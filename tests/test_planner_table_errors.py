"""TASK-022 (T-041) AC1 to AC3 (VER-215, VER-022): a table gap or cases out
of order never show a half plan, each is one table-error count and one
alert, and komy's page shows counts only. AC4 and AC5 are the kept
tests/test_planner_link.py, run unchanged on new-shape plans. The seams are
test-only: a monkeypatched table folder (a real gap in a made-up copy of the
tables) and a monkeypatched case-order test; nothing in a setting, address,
header or form field switches either on. Made-up data only (CON-004).
"""
import html
import re
import shutil

import pytest
from django.core import mail
from django.test import Client

from apps.core import clock, policy
from apps.core.models import Alert
from apps.planner import fit_tables, money_count, money_lines as lines, standin, wording
from apps.planner.models import InvalidInputCount, OutcomeCount, Plan, TableErrorCount
from tests.planner_plan_fixtures import BASE
from tests.test_content_backoffice import komy_client
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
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
    TableErrorCount.objects.all().delete()


def _token(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _submit(lang, visitor=None):
    response = (visitor or Client()).post(
        f"/planner/{lang}/submit/", {**BASE, "form_token": _token(lang)})
    assert response.status_code == 200
    return response.content.decode()


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page)))


def _plans():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def _gap_tables(tmp_path, monkeypatch):
    """A made-up copy of the fit tables with one value taken out: layers'
    birds per square metre, which every layer plan needs."""
    folder = tmp_path / "gap"
    shutil.copytree(fit_tables.TABLE_DIR, folder)
    density = folder / "density.csv"
    kept = [line for line in density.read_text().splitlines() if not line.startswith("layers,birds_per_m2")]
    assert len(kept) == len(density.read_text().splitlines()) - 1
    density.write_text("\n".join(kept) + "\n")
    monkeypatch.setattr(fit_tables, "TABLE_DIR", folder)


def _force_out_of_order(monkeypatch):
    monkeypatch.setattr(money_count.MoneyPlan, "case_order_ok", lambda self: False)


def _alert_texts():
    return [a.message for a in Alert.objects.filter(kind="planner_table_error")]


# ---------------------------------------------------------------- AC1

@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_table_gap_gives_the_neutral_message_one_count_one_alert_no_plan_no_request(
        lang, tmp_path, monkeypatch):
    _gap_tables(tmp_path, monkeypatch)
    page = _plain(_submit(lang))
    assert wording.text("message_not_planned", lang) in page
    assert _plans() == 0
    assert standin.count() == 0
    assert [row.count for row in TableErrorCount.objects.all()] == [1]
    assert OutcomeCount.objects.count() == 0 and InvalidInputCount.objects.count() == 0
    alerts = _alert_texts()
    assert len(alerts) == 1 and "missing from a table" in alerts[0]
    assert len([m for m in mail.outbox if "planner_table_error" in m.subject]) == 1
    for value in (BASE["county"], BASE["length"], BASE["budget"], BASE["layers"]):
        assert value not in alerts[0] and value not in mail.outbox[-1].body
    assert re.findall(r"\d+", alerts[0]) == ["1"]  # counts only


def test_ac1_each_gap_is_its_own_count_and_alert(tmp_path, monkeypatch):
    _gap_tables(tmp_path, monkeypatch)
    for _ in range(2):
        _submit("en")
    assert [row.count for row in TableErrorCount.objects.all()] == [2]
    assert len(_alert_texts()) == 2


# ---------------------------------------------------------------- AC2

@pytest.mark.parametrize("lang", LANGS)
def test_ac2_cases_out_of_order_show_step_1_with_the_no_figure_line(lang, monkeypatch):
    plain_page = _plain(_submit(lang))
    assert not TableErrorCount.objects.exists()
    good_payback = None
    with policy.system_scope("planner test: reading the row"):
        good_plan = Plan.objects.get()
        good_payback = good_plan.outputs["payback"]
        good_first_year = next(r for r in good_plan.outputs["rows"] if r["key"] == "first_year")["lines"]
    assert good_payback["text"] != lines.NO_FIGURE
    _wipe()
    _force_out_of_order(monkeypatch)
    page = _plain(_submit(lang))
    with policy.system_scope("planner test: reading the row"):
        plan = Plan.objects.get()
        assert plan.state == plan.STATE_PRELIMINARY
        assert plan.outputs["payback"] == {"text": lines.NO_FIGURE, "setup_loss": None}
        rows = plan.outputs["rows"]
    # step 1 is shown, with the no-figure line where the payback line was
    assert wording.text("plan_title", lang) in page
    assert wording.text("no_figure", lang) in page
    assert good_payback["text"] not in page
    # no dip sentence and no setup-loss line beside it, in either language (the
    # count's own lines are English on both pages); the constants are the ones
    # the shipped payback line writes, shown not empty by a dipping summary
    dipping = lines.payback_line({"good": {"payback": None, "first_reach": 5},
                                  "typical": {"payback": None, "first_reach": 6},
                                  "bad": {"payback": None, "first_reach": 7}})
    assert lines.DIP_TAIL in dipping["text"] and dipping["setup_loss"]
    for text in (lines.DIP_TAIL, lines.SETUP_LOSS, lines.SETUP_LOSS_STRONG, dipping["text"],
                 dipping["setup_loss"]):
        assert text not in page, (lang, text)
    # the first-year case lines are the ones the count works out for each case
    first_year = next(r for r in rows if r["key"] == "first_year")
    assert first_year["lines"] == good_first_year
    for case, line in first_year["lines"].items():
        assert line is None or line in page, case
    # one count, one alert, counts only
    assert [row.count for row in TableErrorCount.objects.all()] == [1]
    alerts = _alert_texts()
    assert len(alerts) == 1 and "out of order" in alerts[0]
    assert re.findall(r"\d+", alerts[0]) == ["1"]
    assert plain_page != page


def test_ac2_a_repeated_submit_of_the_same_token_adds_no_second_count(monkeypatch):
    _force_out_of_order(monkeypatch)
    token = _token("en")
    for _ in range(2):
        Client().post("/planner/en/submit/", {**BASE, "form_token": token})
    assert [row.count for row in TableErrorCount.objects.all()] == [1]
    assert len(_alert_texts()) == 1


def test_ac2_an_order_failure_whose_payback_is_already_a_no_figure_is_still_one_count_one_alert(monkeypatch):
    """ADR-017 (10): the trigger is the case-order test failing, whatever the
    payback figure is. Here the payback figure is also marked no-figure."""
    real = money_count.MoneyPlan._figure

    def figure(self, name, values, ids):
        real(self, name, values, ids)
        if name == "payback":
            self.figures[name].no_figure = True

    monkeypatch.setattr(money_count.MoneyPlan, "_figure", figure)
    _force_out_of_order(monkeypatch)
    page = _plain(_submit("en"))
    assert wording.text("no_figure", "en") in page
    assert _plans() == 1
    assert [row.count for row in TableErrorCount.objects.all()] == [1]
    assert len(_alert_texts()) == 1


def test_a_plan_with_no_payback_in_any_case_is_in_order_so_no_count_and_no_alert(monkeypatch):
    monkeypatch.setattr(money_count, "reach_and_payback", lambda totals, setup: (None, None))
    page = _plain(_submit("en"))
    with policy.system_scope("planner test: reading the row"):
        plan = Plan.objects.get()
    assert plan.outputs["case_order_failed"] is False
    assert wording.text("plan_title", "en") in page
    assert not TableErrorCount.objects.exists() and not _alert_texts()


@pytest.mark.parametrize("broken", ["count", "alert"])
def test_a_failing_counter_or_alert_never_changes_the_farmers_answer(broken, tmp_path, monkeypatch):
    from apps.planner import tableerror

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(tableerror, "count_one" if broken == "count" else "alerts", boom
                        if broken == "count" else type("A", (), {"send": staticmethod(boom)}))
    _force_out_of_order(monkeypatch)
    assert wording.text("plan_title", "en") in _plain(_submit("en"))
    assert _plans() == 1
    monkeypatch.undo()
    _gap_tables(tmp_path, monkeypatch)
    monkeypatch.setattr(tableerror, "count_one" if broken == "count" else "alerts", boom
                        if broken == "count" else type("A", (), {"send": staticmethod(boom)}))
    assert wording.text("message_not_planned", "en") in _plain(_submit("en"))


def test_a_good_plan_has_no_table_error_and_no_alert():
    _submit("en")
    assert not TableErrorCount.objects.exists() and not _alert_texts()


def test_the_seams_are_not_reachable_from_any_request(settings):
    """Nothing the visitor sends, and no setting, turns a seam on: the
    count's case-order test is the shipped one."""
    token = _token("en")
    response = Client().post(
        "/planner/en/submit/", {**BASE, "form_token": token, "case_order_ok": "0",
                                "force_gap": "1", "table_error": "1"},
        HTTP_X_FORCE_GAP="1")
    assert response.status_code == 200
    assert not TableErrorCount.objects.exists()


# ---------------------------------------------------------------- AC3

def _counts_page(komy):
    response = komy.get("/komy/planner/")
    assert response.status_code == 200
    main = re.search(r"<main>(.*?)</main>", response.content.decode(), re.S).group(1)
    headers = re.findall(r"<th[^>]*>(.*?)</th>", main, re.S)
    return main, headers


def test_ac3_komys_page_shows_the_table_error_counts_by_day_and_month_and_nothing_more(world, tmp_path, monkeypatch):
    clock.set(clock.eat(2026, 12, 30, 23, 50))
    _force_out_of_order(monkeypatch)
    _submit("en")
    monkeypatch.undo()
    _gap_tables(tmp_path, monkeypatch)
    _submit("sw")
    clock.set(clock.eat(2027, 1, 11, 9, 0))
    _submit("en")
    komy = komy_client(Client(), world.komy)
    main, headers = _counts_page(komy)
    assert "Table errors" in headers
    assert not [h for h in headers if "limits" in h.lower() or "disagree" in h.lower()]
    days = dict(re.findall(r"<tr>\s*<td>(\d{4}-\d\d-\d\d)</td>(?:\s*<td>\d+</td>){5}\s*<td>(\d+)</td>", main))
    months = dict(re.findall(r"<tr>\s*<td>(\d{4}-\d\d)</td>(?:\s*<td>\d+</td>){5}\s*<td>(\d+)</td>", main))
    assert days == {"2026-12-30": "2", "2027-01-11": "1"}
    assert months == {"2026-12": "2", "2027-01": "1"}
    assert main.count("<a ") == 1 and 'href="/komy/"' in main
    assert "/planner/" not in main and "form_token" not in main
    with policy.system_scope("planner test: reading the row"):
        for plan in Plan.objects.all():
            assert str(plan.id) not in main and plan.token_hash not in main


def test_ac3_other_roles_and_a_session_without_the_second_factor_are_refused(world):
    TableErrorCount.objects.create(day=clock.today_eat(), count=3)
    for role, party in (("helper", world.helper), ("supplier", world.supplier1), ("pickup", world.agrovet1)):
        response = signed_in_client(Client(), party, role).get("/komy/planner/")
        assert response.status_code in (302, 403), role
        assert "Table errors" not in response.content.decode(), role
    assert Client().get("/komy/planner/").status_code == 302
    from apps.parties.models import Account
    from tests.test_content_reader_cookies import komy_signed_in_client

    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.get("/komy/planner/")
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"
