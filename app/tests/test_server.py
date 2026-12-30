import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.engines import add_engine_paths
from app.paths import AppPaths
from app.runlog import RunLog
from app.settings import AppSettings, load_settings, save_settings
from app.tracker import Tracker

add_engine_paths()

from app import server
from app.server import AppContext, build_app

TOKEN = "t0ken"


class FakePipeline:
    def __init__(self):
        self.running = False
        self.started = []
        self.attention = None

    def status(self):
        return {"running": self.running, "stage": "idle", "needs_attention": self.attention}

    async def start(self, new_startups, find_emails):
        if self.running:
            raise ValueError("A run is already active.")
        self.started.append((new_startups, find_emails))
        return self.status()

    async def start_from_file(self, path, credits):
        self.started.append((Path(path), credits))
        return self.status()

    async def stop(self):
        return None

    async def continue_run(self):
        raise ValueError("Nothing is waiting to continue.")

    async def resume_last(self):
        return self.status()


class FakeLogins:
    def __init__(self):
        self.opened = []

    async def open(self, site):
        self.opened.append(site)

    async def check(self, site):
        return True

    async def close(self, site):
        return None

    def busy(self):
        return False


class FakeStore:
    def __init__(self):
        self.calls = []

    def list_companies(self, *, limit=50, offset=0, search=""):
        self.calls.append((limit, offset, search))
        return [
            SimpleNamespace(
                name="Alpha",
                website="https://alpha.io",
                employee_count="1-10",
                website_status="verified",
                discovered_at="2026-12-15T10:00:00",
                wellfound_url="https://wellfound.com/company/alpha",
                source_id="alpha",
                source_name="",
            ),
            SimpleNamespace(
                name="Beta",
                website="https://beta.dev",
                employee_count="",
                website_status="verified",
                discovered_at="2026-12-16T10:00:00",
                wellfound_url="",
                source_id="yc-beta.dev",
                source_name="y combinator",
            ),
            SimpleNamespace(
                name="Gamma",
                website="https://gamma.dev",
                employee_count="",
                website_status="verified",
                discovered_at="2026-12-10T10:00:00",
                wellfound_url="",
                source_id="",
                source_name="an older source",
            ),
        ]


class FakeLedger:
    def __init__(self):
        self.reset = []

    def find_company(self, domain, wfid=""):
        return {"status": "processed"} if domain == "alpha.io" else None

    def reset_domain(self, domain):
        self.reset.append(domain)
        return True


@pytest.fixture
def saved():
    return []


@pytest.fixture
def ctx(tmp_path, saved):
    paths = AppPaths.default()
    paths.ensure()
    c = AppContext(
        paths=paths,
        pipeline=FakePipeline(),
        logins=FakeLogins(),
        runlog=RunLog(paths.runs_file),
        store=FakeStore(),
        ledger=FakeLedger(),
        discovery=None,
        emails=None,
        tracker=Tracker(paths.data / "tracker.db"),
        settings=AppSettings(exports_dir=str(tmp_path / "out")),
        on_settings_saved=saved.append,
    )
    return c


@pytest.fixture
def client(ctx):
    return TestClient(build_app(ctx, TOKEN), headers={"X-App-Token": TOKEN})


def test_missing_token_is_401(ctx):
    assert TestClient(build_app(ctx, TOKEN)).get("/api/status").status_code == 401


def test_wrong_token_is_401(ctx):
    response = TestClient(build_app(ctx, TOKEN)).get("/api/status", headers={"X-App-Token": "nope"})
    assert response.status_code == 401


def test_ui_needs_no_token(ctx):
    assert TestClient(build_app(ctx, TOKEN)).get("/").status_code == 200


def test_page_limits_scripts_to_its_own_files(ctx):
    policy = TestClient(build_app(ctx, TOKEN)).get("/").headers["Content-Security-Policy"]
    directives = {part.split()[0]: part.split()[1:] for part in policy.split("; ")}
    assert directives["default-src"] == ["'self'"]
    assert directives["object-src"] == ["'none'"]
    assert "script-src" not in directives  # falls back to default-src 'self'
    assert "'unsafe-inline'" not in policy and "'unsafe-eval'" not in policy


def test_status_ok_with_token(client):
    data = client.get("/api/status").json()
    assert data["stage"] == "idle"
    assert data["setup"] == {
        "wellfound": False,
        "apollo": False,
        "dismissed": False,
        "toured": False,
    }


def test_run_starts_pipeline(client, ctx):
    response = client.post("/api/run", json={"new_startups": 5, "find_emails": True})
    assert response.status_code == 200
    assert ctx.pipeline.started == [(5, True)]


def test_run_while_running_is_409(client, ctx):
    ctx.pipeline.running = True
    response = client.post("/api/run", json={"new_startups": 5, "find_emails": True})
    assert response.status_code == 409
    assert "already active" in response.json()["detail"]


def test_run_rejects_out_of_range(client):
    assert client.post("/api/run", json={"new_startups": 0, "find_emails": True}).status_code == 422


def test_continue_without_attention_is_409(client):
    assert client.post("/api/continue").status_code == 409


def test_settings_get_hides_token(client, ctx):
    ctx.settings.telegram_token = "secret"
    data = client.get("/api/settings").json()
    assert data["telegram_token"] == "set"


def test_settings_put_saves_and_applies(client, ctx, saved):
    response = client.put("/api/settings", json={"new_per_run": 40, "telegram_token": ""})
    assert response.status_code == 200
    assert load_settings(ctx.paths).new_per_run == 40
    assert saved[-1].new_per_run == 40


def test_settings_put_accepts_firefox_on_linux(client, ctx, saved, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    response = client.put("/api/settings", json={"browser": "firefox"})
    assert response.status_code == 200
    assert load_settings(ctx.paths).browser == "firefox"
    assert saved[-1].browser == "firefox"


def test_settings_put_keeps_token_when_placeholder_sent(client, ctx):
    ctx.settings.telegram_token = "secret"
    client.put("/api/settings", json={"telegram_token": "set", "new_per_run": 30})
    assert ctx.settings.telegram_token == "secret"


def test_settings_put_validation_error_is_400(client):
    response = client.put("/api/settings", json={"new_per_run": 500})
    assert response.status_code == 400
    assert "between 1 and 200" in response.json()["detail"]


def test_settings_put_while_running_is_409(client, ctx):
    ctx.pipeline.running = True
    assert client.put("/api/settings", json={"new_per_run": 30}).status_code == 409


def test_startups_limit_capped_at_200(client, ctx):
    data = client.get("/api/startups", params={"limit": 5000, "q": "alp"}).json()
    assert ctx.store.calls[-1] == (200, 0, "alp")
    assert data["items"][0]["email_status"] == "processed"
    assert data["items"][0]["name"] == "Alpha"


def test_startups_say_where_each_one_came_from(client):
    items = client.get("/api/startups").json()["items"]
    assert [i["source"] for i in items] == ["Wellfound", "Y Combinator", "Other"]


def test_open_outside_exports_is_400(client, ctx, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "open_path", opened.append)
    outside = tmp_path / "secret.xlsx"
    outside.write_text("x")
    ctx.runlog.add({"run_id": "r1", "output_path": str(outside)})
    assert client.post("/api/open", json={"run_id": "r1", "what": "file"}).status_code == 400
    assert opened == []


def test_open_inside_exports(client, ctx, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "open_path", opened.append)
    out = Path(ctx.settings.exports_dir)
    out.mkdir(parents=True)
    (out / "run.xlsx").write_text("x")
    ctx.runlog.add({"run_id": "r2", "output_path": str(out / "run.xlsx")})
    assert client.post("/api/open", json={"run_id": "r2", "what": "folder"}).status_code == 200
    assert opened == [out.resolve()]


def test_open_exports_creates_and_opens_the_excel_folder(client, ctx, monkeypatch):
    opened = []
    monkeypatch.setattr(server, "open_path", opened.append)
    out = Path(ctx.settings.exports_dir)
    assert not out.exists()
    assert client.post("/api/open-exports").json() == {"ok": True}
    assert out.is_dir()
    assert opened == [out.resolve()]


def test_startups_export_opens_the_written_sheet(client, ctx, tmp_path, monkeypatch):
    opened, calls = [], []
    sheet = tmp_path / "startups.xlsx"

    async def export_sheet(kind, *, path=None):
        calls.append((kind, path))
        return SimpleNamespace(path=sheet)

    ctx.discovery = SimpleNamespace(export_sheet=export_sheet)
    monkeypatch.setattr(server, "open_path", opened.append)
    response = client.post("/api/startups/export")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "path": str(sheet)}
    assert calls == [("xlsx", Path(ctx.settings.exports_dir) / "Startup Finder startups.xlsx")]
    assert opened == [sheet.resolve()]


def test_resume_returns_the_run_status(client, ctx):
    response = client.post("/api/resume")
    assert response.status_code == 200
    assert response.json()["stage"] == "idle"


def test_resume_with_nothing_to_resume_is_409(client, ctx):
    async def resume_last():
        raise ValueError("There is no stopped run to resume.")

    ctx.pipeline.resume_last = resume_last
    response = client.post("/api/resume")
    assert response.status_code == 409
    assert response.json()["detail"] == "There is no stopped run to resume."


def test_upload_rejects_wrong_extension(client):
    response = client.post(
        "/api/run/file", data={"credits": "2"}, files={"file": ("list.exe", b"MZ")}
    )
    assert response.status_code == 400


def test_upload_valid_csv_starts_email_run(client, ctx):
    body = b"company_name,website\nAlpha,https://alpha.io\n"
    response = client.post(
        "/api/run/file", data={"credits": "2"}, files={"file": ("../../list.csv", body)}
    )
    assert response.status_code == 200
    path, credits = ctx.pipeline.started[0]
    assert credits == 2
    assert path.parent == ctx.paths.imports / "uploads"
    assert path.name.endswith("list.csv")


def test_upload_unreadable_list_is_400(client):
    response = client.post(
        "/api/run/file", data={"credits": "2"}, files={"file": ("list.csv", b"foo,bar\n1,2\n")}
    )
    assert response.status_code == 400


def test_the_feature_tour_is_shown_once(client):
    assert client.get("/api/status").json()["setup"]["toured"] is False
    assert client.post("/api/setup/tour").json()["toured"] is True
    assert client.get("/api/status").json()["setup"]["toured"] is True


def test_login_open_and_check_records_setup(client, ctx):
    assert client.post("/api/login/wellfound/open").status_code == 200
    assert client.post("/api/login/wellfound/check").json() == {"signed_in": True}
    assert client.get("/api/status").json()["setup"]["wellfound"] is True


def test_apollo_has_no_sign_in_window(client):
    assert client.post("/api/login/apollo/open").status_code == 404


def test_login_check_browser_failure_is_409_with_reason(client, ctx):
    async def broken(site):
        raise RuntimeError("Wellfound showed a verification screen.")

    ctx.logins.check = broken
    response = client.post("/api/login/wellfound/check")
    assert response.status_code == 409
    assert "verification screen" in response.json()["detail"]


def test_choose_folder_returns_picked_path(client, ctx, tmp_path):
    seen = []
    ctx.pick_folder = lambda start: seen.append(start) or str(tmp_path)
    response = client.post("/api/choose-folder")
    assert response.json() == {"path": str(tmp_path)}
    assert seen == [ctx.settings.exports_dir]


def test_choose_folder_cancelled_is_null(client, ctx):
    ctx.pick_folder = lambda start: None
    assert client.post("/api/choose-folder").json() == {"path": None}


def test_choose_folder_without_window_is_409(client, ctx):
    ctx.pick_folder = None
    assert client.post("/api/choose-folder").status_code == 409


def test_login_open_while_running_is_409(client, ctx):
    ctx.pipeline.running = True
    assert client.post("/api/login/wellfound/open").status_code == 409


def test_login_open_allowed_for_attention_site(client, ctx):
    ctx.pipeline.running = True
    ctx.pipeline.attention = {"site": "wellfound", "message": "verify"}
    assert client.post("/api/login/wellfound/open").status_code == 200
    assert ctx.logins.opened == ["wellfound"]


def test_login_unknown_site_is_404(client):
    assert client.post("/api/login/linkedin/open").status_code == 404


def test_reset_requires_confirm(client, ctx):
    assert (
        client.post("/api/reset-company", json={"domain": "alpha.io", "confirm": ""}).status_code
        == 400
    )
    assert ctx.ledger.reset == []
    assert (
        client.post(
            "/api/reset-company", json={"domain": "https://Alpha.io/", "confirm": "RESET"}
        ).status_code
        == 200
    )
    assert ctx.ledger.reset == ["alpha.io"]


def test_quit_calls_context_quit(client, ctx):
    calls = []
    ctx.quit = lambda: calls.append(1)
    assert client.post("/api/quit").status_code == 200
    assert calls == [1]


def test_quit_stops_the_run_before_closing(client, ctx):
    order = []

    async def stop():
        order.append("stop")

    ctx.pipeline.stop = stop
    ctx.quit = lambda: order.append("quit")
    assert client.post("/api/quit").status_code == 200
    assert order == ["stop", "quit"]


def test_quit_logs_a_failed_stop_and_still_closes(client, ctx, caplog):
    calls = []

    async def stop():
        raise RuntimeError("scan did not answer")

    ctx.pipeline.stop = stop
    ctx.quit = lambda: calls.append(1)
    with caplog.at_level(logging.ERROR, logger="app.server"):
        assert client.post("/api/quit").status_code == 200
    assert calls == [1]
    assert "scan did not answer" in caplog.text


def test_run_details_by_id_and_list_without_activity(client, ctx):
    ctx.runlog.add({"run_id": "r9", "status": "done", "activity": ["[10:00:01] hello"]})
    listed = client.get("/api/runs").json()["items"][0]
    assert listed["run_id"] == "r9" and "activity" not in listed
    detail = client.get("/api/runs/r9").json()
    assert detail["activity"] == ["[10:00:01] hello"]
    assert client.get("/api/runs/missing").status_code == 404


class _KeyCheck:
    """Stands in for ApolloApi: records the key and answers like Apollo would."""

    keys: ClassVar[list[str]] = []
    error: ClassVar[Exception | None] = None

    def __init__(self, settings):
        self.key = settings.api_key

    async def check_key(self):
        _KeyCheck.keys.append(self.key)
        if _KeyCheck.error is not None:
            raise _KeyCheck.error
        return "ok"


@pytest.fixture
def key_check(monkeypatch):
    from apollo_tool import apollo_api

    _KeyCheck.keys, _KeyCheck.error = [], None
    monkeypatch.setattr(apollo_api, "ApolloApi", _KeyCheck)
    return _KeyCheck


def test_test_key_checks_the_pasted_key_without_spaces(client, ctx, key_check):
    response = client.post("/api/apollo/test-key", json={"key": "  pasted-key \n"}).json()
    assert response["ok"] is True
    assert key_check.keys == ["pasted-key"]
    assert client.get("/api/status").json()["setup"]["apollo"] is True


def test_test_key_uses_the_saved_key_when_none_is_pasted(client, ctx, key_check):
    ctx.settings.apollo_api_key = "saved-key"
    assert client.post("/api/apollo/test-key", json={}).json()["ok"] is True
    assert key_check.keys == ["saved-key"]


def test_test_key_shows_apollos_answer(client, key_check):
    from apollo_tool.apollo_api import NO_ACCESS_MESSAGE, ApiAccessError

    key_check.error = ApiAccessError(NO_ACCESS_MESSAGE)
    response = client.post("/api/apollo/test-key", json={"key": "k"}).json()
    assert response == {"ok": False, "message": NO_ACCESS_MESSAGE}
    assert client.get("/api/status").json()["setup"]["apollo"] is False


def test_test_key_without_any_key_says_where_to_get_one(client, key_check):
    response = client.post("/api/apollo/test-key", json={}).json()
    assert response["ok"] is False and "Set as master key" in response["message"]
    assert key_check.keys == []


def test_settings_put_keeps_apollo_key_when_placeholder_sent(client, ctx):
    ctx.settings.apollo_api_key = "secret"
    assert client.get("/api/settings").json()["apollo_api_key"] == "set"
    client.put("/api/settings", json={"apollo_api_key": "set", "new_per_run": 30})
    assert ctx.settings.apollo_api_key == "secret"


# ------------------------------------------------------------------ outreach
def _contact(domain="quill.io", email="asha@quill.io"):
    from app.outreach import Contact

    return Contact(
        domain, "Quill", "Asha Rao", "Founder", email, "2026-12-20T10:00:00", "Notes app"
    )


@pytest.fixture
def contacts(monkeypatch):
    from app import outreach

    found = [_contact()]
    monkeypatch.setattr(outreach, "list_contacts", lambda *_: list(found))
    return found


@pytest.fixture
def browser(monkeypatch):
    from app import server

    opened: list[str] = []
    monkeypatch.setattr(server.webbrowser, "open", lambda url: opened.append(url) or True)
    return opened


def test_emails_lists_every_contact_found(client, contacts):
    items = client.get("/api/emails").json()["items"]
    assert [i["email"] for i in items] == ["asha@quill.io"]
    assert items[0]["opened_at"] == ""


def test_the_list_keeps_the_founders_already_written_to(client, ctx, monkeypatch):
    from app import outreach

    asked = []
    monkeypatch.setattr(outreach, "list_contacts", lambda *args: asked.append(args[2]) or [])
    ctx.tracker.mark("asha@quill.io", "quill.io", "Quill", "sent")
    outreach.mark_opened(ctx.paths.data / "opened.json", "Ben@old.io")
    client.get("/api/emails")
    assert asked == [{"asha@quill.io", "ben@old.io"}]


def test_a_draft_needs_the_users_name_first(client, contacts):
    response = client.post("/api/emails/draft", json={"domain": "quill.io"})
    assert response.status_code == 400
    assert "your name" in response.json()["detail"]


def test_without_a_groq_key_the_draft_is_the_template(client, ctx, contacts):
    ctx.settings.profile_name = "Riya"
    ctx.settings.profile_want = "backend intern"
    draft = client.post("/api/emails/draft", json={"domain": "quill.io"}).json()
    assert draft["source"] == "template"
    assert draft["to"] == "asha@quill.io"
    assert draft["body"].startswith("Hi Asha,")


def test_a_failed_ai_draft_falls_back_to_the_template_and_says_why(
    client, ctx, contacts, monkeypatch
):
    from app import outreach

    async def broken(*args, **kwargs):
        raise outreach.DraftError("Groq's free limit is used up for now.")

    monkeypatch.setattr(outreach, "ai_draft", broken)
    ctx.settings.profile_name, ctx.settings.groq_api_key = "Riya", "gsk_x"
    draft = client.post("/api/emails/draft", json={"domain": "quill.io"}).json()
    assert draft["source"] == "template"
    assert "free limit" in draft["note"]


def test_drafting_an_unknown_startup_is_404(client, ctx, contacts):
    ctx.settings.profile_name = "Riya"
    assert client.post("/api/emails/draft", json={"domain": "nope.io"}).status_code == 404


def test_open_in_gmail_opens_the_compose_window_and_remembers_it(client, contacts, browser):
    body = {"to": "asha@quill.io", "subject": "Hi", "body": "Hello"}
    assert client.post("/api/emails/gmail", json=body).json()["ok"] is True
    assert browser[0].startswith("https://mail.google.com/mail/?view=cm")
    assert client.get("/api/emails").json()["items"][0]["opened_at"] != ""


def test_open_in_gmail_refuses_a_bad_address(client, contacts, browser):
    body = {"to": "a@b.io&bcc=me@x.io", "subject": "Hi", "body": "Hello"}
    assert client.post("/api/emails/gmail", json=body).status_code == 400
    assert browser == []


# ----------------------------------------------------------------- follow-ups
def track(client, status="sent", domain="quill.io"):
    return client.post("/api/tracker", json={"domain": domain, "status": status})


def sent_days_ago(ctx, days):
    from datetime import date, timedelta

    ctx.tracker.mark(
        "asha@quill.io", "quill.io", "Quill", "sent", date.today() - timedelta(days=days)
    )


def test_marking_an_email_sent_saves_today_and_the_status(client, ctx, contacts):
    from datetime import date

    assert client.get("/api/emails").json()["items"][0]["status"] == ""
    assert track(client).status_code == 200
    item = client.get("/api/emails").json()["items"][0]
    assert (item["status"], item["sent_on"]) == ("sent", date.today().isoformat())
    assert item["follow_up_due"] is False
    assert ctx.tracker.get("asha@quill.io").company == "Quill"


def test_every_status_can_be_set_and_sent_can_be_undone(client, contacts):
    for status in ("sent", "replied", "interview", "rejected"):
        assert track(client, status).status_code == 200
        assert client.get("/api/emails").json()["items"][0]["status"] == status
    assert track(client, "none").status_code == 200
    assert client.get("/api/emails").json()["items"][0]["status"] == ""


def test_the_tracker_refuses_unknown_statuses_and_startups(client, contacts):
    assert track(client, "ghosted").status_code == 422
    assert track(client, domain="nope.io").status_code == 404


def test_a_due_follow_up_has_a_ready_draft_and_opens_in_gmail(client, ctx, contacts, browser):
    sent_days_ago(ctx, 5)
    ctx.settings.profile_name, ctx.settings.profile_want = "Riya", "backend intern"
    ctx.settings.groq_api_key = "gsk_x"  # a follow-up is ready at once, without asking Groq
    assert client.get("/api/emails").json()["items"][0]["follow_up_due"] is True
    draft = client.post(
        "/api/emails/draft", json={"domain": "quill.io", "follow_up": True}
    ).json()
    assert draft["subject"].startswith("Following up") and draft["to"] == "asha@quill.io"
    mail = {k: draft[k] for k in ("to", "subject", "body")} | {"follow_up": True}
    assert client.post("/api/emails/gmail", json=mail).status_code == 200
    assert browser[0].startswith("https://mail.google.com/mail/?view=cm")
    # Opening Gmail is not sending: it stays due until the user says it was sent.
    assert client.get("/api/emails").json()["items"][0]["follow_up_due"] is True
    assert client.post("/api/tracker/follow-up", json={"domain": "quill.io"}).status_code == 200
    item = client.get("/api/emails").json()["items"][0]
    assert item["follow_up_due"] is False and item["followed_up_on"]


def test_a_founder_already_emailed_cannot_be_written_to_as_new(client, ctx, contacts, browser):
    ctx.settings.profile_name = "Riya"
    track(client)
    assert client.post("/api/emails/draft", json={"domain": "quill.io"}).status_code == 409
    mail = {"to": "Asha@quill.io", "subject": "Hi", "body": "Hello"}
    assert client.post("/api/emails/gmail", json=mail).status_code == 409
    assert browser == []


def test_a_follow_up_needs_an_email_that_was_sent(client, ctx, contacts, browser):
    ctx.settings.profile_name = "Riya"
    draft = client.post("/api/emails/draft", json={"domain": "quill.io", "follow_up": True})
    assert draft.status_code == 409
    assert client.post("/api/tracker/follow-up", json={"domain": "quill.io"}).status_code == 409


def test_a_startup_already_emailed_cannot_be_checked_in_apollo_again(client, ctx, contacts):
    ctx.tracker.mark("asha@alpha.io", "alpha.io", "Alpha", "sent")
    response = client.post("/api/reset-company", json={"domain": "alpha.io", "confirm": "RESET"})
    assert response.status_code == 409 and "already emailed" in response.json()["detail"]
    assert ctx.ledger.reset == []


def test_profile_and_groq_key_can_be_saved_during_a_run(client, ctx):
    ctx.pipeline.running = True
    response = client.put("/api/settings", json={"profile_name": "Riya", "groq_api_key": "gsk_1"})
    assert response.status_code == 200
    assert response.json()["groq_api_key"] == "set"
    assert ctx.settings.groq_api_key == "gsk_1"
    assert client.put("/api/settings", json={"new_per_run": 5}).status_code == 409


def test_settings_put_keeps_groq_key_when_placeholder_sent(client, ctx):
    ctx.settings.groq_api_key = "gsk_real"
    client.put("/api/settings", json={"groq_api_key": "set"})
    assert ctx.settings.groq_api_key == "gsk_real"


def test_on_a_mac_files_open_with_the_open_command(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(server.sys, "platform", "darwin")
    monkeypatch.setattr(server.subprocess, "run", lambda args, **kw: calls.append(args))
    server.open_path(tmp_path)
    assert calls == [["open", str(tmp_path)]]


def test_on_linux_files_open_with_xdg_open(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(server.sys, "platform", "linux")
    monkeypatch.setattr(server.subprocess, "Popen", lambda args, **kw: calls.append(args))
    server.open_path(tmp_path)
    assert calls == [["xdg-open", str(tmp_path)]]


def test_opening_without_xdg_open_says_what_to_install(monkeypatch, tmp_path):
    def missing(*args, **kwargs):
        raise FileNotFoundError(2, "xdg-open: command not found")

    monkeypatch.setattr(server.sys, "platform", "linux")
    monkeypatch.setattr(server.subprocess, "Popen", missing)
    with pytest.raises(HTTPException) as excinfo:
        server.open_path(tmp_path)
    assert excinfo.value.status_code == 500
    assert "xdg-utils" in excinfo.value.detail


def test_an_unreadable_apollo_key_is_reported_and_can_be_cleared(
    ctx, client, monkeypatch, memory_keychain
):
    """A key the load could not read is still stored: the API reports "set" so
    the UI offers Remove key, an explicit "clear" deletes it, and a plain save
    would keep it."""
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    save_settings(ctx.paths, AppSettings(apollo_api_key="ak-real"))

    def locked(*args, **kwargs):
        raise ValueError("The desktop keyring is locked")

    monkeypatch.setattr(secretstore, "_keychain_get", locked)
    load_settings(ctx.paths)  # the pointer is kept; the in-memory key is ""
    monkeypatch.setattr(secretstore, "_keychain_get", memory_keychain.get)

    assert ctx.settings.apollo_api_key == ""
    assert client.get("/api/settings").json()["apollo_api_key"] == "set"

    kept_body = client.put("/api/settings", json={"apollo_api_key": "set"}).json()
    assert kept_body["apollo_api_key"] == "set"  # "set" never deletes
    assert memory_keychain.get("apollo_api_key") == "ak-real"

    cleared = client.put("/api/settings", json={"apollo_api_key": "clear"}).json()
    assert cleared["apollo_api_key"] == ""
    assert memory_keychain.get("apollo_api_key") is None
    assert client.get("/api/settings").json()["apollo_api_key"] == ""
