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
