import asyncio
import json
import sqlite3
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from app.engines import add_engine_paths

add_engine_paths()

from app.outreach import (
    Contact,
    DraftError,
    Profile,
    ai_draft,
    follow_up_draft,
    gmail_url,
    list_contacts,
    template_draft,
)

PROFILE = Profile(
    name="Riya Sharma",
    want="backend intern",
    about="I'm a final-year CS student and I built a job tracker used by 300 students",
    link="https://github.com/riya",
)
QUILL = Contact(
    domain="quill.io",
    startup="Quill",
    name="Asha Rao",
    role="Founder & CEO",
    email="asha@quill.io",
    found_at="2026-12-20T10:00:00+00:00",
    about="Quill turns meeting notes into tasks for small teams.",
)


def _apollo_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE companies (domain TEXT PRIMARY KEY, company_name TEXT, status TEXT,
            revealed_name TEXT, revealed_email TEXT, completed_at TEXT, last_checked_at TEXT);
        CREATE TABLE people (domain TEXT, person_key TEXT, full_name TEXT, title TEXT,
            email TEXT, source TEXT);
        INSERT INTO companies VALUES ('quill.io', 'Quill', 'processed', 'Asha Rao',
            'asha@quill.io', '2026-12-20T10:00:00+00:00', '');
        INSERT INTO companies VALUES ('old.io', 'Old Co', 'processed', 'Ben Old',
            'ben@old.io', '2026-12-01T10:00:00+00:00', '');
        INSERT INTO companies VALUES ('none.io', 'None Co', 'no_candidate', '', '', '', '');
        INSERT INTO people VALUES ('quill.io', 'p1', 'Asha Rao', 'Founder & CEO',
            'asha@quill.io', 'verified');
        """
    )
    conn.commit()
    conn.close()


def _wellfound_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE companies (website_key TEXT, description TEXT, industry TEXT);
        INSERT INTO companies VALUES ('quill.io', 'Quill turns meeting notes into tasks.', 'SaaS');
        """
    )
    conn.commit()
    conn.close()


def test_contacts_are_the_verified_emails_newest_first(tmp_path):
    _apollo_db(tmp_path / "apollo.db")
    _wellfound_db(tmp_path / "startups.db")
    contacts = list_contacts(tmp_path / "apollo.db", tmp_path / "startups.db")
    assert [c.email for c in contacts] == ["asha@quill.io", "ben@old.io"]
    assert contacts[0].role == "Founder & CEO"
    assert contacts[0].about == "Quill turns meeting notes into tasks."
    assert contacts[1].about == ""


def test_a_founder_or_startup_found_twice_is_listed_once(tmp_path):
    # Databases from before the duplicate check can hold the same email or startup twice.
    _apollo_db(tmp_path / "apollo.db")
    conn = sqlite3.connect(tmp_path / "apollo.db")
    conn.executescript(
        """
        INSERT INTO companies VALUES ('quill.app', 'Quill App', 'processed', 'Asha Rao',
            'Asha@quill.io', '2026-12-22T10:00:00+00:00', '');
        INSERT INTO companies VALUES ('app.old.io', 'Old Co', 'processed', 'Zed Old',
            'zed@old.io', '2026-12-23T10:00:00+00:00', '');
        """
    )
    conn.commit()
    conn.close()
    contacts = list_contacts(tmp_path / "apollo.db", tmp_path / "startups.db")
    assert [c.domain for c in contacts] == ["quill.io", "old.io"]  # the first one found stays


def test_of_two_founders_at_one_startup_the_one_already_written_to_stays(tmp_path):
    _apollo_db(tmp_path / "apollo.db")
    conn = sqlite3.connect(tmp_path / "apollo.db")
    conn.execute(
        "INSERT INTO companies VALUES ('app.old.io', 'Old Co', 'processed', 'Zed Old',"
        " 'Zed@old.io', '2026-12-23T10:00:00+00:00', '')"
    )
    conn.commit()
    conn.close()
    dbs = (tmp_path / "apollo.db", tmp_path / "startups.db")
    assert [c.email for c in list_contacts(*dbs, {"zed@old.io"})] == ["Zed@old.io", "asha@quill.io"]
    assert [c.email for c in list_contacts(*dbs)] == ["asha@quill.io", "ben@old.io"]


def test_no_databases_yet_means_no_contacts(tmp_path):
    assert list_contacts(tmp_path / "apollo.db", tmp_path / "startups.db") == []


def test_template_draft_uses_the_first_name_and_the_profile():
    draft = template_draft(QUILL, PROFILE)
    assert draft.subject == "Backend intern at Quill"
    assert draft.body.startswith("Hi Asha,")
    assert "Riya Sharma" in draft.body and "https://github.com/riya" in draft.body
    assert "\u2014" not in draft.body  # no em dash
    assert draft.source == "template"


def test_template_draft_without_a_name_or_link_still_reads_well():
    contact = Contact(**{**QUILL.__dict__, "name": ""})
    draft = template_draft(contact, Profile(name="Riya", want="intern", about="", link=""))
    assert draft.body.startswith("Hi there,")
    assert "None" not in draft.body and "\n\n\n" not in draft.body


def test_follow_up_draft_names_the_day_and_the_job():
    draft = follow_up_draft(QUILL, PROFILE, "2026-12-03")
    assert draft.subject == "Following up: Backend intern at Quill"
    assert draft.body.startswith("Hi Asha,")
    assert "3 December" in draft.body and "a backend intern" in draft.body
    assert "Riya Sharma" in draft.body and "https://github.com/riya" in draft.body
    assert "\u2014" not in draft.body


def test_drafts_without_a_job_ask_if_the_startup_is_hiring():
    profile = Profile(name="Riya", want="", about="", link="")
    for draft in (template_draft(QUILL, profile), follow_up_draft(QUILL, profile, "2026-12-03")):
        assert "hiring right now" in draft.body and "a a role" not in draft.body


def _groq(handler):
    return httpx.MockTransport(handler)


def test_ai_draft_sends_the_startup_and_profile_and_reads_the_reply():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        text = "Subject: Quick question about Quill\n\nHi Asha,\n\nShort note \u2014 here.\n\nRiya"
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    draft = asyncio.run(ai_draft(QUILL, PROFILE, "gsk_test", transport=_groq(handler)))
    assert seen["auth"] == "Bearer gsk_test"
    assert seen["body"]["model"] == "openai/gpt-oss-120b"
    prompt = json.dumps(seen["body"]["messages"])
    assert "meeting notes" in prompt and "backend intern" in prompt
    assert draft.subject == "Quick question about Quill"
    assert draft.body.startswith("Hi Asha,")
    assert "\u2014" not in draft.body
    assert draft.source == "ai"


@pytest.mark.parametrize(
    ("status", "words"),
    [(401, "Groq key"), (429, "limit"), (500, "Groq")],
)
def test_ai_draft_errors_are_plain_words(status, words):
    transport = _groq(lambda request: httpx.Response(status, json={"error": {"message": "x"}}))
    with pytest.raises(DraftError, match=words):
        asyncio.run(ai_draft(QUILL, PROFILE, "gsk_test", transport=transport))


def test_ai_draft_with_an_empty_reply_is_an_error():
    transport = _groq(
        lambda request: httpx.Response(200, json={"choices": [{"message": {"content": " "}}]})
    )
    with pytest.raises(DraftError):
        asyncio.run(ai_draft(QUILL, PROFILE, "gsk_test", transport=transport))


def test_gmail_url_opens_a_filled_compose_window():
    url = gmail_url("asha@quill.io", "Hi & hello", "Line one\nLine two")
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "mail.google.com", "/mail/")
    query = parse_qs(parts.query)
    assert query["view"] == ["cm"] and query["to"] == ["asha@quill.io"]
    assert query["su"] == ["Hi & hello"] and query["body"] == ["Line one\nLine two"]


def test_gmail_url_refuses_something_that_is_not_an_email():
    with pytest.raises(ValueError):
        gmail_url("asha@quill.io&bcc=x@y.z", "s", "b")
