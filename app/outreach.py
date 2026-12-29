"""Emails found so far, a draft to each founder, and a Gmail compose link.

The app never sends mail: it fills Gmail's compose window and the user presses Send.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

import httpx

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
# llama-3.3-70b-versatile was shut down for free keys on 2026-08-16; this is Groq's replacement.
GROQ_MODEL = "openai/gpt-oss-120b"
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

SYSTEM_PROMPT = """You write short cold emails from a job seeker to a startup founder.
Rules:
- 70 to 120 words in the body. Plain text. No markdown, no bullet points, no emoji.
- Start with "Hi <first name>," (or "Hi there," when no name is given).
- One sentence about what the startup does, taken only from the description given. Never invent facts, numbers, customers or news.
- Say who the sender is and what they want in plain words, using only the profile given.
- End with one simple ask: a 15-minute call, or whether they are hiring for the role.
- Sign off with the sender's name only.
- Sound like a real person typing quickly: short sentences, contractions, no flattery.
- Never use: dashes as punctuation, "I hope this email finds you well", "I came across",
  "I am excited", "passionate", "thrilled", "leverage", "synergy", "innovative",
  "cutting-edge", "game-changer", "delve", "I would love the opportunity".
Reply in exactly this form and nothing else:
Subject: <4 to 8 words, no clickbait>

<body>"""


class DraftError(Exception):
    """Plain-words reason a draft could not be written."""


@dataclass
class Contact:
    domain: str
    startup: str
    name: str
    role: str
    email: str
    found_at: str
    about: str = ""


@dataclass
class Profile:
    name: str
    want: str  # the job the sender is after, e.g. "backend intern"
    about: str  # one or two lines about the sender
    link: str  # portfolio, GitHub or LinkedIn


@dataclass
class Draft:
    subject: str
    body: str
    source: str  # "ai" or "template"


def _read_only(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _abouts(wellfound_db: Path) -> dict[str, str]:
    if not wellfound_db.exists():
        return {}
    try:
        with _read_only(wellfound_db) as conn:
            rows = conn.execute(
                "SELECT website_key, description FROM companies WHERE website_key != ''"
            ).fetchall()
    except sqlite3.Error:
        return {}  # the descriptions only make drafts better; the list works without them
    return {row["website_key"]: (row["description"] or "").strip() for row in rows}


def list_contacts(
    apollo_db: Path, wellfound_db: Path, written: Collection[str] = ()
) -> list[Contact]:
    """Every email Apollo verified, across all runs, newest first; no founder or startup twice.

    `written` holds the lower-case emails the user already wrote to.
    """
    from apollo_tool.excel_input import company_key

    if not apollo_db.exists():
        return []
    with _read_only(apollo_db) as conn:
        rows = conn.execute(
            "SELECT c.domain, c.company_name, c.revealed_name, c.revealed_email, c.completed_at,"
            " (SELECT p.title FROM people p WHERE p.domain = c.domain"
            "  AND lower(p.email) = lower(c.revealed_email) LIMIT 1) AS title"
            " FROM companies c WHERE coalesce(c.revealed_email, '') != ''"
            " ORDER BY c.completed_at"
        ).fetchall()
    abouts = _abouts(wellfound_db)
    # Older databases can hold one founder or startup twice: the one written to stays, else the
    # first one found.
    rows.sort(key=lambda row: row["revealed_email"].lower() not in written)
    seen: set[str] = set()
    kept = []
    for row in rows:
        keys = {row["revealed_email"].lower(), company_key(row["domain"])}
        if not keys & seen:
            kept.append(row)
        seen |= keys
    return [
        Contact(
            domain=row["domain"],
            startup=row["company_name"] or row["domain"],
            name=row["revealed_name"] or "",
            role=row["title"] or "",
            email=row["revealed_email"],
            found_at=row["completed_at"] or "",
            about=abouts.get(row["domain"], "")[:600],
        )
        for row in sorted(kept, key=lambda row: row["completed_at"] or "", reverse=True)
    ]


def _first_name(name: str) -> str:
    return name.split()[0] if name.split() else ""


def _plain(text: str) -> str:
    """Models love the em dash; people writing quick emails do not use it."""
    text = re.sub(r"\s*[\u2014\u2013]\s*", ", ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _question(profile: Profile) -> str:
    """Follows "is <startup>": what the sender wants to know."""
    want = profile.want.strip()
    return f"looking for a {want}" if want else "hiring right now"


def template_draft(contact: Contact, profile: Profile) -> Draft:
    want = profile.want.strip() or "a role"
    first = _first_name(contact.name) or "there"
    intro = f"I'm {profile.name.strip()}"
    if profile.about.strip():
        intro += f". {profile.about.strip().rstrip('.')}"
    paragraphs = [
        f"Hi {first},",
        f"{intro}.",
        (
            f"Is {contact.startup} {_question(profile)}? "
            "I'd be glad to start with a small task so you can see how I work."
        ),
        f"Some of my work: {profile.link.strip()}" if profile.link.strip() else "",
        "Would you have 15 minutes for a quick call this week?",
        f"Thanks,\n{profile.name.strip()}",
    ]
    body = "\n\n".join(p for p in paragraphs if p)
    return Draft(
        subject=f"{want[0].upper()}{want[1:]} at {contact.startup}",
        body=_plain(body),
        source="template",
    )


def follow_up_draft(contact: Contact, profile: Profile, sent_on: str) -> Draft:
    """A short nudge for a founder who has not answered."""
    day = date.fromisoformat(sent_on)
    first = _first_name(contact.name) or "there"
    paragraphs = [
        f"Hi {first},",
        (
            f"I wrote to you on {day.day} {day:%B} to ask if {contact.startup} is "
            f"{_question(profile)}. I know you're busy, so this is just a quick reminder."
        ),
        "I'm still interested, and I'd be glad to start with a small task.",
        f"Some of my work: {profile.link.strip()}" if profile.link.strip() else "",
        "If it's not the right time, a one-line no is fine too.",
        f"Thanks,\n{profile.name.strip()}",
    ]
    return Draft(
        subject=f"Following up: {template_draft(contact, profile).subject}",
        body=_plain("\n\n".join(p for p in paragraphs if p)),
        source="template",
    )


def _prompt(contact: Contact, profile: Profile) -> str:
    return (
        f"Startup: {contact.startup} ({contact.domain})\n"
        f"What it does: {contact.about or 'not known, so do not describe it'}\n"
        f"Founder: {contact.name or 'unknown'}, {contact.role or 'founder'}\n\n"
        f"Sender name: {profile.name}\n"
        f"Sender wants: {profile.want}\n"
        f"About the sender: {profile.about or 'nothing more'}\n"
        f"Link to include once: {profile.link or 'none'}"
    )


async def ai_draft(
    contact: Contact, profile: Profile, key: str, transport: httpx.AsyncBaseTransport | None = None
) -> Draft:
    body = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _prompt(contact, profile)},
        ],
        "temperature": 0.7,
        "max_completion_tokens": 2000,  # the model thinks first; its thinking counts here
    }
    try:
        async with httpx.AsyncClient(timeout=40, transport=transport) as client:
            response = await client.post(
                GROQ_URL, json=body, headers={"Authorization": f"Bearer {key.strip()}"}
            )
    except httpx.HTTPError as exc:
        raise DraftError("Could not reach Groq. Check the internet connection.") from exc
    if response.status_code == 401:
        raise DraftError("Groq says the Groq key is not valid. Paste it again in Settings.")
    if response.status_code == 429:
        raise DraftError("Groq's free limit is used up for now. Try again in a minute.")
    if response.status_code >= 400:
        raise DraftError(f"Groq could not write the email (error {response.status_code}).")
    try:
        text = response.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise DraftError("Groq sent back something unexpected.") from exc
    text = text.strip()
    match = re.match(r"(?i)subject:\s*(.+?)\s*\n(.*)", text, re.DOTALL)
    subject, mail = (match.group(1), match.group(2)) if match else ("", text)
    if not mail.strip():
        raise DraftError("Groq sent back an empty email.")
    fallback = template_draft(contact, profile).subject
    return Draft(subject=_plain(subject) or fallback, body=_plain(mail), source="ai")


def read_opened(path: Path) -> dict[str, str]:
    """Which emails the user already opened in Gmail, and when."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def mark_opened(path: Path, email: str) -> None:
    opened = read_opened(path)
    opened[email.lower()] = time.strftime("%Y-%m-%dT%H:%M:%S")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(opened, indent=1), encoding="utf-8")
    tmp.replace(path)


def gmail_url(to: str, subject: str, body: str) -> str:
    """Gmail's compose window, filled in. It opens in the browser where Gmail is signed in."""
    if not EMAIL_RE.match(to):
        raise ValueError("That is not an email address.")
    query = urlencode({"view": "cm", "fs": "1", "to": to, "su": subject, "body": body})
    return f"https://mail.google.com/mail/?{query}"
