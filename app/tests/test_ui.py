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

from app import __version__, outreach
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
        page.wait_for_selector(".view:not([hidden])")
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
    page.wait_for_selector("select:focus")  # can go on from here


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


def test_no_table_scrolls_sideways_at_any_window_size(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    # A Mac draws the same text slightly wider, so no column may fit it with nothing to spare.
    page.evaluate("() => { document.documentElement.style.letterSpacing = '0.2px'; }")
    long = "Orbital Kitchen Systems International Holdings"
    hidden = "(w) => w.scrollWidth - w.clientWidth"
    page.route(
        "**/api/startups?*",
        lambda route: route.fulfill(json={"items": [{
            "name": long, "website": f"https://{long.replace(' ', '-').lower()}.example",
            "team_size": "1001-5000", "source": "Y Combinator", "website_status": "",
            "email_status": "duplicate", "found": "2026-12-20"}], "limit": 50}),
    )
    page.route(
        "**/api/runs",
        lambda route: route.fulfill(json={"items": [{
            "run_id": "r", "started_at": "2026-12-20 10:00", "status": "stopped",
            "new_startups": 1200, "emails_verified": 200, "credits_used": 200, "credits_cap": 200}]}),
    )
    for view, table in (("emails", "#emails-table"), ("startups", "#startup-table"), ("runs", "#runs-table")):
        page.click(f".nav-item[data-view={view}]")
        page.wait_for_selector(f"{table} tbody tr:not(.skeleton)")
        for width in (944, 1164, 1280, 1920):  # app/main.py: 960 is the smallest window, 1180 the first
            page.set_viewport_size({"width": width, "height": 741})
            assert page.locator(f".table-wrap:has({table})").evaluate(hidden) == 0, (view, width)
            assert page.locator("html").evaluate(hidden) == 0, (view, width)
            for cell in ("1001-5000", "Founder already found") if view == "startups" else ():
                assert page.locator(f"{table} td", has_text=cell).evaluate(hidden) == 0, (cell, width)


def test_the_number_buttons_work_like_the_built_in_ones(ui):
    _, open_page = ui
    page = open_page()
    page.route("**/api/run", lambda route: route.fulfill(json={}))
    page.click(".nav-item[data-view=home]")
    plus = page.locator(".stepper-lg [aria-label=Increase]")
    page.fill("#run-new", "199")
    plus.dblclick()
    page.wait_for_timeout(400)
    assert page.input_value("#run-new") == "200"
    seen = page.locator("#run-new").evaluate("(i) => getComputedStyle(i).color")
    assert seen != "rgba(0, 0, 0, 0)"  # the number is not left hidden behind its animation

    page.fill("#run-new", "5")
    plus.hover()
    page.mouse.down()
    page.wait_for_timeout(900)
    page.mouse.up()
    held = int(page.input_value("#run-new"))
    assert held > 7  # holding keeps counting
    page.wait_for_timeout(200)
    assert page.input_value("#run-new") == str(held)  # and stops with the button
    with page.expect_request("**/api/run") as started:
        page.keyboard.press("Enter")  # the field kept the focus, so Enter starts the run
    assert started.value.post_data_json["new_startups"] == held


def test_a_list_far_down_the_page_can_be_used(ui):
    _, open_page = ui
    page = open_page()
    page.click(".nav-item[data-view=settings]")
    browser_list = page.locator("#s-browser")
    browser_list.scroll_into_view_if_needed()
    before = browser_list.input_value()
    if not browser_list.evaluate("() => CSS.supports('appearance', 'base-select')"):
        pytest.skip("this browser opens the system's own list")
    browser_list.click()
    page.locator("#s-browser option:not(:checked)").first.click()  # fails when something covers it
    assert browser_list.input_value() != before


@pytest.mark.parametrize("width", [960, 1280])
def test_the_status_controls_sit_together_and_clear_of_the_date(ui, width):
    _, open_page = ui
    page = open_page()
    page.set_viewport_size({"width": width, "height": 800})
    row(page).get_by_role("button", name="Mark as sent").click()
    row(page).get_by_role("button", name="Not sent").wait_for()
    date_gap, button_gap = page.evaluate("""() => {
      const select = $("#emails-table select"), cells = select.closest("tr").cells, date = document.createRange();
      date.selectNodeContents(cells[3]);
      const button = $("button", select.closest("tr")).getBoundingClientRect(), box = select.getBoundingClientRect();
      return [box.left - date.getBoundingClientRect().right, button.left - box.right];
    }""")
    assert date_gap >= 24
    assert 0 < button_gap <= 12


def test_a_closing_draft_keeps_its_layout(ui):
    _, open_page = ui
    page = open_page()
    row(page).get_by_role("button", name="Write email").click()
    page.wait_for_selector("#draft-dialog[data-state=ready]")
    before, closing = page.evaluate("""async () => {
      const dialog = $("#draft-dialog"), head = $(".dialog-head", dialog), before = head.offsetWidth;
      dialog.close();
      await new Promise(requestAnimationFrame);
      return [before, head.offsetWidth];
    }""")
    assert closing in (before, 0)  # fading out as it was, or already gone


def test_a_finished_run_is_announced_once(ui):
    _, open_page = ui
    page = open_page()
    same = page.evaluate("""() => {
      const done = { ...state.status, stage: "done", run_id: "r", running: false,
        scan: { new_verified: 2 }, emails: { verified: 1 }, output_path: "C:\\\\x\\\\a.xlsx" };
      const nodes = () => ["title", "line", "file-name"].map((id) => $(`#result-${id}`).firstChild);
      renderResult(done);
      const first = nodes();
      renderResult(done);
      return first.every((node, i) => node && node === nodes()[i]);
    }""")
    assert same


def test_a_run_opens_the_start_popup_and_it_closes_by_itself(ui):
    _, open_page = ui
    page = open_page()
    page.route("**/api/run", lambda route: route.fulfill(json={}))
    page.route("**/api/status", lambda route: route.fulfill(json={
        "running": True, "stage": "discover", "run_id": "20261220-100000", "version": "1",
        "scan": {"discovered": 3, "max_profiles": 9}, "emails": {}}))
    page.click(".nav-item[data-view=home]")
    page.click(".stepper-lg [aria-label=Increase]")
    asked = int(page.input_value("#run-new"))
    page.click("#run-start")
    page.wait_for_selector("#launch-dialog[open]")
    assert page.inner_text("#launch-title") == f"Finding {asked} emails"
    page.wait_for_selector('#launch-dialog [data-step=discover][data-state="active"]')
    page.wait_for_selector("#launch-dialog", state="hidden")
    page.route("**/api/stop", lambda route: route.fulfill(json={}))
    page.click("#run-stop")
    assert page.inner_text("#run-stop") == "Stopping"
    assert page.is_disabled("#run-stop")


def test_the_save_bar_shows_only_while_something_is_unsaved(ui):
    ctx, open_page = ui
    ctx.settings.apollo_api_key = "test-key"
    page = open_page()
    page.click(".nav-item[data-view=settings]")
    assert page.is_hidden("#savebar")
    page.click("#apollo-key-remove")  # changes nothing on screen that counts as typing
    page.wait_for_selector("#savebar", state="visible")
    page.click("#settings-save")
    page.wait_for_selector("#savebar", state="hidden")
    assert ctx.settings.apollo_api_key == ""


def test_picking_from_the_open_list_with_the_keyboard_saves(ui):
    ctx, open_page = ui
    sent(ctx)
    page = open_page()
    select = row(page).locator("select")
    if not select.evaluate("() => CSS.supports('appearance', 'base-select')"):
        pytest.skip("this browser opens the system's own list")
    select.focus()
    page.keyboard.press("Space")
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(200)
    assert status_of(ctx) == "sent"
    page.keyboard.press("Enter")
    page.wait_for_selector(".toast >> text=Replied")
    assert status_of(ctx) == "replied"


def test_settings_shows_the_app_version(ui):
    _, open_page = ui
    page = open_page()
    page.click('[data-view="settings"]')
    assert page.inner_text("#app-version") == f"Version {__version__}"


def test_optional_discovery_filters(ui):
    _, open_page = ui
    page = open_page()
    page.click(".nav-item[data-view=home]")
    assert page.inner_text("#company-type") == "Any company type"
    assert page.inner_text("#job-role") == "Any job role"
    page.click("#company-type")
    page.get_by_label("Fintech", exact=True).check()
    page.fill("#filter-search", "soft")
    assert not page.get_by_label("Fintech", exact=True).is_visible()
    page.get_by_label("Software", exact=True).check()
    page.click("#filter-apply")
    page.click("#company-type")
    assert page.get_by_label("Fintech", exact=True).is_checked()
    page.click("#filter-clear")
    page.click("#filter-cancel")
    assert page.inner_text("#company-type") == "Fintech, Software"
    page.click("#job-role")
    page.get_by_label("Engineering", exact=True).check()
    page.click("#filter-clear")
    page.click("#filter-apply")
    assert page.inner_text("#job-role") == "Any job role"
    page.click("#job-role")
    page.get_by_label("Data analyst", exact=True).check()
    page.get_by_label("Backend", exact=True).check()
    page.click("#filter-apply")
    page.uncheck("#run-emails")
    page.fill("#run-new", "2")
    with page.expect_request("**/api/run") as req:
        page.click("#run-start")
    assert req.value.post_data_json == {
        "new_startups": 2,
        "find_emails": False,
        "company_type": ["Fintech", "Software"],
        "job_role": ["Data analyst", "Backend"],
    }
    page.wait_for_selector("#result-title:has-text('No matching startups')", timeout=10000)
    assert page.is_hidden("#result-file")


def test_profile_fields_from_wellfound_overview(browser):
    from startup_agent.sources.wellfound_browser import EXTRACT_PROFILE_JS

    page = browser.new_page()
    try:
        page.set_content("""
            <h1>Example careers</h1><div class="styles_description__abcd">Builds wallets</div>
            <dl><dd>Company type</dd><dt>Software</dt><dd>Markets</dd><dt>Web3</dt></dl>
            <h2>Jobs at Example</h2>
        """)
        profile = page.evaluate(EXTRACT_PROFILE_JS)
        assert profile["industry"] == "Software, Web3"
        assert "Builds wallets" in profile["tagline"]
        assert "Jobs at" not in profile["tagline"]
    finally:
        page.close()
