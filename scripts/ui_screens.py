"""Screenshot every screen of a running Startup Finder with demo data.

Used by the Mac build on GitHub: it drives WebKit, the engine of the Mac app's window,
so the pictures show how the app looks on a Mac. Fails if the page logs an error.

    STARTUP_FINDER_FAKE_ENGINES=1 python -m app --no-window --port 8765   # prints the URL
    python scripts/ui_screens.py "http://127.0.0.1:8765/#<token>" out-folder [webkit|chromium|msedge]
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright


async def main(url: str, out: Path, engine: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    async with async_playwright() as p:
        if engine == "msedge":  # the Edge already on a Windows laptop
            browser = await p.chromium.launch(channel="msedge")
        else:
            browser = await getattr(p, engine).launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        async def shot(name: str) -> None:
            await page.wait_for_timeout(700)
            await page.screenshot(path=str(out / f"{name}.png"))

        await page.goto(url)
        await page.wait_for_timeout(1500)
        await shot("01-setup")
        await page.evaluate("api('POST', '/api/setup/dismiss')")
        await page.reload()
        await page.wait_for_timeout(1500)
        await shot("02-tour-welcome")
        await page.keyboard.press("ArrowRight")
        await shot("03-tour-start-a-run")
        await page.keyboard.press("Escape")

        await page.fill("#run-new", "5")
        await page.click("#run-start")
        await page.wait_for_timeout(6000)
        await shot("04-home-running")
        for _ in range(60):
            if await page.evaluate("!state.status.running"):
                break
            await page.wait_for_timeout(1000)
        await page.evaluate("document.querySelectorAll('dialog[open]').forEach((d) => d.close())")
        await shot("05-home-finished")

        for view in ("startups", "emails", "runs", "settings"):
            await page.evaluate(f"go('{view}')")
            await shot(f"06-{view}")
        await page.evaluate("go('emails')")
        await page.wait_for_timeout(800)
        write = page.locator("#emails-table tbody tr .btn")
        if await write.count():  # demo data on a fresh install has no emails to write to
            await write.first.click()
            await page.wait_for_timeout(1500)
            await shot("07-write-email")
        await browser.close()
    for line in errors:
        print("page error:", line)
    print(f"{len(list(out.glob('*.png')))} screenshots in {out}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(
        asyncio.run(
            main(sys.argv[1], Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "webkit")
        )
    )
