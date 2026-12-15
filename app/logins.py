"""Sign-in windows: open a site in its own browser profile so the user can
log in (or clear a verification page) by hand, then check the result."""

from __future__ import annotations

import logging
from typing import Any, Callable
from urllib.parse import urlparse

log = logging.getLogger(__name__)

SITES = ("wellfound", "apollo")
WELLFOUND_LOGIN_URL = "https://wellfound.com/login"
# Signed-out visitors always see these in Wellfound's nav (cookies are not a reliable signal).
WELLFOUND_SIGNED_OUT = ('button:has-text("Log In")', 'a:has-text("Log In")', 'button:has-text("Sign Up")')


class LoginHelper:
    def __init__(self, wellfound_factory: Callable[[], Any], apollo_factory: Callable[[], Any]) -> None:
        self._factories = {"wellfound": wellfound_factory, "apollo": apollo_factory}
        self._open: dict[str, Any] = {}

    @property
    def open_sites(self) -> set[str]:
        return set(self._open)

    def busy(self) -> bool:
        return bool(self._open)

    @staticmethod
    def _site(site: str) -> str:
        if site not in SITES:
            raise ValueError(f"Unknown site: {site}")
        return site

    async def open(self, site: str) -> None:
        site = self._site(site)
        if site in self._open:
            return
        browser = self._factories[site]()
        await browser.start()
        self._open[site] = browser
        if site == "wellfound":
            page = await self._wellfound_page(browser)
            await page.goto(WELLFOUND_LOGIN_URL, wait_until="domcontentloaded", timeout=60_000)

    @staticmethod
    async def _wellfound_page(collector):
        pages = collector._context.pages
        return pages[-1] if pages else await collector._context.new_page()

    async def check(self, site: str) -> bool:
        site = self._site(site)
        browser = self._open.get(site)
        if browser is None:
            raise ValueError("Open the sign-in window first.")
        if site == "apollo":
            from apollo_tool.apollo import ApolloError

            try:
                await browser.ensure_logged_in()
            except ApolloError:
                return False
            return True
        page = await self._wellfound_page(browser)
        parsed = urlparse(page.url)
        if "wellfound.com" not in parsed.netloc or parsed.path.startswith(("/login", "/signup", "/auth")):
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
            except Exception:  # noqa: BLE001 - the window may already be gone
                log.debug("closing the %s sign-in window failed", site, exc_info=True)

    async def close_all(self) -> None:
        for site in list(self._open):
            await self.close(site)
