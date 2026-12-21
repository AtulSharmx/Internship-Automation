import asyncio
import csv
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.engines import add_engine_paths
from app.paths import AppPaths, free_name
from app.runlog import RunLog
from app.settings import AppSettings

add_engine_paths()

from apollo_tool.models import CompanyResult
from startup_agent.models import Company

from app.pipeline import Pipeline, write_email_input


# --------------------------------------------------------------------- fakes
class FakeScan:
    """Each start (or resume) puts the next batch of new startups in the store.

    A batch that is an int n stands for a round that opened n profiles, all rejected.
    """

    def __init__(self, store, batches=None, final="completed"):
        self.store = store
        self.batches = list(batches or [])
        self.batch = []
        self.rejected = 0
        self.final = final
        self.status = ""
        self.started = []
        self.resumed = []
        self.stop_requested = False
        self.closed = False
        self.recovered = None

    def _next_batch(self):
        batch = self.batches.pop(0) if self.batches else []
        self.rejected = batch if isinstance(batch, int) else 0
        self.batch = [] if isinstance(batch, int) else batch
        self.store.companies.extend(self.batch)

    async def start(self, mode, settings=None, **_):
        self.started.append((mode, settings))
        self._next_batch()
        self.status = self.final
        return SimpleNamespace(job_id=f"S-{len(self.started)}")

    def get_job(self, job_id):
        return SimpleNamespace(
            job_id=job_id,
            status=self.status,
            note="note",
            error="Wellfound showed a verification page",
        )

    def snapshot(self, job_id):
        return {
            "job_id": job_id,
            "status": self.status,
            # one profile per round is rejected; a round with nothing unseen opens none
            "discovered": self.rejected or (len(self.batch) + 1 if self.batch else 0),
            "new_verified": len(self.batch),
        }

    async def resume_job(self, job_id):
        self.resumed.append(job_id)
        if self.status != "paused":
            self._next_batch()
        self.status = "completed"
        return self.get_job(job_id)

    async def request_stop(self):
        self.stop_requested = True
        self.status = "stopped"

    def recover(self):
        return self.recovered

    async def close(self):
        self.closed = True


def verified_result(domain, name):
    return CompanyResult(
        domain=domain,
        company_name=name,
        wellfound_company_id="",
        status="processed",
        email=f"founder@{domain}",
        email_source="verified",
        revealed_name="Asha Rao",
    )


class FakeEmails:
    """Apollo: a company in has_email gets a verified email for one credit, the rest have nobody."""

    def __init__(self, tmp: Path, ledger):
        self.tmp = tmp
        self.ledger = ledger
        self.has_email = None  # None: every company
        self.calls = []
        self.hold = False
        self.hold_from = 0  # hold from this round on (1-based); 0 means never
        self.fail_from = 0  # fail_with from this round on; 0 means from the first
        self.stopped = False
        self.errors = 0
        self.fail_with = None
        self._running = False
        self.state = SimpleNamespace(phase="idle", last_error="", verified=0, credits=0, errors=0)

    @property
    def running(self):
        return self._running

    async def start(self, path, limit, dry_run, output_path=None):
        if self.fail_with is not None and len(self.calls) + 1 >= self.fail_from:
            raise self.fail_with
        self.calls.append((Path(path), limit, dry_run, output_path))
        credits = 0
        for row in csv.DictReader(Path(path).read_text(encoding="utf-8").splitlines()):
            domain = row["domain"]
            if credits >= limit:
                break
            if self.has_email is None or domain in self.has_email:
                self.ledger.statuses[domain] = "processed"
                self.ledger.results[domain] = verified_result(domain, row["company_name"])
                credits += 1
            else:
                self.ledger.statuses[domain] = "no_candidate"
        self.state = SimpleNamespace(
            phase="done",
            last_error="",
            verified=credits,
            credits=credits,
            errors=self.errors,
            logs=[f"[10:00:0{len(self.calls)}] round {len(self.calls)}"],
        )
        self._running = self.hold or (0 < self.hold_from <= len(self.calls))
        return {}

    async def stop(self):
        self.stopped = True
        self._running = False
        self.state.phase = "stopped"

    def status(self):
        return {"phase": self.state.phase}


class FakeLedger:
    def __init__(self, statuses=None):
        self.statuses = statuses or {}
        self.results = {}

    def find_company(self, domain, wfid=""):
        status = self.statuses.get(domain)
        return {"status": status} if status else None

    def result_for(self, domain, wfid=""):
        return self.results.get(domain)


class FakeStore:
    def __init__(self, companies=None):
        self.companies = list(companies or [])

    def verified_companies(self, run_id="", limit=0):
        return list(self.companies)

    def upsert_company(self, company, **kwargs):
        self.added = [*getattr(self, "added", []), company]


class FakeHN:
    """Hacker News hiring posts: hands out its companies, skipping the ones the run says to."""

    def __init__(self, companies=(), fail=False):
        self.pool = list(companies)
        self.fail = fail
        self.asked = []
        self.resets = 0

    def reset(self):
        self.resets += 1

    async def next_batch(self, wanted, skip):
        self.asked.append(wanted)
        if self.fail:
            raise OSError("Hacker News could not be reached")
        out = []
        while self.pool and len(out) < wanted:
            c = self.pool.pop(0)
            if not skip(c.website.split("//")[1]):
                out.append(c)
        return out


class FakeDiscovery:
    def __init__(self, tmp):
        self.tmp = tmp
        self.calls = 0

    async def export_sheet(self, kind, *, platform="", path=None):
        self.calls += 1
        path = path or self.tmp / "startups.xlsx"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
        return SimpleNamespace(path=path)


class FakeLogins:
    def __init__(self):
        self.open_sites = set()
        self.closed = []

    def busy(self):
        return bool(self.open_sites)

    async def close(self, site):
        self.open_sites.discard(site)
        self.closed.append(site)

    async def close_all(self):
        for site in list(self.open_sites):
            await self.close(site)

    async def drop_closed(self):
        return None


def company(name, website, slug=""):
    return Company(
        record_id=name,
        name=name,
        website=website,
        employee_count="1-10",
        wellfound_url=f"https://wellfound.com/company/{slug or name.lower()}",
        source_id=slug or name.lower(),
    )


def batch(*names):
    return [company(n, f"https://{n.lower()}.io") for n in names]


@pytest.fixture
def env(tmp_path):
    paths = AppPaths.default()
    paths.ensure()
    settings = AppSettings(exports_dir=str(tmp_path / "out"), apollo_api_key="test-key")
    store = FakeStore()
    ledger = FakeLedger()
    ns = SimpleNamespace(
        paths=paths,
        settings=settings,
        scan=FakeScan(store, [batch("Alpha", "Beta")]),
        emails=FakeEmails(tmp_path, ledger),
        ledger=ledger,
        store=store,
        discovery=FakeDiscovery(tmp_path),
        logins=FakeLogins(),
        runlog=RunLog(paths.runs_file),
        events=[],
        hn=None,
    )

    def build():
        p = Pipeline(
            scan=ns.scan,
            store=ns.store,
            discovery=ns.discovery,
            emails=ns.emails,
            ledger=ns.ledger,
            runlog=ns.runlog,
            paths=paths,
            get_settings=lambda: ns.settings,
            logins=ns.logins,
            hn=ns.hn,
            poll=0.01,
        )

        async def notify(kind, status):
            ns.events.append(kind)

        p.notify = notify
        return p

    ns.build = build
    return ns


async def finish(pipeline, timeout=5.0):
    for _ in range(int(timeout / 0.01)):
        status = pipeline.status()
        if not status["running"]:
            return status
        await asyncio.sleep(0.01)
    raise AssertionError(f"pipeline still running: {pipeline.status()}")


async def wait_attention(pipeline):
    for _ in range(500):
        if pipeline.status()["needs_attention"]:
            return pipeline.status()
        await asyncio.sleep(0.01)
    raise AssertionError("no attention request")


def run(env, n=5, find_emails=True):
    async def go():
        p = env.build()
        await p.start(new_startups=n, find_emails=find_emails)
        return await finish(p)

    return asyncio.run(go())


def sheet_rows(path):
    from openpyxl import load_workbook

    return list(load_workbook(path)["Emails"].iter_rows(values_only=True))[1:]


# --------------------------------------------------------------------- tests
def test_email_input_skips_ledger_companies(tmp_path):
    companies = [
        company("Alpha", "https://alpha.io"),
        company("Beta", "https://beta.dev"),
        company("Gamma", "https://gamma.ai"),
    ]
    path = tmp_path / "in.csv"
    written = write_email_input(companies, FakeLedger({"beta.dev": "processed"}), path)
    assert written == 2
    rows = list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
    assert [r["domain"] for r in rows] == ["alpha.io", "gamma.ai"]
    assert rows[0]["company_name"] == "Alpha"
    assert rows[0]["wellfound_company_id"] == "alpha"


def test_email_input_retries_no_candidate_companies(tmp_path):
    written = write_email_input(
        [company("Alpha", "https://alpha.io")],
        FakeLedger({"alpha.io": "no_candidate"}),
        tmp_path / "in.csv",
    )
    assert written == 1


def test_email_input_skips_domains_already_sent_in_this_run(tmp_path):
    written = write_email_input(
        [company("Alpha", "https://alpha.io"), company("Beta", "https://beta.dev")],
        FakeLedger(),
        tmp_path / "in.csv",
        skip={"alpha.io"},
    )
    assert written == 1


def test_email_input_skips_missing_domain(tmp_path):
    written = write_email_input(
        [company("Alpha", ""), company("Beta", "https://beta.dev")],
        FakeLedger(),
        tmp_path / "in.csv",
    )
    assert written == 1


def test_excel_files_get_the_app_name_and_a_number_like_windows_copies(tmp_path):
    assert free_name(tmp_path, "Startup Finder") == tmp_path / "Startup Finder.xlsx"
    (tmp_path / "Startup Finder.xlsx").touch()
    (tmp_path / "Startup Finder (1).xlsx").touch()
    assert free_name(tmp_path, "Startup Finder") == tmp_path / "Startup Finder (2).xlsx"


def test_a_second_run_keeps_the_first_runs_excel(env):
    first = Path(run(env, n=5)["output_path"])
    env.discovery.calls = 0
    second = Path(run(env, n=5)["output_path"])
    assert first.name == "Startup Finder.xlsx" and first.exists()
    assert second.name == "Startup Finder (1).xlsx"


def test_stages_run_in_order(env):
    status = run(env, n=5)
    assert status["stage"] == "done"
    _mode, scan_settings = env.scan.started[0]
    assert scan_settings.max_profiles == 10  # twice the emails wanted
    path, limit, dry_run, output = env.emails.calls[0]
    assert limit == 5 and dry_run is False
    assert output == path.with_suffix(".xlsx")  # Apollo's own workbook stays internal
    assert path.read_text(encoding="utf-8").count("\n") == 3  # header + 2 companies
    assert Path(status["output_path"]).name == "Startup Finder.xlsx"
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["alpha.io", "beta.io"]
    assert env.events == ["started", "finished"]
    entry = env.runlog.recent()[0]
    assert entry["status"] == "done"
    # what the run details page shows without reading technical logs
    assert entry["found"] == 3 and entry["new_startups"] == 2  # round 2 had nothing unseen
    assert entry["emails_verified"] == 2 and entry["credits_used"] == 2
    assert entry["activity"] == ["[10:00:01] round 1"]
    assert entry["companies_failed"] == 0


def test_run_keeps_finding_startups_until_it_has_the_emails(env):
    env.scan.batches = [batch("Alpha", "Beta"), batch("Gamma", "Delta", "Echo")]
    env.emails.has_email = {"gamma.io", "delta.io"}
    status = run(env, n=2)
    assert len(env.scan.started) == 2
    assert env.scan.started[1][1].max_profiles == 4  # still 2 missing after round 1
    assert [call[1] for call in env.emails.calls] == [2, 2]
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["gamma.io", "delta.io"]
    assert env.ledger.find_company("echo.io") is None  # left for the next run


def test_a_later_round_only_gets_the_credits_still_missing(env):
    env.scan.batches = [batch("Alpha", "Beta"), batch("Gamma", "Delta")]
    env.emails.has_email = {"alpha.io", "gamma.io", "delta.io"}
    run(env, n=2)
    assert [call[1] for call in env.emails.calls] == [2, 1]
    assert env.runlog.recent()[0]["credits_used"] == 2


def test_run_ends_when_wellfound_has_nothing_new(env):
    env.scan.batches = [batch("Alpha")]
    env.emails.has_email = set()
    status = run(env, n=3)
    assert status["stage"] == "done"
    assert status["exhausted"] is True  # the app tells the user to widen the search
    assert len(env.scan.started) == 2  # the second round had no profile it had not seen
    assert len(env.emails.calls) == 1
    assert sheet_rows(status["output_path"]) == []


def test_a_round_of_only_wrong_size_startups_does_not_end_the_run(env):
    # The 0-credit run: Wellfound showed 2 profiles, both too big. There may be more behind them.
    env.scan.batches = [2, batch("Alpha")]
    status = run(env, n=1)
    assert status["exhausted"] is False
    assert len(env.scan.started) == 2
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["alpha.io"]


def test_a_run_that_gets_its_emails_is_not_called_exhausted(env):
    status = run(env, n=2)
    assert status["exhausted"] is False


def test_a_run_without_emails_also_says_when_wellfound_ran_out(env):
    env.scan.batches = []
    status = run(env, find_emails=False)
    assert status["exhausted"] is True


def test_run_stops_after_the_last_round(env):
    from app.pipeline import MAX_ROUNDS

    env.scan.batches = [batch(f"Co{i}") for i in range(20)]
    env.emails.has_email = set()
    assert run(env, n=3)["stage"] == "done"
    assert len(env.scan.started) == MAX_ROUNDS


def test_start_without_a_key_is_refused(env):
    env.settings.apollo_api_key = "  "

    async def go():
        with pytest.raises(ValueError, match="Apollo API key"):
            await env.build().start(new_startups=5, find_emails=True)

    asyncio.run(go())
    assert env.scan.started == []


def test_a_run_without_emails_needs_no_key(env):
    env.settings.apollo_api_key = ""
    status = run(env, find_emails=False)
    assert status["stage"] == "done"
    assert env.emails.calls == []
    assert env.discovery.calls == 1
    assert Path(status["output_path"]).name == "Startup Finder startups.xlsx"


def test_own_list_without_a_key_is_refused(env, tmp_path):
    env.settings.apollo_api_key = ""

    async def go():
        with pytest.raises(ValueError, match="Apollo API key"):
            await env.build().start_from_file(tmp_path / "list.csv", 3)

    asyncio.run(go())


def test_stop_between_rounds_starts_no_new_round(env):
    env.scan.batches = [batch("Alpha"), batch("Beta")]
    env.emails.has_email = set()
    env.emails.hold = True

    async def go():
        p = env.build()
        await p.start(new_startups=2, find_emails=True)
        while not env.emails.calls:
            await asyncio.sleep(0.01)
        await p.stop()
        return await finish(p)

    status = asyncio.run(go())
    assert status["stage"] == "stopped"
    assert len(env.scan.started) == 1


def test_excel_lists_only_this_runs_verified_emails(env):
    env.ledger.statuses["old.io"] = "processed"
    env.ledger.results["old.io"] = verified_result("old.io", "Old")
    env.emails.has_email = {"beta.io"}
    status = run(env, n=1)
    assert sheet_rows(status["output_path"]) == [
        ("Beta", "beta.io", "Asha Rao", None, "founder@beta.io")
    ]


def test_a_stopped_run_still_writes_the_emails_it_paid_for(env):
    env.scan.batches = [batch("Alpha"), batch("Beta")]
    env.emails.has_email = {"alpha.io", "beta.io"}
    env.emails.hold_from = 2

    async def go():
        p = env.build()
        await p.start(new_startups=2, find_emails=True)
        while len(env.emails.calls) < 2:
            await asyncio.sleep(0.01)
        await p.stop()
        return await finish(p)

    status = asyncio.run(go())
    assert status["stage"] == "stopped"
    assert [row[4] for row in sheet_rows(status["output_path"])] == [
        "founder@alpha.io",
        "founder@beta.io",
    ]
    assert env.runlog.recent()[0]["output_path"] == status["output_path"]


def test_a_failed_round_still_writes_the_earlier_rounds_emails(env):
    from apollo_tool.apollo_api import ApolloError

    env.scan.batches = [batch("Alpha"), batch("Beta")]
    env.emails.has_email = {"alpha.io"}
    env.emails.fail_with = ApolloError("Apollo's rate limit")
    env.emails.fail_from = 2
    status = run(env, n=2)
    assert status["stage"] == "error"
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["alpha.io"]


def test_a_run_stopped_before_apollo_writes_no_sheet(env):
    env.scan.final = "stopped"
    status = run(env, n=2)
    assert status["stage"] == "stopped"
    assert status["output_path"] == ""


def test_status_adds_up_credits_over_rounds(env):
    env.scan.batches = [batch("Alpha"), batch("Beta")]
    env.emails.has_email = {"alpha.io", "beta.io"}

    async def go():
        p = env.build()
        await p.start(new_startups=2, find_emails=True)
        status = await finish(p)
        return status

    status = asyncio.run(go())
    assert status["emails"]["credits"] == 2 and status["emails"]["verified"] == 2
    assert status["emails"]["limit"] == 2
    assert status["scan"]["new_verified"] == 2


def test_an_apollo_key_problem_ends_the_run_with_its_message(env):
    from apollo_tool.apollo_api import BAD_KEY_MESSAGE, ApiAccessError

    env.emails.fail_with = ApiAccessError(BAD_KEY_MESSAGE)
    status = run(env)
    assert status["stage"] == "error"
    assert status["error"] == BAD_KEY_MESSAGE


def test_companies_that_failed_are_kept_in_the_run_entry(env):
    # A run where Apollo could not check some companies must not read as a clean success later.
    env.emails.errors = 2
    run(env, n=2)
    assert env.runlog.recent()[0]["companies_failed"] == 2


def test_paused_scan_sets_needs_attention_and_continue_resumes(env):
    env.scan.final = "paused"

    async def go():
        p = env.build()
        await p.start(new_startups=5, find_emails=False)
        attention = await wait_attention(p)
        assert attention["needs_attention"]["site"] == "wellfound"
        assert "verification" in attention["needs_attention"]["message"]
        await p.continue_run()
        return await finish(p)

    status = asyncio.run(go())
    assert env.scan.resumed == ["S-1"]
    assert status["stage"] == "done"
    assert status["needs_attention"] is None
    assert "needs_attention" in env.events


def test_start_refused_while_running(env):
    env.emails.hold = True

    async def go():
        p = env.build()
        await p.start(new_startups=5, find_emails=True)
        with pytest.raises(ValueError, match="already active"):
            await p.start(new_startups=5, find_emails=True)
        await p.stop()
        return await finish(p)

    assert asyncio.run(go())["stage"] == "stopped"


def test_start_refused_while_login_open(env):
    env.logins.open_sites.add("wellfound")

    async def go():
        with pytest.raises(ValueError, match="sign-in window is still open"):
            await env.build().start(new_startups=5, find_emails=True)

    asyncio.run(go())
    assert env.scan.started == []


def test_shutdown_stops_both_engines_and_closes_browsers(env):
    env.emails.hold = True

    async def go():
        p = env.build()
        await p.start(new_startups=5, find_emails=True)
        for _ in range(200):
            if env.emails.calls:
                break
            await asyncio.sleep(0.01)
        env.logins.open_sites.add("wellfound")
        await p.shutdown()
        return p.status()

    status = asyncio.run(go())
    assert env.emails.stopped
    assert env.scan.closed
    assert env.logins.closed == ["wellfound"]
    assert status["running"] is False


def test_notify_failure_does_not_fail_run(env):
    async def go():
        p = env.build()

        async def broken(kind, status):
            raise RuntimeError("telegram down")

        p.notify = broken
        await p.start(new_startups=5, find_emails=True)
        return await finish(p)

    assert asyncio.run(go())["stage"] == "done"


def test_interrupted_scan_reported_and_resumable(env):
    env.scan.recovered = SimpleNamespace(job_id="S-old")

    async def go():
        p = env.build()
        assert p.status()["resumable_scan_id"] == "S-old"
        await p.resume_last()
        return await finish(p)

    status = asyncio.run(go())
    assert env.scan.resumed == ["S-old"]
    assert status["stage"] == "done"
    assert status["resumable_scan_id"] == ""


def test_a_resumed_run_takes_its_email_target_from_the_settings(env):
    env.settings.new_per_run = 7
    env.scan.recovered = SimpleNamespace(job_id="S-old")

    async def go():
        p = env.build()
        await p.resume_last()
        return await finish(p)

    asyncio.run(go())
    assert env.emails.calls[0][1] == 7


def test_scan_failure_is_error_stage(env):
    env.scan.final = "failed"
    status = run(env)
    assert status["stage"] == "error"
    assert status["error"]
    assert env.emails.calls == []
    assert "error" in env.events


def test_runlog_marks_runs_cut_off_by_closing_the_app(tmp_path):
    log = RunLog(tmp_path / "runs.jsonl")
    log.add({"run_id": "a", "status": "done"})
    log.add({"run_id": "b", "status": "running"})
    log.close_stale()
    entries = {e["run_id"]: e for e in log.recent()}
    assert entries["a"]["status"] == "done"
    assert entries["b"]["status"] == "stopped"
    assert "closed" in entries["b"]["error"]


def test_runlog_keeps_last_entries(tmp_path):
    log = RunLog(tmp_path / "runs.jsonl", keep=3)
    for i in range(5):
        log.add({"run_id": str(i)})
    log.update("4", status="done")
    assert [e["run_id"] for e in log.recent()] == ["4", "3", "2"]
    assert log.recent()[0]["status"] == "done"


# ------------------------------------------------------------ hacker news
def hn_batch(*names):
    return [company(n, f"https://{n.lower()}.dev", slug=f"hn-{n.lower()}") for n in names]


def test_hacker_news_companies_go_to_apollo_with_wellfounds(env):
    env.hn = FakeHN(hn_batch("Kite"))
    status = run(env, n=3)
    assert [row[1] for row in sheet_rows(status["output_path"])] == [
        "kite.dev",
        "alpha.io",
        "beta.io",
    ]
    assert env.hn.resets == 1  # a new run reads this month's posts again
    assert [c.name for c in env.store.added] == ["Kite"]  # listed on the Startups screen too


def test_when_hacker_news_has_enough_wellfound_is_not_opened(env):
    env.hn = FakeHN(hn_batch("Kite", "Moss", "Reed", "Sage"))
    status = run(env, n=2)
    assert env.scan.started == []
    assert len(sheet_rows(status["output_path"])) == 2
    assert status["exhausted"] is False


def test_hacker_news_is_not_used_when_turned_off(env):
    env.hn = FakeHN(hn_batch("Kite"))
    env.settings.use_hn_hiring = False
    run(env, n=2)
    assert env.hn.asked == []


def test_hacker_news_being_down_does_not_stop_the_run(env):
    env.hn = FakeHN(fail=True)
    status = run(env, n=2)
    assert status["stage"] == "done"
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["alpha.io", "beta.io"]


def test_hacker_news_skips_domains_apollo_already_handled(env):
    env.hn = FakeHN(hn_batch("Kite", "Moss"))
    env.ledger.statuses["kite.dev"] = "processed"
    status = run(env, n=1)
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["moss.dev"]


def test_exhausted_only_when_both_sources_have_nothing(env):
    env.scan.batches = []
    env.hn = FakeHN(hn_batch("Kite"))
    status = run(env, n=3)
    assert status["exhausted"] is True
    assert [row[1] for row in sheet_rows(status["output_path"])] == ["kite.dev"]


def test_email_input_lists_a_domain_once(tmp_path):
    # A Hacker News company Wellfound already found comes from both sources in one round.
    path = tmp_path / "in.csv"
    companies = [company("Kite", "https://kite.dev"), company("Kite", "https://www.kite.dev")]
    assert write_email_input(companies, FakeLedger(), path) == 1
