import csv
import json
from datetime import datetime

from apollo_tool.excel_input import read_input
from apollo_tool.excel_output import EmailRow, rows_from_results, write_emails_sheet
from apollo_tool.models import CompanyResult, Person
from openpyxl import Workbook, load_workbook

HEADERS = [
    "company_name",
    "website",
    "domain",
    "team_size",
    "niche",
    "wellfound_profile_url",
    "date_scraped",
    "wellfound_company_id",
]

VERIFIED_HEADERS = [
    "Startup Name",
    "Official Website",
    "Employee Range",
    "Exact Member Count",
    "Wellfound Profile URL",
    "Website Verification Status",
    "Discovery Date",
    "Last Checked",
    "Source of Website Evidence",
    "Processing Status",
]


def make_input(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Companies"
    ws.append(HEADERS)
    ws.append(
        [
            "Linear",
            "https://linear.app",
            "linear.app",
            "",
            "",
            "https://wellfound.com/company/linear",
            datetime(2026, 10, 1),
            "111",
        ]
    )
    ws.append(
        [
            "Example Co",
            "example.com",
            "example.com",
            "11-50",
            "SaaS",
            "https://wellfound.com/company/example",
            datetime(2026, 10, 2),
            "222",
        ]
    )
    ws.append(
        [
            "Linear duplicate",
            "https://linear.app",
            "linear.app",
            "300",
            "Productivity",
            "https://wellfound.com/company/linear",
            datetime(2026, 10, 3),
            "111",
        ]
    )
    wb.save(path)


def test_read_input(tmp_path):
    path = tmp_path / "input.xlsx"
    make_input(path)
    wb = read_input(path)
    assert wb.sheet_name == "Companies"
    assert len(wb.rows) == 3
    assert wb.rows[0].domain == "linear.app"
    assert wb.rows[1].wellfound_company_id == "222"


def test_read_input_accepts_human_readable_headers(tmp_path):
    path = tmp_path / "input.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(
        [
            "Company Name",
            "Website",
            "Domain",
            "Team Size",
            "Niche",
            "Wellfound Profile URL",
            "Date Scraped",
            "Wellfound Company ID",
        ]
    )
    ws.append(
        [
            "Linear",
            "https://linear.app",
            "linear.app",
            "11-50",
            "SaaS",
            "https://wellfound.com/company/linear",
            datetime(2026, 10, 1),
            "111",
        ]
    )
    wb.save(path)

    source = read_input(path)
    assert source.headers[0] == "Company Name"
    assert source.rows[0].domain == "linear.app"
    assert source.rows[0].data["company_name"] == "Linear"
    assert source.rows[0].data["team_size"] == "11-50"
    assert source.rows[0].data["wellfound_company_id"] == "111"


def test_read_input_skips_cover_sheet_and_blank_column(tmp_path):
    path = tmp_path / "input.xlsx"
    wb = Workbook()
    cover = wb.active
    cover.title = "Read me"
    cover["A1"] = "Instructions"
    ws = wb.create_sheet("Data")
    # A blank spacer column between company_name and website must not shift values.
    ws["A1"] = "company_name"
    ws["C1"] = "website"
    ws["D1"] = "domain"
    ws["E1"] = "team_size"
    ws["F1"] = "niche"
    ws["G1"] = "wellfound_profile_url"
    ws["H1"] = "date_scraped"
    ws["I1"] = "wellfound_company_id"
    ws["A2"] = "Linear"
    ws["C2"] = "https://linear.app"
    ws["D2"] = "linear.app"
    ws["I2"] = "111"
    wb.save(path)

    source = read_input(path)
    assert source.sheet_name == "Data"
    assert source.headers[0:2] == ["company_name", "website"]
    assert source.rows[0].values[0:2] == ["Linear", "https://linear.app"]
    assert source.rows[0].domain == "linear.app"
    assert source.rows[0].data["wellfound_company_id"] == "111"


def make_verified_input(path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Verified"
    ws.append(VERIFIED_HEADERS)
    ws.append(
        [
            "African Minds",
            "http://africanminds.co.za",
            "1 employee",
            None,
            None,
            "verified",
            "2026-10-20T14:23:04+00:00",
            "2026-10-20T15:19:02+00:00",
            "dbpedia - HTTP 200",
            "verified",
        ]
    )
    ws.append(
        [
            "AIKOCorp",
            "https://aikocorp.ai",
            "1-10 Employees",
            None,
            "https://wellfound.com/company/aikocorp",
            "verified",
            "2026-10-20T18:13:52+00:00",
            "2026-10-21T03:50:22+00:00",
            "Wellfound company profile - HTTP 200",
            "verified",
        ]
    )
    wb.save(path)


def test_read_verified_export_xlsx(tmp_path):
    path = tmp_path / "verified.xlsx"
    make_verified_input(path)

    source = read_input(path)
    assert source.headers == VERIFIED_HEADERS
    assert len(source.rows) == 2
    assert source.rows[0].company_name == "African Minds"
    assert source.rows[0].domain == "africanminds.co.za"
    assert source.rows[0].data["team_size"] == "1 employee"
    assert source.rows[1].domain == "aikocorp.ai"
    assert source.rows[1].data["wellfound_profile_url"] == "https://wellfound.com/company/aikocorp"
    assert source.rows[1].wellfound_company_id == "aikocorp"


def test_read_verified_export_csv_and_json(tmp_path):
    csv_path = tmp_path / "verified.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(VERIFIED_HEADERS)
        writer.writerow(
            [
                "African Minds",
                "http://africanminds.co.za",
                "1 employee",
                "",
                "",
                "verified",
                "2026-10-20T14:23:04+00:00",
                "2026-10-20T15:19:02+00:00",
                "dbpedia - HTTP 200",
                "verified",
            ]
        )
    csv_source = read_input(csv_path)
    assert len(csv_source.rows) == 1
    assert csv_source.rows[0].domain == "africanminds.co.za"
    assert csv_source.headers == VERIFIED_HEADERS

    json_path = tmp_path / "verified.json"
    record = dict(
        zip(
            VERIFIED_HEADERS,
            [
                "AIKOCorp",
                "https://aikocorp.ai",
                "1-10 Employees",
                None,
                "https://wellfound.com/company/aikocorp",
                "verified",
                "2026-10-20T18:13:52+00:00",
                "2026-10-21T03:50:22+00:00",
                "Wellfound company profile - HTTP 200",
                "verified",
            ],
        )
    )
    json_path.write_text(json.dumps({"records": [record]}), encoding="utf-8")
    json_source = read_input(json_path)
    assert len(json_source.rows) == 1
    assert json_source.rows[0].domain == "aikocorp.ai"
    assert json_source.rows[0].wellfound_company_id == "aikocorp"
    assert json_source.headers == VERIFIED_HEADERS


def _verified(domain="acme.io", name="Acme", email="asha@acme.io", title="Founder & CEO"):
    return CompanyResult(
        domain=domain,
        company_name=name,
        wellfound_company_id="",
        status="processed",
        email=email,
        email_source="verified",
        revealed_name="Asha Rao",
        people=[
            Person(
                person_key="p1",
                name_raw="Asha Rao",
                full_name="Asha Rao",
                masked=False,
                title=title,
                email=email,
                source="verified",
            ),
            Person(
                person_key="p2",
                name_raw="Ravi K",
                full_name="Ravi K",
                masked=True,
                title="Engineer",
                email="ravi@acme.io",
                source="guessed",
            ),
        ],
    )


def test_sheet_has_only_the_five_columns(tmp_path):
    output = write_emails_sheet(
        tmp_path / "out.xlsx", [EmailRow("Acme", "acme.io", "Asha Rao", "CEO", "asha@acme.io")]
    )
    wb = load_workbook(output)
    assert wb.sheetnames == ["Emails"]
    rows = list(wb["Emails"].iter_rows(values_only=True))
    assert rows == [
        ("Startup", "Domain", "Name", "Role", "Email"),
        ("Acme", "acme.io", "Asha Rao", "CEO", "asha@acme.io"),
    ]


def test_rows_without_a_verified_email_are_left_out():
    no_candidate = CompanyResult(
        domain="beta.io", company_name="Beta", wellfound_company_id="", status="no_candidate"
    )
    review = CompanyResult(
        domain="gamma.io", company_name="Gamma", wellfound_company_id="", status="unknown"
    )
    rows = rows_from_results([_verified(), no_candidate, review])
    assert [row.domain for row in rows] == ["acme.io"]  # one row per startup, guesses left out


def test_role_comes_from_the_revealed_person():
    (row,) = rows_from_results([_verified(title="Co-founder")])
    assert row == EmailRow("Acme", "acme.io", "Asha Rao", "Co-founder", "asha@acme.io")


def test_an_empty_run_still_writes_the_headers(tmp_path):
    wb = load_workbook(write_emails_sheet(tmp_path / "out.xlsx", []))
    assert list(wb["Emails"].iter_rows(values_only=True)) == [
        ("Startup", "Domain", "Name", "Role", "Email")
    ]


def test_scraped_text_is_never_turned_into_a_formula(tmp_path):
    # A startup can name itself "=HYPERLINK(...)"; Excel must show that as text, not run it.
    evil = '=HYPERLINK("http://evil.example","Open")'
    output = write_emails_sheet(
        tmp_path / "out.xlsx", [EmailRow(evil, "acme.io", "+cmd", "-2+3", "a@acme.io")]
    )
    wb = load_workbook(output)
    cells = [cell for row in wb["Emails"].iter_rows() for cell in row]
    assert all(cell.data_type != "f" for cell in cells)
    assert evil in {cell.value for cell in cells}
