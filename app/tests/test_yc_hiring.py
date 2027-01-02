import asyncio
from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from app.engines import add_engine_paths

add_engine_paths()

from startup_agent.models import Company, SizeStatus, WebsiteStatus
from startup_agent.store import Store

from app.yc_hiring import YCombinatorSource, batch_start, pick_companies

TODAY = date(2026, 12, 28)


def entry(name="Quill", **changes):
    return {
        "name": name,
        "website": f"https://www.{name.lower()}.app/",
        "one_liner": "Notes into tasks.",
        "long_description": "Quill turns meeting notes into tasks.",
        "team_size": 6,
        "industry": "B2B",
        "batch": "Summer 2026",
        "status": "Active",
        "all_locations": "Berlin, Germany",
        "url": f"https://www.ycombinator.com/companies/{name.lower()}",
        "isHiring": True,
    } | changes


def names(entries):
    return [c["name"] for c in pick_companies(entries, TODAY)]


@pytest.mark.parametrize(
    ("batch", "start"),
    [
        ("Winter 2025", date(2025, 1, 1)),
        ("Spring 2026", date(2026, 4, 1)),
        ("Summer 2026", date(2026, 7, 1)),
        ("Fall 2025", date(2025, 10, 1)),
        ("Unspecified", None),
        ("", None),
        (None, None),
        ("Winter soon", None),
    ],
)
def test_batch_names_become_dates(batch, start):
    assert batch_start(batch) == start


def test_only_batches_of_the_last_two_years_are_kept_newest_first():
    entries = [
        entry("Old", batch="Fall 2024"),
        entry("Edge", batch="Winter 2025"),
        entry("Next", batch="Winter 2027"),
        entry("Lost", batch="Unspecified"),
    ]
    assert names(entries) == ["Next", "Edge"]


def test_only_teams_of_one_to_fifty_are_kept():
    sizes = {"Zero": 0, "One": 1, "Fifty": 50, "Big": 51, "Unknown": None}
    assert names([entry(n, team_size=s) for n, s in sizes.items()]) == ["One", "Fifty"]


def test_only_active_hiring_companies_with_their_own_website_are_kept():
    entries = [
        entry("Public", status="Public"),
        entry("Quiet", isHiring=False),
        entry("Nosite", website=None),
        entry("Social", website="https://github.com/social"),
        entry("Script", website="javascript:alert(1)"),
        "not a company",
        entry("Good"),
    ]
    assert names(entries) == ["Good"]


def _source(entries, bad=(), status=200):
    calls = []

    class Verifier:
        async def verify(self, url, *, company_name=""):
            return SimpleNamespace(
                ok=company_name not in bad, final_url=url, evidence=f"HTTP 200 at {url}"
            )

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(status, json=entries)

    source = YCombinatorSource(
        Verifier(), transport=httpx.MockTransport(handler), today=lambda: TODAY
    )
    return source, calls


def test_batches_skip_known_domains_and_websites_that_fail():
    source, calls = _source([entry(n) for n in ("Alpha", "Beta", "Gamma", "Delta")], bad=("Beta",))

    async def go():
        first = await source.next_batch(1, skip=lambda d: d == "alpha.app")
        return first, await source.next_batch(5, skip=lambda d: False)

    first, rest = asyncio.run(go())
    assert [c.name for c in first] == ["Gamma"]
    assert [c.name for c in rest] == ["Delta"]
    assert calls == ["https://yc-oss.github.io/api/companies/hiring.json"]  # read once per run


def test_a_company_carries_what_the_list_and_the_drafts_need():
    source, _ = _source([entry()])
    c = asyncio.run(source.next_batch(1, skip=lambda d: False))[0]
    assert c.source_name == "y combinator" and c.platform == "Y Combinator"
    assert c.source_url == "https://www.ycombinator.com/companies/quill"
    assert c.employee_count == "6 employees" and c.size_match is True
    assert c.description.startswith("Notes into tasks.")
    assert c.website_status == "verified" and c.record_id


@pytest.mark.parametrize(
    ("body", "status"), [([], 503), ({"error": "x"}, 200), ("<html>", 200), ([], 200)]
)
def test_a_list_that_cannot_be_used_is_an_error(body, status):
    # An empty or broken list means yc-oss has a problem, not that nobody at YC is hiring.
    source, _ = _source(body, status=status)
    with pytest.raises((httpx.HTTPError, ValueError)):
        asyncio.run(source.next_batch(1, skip=lambda d: False))


def _wellfound(size, low, high, *, match, website_status):
    """Quill as a Wellfound scan saves it."""
    return Company(
        record_id="",
        name="Quill",
        website="https://quill.app",
        website_key="quill.app",
        website_status=website_status,
        employee_count=size,
        employee_min=low,
        employee_max=high,
        size_status=SizeStatus.CONFIRMED if match else SizeStatus.OUTSIDE,
        size_match=match,
        source_name="wellfound",
        source_url="https://wellfound.com/company/quill",
        source_id="quill",
        wellfound_url="https://wellfound.com/company/quill",
    )


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "startups.db")
    yield store
    store.close()


@pytest.mark.parametrize(
    ("size", "low", "high", "match"),
    [("1-10 employees", 1, 10, True), ("11-50 employees", 11, 50, False)],
)
def test_a_yc_startup_that_wellfound_also_lists_stays_usable(store, size, low, high, match):
    # YC says 6 people, Wellfound a range: that is no reason to drop it from the Excel and Apollo.
    source, _ = _source([entry()])
    store.upsert_company(asyncio.run(source.next_batch(1, skip=lambda d: False))[0])
    status = WebsiteStatus.VERIFIED if match else WebsiteStatus.NOT_CHECKED
    store.upsert_company(_wellfound(size, low, high, match=match, website_status=status))
    assert [(c.name, c.employee_count) for c in store.verified_companies()] == [
        ("Quill", "6 employees")
    ]


@pytest.mark.parametrize(
    ("size", "low", "high", "match", "website_status"),
    [
        ("11-50 employees", 11, 50, False, WebsiteStatus.NOT_CHECKED),  # not the size in Settings
        ("1-10 employees", 1, 10, True, WebsiteStatus.UNREACHABLE),  # website down that day
    ],
)
def test_yc_makes_a_startup_wellfound_passed_over_usable(
    store, size, low, high, match, website_status
):
    store.upsert_company(_wellfound(size, low, high, match=match, website_status=website_status))
    assert store.verified_companies() == []
    source, _ = _source([entry()])
    store.upsert_company(asyncio.run(source.next_batch(1, skip=lambda d: False))[0])
    assert [c.name for c in store.verified_companies()] == ["Quill"]
    # The next Wellfound scan sees it again and must not undo that.
    store.upsert_company(_wellfound(size, low, high, match=match, website_status=website_status))
    assert [c.name for c in store.verified_companies()] == ["Quill"]


def test_role_uses_only_jobs_for_this_startup():
    from app.filters import Filters

    source, _ = _source([])
    source.reset(Filters(["Software", "Fintech"], ["Backend", "Data analyst"]))

    def handler(request):
        if request.url.path.endswith(".json"):
            return httpx.Response(200, json=[entry(tags=["Fintech"])])
        assert request.url.path == "/companies/quill/jobs"
        return httpx.Response(
            200,
            text=(
                '<a href="/companies/other/jobs/123-engineer">Engineer</a>'
                '<a href="/companies/quill/jobs/345-data-analyst">Analyst</a>'
            ),
        )

    source.transport = httpx.MockTransport(handler)
    result = asyncio.run(source.next_batch(1, lambda _: False))
    assert result[0].job_urls == [
        "https://www.ycombinator.com/companies/quill/jobs/345-data-analyst"
    ]
