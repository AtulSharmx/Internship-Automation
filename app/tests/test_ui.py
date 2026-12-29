"""The Emails screen in a real browser, on the demo engines. Skipped where no Edge or Chrome is."""

import sys
import threading
import time
from datetime import date

import pytest
import uvicorn
from playwright.sync_api import Error, sync_playwright

from app.engines import add_engine_paths

add_engine_paths()

from apollo_tool.db import Database

from app import outreach
from app.main import build_context
from app.paths import AppPaths
from app.server import build_app
from app.settings import AppSettings

# On a Mac the arrow keys open the list instead of changing it.
arrow_keys = pytest.mark.skipif(sys.platform == "darwin", reason="arrow keys open the list")

FOUNDERS = {"beta.example": ("Beta", "Bo Lind"), "quill.example": ("Quill", "Asha Rao")}


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        for channel in ("msedge", "chrome"):
            try:
                found = p.chromium.launch(channel=channel)
            except Error:
                continue
            yield found
            found.close()
            return
        pytest.skip("needs Edge or Chrome")


@pytest.fixture
def ui(browser):
    """(tracker, open_page): the app's own server with two founders and a saved profile."""
    paths = AppPaths.default()
    paths.ensure()
    settings = AppSettings(exports_dir=str(paths.data), profile_name="Riya", profile_want="intern")
    with Database(paths.apollo_db)._connect() as conn:
        conn.executemany(
            "INSERT INTO companies (domain, company_name, status, revealed_name, revealed_email,"
            " completed_at) VALUES (?, ?, 'processed', ?, 'founder@' || ?, '2026-12-01T10:00:00')",
            [(domain, startup, name, domain) for domain, (startup, name) in FOUNDERS.items()],
        )
        conn.commit()
    ctx, _ = build_context(paths, settings, fake=True, fake_speed=0.01)
    server = uvicorn.Server(uvicorn.Config(build_app(ctx, "t"), port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    port = server.servers[0].sockets[0].getsockname()[1]
    contexts = []

    def open_page(timezone="Asia/Kolkata"):
        context = browser.new_context(timezone_id=timezone, viewport={"width": 1280, "height": 800})
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(5000)
        page.goto(f"http://127.0.0.1:{port}/#t")
        page.wait_for_function("state.status")
        page.evaluate("document.querySelector('#tour').hidden = true")
        page.evaluate("document.querySelectorAll('dialog[open]').forEach((d) => d.close())")
        page.click(".nav-item[data-view=emails]")
        page.wait_for_selector("#emails-table tbody tr")
        return page

    yield ctx, open_page
    for context in contexts:
        context.close()
    server.should_exit = True
    thread.join(10)


def sent(ctx, domain="quill.example", status="sent", day=date(2026, 12, 20)):
    ctx.tracker.mark(f"founder@{domain}", domain, FOUNDERS[domain][0], status, day)


def status_of(ctx, domain="quill.example"):
    tracked = ctx.tracker.get(f"founder@{domain}")
    return tracked and tracked.status


def row(page, startup="Quill"):
    return page.locator("#emails-table tbody tr", has_text=startup)


@arrow_keys
def test_arrow_keys_save_a_status_only_on_enter(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    select = row(page).locator("select")
    select.focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(300)
    assert status_of(ctx) == "sent"  # stepping past Replied is not a choice
    page.keyboard.press("Enter")
    page.wait_for_selector(".toast >> text=Interview")
    assert status_of(ctx) == "interview"
    page.wait_for_function("document.activeElement.tagName === 'SELECT'")  # can go on from here


@arrow_keys
def test_leaving_the_status_saves_it_and_escape_puts_it_back(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    select = row(page).locator("select")
    select.focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Escape")
    page.keyboard.press("Tab")
    page.wait_for_timeout(300)
    assert status_of(ctx) == "sent"
    select.focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Tab")
    page.wait_for_selector(".toast >> text=Replied")
    assert status_of(ctx) == "replied"


def test_picking_a_status_with_the_mouse_saves_at_once(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    row(page).locator("select").select_option("rejected")
    page.wait_for_selector(".toast >> text=Rejected")
    assert status_of(ctx) == "rejected"


def test_no_key_on_the_status_can_delete_a_sent_email(ui):
    ctx, open_page = ui
    sent(ctx, status="rejected")
    page = open_page()
    row(page).locator("select").focus()
    for key in ("ArrowDown", "End", "n", "Enter", "Tab"):
        page.keyboard.press(key)
    page.wait_for_timeout(300)
    assert status_of(ctx) == "rejected"


def test_not_sent_asks_before_it_deletes(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    row(page).get_by_role("button", name="Not sent").click()
    page.click("#unsent-cancel")
    assert status_of(ctx) == "sent"
    row(page).get_by_role("button", name="Not sent").click()
    page.click("#unsent-confirm")
    row(page).get_by_role("button", name="Mark as sent").wait_for()
    assert status_of(ctx) is None


def test_a_closed_slow_draft_never_replaces_the_next_one(ui, monkeypatch):
    ctx, open_page = ui
    sent(ctx)
    ctx.settings.groq_api_key = "gsk_test"

    async def slow_draft(contact, profile, key, **_):
        import asyncio

        await asyncio.sleep(1)
        return outreach.Draft(f"For {contact.startup}", "Slow text", "ai")

    monkeypatch.setattr(outreach, "ai_draft", slow_draft)
    page = open_page()
    row(page, "Beta").get_by_role("button", name="Write email").click()
    page.wait_for_selector("#draft-dialog[data-state=writing]")
    page.keyboard.press("Escape")
    page.click("#due-list >> text=Write follow-up")
    page.wait_for_selector("#draft-dialog[data-state=ready]")
    page.fill("#draft-body", "My own words")
    page.wait_for_timeout(1300)
    assert page.inner_text("#draft-to") == "founder@quill.example"
    assert page.input_value("#draft-body") == "My own words"


def test_a_closed_draft_that_fails_leaves_the_next_one_open(ui, monkeypatch):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    page.route(
        "**/api/emails/draft",
        lambda route: (
            page.wait_for_timeout(800)
            or route.fulfill(status=500, json={"detail": "Late failure"})
            if "beta" in (route.request.post_data or "")
            else route.continue_()
        ),
    )
    page.evaluate("""() => {
      const button = (row) => [...row.querySelectorAll("button")]
        .find((b) => /Write/.test(b.textContent));
      const beta = [...document.querySelectorAll("#emails-table tbody tr")]
        .find((r) => /Beta/.test(r.textContent));
      button(beta).click();
      document.querySelector("#draft-dialog").close();
      button(document.querySelector("#due-list li")).click();
    }""")
    page.wait_for_timeout(1500)
    assert page.locator("#draft-dialog").evaluate("(d) => d.open")
    assert page.inner_text("#draft-to") == "founder@quill.example"


def test_marking_as_sent_keeps_unsaved_profile_text(ui):
    ctx, open_page = ui
    page = open_page()
    page.click("#profile > summary")
    page.fill("#p-name", "Riya Sharma")
    page.fill("#p-groq", "gsk_not_saved_yet")
    row(page).get_by_role("button", name="Mark as sent").click()
    row(page).locator("select").wait_for()
    assert page.input_value("#p-name") == "Riya Sharma"
    assert page.input_value("#p-groq") == "gsk_not_saved_yet"
    assert status_of(ctx) == "sent"


@pytest.mark.parametrize("timezone", ["America/Los_Angeles", "Asia/Kolkata", "Pacific/Auckland"])
def test_the_sent_day_is_the_same_in_every_time_zone(ui, timezone):
    ctx, open_page = ui
    sent(ctx)
    page = open_page(timezone)
    assert "Sent 20 Dec" in row(page).inner_text()
    assert "sent 20 Dec" in page.inner_text("#due-list")


def test_the_buttons_fit_in_the_window_the_app_opens_with(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    for width in (1164, 1280):  # app/main.py opens 1180 wide, borders included
        page.set_viewport_size({"width": width, "height": 741})
        hidden = "(w) => w.scrollWidth - w.clientWidth"
        assert page.locator(".table-wrap:has(#emails-table)").evaluate(hidden) == 0
