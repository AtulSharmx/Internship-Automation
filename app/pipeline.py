"""One run: discover startups, check their websites, find emails, write Excel.

With emails on, the run goes round its sources (Y Combinator, then Wellfound) and Apollo until
it has the emails asked for, no source has a startup the app has not seen, or MAX_ROUNDS is
reached.

The two engines keep their own guarantees: the Wellfound scan checkpoints every
profile, and the Apollo ledger records a company before any credit is spent.
This module only decides what runs next and what the user needs to know.
"""

from __future__ import annotations

import asyncio
import csv
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from apollo_tool.apollo_api import NO_KEY_MESSAGE, ApolloError
from apollo_tool.db import HANDLED
from apollo_tool.excel_input import company_key, normalize_domain, read_input
from apollo_tool.excel_output import rows_from_results, write_emails_sheet
from startup_agent.jobs import (
    JOB_COMPLETED,
    JOB_FAILED,
    JOB_INTERRUPTED,
    JOB_PAUSED,
    JOB_STOPPED,
    MODE_NEW,
    MODE_NEW_RETRY,
    ScanSettings,
)

from app.filters import Filters
from app.yc_hiring import YCombinatorSource

from .paths import EMAILS_FILE, STARTUPS_FILE, AppPaths, free_name
from .runlog import RunLog
from .settings import AppSettings

log = logging.getLogger(__name__)

EMAIL_COLUMNS = [
    "company_name",
    "website",
    "domain",
    "team_size",
    "niche",
    "wellfound_profile_url",
    "date_scraped",
    "wellfound_company_id",
]
YC_UNAVAILABLE = (
    "The Y Combinator list is unavailable right now, so this run looks on Wellfound only."
)
SHUTDOWN_WAIT_SECONDS = 10
ACTIVITY_KEEP = 150  # activity lines kept per run for the run details page
MAX_ROUNDS = (
    12  # Wellfound + Apollo rounds per run, so a run of only wrong-size startups still ends
)
MAX_PROFILES = 200  # the most startups one Wellfound round opens
SCAN_TOTALS = ("discovered", "inspected", "max_profiles", "new_verified", "duplicates_skipped")
EMAIL_TOTALS = ("credits", "verified", "errors")


class _Halt(Exception):
    """The run ended early; the stage and message are already set."""


def write_email_input(companies: list, ledger, path: Path, skip: set[str] | None = None) -> int:
    """Write the companies Apollo has not handled yet and whose company_key is not in skip."""
    rows = []
    listed: set[str] = set()
    for company in companies:
        domain = normalize_domain(company.website)
        key = company_key(domain)
        if not domain or "." not in domain or key in (skip or ()) or key in listed:
            continue
        wfid = company.source_id or ""
        existing = ledger.find_company(domain, wfid)
        if existing is not None and existing["status"] in HANDLED:
            continue
        listed.add(key)
        rows.append(
            {
                "company_name": company.name,
                "website": company.website,
                "domain": domain,
                "team_size": company.employee_count,
                "niche": company.niche or company.industry,
                "wellfound_profile_url": company.wellfound_url,
                "date_scraped": (company.discovered_at or "")[:10],
                "wellfound_company_id": wfid,
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=EMAIL_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def _own_company(row) -> SimpleNamespace:
    """A row of the user's own list, in the shape write_email_input reads."""
    return SimpleNamespace(
        name=row.company_name,
        website=row.domain,
        source_id=row.wellfound_company_id,
        employee_count="",
        niche="",
        industry="",
        wellfound_url="",
        discovered_at="",
    )


class Pipeline:
    def __init__(
        self,
        *,
        scan,
        store,
        discovery,
        emails,
        ledger,
        runlog: RunLog,
        paths: AppPaths,
        get_settings: Callable[[], AppSettings],
        logins=None,
        yc=None,
        tracker=None,
        poll: float = 0.5,
    ) -> None:
        self.scan = scan
        self.store = store
        self.discovery = discovery
        self.emails = emails
        self.ledger = ledger
        self.runlog = runlog
        self.paths = paths
        self.get_settings = get_settings
        self.logins = logins
        self.yc = yc  # Y Combinator's hiring list; None leaves Wellfound as the only source
        self.tracker = tracker  # the startups the user has already emailed
        self.poll = poll
        self.notify: Callable[[str, dict], Awaitable[None]] | None = None
        self._task: asyncio.Task | None = None
        self._wake = asyncio.Event()
        self._stop_requested = False
        self._scan_job_id = ""
        self._inputs: list[Path] = []
        self._find_emails = False
        self._totals: dict[str, Any] = {}
        self._round_open = False
        self._state: dict[str, Any] = self._blank_state()
        self.filters = Filters()
        self.matches = {}
        recovered = scan.recover()
        self.recovered_settings = getattr(recovered, "settings", {})
        self._resumable = recovered.job_id if recovered is not None else ""

    # ------------------------------------------------------------- state
    @staticmethod
    def _blank_state() -> dict[str, Any]:
        return {
            "run_id": "",
            "stage": "idle",
            "needs_attention": None,
            "output_path": "",
            "error": "",
            "exhausted": False,  # no source had a startup left that the app has not seen
            "source_notice": "",  # a source that could not be read; the run went on without it
            "already_known": 0,  # rows of the user's own list the app already had
        }

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def status(self) -> dict[str, Any]:
        data = dict(self._state)
        data["filters"] = bool(self.filters)
        data["running"] = self.running
        data["resumable_scan_id"] = self._resumable
        data["scan"] = self._scan_totals()
        data["emails"] = self._email_totals() if self._state.get("emails_started") else {}
        data.pop("emails_started", None)
        return data

    def _scan_totals(self) -> dict[str, Any]:
        """The current Wellfound round's snapshot, with counts summed over the run's rounds."""
        current = self.scan.snapshot(self._scan_job_id) if self._scan_job_id else {}
        if not current and not self._totals.get("scan_rounds"):
            return {}
        return {
            **current,
            **{k: self._totals.get(k, 0) + (current.get(k) or 0) for k in SCAN_TOTALS},
        }

    def _email_totals(self) -> dict[str, Any]:
        """The Apollo status, with credits, emails and errors summed over the run's rounds."""
        data = dict(self.emails.status())
        state = self.emails.state
        for key in EMAIL_TOTALS:
            live = getattr(state, key, 0) if self._round_open else 0
            data[key] = self._totals.get("email_" + key, 0) + live
        data["limit"] = self._totals.get("target", 0)
        return data

    def _fold_scan(self) -> None:
        snap = self.scan.snapshot(self._scan_job_id) if self._scan_job_id else {}
        for key in SCAN_TOTALS:
            self._totals[key] = self._totals.get(key, 0) + (snap.get(key) or 0)
        self._totals["scan_rounds"] = self._totals.get("scan_rounds", 0) + 1
        self._scan_job_id = ""

    def _fold_emails(self) -> None:
        state = self.emails.state
        for key in EMAIL_TOTALS:
            self._totals["email_" + key] = self._totals.get("email_" + key, 0) + (
                getattr(state, key, 0) or 0
            )
        logs = self._totals.setdefault("logs", [])
        logs.extend(getattr(state, "logs", []) or [])
        self._round_open = False

    async def _notify(self, kind: str) -> None:
        if self.notify is None:
            return
        try:
            await self.notify(kind, self.status())
        except Exception:  # a notification must never break a run
            log.warning("notification %r failed", kind, exc_info=True)

    # ---------------------------------------------------------- commands
    async def _guard(self, find_emails: bool = False) -> None:
        if find_emails and not self.get_settings().apollo_api_key.strip():
            raise ValueError(NO_KEY_MESSAGE)
        if self.running:
            raise ValueError("A run is already active.")
        if self.logins is not None:
            await self.logins.drop_closed()
            if self.logins.busy():
                raise ValueError(
                    "A sign-in window is still open. Finish signing in and close that window, then start the run."
                )

    def _begin(self, **summary: Any) -> str:
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
        self._stop_requested = False
        self._wake = asyncio.Event()
        self._scan_job_id = ""
        self.filters = Filters()
        self.matches = {}
        self._inputs = []
        self._totals = {}
        self._round_open = False
        self._state = {**self._blank_state(), "run_id": run_id, "stage": "discover"}
        self.runlog.add(
            {
                "run_id": run_id,
                "started_at": time.strftime("%Y-%m-%d %H:%M"),
                "status": "running",
                **summary,
            }
        )
        return run_id

    async def start(
        self,
        new_startups: int,
        find_emails: bool,
        company_type: str | list[str] = "",
        job_role: str | list[str] = "",
    ) -> dict:
        filters = Filters(company_type, job_role)
        await self._guard(find_emails)
        # With emails on, the number is the emails wanted; at most one credit per email.
        self._begin(new_startups=new_startups, find_emails=find_emails, credits_cap=new_startups)
        self.filters = filters
        self._task = asyncio.create_task(
            self._run(new_startups, find_emails, new_startups, resume_id="")
        )
        return self.status()

    async def resume_last(self) -> dict:
        await self._guard(self.get_settings().find_emails)
        if not self._resumable:
            raise ValueError("There is no unfinished run to resume.")
        s = self.get_settings()
        resume_id, self._resumable = self._resumable, ""
        self._begin(resumed=resume_id, find_emails=s.find_emails, credits_cap=s.new_per_run)
        self.filters = Filters(
            self.recovered_settings.get("company_type", ""),
            self.recovered_settings.get("job_role", ""),
        )
        self._task = asyncio.create_task(
            self._run(0, s.find_emails, s.new_per_run, resume_id=resume_id)
        )
        return self.status()

    async def start_from_file(self, path: Path, credits: int) -> dict:
        await self._guard(find_emails=True)
        self._begin(input_file=path.name, credits_cap=credits)
        self._task = asyncio.create_task(self._run_file(path, credits))
        return self.status()

    async def stop(self) -> None:
        if not self.running:
            return
        self._stop_requested = True
        if self._scan_job_id:
            job = self.scan.get_job(self._scan_job_id)
            if job is not None and job.status not in (
                JOB_COMPLETED,
                JOB_FAILED,
                JOB_STOPPED,
                JOB_INTERRUPTED,
            ):
                await self.scan.request_stop()
        if self.emails.running:
            await self.emails.stop()
        self._wake.set()

    async def continue_run(self) -> None:
        attention = self._state.get("needs_attention")
        if not attention:
            raise ValueError("Nothing is waiting to continue.")
        if self.logins is not None and attention["site"] in getattr(self.logins, "open_sites", ()):
            await self.logins.close(attention["site"])
        await self.scan.resume_job(self._scan_job_id)
        self._state["needs_attention"] = None
        self._wake.set()

    async def shutdown(self) -> None:
        await self.stop()
        task = self._task
        if task is not None and not task.done():
            try:
                await asyncio.wait_for(asyncio.shield(task), SHUTDOWN_WAIT_SECONDS)
            except TimeoutError, Exception:  # noqa: BLE001
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        await self.scan.close()
        email_task = getattr(self.emails, "_task", None)
        if email_task is not None and not email_task.done():
            # The ledger row is written before any credit is spent, so cancelling is safe.
            email_task.cancel()
            await asyncio.gather(email_task, return_exceptions=True)
        if self.logins is not None:
            await self.logins.close_all()

    # ------------------------------------------------------------ stages
    def _halt(self, stage: str, message: str = "") -> _Halt:
        self._state["stage"] = stage
        self._state["error"] = message
        return _Halt()

    async def _run(
        self, new_startups: int, find_emails: bool, credits: int, resume_id: str
    ) -> None:
        await self._guarded(self._full(new_startups, find_emails, credits, resume_id))

    async def _run_file(self, path: Path, credits: int) -> None:
        async def body() -> None:
            self._find_emails = True
            self._totals["target"] = credits
            rows = [row for row in read_input(path).rows if row.domain]
            known = self._known()
            self._state["already_known"] = len({company_key(r.domain) for r in rows} & known)
            fresh = self.paths.imports / f"run_{self._state['run_id']}_own.csv"
            if write_email_input([_own_company(row) for row in rows], self.ledger, fresh, known):
                self._state["stage"] = "emails"
                await self._emails(fresh, credits)
            await self._excel()

        await self._guarded(body())

    async def _guarded(self, body) -> None:
        await self._notify("started")
        try:
            await body
            self._state["stage"] = "done"
            await self._notify("finished")
        except _Halt:
            await self._keep_paid_emails()
            await self._notify("error" if self._state["stage"] == "error" else "stopped")
        except asyncio.CancelledError:
            self._state["stage"] = "stopped"
            raise
        except Exception as exc:  # shown to the user, logged in full
            log.exception("run failed")
            self._state["stage"] = "error"
            self._state["error"] = f"{type(exc).__name__}: {exc}"
            await self._keep_paid_emails()
            await self._notify("error")
        finally:
            self._finish_log()

    async def _full(
        self, new_startups: int, find_emails: bool, credits: int, resume_id: str
    ) -> None:
        s = self.get_settings()
        self._find_emails = find_emails and credits > 0
        self._totals["target"] = credits
        # Companies never to show or pay for again: earlier runs, emailed ones, then this run's.
        known = self._known()
        yc = self.yc if s.use_yc else None
        if yc is not None:
            if isinstance(yc, YCombinatorSource):
                yc.reset(self.filters)
            else:
                yc.reset()
        for round_no in range(1, MAX_ROUNDS + 1):
            self._check_stop()
            missing = credits - self._totals.get("email_credits", 0)
            yc_found: list = []
            if round_no == 1 and resume_id:
                self._scan_job_id = resume_id
                await self.scan.resume_job(resume_id)
            else:
                # Many tiny startups have nobody in Apollo, so look at twice the emails still missing.
                wanted = min(2 * missing, MAX_PROFILES) if self._find_emails else new_startups
                if yc is not None:
                    yc_found = await self._y_combinator(yc, wanted, known)
                    if self._state["source_notice"]:
                        yc = None  # down: do not wait for it again in every round
                still = wanted - len(yc_found)
                if still > 0:  # Wellfound's browser opens only for what is still needed
                    await self._start_scan(still, retry=round_no == 1 and s.retry_incomplete)
            # Only startups not seen before count; 0 means both sources ran out for this search.
            opened = len(yc_found)
            scan_id = self._scan_job_id
            if self._scan_job_id:
                self._state["stage"] = "discover"
                await self._wait_scan()
                opened += (self.scan.snapshot(self._scan_job_id) or {}).get("discovered") or 0
                self._fold_scan()
            self._check_stop()
            if self.filters:
                candidates = list(yc_found)
                if scan_id:
                    candidates.extend(self.store.verified_companies(run_id=scan_id))
                for company in candidates:
                    if self.filters.accepts(company):
                        self.matches[company_key(company.website)] = company
                self._totals["new_verified"] = len(self.matches)
            if not self._find_emails:
                self._state["exhausted"] = opened == 0
                break
            path = self.paths.imports / f"run_{self._state['run_id']}_{round_no}.csv"
            companies = (
                list(self.matches.values())
                if self.filters
                else [*yc_found, *self.store.verified_companies()]
            )
            written = write_email_input(companies, self.ledger, path, known)
            if written:
                known.update(company_key(row.domain) for row in read_input(path).rows)
                self._state["stage"] = "emails"
                await self._emails(path, missing)
            if self._totals.get("email_credits", 0) >= credits:
                break
            if opened == 0:
                self._state["exhausted"] = True
                break
        await self._excel()

    def _known(self) -> set[str]:
        """Every company Apollo has handled or the user has emailed, in any run."""
        domains = [*self.ledger.handled_domains()]
        if self.tracker is not None:
            domains += self.tracker.domains()
        return {company_key(domain) for domain in domains}

    async def _y_combinator(self, yc, wanted: int, known: set[str]) -> list:
        """New hiring companies from Y Combinator; if the list is down the run goes on without."""
        self._state["stage"] = "discover"
        # Startups Wellfound passed over (size, website down) are not listed, so YC may offer them.
        have = known | {company_key(c.website) for c in self.store.verified_companies()}

        def skip(domain: str) -> bool:
            self._check_stop()  # asked before every website check, so Stop never waits for many
            return company_key(domain) in have

        self._totals["scan_rounds"] = self._totals.get("scan_rounds", 0) + 1
        found: list = []
        while len(found) < wanted:  # one at a time, so the counts are live
            try:
                batch = await yc.next_batch(1, skip)
            except _Halt:
                raise
            except Exception as exc:  # noqa: BLE001 - an optional source must never end the run
                log.warning("the Y Combinator list could not be read: %r", exc)
                self._state["source_notice"] = YC_UNAVAILABLE
                break
            if not batch:
                break
            if self.filters and not self.filters.accepts(batch[0]):
                continue
            try:
                self.store.upsert_company(batch[0])
            except Exception:  # the Startups list is a nicety; Apollo still gets the company
                log.exception("saving a Y Combinator company to the startups list failed")
            found += batch
            for key in ("discovered", "inspected", "new_verified"):
                self._totals[key] = self._totals.get(key, 0) + 1
        return found

    async def _start_scan(self, max_profiles: int, retry: bool) -> None:
        s = self.get_settings()
        scan_settings = ScanSettings(
            company_type=list(self.filters.company_type),
            job_role=list(self.filters.job_role),
            max_profiles=max_profiles,
            delay_seconds=s.delay_seconds,
            max_retries=s.retries,
            retry_incomplete=retry,
        )
        job = await self.scan.start(MODE_NEW_RETRY if retry else MODE_NEW, scan_settings)
        self._scan_job_id = job.job_id

    async def _wait_scan(self) -> None:
        while True:
            job = self.scan.get_job(self._scan_job_id)
            if job is None:
                raise self._halt("error", "The Wellfound scan failed.")
            status = job.status
            if status == JOB_COMPLETED:
                return
            if status == JOB_PAUSED:
                if not self._state["needs_attention"]:
                    self._state["needs_attention"] = {
                        "site": "wellfound",
                        "message": job.error
                        or job.note
                        or "Wellfound needs you to verify in the browser.",
                    }
                    await self._notify("needs_attention")
            elif status in (JOB_STOPPED, JOB_INTERRUPTED):
                raise self._halt("stopped")
            elif status == JOB_FAILED:
                raise self._halt("error", job.error or "The Wellfound scan failed.")
            elif self.scan.snapshot(self._scan_job_id).get("discovered"):
                self._state["stage"] = "websites"
            await asyncio.sleep(self.poll)

    async def _emails(self, path: Path, credits: int) -> None:
        """One Apollo round over the companies in path; its workbook stays in the imports folder."""
        self._check_stop()
        self._state["emails_started"] = True
        self._inputs.append(path)
        try:
            await self.emails.start(path, credits, False, output_path=path.with_suffix(".xlsx"))
        except ApolloError as exc:
            raise self._halt("error", str(exc)) from exc
        self._round_open = True
        while self.emails.running:
            if self._stop_requested and self.emails.state.phase != "stopping":
                await self.emails.stop()
            await asyncio.sleep(self.poll)
        self._fold_emails()
        state = self.emails.state
        if self._stop_requested:
            raise self._halt("stopped")
        if state.phase == "error":
            raise self._halt("error", state.last_error or "Finding emails failed.")

    def _check_stop(self) -> None:
        if self._stop_requested:
            raise self._halt("stopped")

    async def _excel(self) -> None:
        self._state["stage"] = "excel"
        if not self._find_emails:
            if self.filters and not self.matches:
                return
            if self.filters:
                from startup_agent.export import SHEET_COLUMNS, SHEET_HEADERS
                from startup_agent.xlsx import xlsx_bytes

                path = free_name(Path(self.get_settings().exports_dir), STARTUPS_FILE)
                path.parent.mkdir(parents=True, exist_ok=True)
                columns = SHEET_COLUMNS + self.filters.columns
                rows = []
                for company in self.matches.values():
                    row = {
                        "name": company.name,
                        "website": company.website,
                        "platform": company.platform,
                        "members": company.employee_count or "Unknown",
                    }
                    row.update(
                        zip(self.filters.columns, self.filters.matched_values(company), strict=True)
                    )
                    rows.append(row)
                widths: dict[str, float] = {
                    "name": 32,
                    "website": 38,
                    "platform": 19,
                    "members": 22,
                }
                for key in self.filters.columns:
                    widths[key] = min(100, max(22, max(len(row[key]) for row in rows) + 5))
                path.write_bytes(
                    xlsx_bytes(rows, columns=columns, header_map=SHEET_HEADERS, widths=widths)
                )
                self._state["output_path"] = str(path)
                return
            result = await self.discovery.export_sheet(
                "xlsx",
                path=free_name(Path(self.get_settings().exports_dir), STARTUPS_FILE),
            )
            self._state["output_path"] = str(result.path)
            return
        await self._write_sheet()

    async def _keep_paid_emails(self) -> None:
        """A run that ends early still gets its sheet: the credits for its emails are spent."""
        if not (self._find_emails and self._inputs and not self._state["output_path"]):
            return
        try:
            await self._write_sheet()
        except Exception:  # the stop or error the user sees matters more than this file
            log.exception("writing the emails sheet of an unfinished run failed")

    async def _write_sheet(self) -> None:
        """The user's Excel: this run's verified emails, read from the ledger."""
        results, seen = [], set()
        for path in self._inputs:
            for row in read_input(path).rows:
                if row.domain and row.domain not in seen:
                    seen.add(row.domain)
                    result = self.ledger.result_for(row.domain, row.wellfound_company_id)
                    if result is not None:
                        results.append(result)
        target = free_name(Path(self.get_settings().exports_dir), EMAILS_FILE)
        rows = rows_from_results(results)
        if self.filters and not rows:
            return
        extra = {}
        if self.filters:
            for row in rows:
                company = self.matches.get(company_key(row.domain))
                if company is not None:
                    extra[row.domain] = self.filters.matched_values(company)
        output = await asyncio.to_thread(
            write_emails_sheet,
            target,
            rows,
            contact_header="Contact Title" if self.filters.job_role else "Role",
            extra_headers=self.filters.columns,
            extra_values=extra,
        )
        self._state["output_path"] = str(output)

    def _finish_log(self) -> None:
        if self._round_open:  # the run ended while Apollo was still working
            self._fold_emails()
        if self._scan_job_id:
            self._fold_scan()
        totals = self._totals
        self.runlog.update(
            self._state["run_id"],
            status=self._state["stage"],
            finished_at=time.strftime("%Y-%m-%d %H:%M"),
            output_path=self._state["output_path"],
            error=self._state["error"],
            source_notice=self._state["source_notice"],
            new_startups=totals.get("new_verified", 0),
            found=totals.get("discovered", 0),
            already_seen=totals.get("duplicates_skipped", 0),
            activity=list(totals.get("logs", []))[-ACTIVITY_KEEP:],
            emails_verified=totals.get("email_verified", 0),
            credits_used=totals.get("email_credits", 0),
            companies_failed=totals.get("email_errors", 0),
        )
