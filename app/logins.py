"""The Wellfound sign-in window: open it on the app's browser profile so the user can
log in (or clear a verification page) by hand, then check the result.

Apollo needs no window: it works through the API key."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

log = logging.getLogger(__name__)

SITES = ("wellfound",)
WELLFOUND_LOGIN_URL = "https://wellfound.com/login"
WELLFOUND_HOME_URL = "https://wellfound.com/jobs"
# Signed-out visitors always see these in Wellfound's nav (cookies are not a reliable signal).
WELLFOUND_SIGNED_OUT = (
    'button:has-text("Log In")',
    'a:has-text("Log In")',
    'button:has-text("Sign Up")',
)


class LoginHelper:
    def __init__(self, wellfound_factory: Callable[[], Any]) -> None:
        self._factories = {"wellfound": wellfound_factory}
        self._open: dict[str, Any] = {}

    @property
    def open_sites(self) -> set[str]:
        return set(self._open)

    def busy(self) -> bool:
        """A sign-in window is still on screen (one the user closed by hand does not count)."""
        return any(self._alive(site, browser) for site, browser in self._open.items())

    async def drop_closed(self) -> None:
        """Let go of windows the user closed by hand, so their browser profile is free for a run."""
        for site, browser in list(self._open.items()):
            if not self._alive(site, browser):
                await self.close(site)

    @staticmethod
    def _site(site: str) -> str:
        if site not in SITES:
            raise ValueError(f"Unknown site: {site}")
        return site

    @staticmethod
    def _alive(site: str, browser: Any) -> bool:
        """False once the user has closed the window by hand."""
        context = browser._context
        return bool(context and any(not page.is_closed() for page in context.pages))

    async def _window(self, site: str) -> tuple[Any, bool]:
        """The site's window, reopened on its saved profile if it was closed. Returns (browser, fresh)."""
        browser = self._open.get(site)
        if browser is not None and self._alive(site, browser):
            return browser, False
        await self.close(site)
        browser = self._factories[site]()
        await browser.start()
        self._open[site] = browser
        return browser, True

    async def open(self, site: str) -> None:
        site = self._site(site)
        browser, fresh = await self._window(site)
        page = await self._wellfound_page(browser)
        if fresh:
            await page.goto(WELLFOUND_LOGIN_URL, wait_until="domcontentloaded", timeout=60_000)
        else:
            await page.bring_to_front()

    @staticmethod
    async def _wellfound_page(collector):
        pages = [page for page in collector._context.pages if not page.is_closed()]
        return pages[-1] if pages else await collector._context.new_page()

    async def check(self, site: str) -> bool:
        """Is the site signed in? Works after the user closed the window: the profile keeps the login."""
        site = self._site(site)
        browser, fresh = await self._window(site)
        page = await self._wellfound_page(browser)
        if fresh:
            await page.goto(WELLFOUND_HOME_URL, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_timeout(
                2500
            )  # let the nav render its signed-in or signed-out buttons
        parsed = urlparse(page.url)
        if "wellfound.com" not in parsed.netloc or parsed.path.startswith(
            ("/login", "/signup", "/auth")
        ):
            return False
        for selector in WELLFOUND_SIGNED_OUT:
            if await page.locator(selector).count():
                return False
        return True

    async def close(self, site: str) -> None:
        browser = self._open.pop(self._site(site), None)
        if browser is not None:
            try:
                await browser.close()
            except Exception:  # the window may already be gone
                log.debug("closing the %s sign-in window failed", site, exc_info=True)

    async def close_all(self) -> None:
        for site in list(self._open):
            await self.close(site)
