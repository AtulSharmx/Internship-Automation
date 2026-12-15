import asyncio
import socket
from pathlib import Path

from app.main import build_context, free_port, release_instance, single_instance
from app.paths import AppPaths
from app.settings import AppSettings


def test_second_instance_gets_none():
    first = single_instance("Local\\StartupFinderTest")
    assert first is not None
    try:
        assert single_instance("Local\\StartupFinderTest") is None
    finally:
        release_instance(first)
    again = single_instance("Local\\StartupFinderTest")
    assert again is not None
    release_instance(again)


def test_free_port_is_bindable():
    port = free_port()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))


def _paths():
    paths = AppPaths.default()
    paths.ensure()
    return paths


def test_fake_engines_run_completes(tmp_path):
    settings = AppSettings(exports_dir=str(tmp_path / "out"))

    async def go():
        ctx, notifier = build_context(_paths(), settings, fake=True, fake_speed=0.0)
        await ctx.pipeline.start(new_startups=3, find_emails=True, credits=2)
        for _ in range(500):
            status = ctx.pipeline.status()
            if not status["running"]:
                return ctx, status
            await asyncio.sleep(0.01)
        raise AssertionError(ctx.pipeline.status())

    ctx, status = asyncio.run(go())
    assert status["stage"] == "done"
    assert Path(status["output_path"]).is_file()
    assert Path(status["output_path"]).is_relative_to(tmp_path / "out")
    assert ctx.runlog.recent()[0]["credits_used"] == 2


def test_settings_saved_reconfigures_engines(tmp_path):
    ctx, _ = build_context(_paths(), AppSettings(exports_dir=str(tmp_path / "a")))
    try:
        updated = AppSettings(browser="chrome", people_pages=4, size_to="SIZE_11_50", exports_dir=str(tmp_path / "b"))
        ctx.on_settings_saved(updated)
        assert ctx.pipeline.scan.cfg.browser_channel == "chrome"
        assert ctx.pipeline.scan.cfg.target_size_max == 50
        assert ctx.discovery.exporter.cfg.export_dir == tmp_path / "b"
        assert ctx.emails.settings.people_pages == 4
        assert ctx.emails.browser.settings.exports_dir == tmp_path / "b"
    finally:
        ctx.store.close()
