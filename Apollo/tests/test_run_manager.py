import asyncio
from pathlib import Path

from apollo_tool.config import Settings
from apollo_tool.db import Database
from apollo_tool.runner import RunManager


class _ClosedWindowBrowser:
    """Apollo's window gets closed by hand while the first company is searched."""

    def __init__(self):
        self.is_open = False
        self.window_hidden = False
        self.hide_window_preference = True
        self.searched = []

    async def start(self):
        self.is_open = True

    async def ensure_logged_in(self):
        return None

    async def search_people(self, domain, page_num):
        self.searched.append(domain)
        self.is_open = False
        raise RuntimeError("Target page, context or browser has been closed")

    async def close(self):
        self.is_open = False


def test_closing_the_apollo_window_stops_the_run(tmp_path):
    csv = tmp_path / "in.csv"
    csv.write_text("company,website\nAcme,acme.io\nBeta,beta.io\nGamma,gamma.io\n", encoding="utf-8")
    settings = Settings(root=tmp_path, profile_dir=tmp_path / "p", db_path=tmp_path / "a.db",
                        imports_dir=tmp_path, uploads_dir=tmp_path, exports_dir=tmp_path / "out",
                        logs_dir=tmp_path / "logs", company_delay_min=0, company_delay_max=0)
    settings.ensure_dirs()
    manager = RunManager(settings, Database(settings.db_path))
    manager.browser = _ClosedWindowBrowser()

    async def run():
        await manager.start(csv, limit=3, dry_run=False, hide_browser=True)
        await manager._task

    asyncio.run(run())
    # One company was being searched; the other two are left for the next run, not failed one by one.
    assert manager.browser.searched == ["acme.io"]
    assert "window was closed" in manager.state.last_error
    assert manager.db.result_for("beta.io", "") is None
