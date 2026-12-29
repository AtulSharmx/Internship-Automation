import asyncio
import json

from apollo_tool.config import Settings
from apollo_tool.db import Database
from apollo_tool.runner import RunManager


def test_companies_already_in_the_ledger_are_never_picked_again(tmp_path):
    # The core promise: a company Apollo already handled is not searched or paid for twice.
    from apollo_tool.excel_input import read_input
    from apollo_tool.models import CompanyFacts, CompanyResult

    csv = tmp_path / "in.csv"
    csv.write_text(
        "company,website\nAcme,acme.io\nBeta,beta.io\nGamma,gamma.io\nDelta,delta.io\nNew,new.io\n"
        "Acme again,https://www.acme.io/about\n",
        encoding="utf-8",
    )
    settings = Settings(
        root=tmp_path,
        db_path=tmp_path / "a.db",
        imports_dir=tmp_path,
        uploads_dir=tmp_path,
        exports_dir=tmp_path / "out",
        logs_dir=tmp_path / "logs",
        company_delay_min=0,
        company_delay_max=0,
    )
    settings.ensure_dirs()
    db = Database(settings.db_path)
    db.save_result(
        CompanyResult(
            domain="acme.io",
            company_name="Acme",
            wellfound_company_id="",
            status="processed",
            email="a@acme.io",
            email_source="verified",
        ),
        "r1",
    )
    db.begin_attempt("beta.io", "Beta", "", "r1", 10)  # as in a run: the attempt row comes first
    db.mark_unknown("beta.io", "Beta", "", "clicked, no address", "r1")
    db.begin_attempt("gamma.io", "Gamma", "", "r1", 10)
    db.mark_no_candidate("delta.io", "Delta", "", "no founder", CompanyFacts(), [], "r1")
    manager = RunManager(settings, db)

    picked = [row.domain for row in manager._select_work(read_input(csv), limit=10)]
    assert picked == ["new.io"]


def _settings(tmp_path, **extra):
    settings = Settings(
        root=tmp_path,
        db_path=tmp_path / "a.db",
        imports_dir=tmp_path,
        uploads_dir=tmp_path,
        exports_dir=tmp_path / "out",
        logs_dir=tmp_path / "logs",
        company_delay_min=0,
        company_delay_max=0,
        **extra,
    )
    settings.ensure_dirs()
    return settings


def _api_manager(tmp_path, handler, companies=("Acme,acme.io",)):
    import httpx
    from apollo_tool.apollo_api import ApolloApi

    csv = tmp_path / "in.csv"
    csv.write_text("company,website\n" + "\n".join(companies) + "\n", encoding="utf-8")
    settings = _settings(tmp_path, api_key="test-key")
    manager = RunManager(settings, Database(tmp_path / "a.db"))
    manager.api = ApolloApi(settings, transport=httpx.MockTransport(handler), retry_wait_cap=0)

    async def run():
        await manager.start(csv, limit=len(companies), dry_run=False)
        await manager._task

    asyncio.run(run())
    return manager


def _apollo_api(status="verified"):
    import httpx

    calls = []

    def handler(request):
        path = request.url.path
        calls.append(path)
        if path.endswith("/people/match"):
            return httpx.Response(
                200,
                json={
                    "person": {
                        "name": "Asha Rao",
                        "title": "Founder",
                        "email": "asha.rao@acme.io",
                        "email_status": status,
                        "organization": {"estimated_num_employees": 6},
                    }
                },
            )
        people = [
            {
                "id": "p1",
                "first_name": "Asha",
                "last_name_obfuscated": "Ra***o",
                "title": "Founder",
                "has_email": True,
            },
            {
                "id": "p2",
                "first_name": "Ravi",
                "last_name_obfuscated": "Ku***r",
                "title": "Engineer",
                "has_email": True,
            },
        ]
        return httpx.Response(200, json={"people": people, "total_entries": 2})

    return handler, calls


def test_api_run_reveals_one_email_and_records_it(tmp_path):
    handler, calls = _apollo_api()
    manager = _api_manager(tmp_path, handler)
    assert manager.state.phase == "done"
    assert calls.count("/api/v1/people/match") == 1
    result = manager.db.result_for("acme.io", "")
    assert result.status == "processed" and result.email == "asha.rao@acme.io"
    assert manager.state.credits == 1


def test_api_run_does_not_charge_a_company_twice(tmp_path):
    handler, calls = _apollo_api()
    _api_manager(tmp_path, handler)
    calls.clear()
    _api_manager(tmp_path, handler)
    assert calls == []  # already in the ledger: no search, no credit


def test_api_email_that_is_not_verified_goes_to_review_and_the_run_goes_on(tmp_path):
    handler, _calls = _apollo_api(status="unverified")
    manager = _api_manager(tmp_path, handler, companies=("Acme,acme.io", "Beta,beta.io"))
    assert manager.db.result_for("acme.io", "").status == "unknown"
    assert manager.db.result_for("beta.io", "").status == "unknown"  # the second company was tried
    assert manager.state.phase == "done"


def test_bad_api_key_stops_the_run_with_a_plain_message(tmp_path):
    import httpx
    from apollo_tool.apollo_api import BAD_KEY_MESSAGE

    manager = _api_manager(
        tmp_path, lambda request: httpx.Response(401), companies=("Acme,acme.io", "Beta,beta.io")
    )
    assert manager.state.phase == "error"
    assert manager.state.last_error == BAD_KEY_MESSAGE
    assert manager.db.result_for("acme.io", "") is None
    assert manager.db.result_for("beta.io", "") is None


def test_run_without_a_key_is_refused_before_anything_starts(tmp_path):
    import pytest
    from apollo_tool.apollo_api import NO_KEY_MESSAGE, ApiAccessError

    csv = tmp_path / "in.csv"
    csv.write_text("company,website\nAcme,acme.io\n", encoding="utf-8")
    manager = RunManager(_settings(tmp_path), Database(tmp_path / "a.db"))
    with pytest.raises(ApiAccessError, match="API key"):
        asyncio.run(manager.start(csv, limit=1, dry_run=False))
    assert NO_KEY_MESSAGE.startswith("Add your Apollo API key")
    assert not manager.running


def test_the_run_writes_its_workbook_where_it_is_told(tmp_path):
    handler, _calls = _apollo_api()
    csv = tmp_path / "in.csv"
    csv.write_text("company,website\nAcme,acme.io\n", encoding="utf-8")
    settings = _settings(tmp_path, api_key="test-key")
    manager = RunManager(settings, Database(tmp_path / "a.db"))
    import httpx
    from apollo_tool.apollo_api import ApolloApi

    manager.api = ApolloApi(settings, transport=httpx.MockTransport(handler), retry_wait_cap=0)
    target = tmp_path / "inner" / "round1.xlsx"

    async def run():
        await manager.start(csv, limit=1, dry_run=False, output_path=target)
        await manager._task

    asyncio.run(run())
    assert target.exists()
    assert manager.state.output_path == str(target)


def _per_domain_api(with_people):
    """Companies in with_people have a founder with an email; the rest have nobody in Apollo."""
    import httpx

    matches = []

    def handler(request):
        body = json.loads(request.content)
        if request.url.path.endswith("/people/match"):
            matches.append(body["id"])
            domain = body["id"].split("@", 1)[1]
            return httpx.Response(
                200,
                json={
                    "person": {
                        "name": "Asha Rao",
                        "title": "Founder",
                        "email": f"asha@{domain}",
                        "email_status": "verified",
                    }
                },
            )
        domain = body["q_organization_domains_list"][0]
        people = []
        if domain in with_people:
            people = [
                {
                    "id": f"p@{domain}",
                    "first_name": "Asha",
                    "last_name_obfuscated": "Ra***o",
                    "title": "Founder",
                    "has_email": True,
                }
            ]
        return httpx.Response(200, json={"people": people, "total_entries": len(people)})

    return handler, matches


def _run_with_cap(tmp_path, handler, domains, cap):
    import httpx
    from apollo_tool.apollo_api import ApolloApi

    csv = tmp_path / "in.csv"
    csv.write_text("company,website\n" + "".join(f"{d},{d}\n" for d in domains), encoding="utf-8")
    settings = _settings(tmp_path, api_key="test-key")
    manager = RunManager(settings, Database(tmp_path / "a.db"))
    manager.api = ApolloApi(settings, transport=httpx.MockTransport(handler), retry_wait_cap=0)

    async def run():
        await manager.start(csv, limit=cap, dry_run=False)
        await manager._task

    asyncio.run(run())
    return manager


def test_companies_without_apollo_data_do_not_use_up_the_credit_limit(tmp_path):
    domains = ["a.io", "b.io", "c.io", "d.io"]
    handler, matches = _per_domain_api(with_people={"c.io", "d.io"})
    manager = _run_with_cap(tmp_path, handler, domains, cap=2)
    assert matches == ["p@c.io", "p@d.io"]  # a.io and b.io had nobody, so the run went on
    assert manager.state.credits == 2
    assert manager.state.phase == "done"


def test_run_stops_once_the_credit_limit_is_spent(tmp_path):
    domains = ["a.io", "b.io", "c.io"]
    handler, matches = _per_domain_api(with_people=set(domains))
    manager = _run_with_cap(tmp_path, handler, domains, cap=2)
    assert matches == ["p@a.io", "p@b.io"]
    assert manager.state.credits == 2
    assert manager.db.result_for("c.io", "") is None  # left for the next run


def _same_person_api(person_id_by_domain, email):
    """Every company's founder is found; the reveal always gives the same email."""
    import httpx

    matches = []

    def handler(request):
        body = json.loads(request.content)
        if request.url.path.endswith("/people/match"):
            matches.append(body["id"])
            person = {
                "name": "Asha Rao",
                "title": "Founder",
                "email": email,
                "email_status": "verified",
            }
            return httpx.Response(200, json={"person": person})
        person = {
            "id": person_id_by_domain[body["q_organization_domains_list"][0]],
            "first_name": "Asha",
            "last_name_obfuscated": "Ra***o",
            "title": "Founder",
            "has_email": True,
        }
        return httpx.Response(200, json={"people": [person], "total_entries": 1})

    return handler, matches


def test_a_founder_already_found_at_another_startup_costs_no_credit(tmp_path):
    handler, matches = _same_person_api({"acme.io": "p1", "acme-labs.io": "p1"}, "asha@acme.io")
    manager = _run_with_cap(tmp_path, handler, ["acme.io", "acme-labs.io"], cap=5)
    assert matches == ["p1"]  # the second startup was never paid for
    assert manager.state.credits == 1 and manager.state.verified == 1
    second = manager.db.result_for("acme-labs.io")
    assert second.status == "duplicate" and second.email == "" and second.credit_spent == 0


def test_an_email_already_found_at_another_startup_is_not_shown_again(tmp_path):
    # Apollo sometimes keeps one founder under two ids; only the paid reveal shows it.
    handler, matches = _same_person_api({"acme.io": "p1", "acme-labs.io": "p2"}, "Asha@acme.io")
    manager = _run_with_cap(tmp_path, handler, ["acme.io", "acme-labs.io"], cap=5)
    assert matches == ["p1", "p2"]
    assert manager.state.credits == 2 and manager.state.verified == 1
    second = manager.db.result_for("acme-labs.io")
    assert second.status == "duplicate" and second.email == "" and second.credit_spent == 1
    assert sorted(manager.db.handled_domains()) == ["acme-labs.io", "acme.io"]


def test_a_duplicate_is_not_looked_up_again_in_the_next_run(tmp_path):
    handler, matches = _same_person_api({"acme.io": "p1", "acme-labs.io": "p1"}, "asha@acme.io")
    _run_with_cap(tmp_path, handler, ["acme.io", "acme-labs.io"], cap=5)
    matches.clear()
    manager = _run_with_cap(tmp_path, handler, ["acme-labs.io"], cap=5)
    assert matches == [] and manager.state.credits == 0


def test_a_startup_looked_up_again_after_a_reset_gets_its_founder_back(tmp_path):
    # acme-labs.io only repeats acme.io's founder, so it must not block acme.io itself.
    handler, _ = _same_person_api({"acme.io": "p1", "acme-labs.io": "p2"}, "asha@acme.io")
    manager = _run_with_cap(tmp_path, handler, ["acme.io", "acme-labs.io"], cap=5)
    assert manager.db.reset_domain("acme.io")
    manager = _run_with_cap(tmp_path, handler, ["acme.io"], cap=5)
    again = manager.db.result_for("acme.io")
    assert (again.status, again.email) == ("processed", "asha@acme.io")
