"""Which founders the user has emailed, what came of it, and who is due a follow-up.

The user marks an email as sent; the app never sends mail and cannot see Gmail.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path

STATUSES = ("sent", "replied", "interview", "rejected")
FOLLOW_UP_DAYS = 5


@dataclass
class Tracked:
    email: str
    domain: str
    company: str
    sent_on: str  # YYYY-MM-DD, the user's own day
    status: str
    followed_up_on: str

    def due(self, today: date) -> bool:
        """No answer for FOLLOW_UP_DAYS and no follow-up yet; a founder gets only one."""
        waited = (today - date.fromisoformat(self.sent_on)).days
        return self.status == "sent" and not self.followed_up_on and waited >= FOLLOW_UP_DAYS


class Tracker:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._run(
            "CREATE TABLE IF NOT EXISTS sent_emails (email TEXT PRIMARY KEY, domain TEXT NOT NULL,"
            " company TEXT NOT NULL, sent_on TEXT NOT NULL, status TEXT NOT NULL,"
            " followed_up_on TEXT NOT NULL DEFAULT '')"
        )

    def _run(self, sql: str, values: tuple = ()) -> list[tuple]:
        with closing(sqlite3.connect(self.path, timeout=30)) as conn, conn:
            return conn.execute(sql, values).fetchall()

    def mark(
        self, email: str, domain: str, company: str, status: str, today: date | None = None
    ) -> None:
        """Save an email as sent today, or change its status and keep the day it was sent."""
        if status not in STATUSES:
            raise ValueError(f"The status must be one of: {', '.join(STATUSES)}.")
        self._run(
            "INSERT INTO sent_emails (email, domain, company, sent_on, status)"
            " VALUES (?, ?, ?, ?, ?) ON CONFLICT(email) DO UPDATE SET status = excluded.status",
            (email.lower(), domain, company, (today or date.today()).isoformat(), status),
        )

    def followed_up(self, email: str, today: date | None = None) -> None:
        self._run(
            "UPDATE sent_emails SET followed_up_on = ? WHERE email = ?",
            ((today or date.today()).isoformat(), email.lower()),
        )

    def remove(self, email: str) -> None:
        self._run("DELETE FROM sent_emails WHERE email = ?", (email.lower(),))

    def all(self) -> dict[str, Tracked]:
        rows = self._run(
            "SELECT email, domain, company, sent_on, status, followed_up_on FROM sent_emails"
        )
        return {row[0]: Tracked(*row) for row in rows}

    def get(self, email: str) -> Tracked | None:
        return self.all().get(email.lower())

    def domains(self) -> set[str]:
        return {row.domain for row in self.all().values()}
