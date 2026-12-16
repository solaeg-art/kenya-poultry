"""TASK-039 (I-002 SLICE-011, FR-008, BR-006, VER-220): komy's planner page
shows the Claude month honestly (recorded cost, open holds and set-asides at
the rate now split into not yet confirmed and kept, the next release, late
confirmations, the rate), warns when the pot keeps pausing new plans or a
rate change leaves open amounts over the cap, and komy gets the monthly
summary on the 1st.

Made-up values only (CON-004): a cap of KES 100, most-costs of KES 4 (step
1) and KES 6 (step 2) at the made-up rate of KES 100 for one US dollar (the
shared fixture in tests/conftest.py), the stand-in's made-up cost of USD
0.03 (KES 3) for step 1. No network, no key.
"""
import datetime as dt
import html as htmllib
import re
from decimal import Decimal

import pytest
from django.core import mail
from django.db import connections
from django.test import Client

from apps.core import clock
from apps.core.models import Alert
from apps.planner import claude_money, jobs, standin, wording
from apps.planner.models import (
    ClaudeDay, ClaudeEntry, ClaudeEvent, ClaudeMonth, InvalidInputCount, OutcomeCount, Step2Count,
    TableErrorCount,
)
from tests.test_content_backoffice import komy_client
from tests.test_planner_counts import parse
from tests.test_planner_task036 import _plain, _wipe, paused, state, submit
from tests.test_planner_task037 import confirm, late, open_plan

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

JUN = dt.date(2027, 6, 1)
JUL = dt.date(2027, 7, 1)


@pytest.fixture(autouse=True)
def money_world(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_CLAUDE_STEP1_MOST_USD = "0.04"
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"
    standin.reset()
    standin.usage("0.03")
    _clean()
    yield
    standin.reset()
    _clean()


def _clean():
    _wipe()
    ClaudeEvent.objects.all().delete()
    ClaudeDay.objects.all().delete()
    for model in (OutcomeCount, InvalidInputCount, TableErrorCount, Step2Count):
        model.objects.all().delete()
    Alert.objects.all().delete()


def at(day, hour=10, minute=0, month=6):
    clock.set(clock.eat(2027, month, day, hour, minute))


def main_text(world, client=None):
    """komy's page as text: tags removed, line breaks kept. komy signs in
    afresh at the moved clock (a session does not outlive the days the
    fixture moves over)."""
    client = komy_client(Client(), world.komy)
    response = client.get("/komy/planner/")
    assert response.status_code == 200
    return htmllib.unescape(re.sub(r"<[^>]*>", "", response.content.decode()))


def num(value):
    return claude_money._num(value)


def eat_text(moment):
    return f"{moment.astimezone(clock.EAT):%Y-%m-%d %H:%M}"


def open_rows(kind=None):
    rows = ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN, usd__gt=0)
    return rows.filter(kind=kind) if kind else rows


# ------------------------------------------------------------------ AC1

def test_ac1_the_page_equals_the_ledger_at_each_chosen_moment_of_the_7_day_fixture(world):
    at(1, 10, 0)
    state(0, month=JUN)
    token_a, _ = submit()                       # recorded 3, set-aside 6, releases day 8 10:00
    at(1, 10, 30)
    token_b, _ = submit()                       # recorded 6, set-aside 6, releases day 8 10:30
    komy = komy_client(Client(), world.komy)

    text = main_text(world, komy)
    rate = Decimal(100)
    assert f"Claude cost recorded this month: KES {num(ClaudeMonth.objects.get(month=JUN).recorded_kes)}." in text
    assert "Claude cost recorded this month: KES 6." in text
    assert "Open holds and set-asides at the rate now: KES 12." in text
    assert "Held for requests in progress: 0, KES 0." in text
    assert "Not yet confirmed (released at their release time): 2, KES 12." in text
    for entry in open_rows(ClaudeEntry.SET_ASIDE):
        assert f"KES {num(entry.usd * rate)}, releases {eat_text(entry.release_at)}" in text
    assert "releases 2027-06-08 10:00" in text and "releases 2027-06-08 10:30" in text
    assert "Next release: 2027-06-08 10:00." in text
    assert "Kept (a Confirm was let through): 0, KES 0." in text
    assert "Exchange rate now: 100" in text

    # A's Confirm is withheld after costing 3: the set-aside is kept and gives back 3
    at(3, 9, 0)
    standin.script("[money_meaning]\nYou will make 5000 shillings.")
    confirm(token_a)
    standin.reset()
    standin.usage("0.03")
    text = main_text(world, komy)
    assert f"Claude cost recorded this month: KES {num(ClaudeMonth.objects.get(month=JUN).recorded_kes)}." in text
    assert "Claude cost recorded this month: KES 9." in text
    assert "Open holds and set-asides at the rate now: KES 9." in text
    assert "Not yet confirmed (released at their release time): 1, KES 6." in text
    assert "Kept (a Confirm was let through): 1, KES 3." in text
    assert "Next release: 2027-06-08 10:30." in text
    assert "releases 2027-06-08 10:00" not in text

    # after B's release time the hourly job releases it, 23.5 hours late
    at(9, 10, 0)
    jobs.sweep()
    text = main_text(world, komy)
    assert "Not yet confirmed (released at their release time): 0, KES 0." in text
    assert "Next release: nothing waiting." in text
    assert "1 by the hourly job" in text and "0 by the locked step" in text
    assert "Latest release came 84600 seconds after its time." in text

    # B confirms late and there is room: it passes
    at(9, 11, 0)
    assert not late(confirm(token_b))
    # C is made, released unconfirmed, and its late press finds no room: turned away
    token_c, _ = submit()
    at(17, 12, 0)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal(95))
    assert late(confirm(token_c))
    text = main_text(world, komy)
    day = ClaudeDay.objects.get(day=dt.date(2027, 6, 17))
    assert (day.late_turned_away, day.late_passed) == (1, 0)
    assert "Late confirmations this month: 1 passed, 1 turned away." in text
    assert ClaudeDay.objects.get(day=dt.date(2027, 6, 9)).late_passed == 1


def test_ac1_late_confirmations_cover_the_current_month_from_the_1st(world):
    at(1)
    state(0, month=JUN)
    token, _ = submit()
    at(9)
    assert not late(confirm(token))             # released unconfirmed, room: a new kept set-aside
    assert "Late confirmations this month: 1 passed, 0 turned away." in main_text(world)
    at(28, 9)                                   # still June: more than 7 days later, still counted
    assert "Late confirmations this month: 1 passed, 0 turned away." in main_text(world)
    at(1, 9, month=7)                           # a new month starts from nothing
    assert "Late confirmations this month: 0 passed, 0 turned away." in main_text(world)


def test_ac1_no_rate_set_shows_the_recorded_cost_and_says_open_amounts_need_a_rate(world):
    from apps.planner.models import ClaudeRate
    at(1)
    state(7, month=JUN)
    ClaudeRate.objects.all().delete()
    text = main_text(world)
    assert "Claude cost recorded this month: KES 7." in text
    assert "cannot be shown in KES until a rate is set" in text
    assert "No exchange rate is set yet" in text


def test_ac1_a_kept_set_aside_resting_at_zero_adds_nothing_and_is_not_counted(world):
    at(1)
    state(0, month=JUN)
    ClaudeEntry.objects.create(kind=ClaudeEntry.SET_ASIDE, usd=Decimal(0), release_at=None)
    text = main_text(world)
    assert "Kept (a Confirm was let through): 0, KES 0." in text
    assert "Open holds and set-asides at the rate now: KES 0." in text


# ------------------------------------------------------------------ AC2

def test_ac2_two_paused_days_show_no_warning_and_three_show_one(world):
    state(0, month=JUN)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal(98))
    at(10)
    _, html = submit()
    assert paused(html)
    at(11)
    assert paused(submit()[1])
    text = main_text(world)
    assert "Days in the last 7 on which a check found new plans paused: 2 (0 by set-asides, 2 by recorded cost)." in text
    assert "Warning: new plans were paused" not in text
    at(12)
    assert paused(submit()[1])
    text = main_text(world)
    assert "Days in the last 7 on which a check found new plans paused: 3 (0 by set-asides, 3 by recorded cost)." in text
    assert "Warning: new plans were paused on 3 of the last 7 days." in text


def test_ac2_a_pause_by_set_asides_is_told_from_one_by_recorded_cost_and_a_day_can_carry_both(world):
    at(10)
    state(0, aside_kes=95, month=JUN)           # recorded 0, room only for set-asides
    assert paused(submit()[1])
    day = ClaudeDay.objects.get(day=dt.date(2027, 6, 10))
    assert (day.paused_by_set_asides, day.paused_by_cost) == (True, False)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal(95))
    assert paused(submit()[1])
    day = ClaudeDay.objects.get(day=dt.date(2027, 6, 10))
    assert (day.paused_by_set_asides, day.paused_by_cost) == (True, True)
    text = main_text(world)
    assert "paused: 1 (1 by set-asides, 1 by recorded cost)." in text


def test_ac2_a_pause_older_than_the_last_7_days_is_not_counted(world):
    state(0, month=JUN)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal(98))
    at(3)
    assert paused(submit()[1])
    at(9)                                       # window is the 3rd to the 9th: still counted
    assert "paused: 1 (" in main_text(world)
    at(10)                                      # window is the 4th to the 10th: gone
    assert "paused: 0 (" in main_text(world)


def test_ac2_a_failure_to_record_the_pause_day_never_changes_the_answer_and_is_logged(monkeypatch, caplog):
    at(10)
    state(0, month=JUN)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal(98))

    def broken(*args, **kwargs):
        raise RuntimeError("the day row could not be written")

    monkeypatch.setattr(claude_money, "_day_row", broken)
    assert paused(submit()[1])
    assert ClaudeDay.objects.count() == 0
    assert "the pause day could not be recorded" in caplog.text


def test_ac2_an_ordinary_start_and_an_ordinary_confirm_write_no_day_row():
    at(1)
    state(0, month=JUN)
    token, html = submit()
    assert wording.text("plan_title", "en") in _plain(html)
    at(3)
    assert not late(confirm(token))
    assert ClaudeDay.objects.count() == 0


# ------------------------------------------------------------------ AC3

def test_ac3_a_rate_raise_that_leaves_open_amounts_over_the_cap_warns_and_lowering_it_clears_it(world):
    at(1)
    state(0, aside_kes=60, month=JUN)
    komy = komy_client(Client(), world.komy)
    warning = "Warning: at the rate now, the recorded cost plus the open amounts are over the cap"
    assert warning not in main_text(world, komy)
    claude_money.set_rate("200")                # 60 KES of open amounts become 120
    text = main_text(world, komy)
    assert warning in text and "Open holds and set-asides at the rate now: KES 120." in text
    claude_money.set_rate("100")
    text = main_text(world, komy)
    assert warning not in text and "Open holds and set-asides at the rate now: KES 60." in text


def test_ac3_exactly_at_the_cap_is_not_over_it(world):
    at(1)
    state(40, aside_kes=60, month=JUN)
    assert "Warning: at the rate now" not in main_text(world)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal("40.000001"))
    assert "Warning: at the rate now" in main_text(world)


# ------------------------------------------------------------------ AC4

def _counts_for_june():
    OutcomeCount.objects.create(day=dt.date(2027, 6, 4), requested=5, withheld=1, not_made=2, turned_away=3)
    OutcomeCount.objects.create(day=dt.date(2027, 6, 20), requested=7)
    InvalidInputCount.objects.create(day=dt.date(2027, 6, 4), count=4)
    TableErrorCount.objects.create(day=dt.date(2027, 6, 5), count=2)
    Step2Count.objects.create(day=dt.date(2027, 6, 6), count=6)
    OutcomeCount.objects.create(day=dt.date(2027, 5, 31), requested=99)
    OutcomeCount.objects.create(day=dt.date(2027, 7, 1), requested=88)


def summaries():
    return Alert.objects.filter(kind="planner_month")


def test_ac4_one_summary_on_the_1st_with_last_months_counts_and_cost_and_no_second_one():
    _counts_for_june()
    state(0, month=JUN)
    ClaudeMonth.objects.filter(month=JUN).update(recorded_kes=Decimal("41.5"))
    at(30, 23, 0)
    jobs.sweep()
    assert summaries().count() == 0                                       # not the 1st
    at(1, 0, 30, month=7)
    mail.outbox.clear()
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}                   # return unchanged
    assert summaries().count() == 1
    message = summaries().get().message
    assert message.startswith("Planner 2027-06: Check the Claude bill against your rate of 100.")
    assert "Claude cost recorded KES 41.5." in message
    assert ("Asked for 12, withheld 1, not made 2, turned away 3, refused 4, "
            "table errors 2, step 2 plans 6.") in message
    assert len(message) < 270                                             # whole, with the SMS prefix, in 300
    assert len([m for m in mail.outbox if "planner_month" in m.subject]) == 1
    at(1, 5, 0, month=7)
    jobs.sweep()
    at(2, 5, 0, month=7)
    jobs.sweep()
    assert summaries().count() == 1                                       # exactly one that month
    at(1, 0, 30, month=8)
    jobs.sweep()
    assert summaries().count() == 2                                       # the next month has its own


def test_ac4_a_missed_1st_is_not_caught_up_on_later_days():
    at(1, 0, 30, month=7)
    at(2, 8, 0, month=7)
    jobs.sweep()
    assert summaries().count() == 0


def test_ac4_the_summary_holds_no_input_text_token_reference_or_address(world):
    _counts_for_june()
    state(5, aside_kes=6, month=JUN)
    token, _ = submit()
    at(1, 0, 30, month=7)
    jobs.sweep()
    message = summaries().get().message
    sent = "\n".join(m.subject + m.body for m in mail.outbox if "planner_month" in m.subject)
    marks = [token, str(ClaudeEntry.objects.first().ref)]
    for mark in marks:
        assert mark not in message and mark not in sent
    assert not re.search(r"[0-9a-f]{32}|@|https?:|/planner", message)


def test_ac4_with_the_switch_off_the_job_still_sends_the_summary(settings):
    settings.PLANNER_PUBLIC = False
    state(0, month=JUN)
    at(1, 0, 30, month=7)
    jobs.sweep()
    assert summaries().count() == 1


# ------------------------------------------------------------------ AC5

def test_ac5_the_money_lines_list_and_open_no_plan_and_hold_no_reference_token_or_input(world):
    at(1)
    state(0, month=JUN)
    token, _ = submit()
    plan_ref = str(ClaudeEntry.objects.filter(kind=ClaudeEntry.SET_ASIDE).first().ref)
    komy = komy_client(Client(), world.komy)
    response = komy.get("/komy/planner/")
    html = response.content.decode()
    _, main = parse(html)
    assert main.count("<a ") == 1 and 'href="/komy/"' in main              # the back link only
    assert "form_token" not in main and "/planner/" not in main
    assert token not in html and plan_ref not in html
    assert not re.search(r"\b[0-9a-f]{32,}\b", main)
    assert "<script" not in main.lower()


def test_ac5_the_page_keeps_komys_role_and_second_factor(world):
    assert Client().get("/komy/planner/").status_code == 302
    from apps.parties.models import Account
    from tests.test_content_reader_cookies import komy_signed_in_client
    half = komy_signed_in_client(Client(), Account.objects.get(id=world.komy.account_id))
    response = half.get("/komy/planner/")
    assert response.status_code == 302 and response.headers["Location"] == "/komy/otp/"


def test_ac5_with_the_planner_switch_off_the_page_and_the_job_still_work(world, settings):
    settings.PLANNER_PUBLIC = False
    at(1)
    state(3, month=JUN)
    text = main_text(world)
    assert "Claude cost recorded this month: KES 3." in text
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}


def test_ac5_the_new_platform_table_holds_a_day_two_flags_and_two_numbers_only():
    with connections["default"].cursor() as cursor:
        cursor.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'planner_claudeday' ORDER BY ordinal_position")
        columns = cursor.fetchall()
    assert columns == [("day", "date"), ("paused_by_set_asides", "boolean"), ("paused_by_cost", "boolean"),
                       ("late_passed", "integer"), ("late_turned_away", "integer")]
    for name, _ in columns:
        assert not re.search(r"token|hash|plan|answer|address|text|phone|name|result|input|farmer|session|ref",
                             name), name
    with connections["planner"].cursor() as cursor:
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        assert not [n for (n,) in cursor.fetchall() if n.startswith("planner_claude")]


def test_ac5_the_release_figures_count_what_the_ledger_holds(world):
    at(1)
    state(0, month=JUN)
    submit()
    at(9, 10, 0)
    claude_money.release_due()
    ClaudeEvent.objects.create(entry_ref=ClaudeEntry.objects.first().ref, kind=ClaudeEvent.BY_LOCKED_STEP,
                               at=clock.now(), late_seconds=120)
    info = claude_money.report()
    assert info["released"][ClaudeEvent.BY_JOB] == 1 and info["released"][ClaudeEvent.BY_LOCKED_STEP] == 1
    assert info["latest_late_seconds"] == 86400          # released at 10:00 on the 8th, found at 10:00 on the 9th
    assert "Set-aside releases in the last 7 days: 1 by the locked step, 1 by the hourly job" in main_text(world)


def test_ac5_the_rate_form_and_the_two_count_tables_stay_on_the_page(world):
    text = main_text(world)
    assert "Set the exchange rate" in text and "Each month (East Africa Time)" in text
    assert "Each day (East Africa Time)" in text


def test_ac1_the_7_day_fixture_of_task037_replayed_move_for_move_with_the_page_at_chosen_moments(world):
    """TASK-037's 7-day fixture is the body of one kept test
    (`test_ac2_the_7_day_fixture_amounts_at_every_step`), not an importable
    fixture, and a kept file may not change; its moves are replayed here
    unchanged and the page is read at the moments named below."""
    state(70, month=JUN)
    at(2)
    tokens = {name: submit()[0] for name in "PQR"}
    text = main_text(world)
    assert "Claude cost recorded this month: KES 79." in text
    assert "Open holds and set-asides at the rate now: KES 18." in text
    assert "Not yet confirmed (released at their release time): 3, KES 18." in text
    assert "Next release: 2027-06-09 10:00." in text
    at(2, 11)
    assert paused(submit()[1])
    assert "on which a check found new plans paused: 1 (1 by set-asides, 0 by recorded cost)." in main_text(world)
    standin.usage("0.05")
    at(4)
    confirm(tokens["P"])
    at(5)
    open_plan(tokens["Q"])
    at(7)
    confirm(tokens["R"])
    text = main_text(world)
    assert "Claude cost recorded this month: KES 89." in text
    assert "Open holds and set-asides at the rate now: KES 6." in text
    assert "Not yet confirmed (released at their release time): 1, KES 6." in text
    assert "Kept (a Confirm was let through): 0, KES 0." in text
    at(8)
    open_plan(tokens["Q"])
    at(9, 11)
    jobs.sweep()                                # Q's KES 6 is released by 11:00 on 9 June
    text = main_text(world)
    assert "Open holds and set-asides at the rate now: KES 0." in text
    assert "Next release: nothing waiting." in text
    assert "1 by the hourly job" in text and "2 once step 2 was shown, 2 kept." in text
    assert "Latest release came 3600 seconds after its time." in text
    standin.usage("0.03")
    at(10)
    tokens["T"] = submit()[0]
    at(11)
    assert late(confirm(tokens["Q"]))           # check 104 fails: turned away
    assert "Late confirmations this month: 0 passed, 1 turned away." in main_text(world)
    standin.usage("0.05")
    at(12)
    confirm(tokens["T"])
    at(13)
    assert late(confirm(tokens["Q"]))           # check 103 fails: turned away again
    assert "Late confirmations this month: 0 passed, 2 turned away." in main_text(world)
    assert "Claude cost recorded this month: KES 97." in main_text(world)
    clock.set(clock.eat(2027, 7, 2, 10, 0))
    assert not late(confirm(tokens["Q"]))       # check 6 passes: a new kept set-aside
    text = main_text(world)
    assert "Claude cost recorded this month: KES 5." in text
    assert "Late confirmations this month: 1 passed, 0 turned away." in text


def test_ac5_the_latest_release_is_told_by_time_not_by_the_largest_delay(world):
    at(9, 12, 0)
    entry = ClaudeEntry.objects.create(kind=ClaudeEntry.SET_ASIDE, usd=Decimal("0.06"),
                                       release_at=None, state=ClaudeEntry.RELEASED)
    ClaudeEvent.objects.create(entry_ref=entry.ref, kind=ClaudeEvent.BY_JOB,
                               at=clock.eat(2027, 6, 8, 10, 0), late_seconds=5000)
    ClaudeEvent.objects.create(entry_ref=entry.ref, kind=ClaudeEvent.BY_LOCKED_STEP,
                               at=clock.eat(2027, 6, 9, 10, 0), late_seconds=10)
    assert claude_money.report()["latest_late_seconds"] == 10
    assert "Latest release came 10 seconds after its time." in main_text(world)


def test_ac4_a_failing_summary_never_stops_the_release_of_a_due_set_aside_that_hour(monkeypatch, caplog):
    at(20)
    state(0, month=JUN)
    submit()                                    # its set-aside is due on 27 June 10:00
    at(1, 0, 30, month=7)

    def broken(*args, **kwargs):
        raise RuntimeError("the alert could not be written")

    monkeypatch.setattr("apps.core.alerts.send", broken)
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN, kind=ClaudeEntry.SET_ASIDE).count() == 0
    assert ClaudeEvent.objects.filter(kind=ClaudeEvent.BY_JOB).count() == 1
    assert "the monthly summary could not be sent" in caplog.text
