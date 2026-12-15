from pathlib import Path

import pytest

from apollo_tool import apollo
from apollo_tool.apollo import ApolloError, _browser_binary

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


@pytest.fixture
def installed(monkeypatch):
    present: set[str] = set()
    monkeypatch.setattr(apollo.shutil, "which", lambda _name: None)
    monkeypatch.setattr(Path, "is_file", lambda self: str(self) in present)
    monkeypatch.delenv("APOLLO_CHROME_PATH", raising=False)
    return present


def test_edge_preferred_when_selected(installed, monkeypatch):
    installed.update({EDGE, CHROME})
    monkeypatch.setenv("APOLLO_BROWSER", "msedge")
    assert _browser_binary() == EDGE


def test_chrome_preferred_when_selected(installed, monkeypatch):
    installed.update({EDGE, CHROME})
    monkeypatch.setenv("APOLLO_BROWSER", "chrome")
    assert _browser_binary() == CHROME


def test_falls_back_to_chrome(installed, monkeypatch):
    installed.add(CHROME)
    monkeypatch.setenv("APOLLO_BROWSER", "msedge")
    assert _browser_binary() == CHROME


def test_explicit_path_wins(installed, monkeypatch):
    installed.update({EDGE, r"D:\custom\chrome.exe"})
    monkeypatch.setenv("APOLLO_CHROME_PATH", r"D:\custom\chrome.exe")
    assert _browser_binary() == r"D:\custom\chrome.exe"


def test_none_found_raises_apollo_error(installed, monkeypatch):
    monkeypatch.setenv("APOLLO_BROWSER", "msedge")
    with pytest.raises(ApolloError, match="Neither Microsoft Edge nor Google Chrome"):
        _browser_binary()



@pytest.fixture
def debug_server():
    """A stand-in for a browser already running on the profile with debugging on."""
    import http.server
    import threading

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200 if self.path == "/json/version" else 404)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def test_active_port_read_from_profile(tmp_path, debug_server):
    (tmp_path / "DevToolsActivePort").write_text(f"{debug_server}\n/devtools/browser/x\n")
    assert apollo._active_port(tmp_path) == debug_server


def test_active_port_missing_or_dead_is_none(tmp_path):
    assert apollo._active_port(tmp_path) is None
    (tmp_path / "DevToolsActivePort").write_text("1\n")
    assert apollo._active_port(tmp_path) is None


def test_plan_wall_seen_on_upgrade_page_or_trial_modal():
    assert apollo._plan_wall("https://app.apollo.io/#/settings/plans/upgrade", "")
    body = "Your Professional trial has ended\nKeep the workflows you built during your trial. Pick a plan, cancel anytime."
    assert apollo._plan_wall("https://app.apollo.io/#/people", body)
    assert not apollo._plan_wall("https://app.apollo.io/#/people", "People  Companies  Lists")


def test_stray_browser_script_matches_only_this_profile():
    script = apollo._stray_browser_script(Path(r"C:\Users\O'Neil\Startup Finder\profiles\apollo"))
    assert "'c:\\users\\o''neil\\startup finder\\profiles\\apollo'" in script  # quote escaped for PowerShell
    assert "msedge.exe" in script and "chrome.exe" in script
    assert "Stop-Process" in script
    assert "Wait-Process" in script  # the profile is only free once the processes are gone
    assert "ToLowerInvariant" in script  # Windows paths compare without case


class _Launcher:
    """Edge's launcher: hands the window to a child process and exits with code 0."""

    pid = 1

    def poll(self):
        return 0


def test_launcher_that_exits_cleanly_is_not_a_failed_start(monkeypatch, tmp_path):
    ports = iter([None, None, None, 61234])
    monkeypatch.setattr(apollo, "_active_port", lambda _profile: next(ports))
    monkeypatch.setattr(apollo.subprocess, "Popen", lambda *a, **k: _Launcher())

    async def nothing(*_a):
        return None

    monkeypatch.setattr(apollo, "_end_stray_browsers", nothing)
    monkeypatch.setattr(apollo.asyncio, "sleep", nothing)
    browser = apollo.ApolloBrowser.__new__(apollo.ApolloBrowser)
    browser.settings = type("S", (), {"profile_dir": tmp_path})()

    import asyncio

    assert asyncio.run(browser._launch("msedge.exe")) == 61234
