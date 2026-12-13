"""TASK-009 (T-020) AC4: plans made while someone is signed in hold
nothing that says who; no back-office or admin page lists, searches or
opens a plan; and komy's planner page shows daily and monthly counts equal
to the known numbers of a scripted made-up run, and nothing else about any
plan. The stand-in answers everywhere. Made-up data only (CON-004).
"""
import re

import pytest
from django.conf import settings as django_settings
from django.contrib import admin
from django.test import Client

from apps.core import clock, policy
from apps.parties.models import Account
from apps.planner import plans, standin
from apps.planner.models import InvalidInputCount, OutcomeCount, Plan, PlanTimeBucket, Step2Count
from tests.planner_plan_fixtures import case_by_name
from tests.test_content_backoffice import komy_client
from tests.test_planner_concurrency import Holders
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

VALUES = case_by_name("fr002_example")
BAD_VALUES = {**VALUES, "layers": "-5"}
FIELDS = ("requested", "withheld", "not_made", "turned_away", "invalid", "table_errors", "step2")


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    _wipe()
    yield
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()
    InvalidInputCount.objects.all().delete()
    PlanTimeBucket.objects.all().delete()
    Step2Count.objects.all().delete()


def token_from(visitor):
    page = visitor.get("/planner/en/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def submit(visitor, values=VALUES):
    token = token_from(visitor)
    response = visitor.post("/planner/en/submit/", {**values, "form_token": token})
    return token, response


# ------------------------------------------------ plans hold no identity

def _stored_text(plan):
    """Every column of the row and the stored result, as text."""
    return " ".join(str(getattr(plan, field.attname)) for field in Plan._meta.fields)


def test_plans_made_from_signed_in_sessions_of_each_role_hold_no_identity(world):
    cases = {
        "komy": (komy_client(Client(), world.komy), Account.objects.get(id=world.komy.account_id)),
        "helper": (signed_in_client(Client(), world.helper, "helper"), Account.objects.get(party=world.helper)),
        "supplier": (signed_in_client(Client(), world.supplier1, "supplier"),
                     Account.objects.get(party=world.supplier1)),
        "pickup": (signed_in_client(Client(), world.agrovet1, "pickup"),
                   Account.objects.get(party=world.agrovet1)),
    }
    for role, (visitor, account) in cases.items():
        session_id = visitor.cookies[django_settings.SESSION_COOKIE_NAME].value
        identity = [str(account.id), account.phone, session_id]
        if account.party_id:
            identity.append(str(account.party_id))
        token, response = submit(visitor)
        assert response.status_code == 200 and not response.cookies, role
        with policy.system_scope("planner test: reading the row"):
            plan = Plan.objects.get(token_hash=plans.token_hash(token))
            stored = _stored_text(plan)
        assert plan.state == plan.STATE_PRELIMINARY, role
        for value in identity:
            assert value not in stored, (role, "identity value in the stored row")
            assert value not in response.content.decode(), (role, "identity value in the page")
        for column in ("account", "party", "phone", "role", "session"):
            assert not [f for f in Plan._meta.fields if column in f.name], (role, column)
        keys = set(plan.inputs) | set(plan.outputs)
        assert not {"account", "party", "phone", "role", "session", "session_key", "actor"} & keys
        assert not re.search(r"\b" + role + r"\b", stored, re.I), (role, "role word in the stored row")


# ------------------------------------------- no back-office or admin view

KOMY_PAGES = ["/komy/", "/komy/groups/", "/komy/parties/", "/komy/farmers/", "/komy/switches/",
              "/komy/refusals/", "/komy/orders/", "/komy/problems/", "/komy/call-tasks/", "/komy/tips/",
              "/komy/requests/", "/komy/support/", "/komy/holidays/", "/komy/report/", "/komy/outages/",
              "/komy/breaches/", "/komy/content/", "/komy/planner/", "/config-admin/", "/config-admin/planner/"]


def test_no_back_office_or_admin_page_lists_searches_or_opens_a_plan(world):
    visitor = Client()
    token, _ = submit(visitor)
    with policy.system_scope("planner test: reading the row"):
        plan = Plan.objects.get(token_hash=plans.token_hash(token))
        marks = [token, plan.token_hash, str(plan.id), plan.result.splitlines()[1][:30]]
    komy = komy_client(Client(), world.komy)
    assert not [m for m in admin.site._registry if m._meta.app_label == "planner"]
    searches = [f"{page}?q={token}&search={token}" for page in ("/komy/farmers/", "/komy/parties/", "/komy/requests/")]
    for page in KOMY_PAGES + searches + [f"/komy/planner/{plan.id}/", f"/config-admin/planner/plan/{plan.id}/change/"]:
        response = komy.get(page)
        body = response.content.decode(errors="replace") + str(response.headers.get("Location", ""))
        for mark in marks:
            assert mark not in body, (page, "plan data on a page")
        assert not re.search(r"/planner/(sw|en)/p/", body), page


def test_komys_page_is_refused_to_everyone_else(world, client):
    assert Client().get("/komy/planner/").status_code == 302  # no session: to sign in
    for role, party in (("helper", world.helper), ("supplier", world.supplier1), ("pickup", world.agrovet1)):
        response = signed_in_client(Client(), party, role).get("/komy/planner/")
        assert response.status_code in (302, 403), role
        assert "Farm planner use" not in response.content.decode(), role
    from tests.test_content_reader_cookies import komy_signed_in_client

    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.get("/komy/planner/")  # before the second factor
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"


# ---------------------------------------------------- komy's counts page

def parse(html):
    """{caption: {first cell: [the seven numbers]}} of komy's page."""
    main = re.search(r"<main>(.*?)</main>", html, re.S).group(1)
    result = {}
    for caption, table in re.findall(r"<h2>(.*?)</h2>\s*<div class=\"tablewrap\"><table>(.*?)</table>", main, re.S):
        rows = {}
        for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)[1:]:
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            rows[cells[0]] = [int(c) for c in cells[1:]]
        result[caption] = rows
    return result, main


def scripted_run():
    """Two days in two months, each outcome made by a real submit."""
    visitor = Client()
    clock.set(clock.eat(2026, 12, 30, 23, 50))  # still December in East Africa Time
    for _ in range(2):
        submit(visitor)
    submit(visitor, BAD_VALUES)
    clock.set(clock.eat(2027, 1, 11, 9, 0))
    for _ in range(3):
        submit(visitor)
    standin.behave("error")
    submit(visitor)  # not made
    standin.script("this reply has no layout")
    submit(visitor)  # withheld
    standin.reset()
    for _ in range(2):
        submit(visitor, BAD_VALUES)
    with Holders(4):
        for _ in range(2):
            submit(visitor)  # turned away: four are already running


EXPECTED = {
    "2026-12": [2, 0, 0, 0, 1, 0, 0],
    "2027-01": [5, 1, 1, 2, 2, 0, 0],
}
EXPECTED_DAYS = {
    "2027-01-11": [5, 1, 1, 2, 2, 0, 0],
    "2026-12-30": [2, 0, 0, 0, 1, 0, 0],
}


def test_komys_page_shows_daily_and_monthly_counts_equal_to_the_scripted_run(world):
    scripted_run()
    komy = komy_client(Client(), world.komy)
    response = komy.get("/komy/planner/")
    assert response.status_code == 200
    tables, main = parse(response.content.decode())
    assert tables["Each month (East Africa Time)"] == EXPECTED
    assert tables["Each day (East Africa Time)"] == EXPECTED_DAYS
    # nothing else about any plan: no link, address, token or plan text
    assert main.count("<a ") == 1 and 'href="/komy/"' in main  # the back link only
    assert "form_token" not in main and "/planner/" not in main
    with policy.system_scope("planner test: reading the row"):
        for plan in Plan.objects.all():
            assert str(plan.id) not in main and plan.token_hash not in main
            assert plan.result.splitlines()[1][:30] not in main
    assert "[house]" not in main and "histogram" not in main.lower()


def test_komys_page_with_no_counts_says_none(world):
    response = komy_client(Client(), world.komy).get("/komy/planner/")
    assert response.status_code == 200
    assert response.content.decode().count("None.") == 2  # both tables, no rows
