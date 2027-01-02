"""Y Combinator companies that are hiring now, from yc-oss's free JSON (github.com/yc-oss/api).

Role searches also read public job links on the listed YC company pages.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from datetime import date, timedelta
from html.parser import HTMLParser

import httpx
from startup_agent.models import Y_COMBINATOR, Company, SizeStatus, WebsiteStatus, iso_now
from startup_agent.normalize import record_id_for, website_key

from .filters import Filters

HIRING_URL = "https://yc-oss.github.io/api/companies/hiring.json"
RECENT = timedelta(days=2 * 365)
TEAM_SIZE = range(1, 51)
SEASON_MONTH = {"Winter": 1, "Spring": 4, "Summer": 7, "Fall": 10}


def batch_start(batch: object) -> date | None:
    """ "Summer 2026" -> 1 July 2026; None for "Unspecified" and anything else."""
    season, _, year = str(batch or "").partition(" ")
    if season not in SEASON_MONTH or len(year) != 4 or not year.isdecimal():
        return None
    return date(int(year), SEASON_MONTH[season], 1)


def pick_companies(entries: list, today: date) -> list[dict]:
    """Active, hiring, 1 to 50 people, batch from the last two years; newest batch first."""
    picked = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        start = batch_start(entry.get("batch"))
        if (
            start is not None
            and start >= today - RECENT
            and entry.get("status") == "Active"
            and entry.get("isHiring") is True
            and entry.get("team_size") in TEAM_SIZE
            and entry.get("name")
            and website_key(entry.get("website"))  # empty for no website or a social profile
        ):
            picked.append((start, entry))
    picked.sort(key=lambda pair: pair[0], reverse=True)
    return [entry for _, entry in picked]


async def fetch_hiring(transport: httpx.AsyncBaseTransport | None = None) -> list:
    async with httpx.AsyncClient(timeout=30, transport=transport) as client:
        reply = await client.get(HIRING_URL)
        reply.raise_for_status()
        entries = reply.json()
    if not isinstance(entries, list) or not entries:
        raise ValueError("yc-oss sent something other than a list of companies")
    return entries


class JobLinks(HTMLParser):
    def __init__(self, slug):
        super().__init__()
        self.path = f"/companies/{slug}/jobs/"
        self.links = set()

    def handle_starttag(self, tag, attrs):
        href = (dict(attrs).get("href") or "").removeprefix("https://www.ycombinator.com")
        if tag == "a" and href.startswith(self.path) and href != self.path:
            self.links.add("https://www.ycombinator.com" + href)


async def job_links(url, transport):
    company = re.fullmatch(r"https://www\.ycombinator\.com/companies/([\w-]+)/?", url)
    if not company:
        return []
    parser = JobLinks(company[1])
    async with httpx.AsyncClient(timeout=10, transport=transport) as client:
        response = await client.get(url.rstrip("/") + "/jobs")
        if response.status_code == 404:
            return []
        response.raise_for_status()
        parser.feed(response.text)
    return sorted(parser.links)


class YCombinatorSource:
    """Hands out hiring companies with a working website, a few at a time, for one run."""

    def __init__(
        self,
        verifier,
        transport: httpx.AsyncBaseTransport | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.verifier = verifier
        self.transport = transport
        self.today = today
        self.filters = Filters()
        self.job_checks = 0
        self._pool: list[dict] | None = None

    def reset(self, filters: Filters | None = None) -> None:
        """A new run reads the list again; yc-oss updates it every day."""
        self._pool = None
        self.filters = filters or Filters()
        self.job_checks = 0

    async def next_batch(self, wanted: int, skip: Callable[[str], bool]) -> list[Company]:
        if self._pool is None:
            self._pool = pick_companies(await fetch_hiring(self.transport), self.today())
        batch: list[Company] = []
        while self._pool and len(batch) < wanted:
            entry = self._pool.pop(0)
            domain = website_key(entry["website"])
            if skip(domain):
                continue
            name, size = str(entry["name"]), entry["team_size"]
            tags = " ".join(str(entry.get(k) or "") for k in ("tags", "industries", "subindustry"))
            about = (entry.get("one_liner"), entry.get("long_description"))
            company = Company(
                record_id="",
                name=name,
                website=entry["website"],
                website_key=domain,
                website_status=WebsiteStatus.VERIFIED,
                website_checked_at=iso_now(),
                raw={"industry_tags": tags},
                employee_count=f"{size} employee{'' if size == 1 else 's'}",
                employee_min=size,
                employee_max=size,
                size_status=SizeStatus.CONFIRMED,  # YC has its own 1 to 50 range, not the setting
                size_match=True,
                industry=str(entry.get("industry") or ""),
                description="\n".join(str(text) for text in about if text)[:4000],
                location=str(entry.get("all_locations") or ""),
                source_name=Y_COMBINATOR,
                source_url=str(entry.get("url") or ""),
                source_id=f"yc-{domain}",
                discovered_at=iso_now(),
                notes=f"Y Combinator {entry['batch']}, hiring",
            )
            if not self.filters.company_matches(f"{company.industry} {company.description} {tags}"):
                continue
            if self.filters.job_role:
                if self.job_checks >= 50:
                    break
                if self.job_checks:
                    await asyncio.sleep(0.5)
                self.job_checks += 1
                company.job_urls = await job_links(company.source_url, self.transport)
                if not self.filters.accepts(company):
                    continue
            check = await self.verifier.verify(entry["website"], company_name=name)
            if not check.ok:
                continue
            company.website_final_url = check.final_url
            company.website_evidence = check.evidence
            company.record_id = record_id_for(company)
            batch.append(company)
        return batch
