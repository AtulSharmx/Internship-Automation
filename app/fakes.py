"""Stand-in engines for development and UI checks (STARTUP_FINDER_FAKE_ENGINES=1).

They walk through every stage in a few seconds, never open a browser and never
touch Wellfound or Apollo. The real app never loads this module.
"""

from __future__ import annotations

import asyncio
import csv
import os
import time
from pathlib import Path
from types import SimpleNamespace

from openpyxl import Workbook

NAMES = [
    "Lumen Labs",
    "Quill",
    "Ferrous",
    "Tidepool",
    "Orbital Kitchen",
    "Northbeam",
    "Plinth",
    "Sparrow AI",
]


def _company(i: int):
    from startup_agent.models import Company

    name = NAMES[i % len(NAMES)] + ("" if i < len(NAMES) else f" {i}")
    slug = name.lower().replace(" ", "")
    return Company(
        record_id=str(i),
        name=name,
        website=f"https://{slug}.example",
        employee_count="1-10 Employees",
        website_status="verified",
        wellfound_url=f"https://wellfound.com/company/{slug}",
        source_id=slug,
        source_name="wellfound",
        discovered_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
    )


def _write_xlsx(path: Path, rows: list[list[str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.worksheets[0]
    for row in rows:
        sheet.append(row)
    book.save(path)
    return path


class DevStore:
    def __init__(self) -> None:
        self.companies: list = []

    def upsert_company(self, company, **_) -> None:
        self.companies.append(company)

    def verified_companies(self, run_id: str = "", limit: int = 0) -> list:
        return list(self.companies)

    def list_companies(self, *, limit: int = 50, offset: int = 0, search: str = "") -> list:
        rows = [c for c in reversed(self.companies) if search.lower() in c.name.lower()]
        return rows[offset : offset + limit]

    def close(self) -> None:
        return None


class DevYC:
    """Dev only: two hiring companies from "Y Combinator", no network."""

    def reset(self) -> None:
        self.pool = [_company(1000), _company(1001)]
        for company in self.pool:
            company.source_name, company.employee_count = "y combinator", "12 employees"
            company.wellfound_url = ""

    async def next_batch(self, wanted: int, skip) -> list:
        if os.environ.get("STARTUP_FINDER_FAKE_TROUBLE") == "ycdown":
            raise OSError("yc-oss is down (dev only)")
        out = []
        while self.pool and len(out) < wanted:
            company = self.pool.pop(0)
            if not skip(company.website.split("//")[1]):
                out.append(company)
        return out


class DevScan:
    def __init__(self, store: DevStore, speed: float) -> None:
        self.store, self.speed = store, speed
        self.jobs: dict[str, dict] = {}
        # Dev only: "exhausted" makes Wellfound run out after 4 startups, to check that message.
        self.pool = 4 if os.environ.get("STARTUP_FINDER_FAKE_TROUBLE") == "exhausted" else 10**6
        self.cfg = SimpleNamespace()

    def recover(self):
        if os.environ.get("STARTUP_FINDER_FAKE_TROUBLE") != "resume":
            return None
        # Dev only: pretend the app was closed in the middle of a scan.
        self.jobs["S-0"] = {
            "job_id": "S-0",
            "status": "paused",
            "discovered": 3,
            "inspected": 1,
            "new_verified": 1,
            "duplicates_skipped": 0,
            "max_profiles": 3,
            "note": "",
            "error": "",
            "last_profile": "",
        }
        return self.get_job("S-0")

    async def start(self, mode, settings, **_):
        job_id = f"S-{len(self.jobs) + 1}"
        self.jobs[job_id] = {
            "job_id": job_id,
            "status": "running",
            "discovered": 0,
            "inspected": 0,
            "new_verified": 0,
            "duplicates_skipped": 0,
            "max_profiles": settings.max_profiles,
            "note": "",
            "error": "",
            "last_profile": "",
        }
        asyncio.get_running_loop().create_task(self._work(job_id))
        return SimpleNamespace(job_id=job_id)

    async def _work(self, job_id: str) -> None:
        job = self.jobs[job_id]
        await asyncio.sleep(self.speed * 2)
        count = max(0, min(job["max_profiles"], self.pool - len(self.store.companies)))
        job["discovered"] = count
        for _ in range(count):
            if job["status"] != "running":
                return
            company = _company(len(self.store.companies))
            job["last_profile"] = company.wellfound_url
            await asyncio.sleep(self.speed)
            self.store.companies.append(company)
            job["inspected"] += 1
            job["new_verified"] += 1
        job["status"] = "completed"

    def get_job(self, job_id):
        job = self.jobs.get(job_id)
        return SimpleNamespace(**job) if job else None

    def snapshot(self, job_id):
        return dict(self.jobs.get(job_id, {}))

    async def resume_job(self, job_id):
        self.jobs[job_id]["status"] = "running"
        asyncio.get_running_loop().create_task(self._work(job_id))
        return self.get_job(job_id)

    async def request_stop(self):
        for job in self.jobs.values():
            if job["status"] == "running":
                job["status"] = "stopped"

    async def close(self) -> None:
        await self.request_stop()


class DevDiscovery:
    def __init__(self, store: DevStore, exports_dir: Path) -> None:
        self.store = store
        self.exporter = SimpleNamespace(cfg=SimpleNamespace(export_dir=exports_dir))

    async def export_sheet(self, kind, *, path=None):
        rows = [[c.name, c.website, c.platform, c.employee_count] for c in self.store.companies]
        path = (
            path or self.exporter.cfg.export_dir / f"startups_{time.strftime('%Y%m%d-%H%M%S')}.xlsx"
        )
        return SimpleNamespace(
            path=_write_xlsx(path, [["Name", "Website", "Platform", "Members"], *rows])
        )


class DevLedger:
    def __init__(self) -> None:
        self.statuses: dict[str, str] = {}
        self.results: dict[str, object] = {}

    def find_company(self, domain, wfid=""):
        status = self.statuses.get(domain)
        return {"status": status} if status else None

    def result_for(self, domain, wfid=""):
        return self.results.get(domain)

    def handled_domains(self) -> list[str]:
        return [d for d, status in self.statuses.items() if status != "no_candidate"]

    def record(self, domain: str, name: str) -> None:
        from apollo_tool.models import CompanyResult, Person

        email = f"founder@{domain}"
        self.statuses[domain] = "processed"
        self.results[domain] = CompanyResult(
            domain=domain,
            company_name=name,
            wellfound_company_id="",
            status="processed",
            email=email,
            email_source="verified",
            revealed_name=f"Founder of {name}",
            people=[
                Person(
                    person_key="dev",
                    name_raw=f"Founder of {name}",
                    full_name=f"Founder of {name}",
                    masked=False,
                    title="Founder & CEO",
                    email=email,
                    source="verified",
                )
            ],
        )

    def reset_domain(self, domain):
        return self.statuses.pop(domain, None) is not None


class DevEmails:
    """Every third startup has nobody in Apollo, so a run needs more than one round."""

    def __init__(self, exports_dir: Path, speed: float, ledger: DevLedger) -> None:
        self.settings = SimpleNamespace(exports_dir=exports_dir, people_pages=2)
        self.speed = speed
        self.ledger = ledger
        self._task: asyncio.Task | None = None
        self._stop = False
        self.state = self._fresh()
        # Dev only: "errors" or "badkey" makes the first email round hit that problem once.
        self.trouble = os.environ.get("STARTUP_FINDER_FAKE_TROUBLE", "")

    @staticmethod
    def _fresh():
        return SimpleNamespace(
            phase="idle",
            running=False,
            current_company="",
            credits=0,
            verified=0,
            planned=0,
            handled=0,
            output_path="",
            last_error="",
            errors=0,
            logs=[],
        )

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self, path, limit, dry_run, output_path=None):
        text = await asyncio.to_thread(Path(path).read_text, encoding="utf-8")
        rows = list(csv.DictReader(text.splitlines()))
        self.state = self._fresh()
        self.state.phase, self.state.running, self.state.planned = "running", True, len(rows)
        self._stop = False
        self._task = asyncio.get_running_loop().create_task(self._work(rows, limit))
        return vars(self.state)

    async def _work(self, rows: list[dict], limit: int) -> None:
        from apollo_tool.apollo_api import BAD_KEY_MESSAGE

        for row in rows:
            if self._stop or self.state.credits >= limit:
                break
            domain = row.get("domain") or row.get("website", "").split("//")[-1].strip("/")
            self.state.current_company = row["company_name"]
            self.state.logs.append(
                f"[{time.strftime('%H:%M:%S')}] {row['company_name']} <{domain}>"
            )
            await asyncio.sleep(self.speed)
            trouble, self.trouble = self.trouble, ""
            if trouble == "badkey":
                self.state.last_error = BAD_KEY_MESSAGE
                self.state.phase, self.state.running = "error", False
                return
            if trouble == "errors":
                self.state.errors += 2  # two companies failed; the run carries on
            self.state.handled += 1
            if sum(map(ord, domain)) % 3 == 0:
                self.ledger.statuses[domain] = "no_candidate"
                self.state.logs.append("  nobody with an email in Apollo (0 credits)")
                continue
            self.ledger.record(domain, row["company_name"])
            self.state.credits += 1
            self.state.verified += 1
        self.state.phase = "stopped" if self._stop else "done"
        self.state.running = False

    async def stop(self):
        self._stop = True
        self.state.phase = "stopping"
        return vars(self.state)

    def status(self) -> dict:
        data = dict(vars(self.state))
        data["logs"] = list(self.state.logs)
        return data


class DevLogins:
    def __init__(self) -> None:
        self.open_sites: set[str] = set()

    def busy(self) -> bool:
        return bool(self.open_sites)

    async def open(self, site):
        self.open_sites.add(site)

    async def check(self, site):
        if site not in self.open_sites:
            raise ValueError("Open the sign-in window first.")
        return True

    async def close(self, site):
        self.open_sites.discard(site)

    async def close_all(self):
        self.open_sites.clear()

    async def drop_closed(self):
        return None
