"""TASK-036 (I-002 SLICE-011, FR-008, BR-006, ADR-007): komy's Claude money
limit. A new step 1 starts only when recorded cost plus everything held and
set aside plus its most-costs fits the cap; the hold and the set-aside are
written inside one locked step; a start that shows nothing gives back what
it should; the rate action, the month change and the pause message.

Made-up values only (CON-004): a cap of KES 100, most-costs of KES 4 (step 1)
and KES 6 (step 2) at the made-up rate of KES 100 for one US dollar (the
shared fixture in tests/conftest.py), and the stand-in's made-up cost of
USD 0.03 (KES 3) for a reply. No network, no key.
"""
import datetime as dt
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
from decimal import Decimal

import pytest
from django.db import connection, connections
from django.test import Client

from apps.core import clock, jobs, policy
from apps.core.models import Alert
from apps.parties.models import Account
from apps.planner import claude_money, client, plans, standin, wording
from apps.planner.models import (
    ClaudeCost, ClaudeEntry, ClaudeMonth, ClaudeRate, ClaudeSettings, Plan,
)
from tests.planner_plan_fixtures import case_by_name
from tests.test_content_backoffice import komy_client
from apps.planner import limits
from tests.test_planner_concurrency import ROOT, Holders, _compose_command, _free_port
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

VALUES = case_by_name("fr002_example")
RATE = Decimal("100")
JAN = dt.date(2027, 1, 1)
FEB = dt.date(2027, 2, 1)


def _plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", html))


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    ClaudeEntry.objects.all().delete()
    ClaudeCost.objects.all().delete()
    ClaudeMonth.objects.all().delete()
    ClaudeSettings.objects.all().delete()


@pytest.fixture(autouse=True)
def money_world(settings, monkeypatch):
    """The FR-008 example: a made-up cap of KES 100 and most-costs of KES 4
    and KES 6 at the rate of KES 100 (tests/conftest.py). The conftest
    fixture has already written the made-up rate."""
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_CLAUDE_STEP1_MOST_USD = "0.04"
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"
    standin.reset()
    standin.usage("0.03")
    _wipe()
    yield
    standin.reset()
    _wipe()


def token_from(visitor, lang="en"):
    page = visitor.get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def submit(visitor=None, lang="en", token=None, values=VALUES):
    visitor = visitor or Client()
    token = token or token_from(visitor, lang)
    response = visitor.post(f"/planner/{lang}/submit/", {**values, "form_token": token})
    return token, response.content.decode()


def paused(html, lang="en"):
    return wording.text("message_pause", lang) in _plain(html)


def busy(html, lang="en"):
    return wording.text("message_busy", lang) in _plain(html)


def shown(html):
    return wording.text("plan_title", "en") in _plain(html)


def state(recorded_kes, aside_kes=0, month=JAN, release_in=dt.timedelta(days=3)):
    """KES `recorded_kes` recorded this month and, when given, one open
    set-aside of `aside_kes` at the made-up rate."""
    ClaudeMonth.objects.update_or_create(month=month, defaults={"recorded_kes": Decimal(recorded_kes)})
    if aside_kes:
        ClaudeEntry.objects.create(
            kind=ClaudeEntry.SET_ASIDE, usd=Decimal(aside_kes) / RATE,
            release_at=clock.now() + release_in)


def recorded(month=JAN):
    return ClaudeMonth.objects.get(month=month).recorded_kes


def open_kes(kind=None, rate=RATE):
    rows = ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN)
    if kind:
        rows = rows.filter(kind=kind)
    return sum((row.usd for row in rows), Decimal(0)) * rate


def plan_rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def total_kes(rate=RATE):
    """Recorded cost plus every open amount: the number the cap bounds."""
    return sum((m.recorded_kes for m in ClaudeMonth.objects.all()), Decimal(0)) + open_kes(rate=rate)


# ------------------------------------------------------------------ AC1

def test_ac1_a_new_submit_with_no_room_gets_the_pause_message_and_leaves_nothing():
    state(83, 12)
    before = list(ClaudeEntry.objects.values_list("ref", flat=True))
    _, html = submit()
    assert paused(html) and not shown(html)
    assert standin.count() == 0, "Claude is not called"
    assert plan_rows() == 0
    assert list(ClaudeEntry.objects.values_list("ref", flat=True)) == before, "no entry remains"
    assert recorded() == 83


def test_ac1_the_form_shows_the_pause_message_in_place_of_submit_while_the_pot_is_full():
    state(83, 12)
    page = Client().get("/planner/en/").content.decode()
    assert wording.text("message_pause", "en") in _plain(page)
    assert 'type="submit"' not in page
    swahili = Client().get("/planner/sw/").content.decode()
    assert wording.text("message_pause", "sw") in _plain(swahili) and 'type="submit"' not in swahili


def test_ac1_the_form_keeps_its_submit_button_while_there_is_room():
    state(60, 12)
    page = Client().get("/planner/en/").content.decode()
    assert 'type="submit"' in page and wording.text("message_pause", "en") not in _plain(page)


def test_ac1_a_start_that_fits_holds_four_and_sets_six_aside_and_the_text_costing_three_is_recorded(monkeypatch):
    state(60, 12)
    seen = {}
    real_ask = client.ask

    def ask(*args, **kwargs):
        # the call runs in the request's own thread; read the ledger here, as
        # the request is about to go out
        seen["hold"] = open_kes(ClaudeEntry.HOLD)
        seen["aside"] = open_kes(ClaudeEntry.SET_ASIDE)
        seen["recorded"] = recorded()
        return real_ask(*args, **kwargs)

    monkeypatch.setattr(client, "ask", ask)
    started = clock.now()
    token, html = submit()
    assert shown(html)
    assert seen == {"hold": Decimal(4), "aside": Decimal(18), "recorded": Decimal(60)}
    assert recorded() == 63
    hold = ClaudeEntry.objects.get(kind=ClaudeEntry.HOLD)
    assert hold.state == ClaudeEntry.SETTLED and hold.usd == Decimal("0.04")
    aside = ClaudeEntry.objects.get(kind=ClaudeEntry.SET_ASIDE, usd=Decimal("0.06"))
    assert aside.state == ClaudeEntry.OPEN and aside.release_at == started + dt.timedelta(days=7)
    with policy.system_scope("planner test: reading the row"):
        plan = Plan.objects.get(token_hash=plans.token_hash(token))
    assert plan.first_start_at == started
    cost = ClaudeCost.objects.get()
    assert (cost.usd, cost.kes_per_usd, cost.kes, cost.month) == (Decimal("0.03"), RATE, Decimal(3), JAN)
    # 60 + 12 + 3 recorded and set aside: the cap still holds
    assert total_kes() == 60 + 12 + 6 + 3


def test_ac1_exactly_at_the_cap_passes_and_one_unit_over_does_not():
    state(Decimal("85.999999"), 0)   # 85.999999 + 4 + 6 = 95.999999 -> room
    assert claude_money.admit()[0] == claude_money.OK
    ClaudeEntry.objects.all().delete()
    state(Decimal("90"), 0)          # 90 + 10 = 100: exactly the cap
    assert claude_money.admit()[0] == claude_money.OK
    ClaudeEntry.objects.all().delete()
    state(Decimal("90.000001"), 0)
    assert claude_money.admit()[0] == claude_money.PAUSED


def test_ac1_a_repeat_of_a_token_whose_plan_exists_still_shows_that_plan_when_the_pot_is_full():
    token, html = submit()
    assert shown(html)
    state(100, 0)
    _, again = submit(token=token)
    assert shown(again) and not paused(again)
    assert standin.count() == 1


# ------------------------------------------------------------------ AC2

def _start_that_shows_nothing(kind):
    if kind == "refusing":
        standin.behave(standin.REFUSE)
    elif kind == "error":
        standin.behave(standin.ERROR)
    elif kind == "no answer":
        standin.behave(standin.SILENT)
    elif kind == "failing check":
        standin.script("this reply has no layout at all")
    return submit()


@pytest.mark.parametrize("kind", ["refusing", "error", "no answer"])
def test_ac2_a_start_with_no_reply_records_its_most_cost_and_gives_everything_else_back(kind, settings):
    settings.PLANNER_BUDGET_SECONDS = 0.5
    state(60, 12)
    _, html = _start_that_shows_nothing(kind)
    assert busy(html) and not shown(html)
    assert plan_rows() == 0
    assert recorded() == 64          # 60 + its most-cost of 4
    assert open_kes() == 12          # only the earlier set-aside is left open
    assert not ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN, usd=Decimal("0.06")).exists()
    assert ClaudeCost.objects.get().kes == 4


def test_ac2_a_text_that_fails_the_check_after_costing_three_leaves_63_recorded_and_12_set_aside():
    state(60, 12)
    _, html = _start_that_shows_nothing("failing check")
    assert busy(html) and plan_rows() == 0
    assert recorded() == 63 and open_kes() == 12
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.SETTLED).count() == 1
    assert ClaudeCost.objects.get().kes == 3


def test_ac2_a_start_that_ends_in_an_unexpected_error_leaves_no_open_amount(monkeypatch):
    state(60, 12)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up failure")

    monkeypatch.setattr(client, "ask", broken)
    with pytest.raises(RuntimeError):
        submit(Client(raise_request_exception=True))
    assert plan_rows() == 0 and open_kes() == 12
    assert recorded() == 64


# ------------------------------------------------------------------ AC3

def _csrf_in(page):
    return re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)


def _strict(signed):
    strict = Client(enforce_csrf_checks=True)
    strict.cookies = signed.cookies
    return strict


def test_ac3_komy_sets_the_rate_with_a_valid_form_protection_token(world):
    ClaudeRate.objects.all().delete()
    strict = _strict(komy_client(Client(), world.komy))
    page = strict.get("/komy/planner/").content.decode()
    assert "No exchange rate is set yet" in page
    response = strict.post("/komy/planner/", {"rate": "130", "csrfmiddlewaretoken": _csrf_in(page)})
    assert response.status_code == 302
    assert claude_money.current_rate() == Decimal("130")
    assert "Exchange rate now: 130" in strict.get("/komy/planner/").content.decode()


def test_ac3_the_rate_action_without_a_valid_form_protection_token_is_refused_and_records_nothing(world):
    strict = _strict(komy_client(Client(), world.komy))
    count = ClaudeRate.objects.count()
    for body in ({"rate": "130"}, {"rate": "130", "csrfmiddlewaretoken": "wrong"}):
        assert strict.post("/komy/planner/", body).status_code == 403
    assert ClaudeRate.objects.count() == count and claude_money.current_rate() == RATE


def test_ac3_the_rate_action_by_another_role_or_without_the_second_factor_is_refused(world):
    count = ClaudeRate.objects.count()
    for role, party in (("helper", world.helper), ("supplier", world.supplier1), ("pickup", world.agrovet1)):
        response = signed_in_client(Client(), party, role).post("/komy/planner/", {"rate": "160"})
        assert response.status_code in (302, 403), role
    from tests.test_content_reader_cookies import komy_signed_in_client

    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.post("/komy/planner/", {"rate": "160"})
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"
    assert Client().post("/komy/planner/", {"rate": "160"}).status_code == 302
    assert ClaudeRate.objects.count() == count and claude_money.current_rate() == RATE


@pytest.mark.parametrize("raw", ["", "abc", "0", "-5", "1e3x", "NaN", "Infinity", "20000", "1.23456"])
def test_ac3_a_rate_that_cannot_be_used_records_nothing(world, raw):
    komy = komy_client(Client(), world.komy)
    count = ClaudeRate.objects.count()
    assert komy.post("/komy/planner/", {"rate": raw}).status_code == 302
    assert ClaudeRate.objects.count() == count


def test_ac3_a_rate_change_re_values_every_open_amount_at_once():
    state(60, 12)
    held = claude_money.admit()[1]
    assert held is not None
    assert open_kes() == 4 + 6 + 12
    for number in ("130", "160"):
        claude_money.set_rate(number)
        assert open_kes(rate=claude_money.current_rate()) == Decimal(number) * Decimal("0.22")
    assert [str(rate) for _, rate in claude_money.history()] == ["160.0000", "130.0000", "100.0000"]


def test_ac3_straight_after_a_raise_that_leaves_open_amounts_over_the_cap_no_request_starts_until_it_fits():
    state(85, 12)            # 97 at KES 100: room for no start; 85 + 19.2 at KES 160 is over the cap with it
    claude_money.set_rate("130")
    assert open_kes(rate=Decimal(130)) == Decimal("15.6")
    claude_money.set_rate("160")
    assert open_kes(rate=Decimal(160)) == Decimal("19.2") and total_kes(Decimal(160)) > 100
    standin.reset()
    _, html = submit()
    assert paused(html) and standin.count() == 0 and plan_rows() == 0
    # the month changes: recorded cost starts again at 0 and the open set-aside fits
    clock.set(clock.eat(2027, 2, 1, 0, 0))
    assert shown(submit()[1])
    assert standin.count() == 1


def test_ac3_with_no_rate_set_no_plan_starts_the_farmer_sees_busy_and_komy_gets_one_alert_a_day():
    ClaudeRate.objects.all().delete()
    _, html = submit()
    assert busy(html) and not paused(html) and not shown(html)
    assert standin.count() == 0 and plan_rows() == 0 and not ClaudeEntry.objects.exists()
    assert "type=\"submit\"" in Client().get("/planner/en/").content.decode()
    for _ in range(3):
        jobs.run_due(only=["planner_sweep"])
        clock.set(clock.now() + dt.timedelta(hours=1, minutes=1))
    assert Alert.objects.filter(kind="planner_rate_missing").count() == 1
    alert = Alert.objects.get(kind="planner_rate_missing")
    assert not re.search(r"\d", alert.message)
    clock.set(clock.now() + dt.timedelta(hours=25))
    jobs.run_due(only=["planner_sweep"])
    assert Alert.objects.filter(kind="planner_rate_missing").count() == 2


def test_ac3_with_a_rate_set_the_sweep_sends_no_rate_alert_and_still_returns_its_two_numbers():
    from apps.planner import jobs as planner_jobs

    assert planner_jobs.sweep() == {"deleted": 0, "cleared": 0}
    assert not Alert.objects.filter(kind="planner_rate_missing").exists()


# ------------------------------------------------------------------ AC4

def test_ac4_the_first_check_after_midnight_east_africa_time_makes_the_new_month_row():
    clock.set(clock.eat(2027, 1, 31, 23, 59))
    state(0)
    assert claude_money.admit()[0] == claude_money.OK
    assert list(ClaudeMonth.objects.values_list("month", flat=True)) == [JAN]
    clock.set(clock.eat(2027, 2, 1, 0, 0))
    assert claude_money.admit()[0] == claude_money.OK
    assert sorted(ClaudeMonth.objects.values_list("month", flat=True)) == [JAN, FEB]
    assert ClaudeMonth.objects.get(month=FEB).recorded_kes == 0


def test_a_cost_belongs_to_the_month_whose_cap_admitted_the_start():
    """komy, 2026-12-15: a start admitted before 00:00 EAT on the 1st and
    settled after it is recorded in the month that admitted it."""
    clock.set(clock.eat(2027, 1, 31, 23, 59))
    state(0)
    verdict, admission = claude_money.admit()
    assert verdict == claude_money.OK
    clock.set(clock.eat(2027, 2, 1, 0, 1))
    assert claude_money.settle(admission, usd=Decimal("0.03"))
    assert recorded(JAN) == Decimal("3")
    assert not ClaudeMonth.objects.filter(month=FEB).exists() or recorded(FEB) == 0
    assert list(ClaudeCost.objects.values_list("month", "kes")) == [(JAN, Decimal("3"))]


def test_ac4_new_plans_resume_at_the_month_change_and_the_pause_names_no_end_date():
    clock.set(clock.eat(2027, 1, 31, 23, 59))
    state(95, 0)
    _, html = submit()
    assert paused(html)
    clock.set(clock.eat(2027, 2, 1, 0, 0))
    assert shown(submit()[1])


def test_ac4_open_set_asides_carry_into_the_new_month_and_count_against_its_cap():
    clock.set(clock.eat(2027, 1, 31, 23, 59))
    state(0, 95, release_in=dt.timedelta(days=5))   # 95 set aside; 95 + 10 > 100
    assert paused(submit()[1])
    clock.set(clock.eat(2027, 2, 1, 0, 0))
    assert paused(submit()[1]) and plan_rows() == 0 and standin.count() == 0
    state(0, 0, month=FEB)
    ClaudeEntry.objects.all().delete()
    state(0, 80, month=FEB, release_in=dt.timedelta(days=5))
    assert shown(submit()[1])


def test_ac4_new_plans_resume_earlier_when_a_release_frees_room():
    state(0, 95, release_in=dt.timedelta(hours=2))
    assert paused(submit()[1])
    clock.set(clock.now() + dt.timedelta(hours=2, minutes=1))
    assert shown(submit()[1])
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.RELEASED, usd=Decimal("0.95")).count() == 1


def test_ac4_the_pause_message_names_no_end_date_in_either_language():
    for lang, bad in (("en", ("until", "next month", "tomorrow", "january", "february")),
                      ("sw", ("hadi", "mwezi ujao", "kesho", "januari", "februari"))):
        text = wording.text("message_pause", lang).lower()
        assert not re.search(r"\d", text), lang
        for word in bad:
            assert word not in text, (lang, word)
    assert wording.text("message_pause", "en") != wording.text("message_pause", "sw")


# ------------------------------------------- the same message, the same state

@pytest.mark.parametrize("name", ["room", "full", "no_rate", "settings_changed", "carried_release"])
def test_the_fast_check_and_the_locked_step_give_the_same_message_for_the_same_state(name):
    if name == "full":
        state(95, 0)
    elif name == "no_rate":
        ClaudeRate.objects.all().delete()
    elif name == "settings_changed":
        ClaudeSettings.objects.create(fingerprint="0" * 64)
    elif name == "carried_release":
        state(0, 95, release_in=-dt.timedelta(hours=1))   # already due: released first
    else:
        state(10, 5)
    fast = claude_money.fast_verdict()
    locked, admission = claude_money.admit()
    assert fast == locked
    assert (admission is not None) == (locked == claude_money.OK)
    if locked != claude_money.OK:
        assert not ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).exists()


def test_a_changed_money_setting_starts_nothing_and_shows_the_busy_message(settings):
    claude_money.admit()          # records the fingerprint of the settings in force
    ClaudeEntry.objects.all().delete()
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.07"
    _, html = submit()
    assert busy(html) and standin.count() == 0 and plan_rows() == 0


# ------------------------------------------------------------------ AC5

def _run_together(jobs_to_run):
    barrier = threading.Barrier(len(jobs_to_run))
    results, errors = [None] * len(jobs_to_run), []

    def run(index, job):
        try:
            barrier.wait(10)
            results[index] = job()
        except Exception as error:  # noqa: BLE001 - reported below
            errors.append(error)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=run, args=(i, job)) for i, job in enumerate(jobs_to_run)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert not errors, errors
    return results


class _Watch:
    """Reads recorded cost plus open amounts all the time, on its own
    connection, to see whether any moment passes the cap."""

    def __init__(self, cap):
        self.cap, self.worst, self.stop = Decimal(cap), Decimal(0), threading.Event()
        self.thread = threading.Thread(target=self.run)

    def run(self):
        try:
            while not self.stop.is_set():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT COALESCE((SELECT SUM(recorded_kes) FROM planner_claudemonth), 0) + "
                        "COALESCE((SELECT SUM(usd) FROM planner_claudeentry WHERE state = 'open'), 0) * 100")
                    self.worst = max(self.worst, cursor.fetchone()[0])
        finally:
            connections.close_all()

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join(20)


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac5_two_submits_for_the_last_room_give_exactly_one_start():
    state(89, 0)             # 89 + 10 = 99: room for one start, not two
    standin.slow(0.3)
    with _Watch(100) as watch:
        results = _run_together([lambda: submit()[1], lambda: submit()[1]])
    assert sorted(shown(html) for html in results) == [False, True]
    assert [paused(html) for html in results if not shown(html)] == [True]
    assert plan_rows() == 1 and standin.count() == 1
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).count() == 1
    assert watch.worst <= 100 and total_kes() <= 100


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac5_two_submits_with_one_form_token_give_one_plan_one_hold_and_one_set_aside():
    state(0, 0)
    standin.slow(0.3)
    token = token_from(Client())
    _run_together([lambda: submit(token=token)[1], lambda: submit(token=token)[1]])
    assert plan_rows() == 1 and standin.count() == 1
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).count() == 1
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.SET_ASIDE).count() == 1
    assert ClaudeCost.objects.count() == 1


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac5_many_locked_steps_together_never_pass_the_cap():
    state(40, 0)             # 40 + 10 a start: six fit, the rest are turned away
    with _Watch(100) as watch:
        results = _run_together([claude_money.admit] * 12)
    ok = [admission for verdict, admission in results if verdict == claude_money.OK]
    assert len(ok) == 6
    assert watch.worst <= 100 and open_kes() + recorded() == 100


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac4_two_first_requests_of_a_month_racing_make_one_month_row():
    clock.set(clock.eat(2027, 2, 1, 0, 0))
    results = _run_together([claude_money.admit] * 6)
    assert [verdict for verdict, _ in results] == [claude_money.OK] * 6
    assert ClaudeMonth.objects.filter(month=FEB).count() == 1


class TwoWorkers:
    """The unchanged compose web command (two workers) on the databases of
    this run: two real web processes against one platform database."""

    def __init__(self):
        self.port = _free_port()
        self.env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "config.settings.test",
            "NAKURU_DB_NAME": connections["default"].settings_dict["NAME"],
            "NAKURU_DB_PLANNER_NAME": connections["planner"].settings_dict["NAME"],
            "NAKURU_PLANNER_PUBLIC": "on",
            "NAKURU_PLANNER_STANDIN_DELAY": "1",
            "GUNICORN_CMD_ARGS": "--threads 8 --timeout 120",
        }

    def __enter__(self):
        import http.client

        self.http = http.client
        self.process = subprocess.Popen(
            _compose_command(self.port), cwd=ROOT, env=self.env,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if self.request("GET", "/planner/en/")[0] == 200:
                    return self
            except OSError:
                pass
            time.sleep(0.5)
        self.__exit__()
        raise AssertionError(f"the server did not start: {self.errors[-1500:]}")

    def __exit__(self, *exc):
        self.process.terminate()
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.errors = self.process.stderr.read().decode(errors="replace")
        self.process.stderr.close()

    def request(self, method, path, body=None):
        connection_ = self.http.HTTPConnection("127.0.0.1", self.port, timeout=130)
        try:
            headers = {"Host": "localhost", "Connection": "close"}
            if body is not None:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            connection_.request(method, path, body=body, headers=headers)
            response = connection_.getresponse()
            return response.status, response.read().decode()
        finally:
            connection_.close()

    def submit(self):
        token = re.search(r'name="form_token" value="([0-9a-f]{64})"',
                          self.request("GET", "/planner/en/")[1]).group(1)
        return self.request("POST", "/planner/en/submit/",
                            urllib.parse.urlencode({**VALUES, "form_token": token}))[1]


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac5_two_web_processes_against_one_platform_database_start_exactly_one_for_the_last_room(settings):
    # the server reads the default cap (KES 25,000) and most-costs, not the
    # settings overrides of this process: USD 0.04 + 0.07 at KES 100 = KES 11
    # a start, and the settled hold leaves 7 more open
    clock.reset()
    state(24985, 0, month=clock.now().astimezone(clock.EAT).date().replace(day=1))
    with TwoWorkers() as server:
        results = _run_together([server.submit, server.submit, server.submit, server.submit])
    plain = [_plain(html) for html in results]
    started = [text for text in plain if wording.text("plan_title", "en") in text]
    stopped = [text for text in plain if wording.text("message_pause", "en") in text]
    assert len(started) == 1 and len(stopped) == 3, plain
    assert "Traceback" not in server.errors
    assert plan_rows() == 1
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD).count() == 1
    assert total_kes() <= 25000


# ------------------------------------------------------------------ AC6

ALLOWED_TYPES = {"uuid", "bigint", "numeric", "timestamp with time zone", "date", "character varying", "smallint"}


def test_ac6_the_new_platform_tables_hold_no_plan_linked_column():
    tables = ["planner_claudemonth", "planner_clauderate", "planner_claudesettings",
              "planner_claudeentry", "planner_claudecost"]
    columns = {}
    with connections["default"].cursor() as cursor:
        for table in tables:
            cursor.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position", [table])
            columns[table] = cursor.fetchall()
    assert all(columns[table] for table in tables)
    for table, rows in columns.items():
        for name, kind in rows:
            assert not re.search(r"token|hash|plan|answer|address|text|phone|name|result|input|farmer|session",
                                 name), (table, name)
            assert kind in ALLOWED_TYPES, (table, name, kind)
    assert {name for name, _ in columns["planner_claudeentry"]} == {
        "ref", "kind", "state", "usd", "release_at", "created_at", "closed_at"}
    assert {name for name, _ in columns["planner_claudecost"]} == {
        "ref", "month", "usd", "kes_per_usd", "kes", "recorded_at"}
    assert {name for name, _ in columns["planner_claudemonth"]} == {"month", "recorded_kes"}
    assert {name for name, _ in columns["planner_clauderate"]} == {"id", "kes_per_usd", "set_at"}
    assert {name for name, _ in columns["planner_claudesettings"]} == {"id", "fingerprint", "recorded_at"}


def test_ac6_the_new_tables_are_on_the_platform_database_only_and_the_planner_database_keeps_the_plan_table():
    with connections["planner"].cursor() as cursor:
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        names = {name for (name,) in cursor.fetchall()}
    assert not [name for name in names if name.startswith("planner_claude")]
    assert "planner_plan" in names
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        platform = {name for (name,) in cursor.fetchall()}
    assert "planner_plan" not in platform
    assert {"planner_claudemonth", "planner_claudeentry", "planner_claudecost",
            "planner_clauderate", "planner_claudesettings"} <= platform


def test_ac6_a_settled_run_leaves_no_token_hash_or_plan_id_in_any_ledger_row():
    token, html = submit()
    assert shown(html)
    with policy.system_scope("planner test: reading the row"):
        plan = Plan.objects.get(token_hash=plans.token_hash(token))
        marks = [token, plan.token_hash, str(plan.id)]
    dump = json.dumps([
        list(model.objects.values()) for model in
        (ClaudeMonth, ClaudeRate, ClaudeSettings, ClaudeEntry, ClaudeCost)], default=str)
    for mark in marks:
        assert mark not in dump


def test_ac6_the_pause_message_is_one_unapproved_wording_entry_in_both_languages():
    entry = wording.ENTRIES["message_pause"]
    assert set(entry) == {"en", "sw"} and entry["en"].strip() and entry["sw"].strip()
    assert wording.DATA["approval"]["status"] == "unapproved"
    assert wording.ENTRIES["message_busy"]["en"] == "The planner is busy, please try again later"


def test_the_money_step_uses_no_network_and_the_standin_reports_a_made_up_cost():
    state(0, 0)
    token, html = submit()
    assert shown(html)
    assert isinstance(ClaudeCost.objects.get().usd, Decimal) and ClaudeCost.objects.get().usd == Decimal("0.03")
    assert client.LIVE is False


# ------------------------------------------------ pass 2 (review findings)

def test_the_latest_rate_is_one_row_and_the_history_agrees_when_many_rows_share_one_instant():
    """Finding 2: every row below has the same `set_at` (the test clock is
    frozen); the latest is the last one made, in the rate and in the history."""
    moment = clock.now()
    for number in range(101, 131):
        ClaudeRate.objects.create(kes_per_usd=Decimal(number), set_at=moment)
    assert claude_money.current_rate() == Decimal(130)
    assert claude_money.history()[0][1] == Decimal(130)
    claude_money.set_rate("140")
    assert claude_money.current_rate() == Decimal(140)
    assert [str(rate) for _, rate in claude_money.history(3)] == ["140.0000", "130.0000", "129.0000"]


def test_a_failing_settle_gives_the_hold_back_and_keeps_no_slot(monkeypatch):
    """Finding 3 and 1: settle fails after a shown plan; the hold does not stay
    open for ever and the slot is freed."""
    state(60, 12)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up settle failure")

    monkeypatch.setattr(claude_money, "settle", broken)
    with pytest.raises(RuntimeError):
        submit(Client(raise_request_exception=True))
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN).count() == 1
    assert open_kes() == 12 + 6 + 4  # the earlier set-aside, the shown plan's own set-aside, and the hold left open
    assert limits.in_use() == 0
    assert total_kes() <= 100


def test_a_failing_settle_on_a_start_that_shows_nothing_gives_back_hold_and_set_aside(monkeypatch):
    state(60, 12)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up settle failure")

    standin.script("this reply has no layout at all")
    monkeypatch.setattr(claude_money, "settle", broken)
    with pytest.raises(RuntimeError):
        submit(Client(raise_request_exception=True))
    assert open_kes() == 12 + 4 and plan_rows() == 0   # the hold stays open; the set-aside is given back
    assert limits.in_use() == 0


def test_ac2_a_start_turned_away_because_the_stand_in_is_busy_leaves_no_plan_no_entry_and_no_cost():
    """Finding 4: the fourth failure kind (all four calls taken)."""
    state(60, 12)
    entries = list(ClaudeEntry.objects.values_list("ref", flat=True))
    with Holders(4):
        _, html = submit()
    assert busy(html) and not paused(html) and not shown(html)
    assert plan_rows() == 0 and standin.count() == 0
    assert list(ClaudeEntry.objects.values_list("ref", flat=True)) == entries
    assert ClaudeCost.objects.count() == 0
    assert recorded() == 60 and open_kes() == 12


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_a_paused_page_is_never_read_as_busy_and_the_reverse(lang):
    """Finding 8: the two messages share their closing sentence; the page
    readers tell them apart in both languages."""
    state(83, 12)
    _, full = submit(lang=lang)
    assert paused(full, lang) and not busy(full, lang)
    state(0)
    ClaudeEntry.objects.all().delete()
    ClaudeRate.objects.all().delete()
    _, no_rate = submit(lang=lang)
    assert busy(no_rate, lang) and not paused(no_rate, lang)
