"""Companies hiring this month, from Hacker News "Ask HN: Who is hiring?" threads.

Read through the public HN Search API (hn.algolia.com), which YC offers for exactly this kind
of use: no key, no browser, no scraping. Posts usually start "Company | Role | Location".
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
from startup_agent.models import Company, WebsiteStatus, iso_now
from startup_agent.normalize import record_id_for, website_key

API = "https://hn.algolia.com/api/v1"
THREADS = 2  # this month's thread and last month's; many companies still hire a month later
URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
# Links in posts that are not the company's own site.
NOT_COMPANY_SITES = (
    "cloud.sap",
    "ycombinator.com",
    "lever.co",
    "greenhouse.io",
    "ashbyhq.com",
    "workable.com",
    "bamboohr.com",
    "recruitee.com",
    "breezy.hr",
    "smartrecruiters.com",
    "jobvite.com",
    "workday.com",
    "myworkdayjobs.com",
    "applytojob.com",
    "notion.site",
    "notion.so",
    "google.com",
    "forms.gle",
    "typeform.com",
    "calendly.com",
    "airtable.com",
    "welcometothejungle.com",
    "otta.com",
    "linkedin.com",
    "github.com",
    "twitter.com",
    "x.com",
    "wellfound.com",
    "angel.co",
    "workatastartup.com",
    "bit.ly",
    "loom.com",
    "youtube.com",
    "medium.com",
    "substack.com",
)


CAREER_LABELS = {"join", "jobs", "careers", "career", "apply", "hiring", "work", "boards"}


@dataclass
class HnPost:
    name: str
    website: str
    domain: str
    post_url: str


def _company_site(url: str) -> str:
    host = website_key(url)
    if not host or "." not in host:
        return ""
    while host.count(".") > 1 and host.split(".")[0] in CAREER_LABELS:
        host = host.split(".", 1)[1]  # join.cnh.com -> cnh.com
    if any(host == bad or host.endswith("." + bad) for bad in NOT_COMPANY_SITES):
        return ""
    return host


GENERIC_WORDS = {
    "inc",
    "llc",
    "ltd",
    "labs",
    "the",
    "and",
    "technologies",
    "technology",
    "company",
    "group",
    "corp",
    "stealth",
    "startup",
    "hiring",
    "remote",
    "seeking",
    "work",
}


def _names_match(name: str, host: str) -> bool:
    """The site belongs to the company when the company's name is in its host name."""
    compact_host = host.replace("-", "")
    compact_name = re.sub(r"[^a-z0-9]", "", name.lower())
    words = [
        w for w in re.findall(r"[a-z0-9]+", name.lower()) if len(w) >= 3 and w not in GENERIC_WORDS
    ]
    label = host.split(".")[0].replace("-", "")
    return any(w in compact_host for w in words) or (len(label) >= 3 and label in compact_name)


def parse_post(comment_html: str, object_id: str) -> HnPost | None:
    """The company name and its own website from one post, or None when either is missing."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", comment_html.replace("<p>", "\n")))
    first_line = text.strip().split("\n", 1)[0]
    name = first_line.split("|", 1)[0].strip() if "|" in first_line else ""
    name = re.sub(r"\s*\(.*?\)\s*$", "", name).strip()  # "Acme (YC W24)" -> "Acme"
    if not name or len(name) > 80:
        return None
    hrefs = [html.unescape(h) for h in re.findall(r'href="([^"]+)"', comment_html)]
    for url in [*hrefs, *URL_RE.findall(text)]:
        host = _company_site(url.rstrip(".,;"))
        if host and _names_match(name, host):
            scheme = urlsplit(url).scheme or "https"
            return HnPost(
                name,
                f"{scheme}://{host}",
                host,
                f"https://news.ycombinator.com/item?id={object_id}",
            )
    return None


async def fetch_hiring(transport: httpx.AsyncBaseTransport | None = None) -> list[HnPost]:
    """Top-level posts of the latest "Who is hiring?" threads, newest thread first."""
    async with httpx.AsyncClient(base_url=API, timeout=30, transport=transport) as client:
        found = await client.get(
            "/search_by_date", params={"tags": "story,author_whoishiring", "hitsPerPage": 10}
        )
        found.raise_for_status()
        # The same account also posts "Who wants to be hired?" and "Freelancer?" threads.
        threads = [
            hit["objectID"]
            for hit in found.json().get("hits", [])
            if "who is hiring" in str(hit.get("title", "who is hiring")).lower()
        ][:THREADS]
        posts: list[HnPost] = []
        seen: set[str] = set()
        for thread in threads:
            reply = await client.get(
                "/search", params={"tags": f"comment,story_{thread}", "hitsPerPage": 1000}
            )
            reply.raise_for_status()
            for hit in reply.json().get("hits", []):
                if str(hit.get("parent_id")) != thread:
                    continue  # a reply to a post, not a post
                post = parse_post(hit.get("comment_text") or "", str(hit.get("objectID")))
                if post and post.domain not in seen:
                    seen.add(post.domain)
                    posts.append(post)
        return posts


class HackerNewsSource:
    """Hands out hiring companies with a working website, a few at a time, for one run."""

    def __init__(self, verifier, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.verifier = verifier
        self.transport = transport
        self._posts: list[HnPost] | None = None

    def reset(self) -> None:
        """A new run reads the threads again, since they gain posts during the month."""
        self._posts = None

    async def next_batch(self, wanted: int, skip: Callable[[str], bool]) -> list[Company]:
        if self._posts is None:
            self._posts = await fetch_hiring(self.transport)
        batch: list[Company] = []
        while self._posts and len(batch) < wanted:
            post = self._posts.pop(0)
            if skip(post.domain):
                continue
            check = await self.verifier.verify(post.website, company_name=post.name)
            if not check.ok:
                continue
            company = Company(
                record_id="",
                name=post.name,
                website=post.website,
                website_status=WebsiteStatus.VERIFIED,
                website_final_url=check.final_url,
                website_checked_at=iso_now(),
                website_evidence=f"Hacker News hiring post · {check.evidence}",
                source_name="hacker news",
                source_url=post.post_url,
                source_id=f"hn-{post.domain}",
                discovered_at=iso_now(),
                notes="Hiring on Hacker News; team size not given",
            )
            company.record_id = record_id_for(company)
            batch.append(company)
        return batch
