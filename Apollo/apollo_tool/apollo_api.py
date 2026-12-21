"""Apollo's official API: the only way the app finds emails.

The ledger, the credit cap, candidate selection and the workbook sit in the runner;
this module only talks to Apollo. No browser, so no security check.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

from .config import Settings
from .models import CompanyFacts, Person, RevealResult

log = logging.getLogger(__name__)

BASE_URL = "https://api.apollo.io/api/v1"
PER_PAGE = 30  # the runner stops paging when a page has fewer than 30 people
RATE_LIMIT_TRIES = 3
# Work email only: never ask for data that costs extra credits (phones, personal emails, waterfall).
WORK_EMAIL_ONLY = {
    "reveal_personal_emails": False,
    "reveal_phone_number": False,
    "run_waterfall_email": False,
    "run_waterfall_phone": False,
}
KEY_PAGE = "Apollo > Settings > Integrations > API Keys"
NO_KEY_MESSAGE = (
    "Add your Apollo API key in Settings to find emails. "
    f'Create one in {KEY_PAGE} with "Set as master key" turned on.'
)
BAD_KEY_MESSAGE = (
    f"Apollo says this API key is not valid. Copy it again from {KEY_PAGE} with no spaces, "
    "paste it in Settings, then press Test key."
)
NO_ACCESS_MESSAGE = (
    f"This API key cannot search people in Apollo. In {KEY_PAGE}, create a new key with "
    '"Set as master key" turned on and paste it in Settings. On Apollo\'s free plan the API '
    "only works for accounts made with a work email, not Gmail."
)
RATE_LIMIT_MESSAGE = "Apollo's API rate limit is still reached. Try the run again later."


class ApolloError(RuntimeError):
    pass


class ApiAccessError(ApolloError):
    """The key or plan cannot use the API: every later company would fail the same way."""


class RevealCaptureError(ApolloError):
    """Apollo answered, but without a verified email to save."""


@dataclass
class PeoplePage:
    people: list[Person] = field(default_factory=list)
    total_text: str = ""


def _apollo_text(response: httpx.Response) -> str:
    """Apollo's own explanation, so a screenshot of the message shows the real reason."""
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    return str(body.get("error") or body.get("message") or "").strip()[:300]


def _with_apollo_text(message: str, response: httpx.Response) -> str:
    text = _apollo_text(response)
    return f"{message} (Apollo said: {text})" if text else message


class ApolloApi:
    def __init__(
        self,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
        retry_wait_cap: float = 120.0,
    ) -> None:
        self.settings = settings
        self._transport = transport
        self._retry_wait_cap = retry_wait_cap
        self._last_org: dict[str, Any] = {}

    async def check_key(self) -> str:
        """A one-person search: proves the key is valid and may search people, and costs nothing."""
        await self._post(
            "/mixed_people/api_search",
            {"q_organization_domains_list": ["apollo.io"], "page": 1, "per_page": 1},
        )
        return "ok"

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        headers = {"x-api-key": self.settings.api_key.strip(), "Cache-Control": "no-cache"}
        async with httpx.AsyncClient(
            base_url=BASE_URL, transport=self._transport, timeout=60
        ) as client:
            for attempt in range(1, RATE_LIMIT_TRIES + 1):
                try:
                    response = await client.post(path, json=body, headers=headers)
                except httpx.HTTPError as exc:
                    raise ApolloError(
                        f"Could not reach Apollo's API ({type(exc).__name__})"
                    ) from exc
                if response.status_code == 401:
                    raise ApiAccessError(_with_apollo_text(BAD_KEY_MESSAGE, response))
                if response.status_code == 403:
                    raise ApiAccessError(_with_apollo_text(NO_ACCESS_MESSAGE, response))
                if response.status_code == 429:
                    if attempt == RATE_LIMIT_TRIES:
                        raise ApiAccessError(RATE_LIMIT_MESSAGE)
                    wait = _retry_after(response)
                    log.info("Apollo API rate limit; waiting %ss", wait)
                    await asyncio.sleep(min(wait, self._retry_wait_cap))
                    continue
                if response.status_code >= 400:
                    raise ApolloError(
                        _with_apollo_text(
                            f"Apollo's API answered HTTP {response.status_code}", response
                        )
                    )
                return response.json()
        # Not reached: the last try either returns or raises. Here for the type checker.
        raise ApiAccessError(RATE_LIMIT_MESSAGE)

    async def _search(self, domain: str, page_num: int, titles: list[str] | None) -> PeoplePage:
        body: dict[str, Any] = {
            "q_organization_domains_list": [domain],
            "page": page_num,
            "per_page": PER_PAGE,
        }
        if titles:
            body["person_titles"] = titles
        data = await self._post("/mixed_people/api_search", body)
        people = [_person(item) for item in data.get("people") or [] if item.get("id")]
        total = data.get("total_entries") or len(people)
        return PeoplePage(people=people, total_text=f"1 - {len(people)} of {total}")

    async def search_people(self, domain: str, page_num: int = 1) -> PeoplePage:
        return await self._search(domain, page_num, None)

    async def search_titles(self, domain: str, titles: list[str]) -> PeoplePage:
        return await self._search(domain, 1, titles)

    async def reveal_email(
        self, person_href: str, expected_domain: str, before_click_cb=None
    ) -> RevealResult:
        person_id = person_href.removeprefix("api:")
        self._last_org = {}
        if before_click_cb is not None:
            await before_click_cb(None)  # recorded before the call that can spend a credit
        data = await self._post("/people/match", {"id": person_id, **WORK_EMAIL_ONLY})
        person = data.get("person") or {}
        self._last_org = person.get("organization") or {}
        email = (person.get("email") or "").strip()
        status = (person.get("email_status") or "").strip().lower()
        if not email or status != "verified":
            raise RevealCaptureError(
                f"Apollo's API returned no verified email (status: {status or 'none'}); "
                "check this company by hand"
            )
        return RevealResult(
            email=email, full_name=person.get("name") or "", title=person.get("title") or ""
        )

    async def person_facts(self) -> CompanyFacts:
        org = self._last_org
        place = ", ".join(str(org[key]) for key in ("city", "country") if org.get(key))
        return CompanyFacts(
            employees=str(org.get("estimated_num_employees") or ""),
            industries=[org["industry"]] if org.get("industry") else [],
            founded=str(org.get("founded_year") or ""),
            location=place,
            description=org.get("short_description") or "",
            keywords=list(org.get("keywords") or []),
        )


def _person(item: dict[str, Any]) -> Person:
    name = " ".join(
        part for part in (item.get("first_name"), item.get("last_name_obfuscated")) if part
    )
    return Person(
        person_key=str(item["id"]),
        name_raw=name,
        full_name=name,
        masked=True,  # the search hides last names; the reveal brings the full one
        title=item.get("title") or "",
        href=f"api:{item['id']}",
        reason="api-has-email" if item.get("has_email") else "unavailable",
    )


def _retry_after(response: httpx.Response) -> float:
    try:
        wait = float((response.json() or {}).get("retry_after_seconds") or 0)
    except ValueError:
        wait = 0.0
    return wait if wait > 0 else 30.0
