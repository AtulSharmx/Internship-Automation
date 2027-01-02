"""Write the run's emails as one plain sheet: Startup, Domain, Name, Role, Email."""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import astuple, dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import CompanyResult

HEADERS = ("Startup", "Domain", "Name", "Role", "Email")
WIDTHS = (32, 26, 26, 32, 36)
HEADER_FILL = PatternFill("solid", fgColor="287C78")
HEADER_FONT = Font(bold=True, color="FFFFFF")


@dataclass(frozen=True)
class EmailRow:
    startup: str
    domain: str
    name: str
    role: str
    email: str


def rows_from_results(results: Iterable[CompanyResult]) -> list[EmailRow]:
    """One row per startup that has an email Apollo verified; guesses and blanks are left out."""
    rows: list[EmailRow] = []
    for result in results:
        if not result.email or result.email_source != "verified":
            continue
        person = next(
            (p for p in result.people if p.source == "verified" and p.email == result.email), None
        )
        rows.append(
            EmailRow(
                startup=result.company_name or result.domain,
                domain=result.domain,
                name=result.revealed_name or (person.full_name if person else ""),
                role=person.title if person else "",
                email=result.email,
            )
        )
    return rows


def write_emails_sheet(
    path: Path,
    rows: list[EmailRow],
    *,
    contact_header: str = "Role",
    extra_headers: tuple[str, ...] = (),
    extra_values: dict[str, tuple[str, ...]] | None = None,
) -> Path:
    wb = Workbook()
    ws = wb.worksheets[0]
    ws.title = "Emails"
    # The original Role is the contact's title, independent of open job roles.
    headers = tuple(contact_header if h == "Role" else h for h in HEADERS)
    ws.append(headers + extra_headers)
    extra_values = extra_values or {}
    for row in rows:
        values = extra_values.get(row.domain, ("",) * len(extra_headers))
        ws.append([str(value or "") for value in astuple(row) + values])
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for letter, width in zip("ABCDE", WIDTHS, strict=True):
        ws.column_dimensions[letter].width = width
    for i, header in enumerate(extra_headers):
        width = max([len(header), *(len(values[i]) for values in extra_values.values())])
        ws.column_dimensions[get_column_letter(len(HEADERS) + i + 1)].width = min(
            100, max(22, width + 5)
        )
    ws.freeze_panes = "A2"
    # openpyxl stores text starting with "=" as a formula; a startup named '=HYPERLINK(...)'
    # must stay plain text instead of running in Excel.
    for line in ws.iter_rows():
        for cell in line:
            if cell.data_type == "f":
                cell.data_type = "s"

    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.stem + ".tmp" + path.suffix)
    wb.save(temp_path)
    try:
        os.replace(temp_path, path)
    except PermissionError:  # the old file is open in Excel: keep both
        alternate = path.with_name(f"{path.stem}_{datetime.now():%H%M%S}{path.suffix}")
        os.replace(temp_path, alternate)
        return alternate
    return path
