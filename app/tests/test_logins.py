import asyncio

import pytest

from app.engines import add_engine_paths

add_engine_paths()

from apollo_tool.apollo import LoginRequired  # noqa: E402

from app.logins import LoginHelper  # noqa: E402


class FakeLocator:
    def __init__(self, n):
        self.n = n

    async def count(self):
        return self.n


class FakePage:
    def __init__(self, url, signed_in):
        self.url = url
        self.signed_in = signed_in
        self.visited = []

    async def goto(self, url, **_):
        self.visited.append(url)
        self.url = url

    def locator(self, selector):
        return FakeLocator(0 if self.signed_in else 1)


class FakeContext:
    def __init__(self, page):
        self.pages = [page]

    async def new_page(self):
        return self.pages[0]


class FakeCollector:
    def __init__(self, page):
        self._context = FakeContext(page)
        self.closed = False

    async def start(self):
        return None

    async def close(self):
        self.closed = True


class FakeApollo:
    def __init__(self, signed_in):
        self.signed_in = signed_in
        self.closed = False

    async def start(self):
        return None

    async def ensure_logged_in(self):
        if not self.signed_in:
            raise LoginRequired("log in")

    async def close(self):
        self.closed = True


def helper(page=None, apollo=None):
    page = page or FakePage("about:blank", signed_in=False)
    made = {}

    def wf():
        made["wellfound"] = FakeCollector(page)
        return made["wellfound"]

    def ap():
        made["apollo"] = apollo or FakeApollo(False)
        return made["apollo"]

    return LoginHelper(wf, ap), page, made


def test_open_marks_busy_and_close_releases():
    h, page, made = helper()

    async def go():
        await h.open("wellfound")
        assert h.busy()
        assert page.visited == ["https://wellfound.com/login"]
        await h.close("wellfound")
        assert not h.busy()

    asyncio.run(go())
    assert made["wellfound"].closed


def test_wellfound_signed_out_on_login_page():
    h, page, _ = helper(FakePage("https://wellfound.com/login", signed_in=True))

    async def go():
        await h.open("wellfound")
        page.url = "https://wellfound.com/login"
        return await h.check("wellfound")

    assert asyncio.run(go()) is False


def test_wellfound_signed_in_without_login_buttons():
    h, page, _ = helper(FakePage("https://wellfound.com/jobs", signed_in=True))

    async def go():
        await h.open("wellfound")
        page.url = "https://wellfound.com/jobs"
        return await h.check("wellfound")

    assert asyncio.run(go()) is True


def test_apollo_check_follows_ensure_logged_in():
    h_in, _, _ = helper(apollo=FakeApollo(True))
    h_out, _, _ = helper(apollo=FakeApollo(False))

    async def go(h):
        await h.open("apollo")
        return await h.check("apollo")

    assert asyncio.run(go(h_in)) is True
    assert asyncio.run(go(h_out)) is False


def test_check_without_open_window_is_error():
    h, _, _ = helper()
    with pytest.raises(ValueError, match="Open the sign-in window first"):
        asyncio.run(h.check("apollo"))


def test_unknown_site_rejected():
    h, _, _ = helper()
    with pytest.raises(ValueError):
        asyncio.run(h.open("linkedin"))


def test_close_all():
    h, _, made = helper()

    async def go():
        await h.open("wellfound")
        await h.open("apollo")
        await h.close_all()

    asyncio.run(go())
    assert not h.busy()
    assert made["wellfound"].closed and made["apollo"].closed
