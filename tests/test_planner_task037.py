"""TASK-037 (I-002 SLICE-011, FR-008, BR-006, ADR-007): the Confirm side of
komy's Claude money limit. The first Confirm let through keeps the plan's
set-aside and step 2 draws on it, a set-aside not kept is released at its
release time (inside the next locked step or by the hourly job), a late
confirmer is checked for room at each press, and the plan row's copy of the
kept time is written after the platform commit.

Made-up values only (CON-004): a cap of KES 100, most-costs of KES 4 (step
1) and KES 6 (step 2) at the made-up rate of KES 100 for one US dollar (the
shared fixture in tests/conftest.py); the stand-in's made-up cost of USD 0.03
(KES 3) for step 1 and USD 0.05 (KES 5) for step 2 in the 7-day fixture. No
network, no key.
"""
import datetime as dt
import re
import threading
from decimal import Decimal

import pytest
from django.db import connections
from django.test import Client

from apps.core import clock, policy
from apps.planner import claude_money, jobs, plans, standin, wording
from apps.planner.models import ClaudeCost, ClaudeEntry, ClaudeEvent, ClaudeMonth, ClaudeRate, Plan
from tests.test_planner_task036 import (
    VALUES, _Watch, _plain, _run_together, _wipe, open_kes, plan_rows, recorded, state, submit,
    token_from,
)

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
    _wipe()
    ClaudeEvent.objects.all().delete()
    yield
    standin.reset()
    _wipe()
    ClaudeEvent.objects.all().delete()


# ---------------------------------------------------------------- helpers

def confirm(token, lang="en", visitor=None):
    response = (visitor or Client()).post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def open_plan(token, lang="en"):
    response = Client().post(f"/planner/{lang}/open/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def row(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.get(token_hash=plans.token_hash(token))


def exists(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.filter(token_hash=plans.token_hash(token)).exists()


def aside(token):
    return ClaudeEntry.objects.get(ref=row(token).set_aside_ref)


def late(html, lang="en"):
    return wording.text("message_late", lang) in _plain(html)


def is_step2(token):
    return row(token).state == Plan.STATE_STEP2


def kes(entry):
    return entry.usd * 100


def month_total(month=JUN):
    """Recorded cost of the month plus every open amount: the number the cap bounds."""
    return recorded(month) + open_kes()


def events(kind=None):
    rows = ClaudeEvent.objects.all()
    return rows.filter(kind=kind) if kind else rows


def sweep_done():
    return jobs.sweep()


def at(day, hour=10, minute=0, month=6):
    clock.set(clock.eat(2027, month, day, hour, minute))


# ------------------------------------------------------------------ AC1

def test_ac1_the_first_confirm_keeps_the_set_aside_and_step_2_draws_on_it_while_new_plans_are_paused():
    state(0)
    token, html = submit()
    first = aside(token)
    assert first.release_at == clock.now() + dt.timedelta(days=7) and kes(first) == 6
    assert row(token).kept_at is None
    ClaudeMonth.objects.update_or_create(month=clock.now().date().replace(day=1),
                                         defaults={"recorded_kes": Decimal(90)})
    _, paused_html = submit()
    assert wording.text("message_pause", "en") in _plain(paused_html)       # new plans are paused
    clock.advance(days=3)
    page = confirm(token)
    assert is_step2(token) and not late(page)
    # nothing beyond the set-aside and the actual cost (KES 3) was taken
    month = clock.now().date().replace(day=1)
    assert recorded(month) == 90 + 3
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).count() == 0
    done = ClaudeEntry.objects.get(ref=first.ref)
    assert done.state == ClaudeEntry.RELEASED and done.release_at is None
    kept = events(ClaudeEvent.KEPT).get(entry_ref=first.ref)
    assert kept.at == clock.now() and row(token).kept_at == kept.at
    assert events(ClaudeEvent.BY_SHOWN).filter(entry_ref=first.ref).count() == 1


def test_ac1_a_failed_attempt_keeps_the_set_aside_kept_and_gives_back_what_it_drew_beyond_its_cost():
    state(0)
    token, _ = submit()
    entry = aside(token)
    clock.advance(days=6)
    standin.script("[money_meaning]\nYou will make 5000 shillings.")       # a reply the check withholds
    page = confirm(token)
    assert not is_step2(token) and row(token).state == Plan.STATE_PRELIMINARY and not late(page)
    kept = ClaudeEntry.objects.get(ref=entry.ref)
    assert kept.state == ClaudeEntry.OPEN and kept.release_at is None   # kept past day 7
    assert kes(kept) == 3 and row(token).kept_at is not None            # 6 drawn, 3 spent, 3 given back
    assert recorded(clock.now().date().replace(day=1)) == 3 + 3
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN).count() == 0
    clock.advance(days=3)
    sweep_done()
    assert ClaudeEntry.objects.get(ref=entry.ref).state == ClaudeEntry.OPEN    # the job never takes a kept one
    standin.reset()
    standin.usage("0.03")
    assert not late(confirm(token)) and is_step2(token)                  # the shortfall (KES 3) fits
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).count() == 0
    assert recorded(clock.now().date().replace(day=1)) == 3 + 3 + 3


def test_ac1_a_settle_that_fails_never_lowers_what_the_pot_counts(monkeypatch):
    state(0)
    token, _ = submit()
    month = clock.now().date().replace(day=1)
    before = recorded(month) + open_kes()                      # 3 recorded + 6 set aside
    clock.advance(days=2)

    def broken(*args, **kwargs):
        raise RuntimeError("the settle could not be written")

    monkeypatch.setattr(claude_money, "settle_step2", broken)
    with pytest.raises(RuntimeError):
        confirm(token)
    monkeypatch.undo()
    after = recorded(month) + open_kes()
    assert after >= before and after <= 100
    holds = ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN)
    assert holds.count() == 1 and kes(holds.get()) == 6        # the hold stays open: still counted
    assert kes(aside(token)) == 6 and aside(token).release_at is None   # restored to its pre-draw amount
    assert row(token).state == Plan.STATE_STEP2             # step 2 was written; only the money record failed


def test_ac1_a_repeat_failure_credits_the_set_aside_only_with_what_it_gave():
    state(0)
    token, _ = submit()
    month = clock.now().date().replace(day=1)
    standin.script("[money_meaning]\nYou will make 5000 shillings.")
    confirm(token)                                           # cost 3: the set-aside is back to 3 of 6
    assert kes(aside(token)) == 3
    standin.reset()
    standin.usage("0.04")
    standin.script("[money_meaning]\nYou will make 5000 shillings.")
    confirm(token)                                           # set-aside 3 gave 3, free room 3, cost 4
    assert kes(aside(token)) == 0                            # not 2: the free-room part is not credited to it
    assert recorded(month) == 3 + 3 + 4 and open_kes() == 0
    assert row(token).state == Plan.STATE_PRELIMINARY


def test_ac4_a_late_press_writes_its_new_kept_set_aside_at_the_step_2_most_cost_before_the_draw():
    state(0)
    token, _ = submit()
    clock.advance(days=8)
    standin.script("[money_meaning]\nYou will make 5000 shillings.")
    confirm(token)                                           # withheld, cost 3
    new = aside(token)
    assert new.release_at is None and kes(new) == 3          # 6 written, 6 drawn, 3 given back
    assert row(token).state == Plan.STATE_PRELIMINARY


def test_ac1_another_attempt_starts_only_when_its_check_passes():
    state(0)
    token, _ = submit()
    standin.behave("error")
    confirm(token)                                           # a request went out and failed: its most-cost counts
    assert row(token).state == Plan.STATE_PRELIMINARY
    month = clock.now().date().replace(day=1)
    assert recorded(month) == 3 + 6 and kes(aside(token)) == 0
    ClaudeMonth.objects.filter(month=month).update(recorded_kes=Decimal(95))
    asked = standin.count()
    page = confirm(token)
    assert late(page) and standin.count() == asked           # no room for the shortfall: no request
    assert aside(token).release_at is None and row(token).state == Plan.STATE_PRELIMINARY
    ClaudeMonth.objects.filter(month=month).update(recorded_kes=Decimal(40))
    standin.reset()
    standin.usage("0.03")
    assert not late(confirm(token)) and is_step2(token)


def test_ac1_delete_now_releases_the_set_aside_at_once_and_so_does_the_30_day_deletion():
    state(0)
    token, _ = submit()
    entry = aside(token)
    assert plans.delete_now(row(token))
    assert ClaudeEntry.objects.get(ref=entry.ref).state == ClaudeEntry.RELEASED
    assert events(ClaudeEvent.BY_DELETE).filter(entry_ref=entry.ref).count() == 1
    token2, _ = submit()
    entry2 = aside(token2)
    standin.behave("error")
    confirm(token2)                                          # kept, step 1 again
    assert ClaudeEntry.objects.get(ref=entry2.ref).release_at is None
    clock.advance(days=31)
    assert plans.delete_expired() == 1
    assert not exists(token2)
    assert ClaudeEntry.objects.get(ref=entry2.ref).state == ClaudeEntry.RELEASED


def test_ac1_a_cost_belongs_to_the_month_of_the_confirm_press_that_admitted_it():
    state(0, month=JUN)
    clock.set(clock.eat(2027, 6, 30, 23, 59))
    token, _ = submit()
    clock.set(clock.eat(2027, 6, 30, 23, 59, 30))
    verdict, admission = claude_money.confirm_admit(row(token).set_aside_ref)
    assert verdict == claude_money.OK
    clock.set(clock.eat(2027, 7, 1, 0, 1))                    # it ends after 00:00 on the 1st
    assert claude_money.settle_step2(admission, Decimal("0.05"), shown=True)
    assert recorded(JUN) == 3 + 5
    assert not ClaudeMonth.objects.filter(month=JUL, recorded_kes__gt=0).exists()
    assert not claude_money.settle_step2(admission, Decimal("0.05"), shown=True)   # a second call changes nothing
    assert recorded(JUN) == 3 + 5


# ------------------------------------------------------------------ AC2

def test_ac2_the_7_day_fixture_amounts_at_every_step():
    state(70, month=JUN)
    at(2)
    tokens = {name: submit()[0] for name in "PQR"}
    assert recorded(JUN) == 79 and open_kes() == 18 and month_total() == 97
    at(2, 11)
    _, html = submit()
    assert wording.text("message_pause", "en") in _plain(html) and month_total() == 97     # check 107
    standin.usage("0.05")
    at(4)
    confirm(tokens["P"])
    assert is_step2(tokens["P"]) and recorded(JUN) == 84 and open_kes() == 12
    at(5)
    open_plan(tokens["Q"])
    at(7)
    confirm(tokens["R"])
    assert is_step2(tokens["R"]) and recorded(JUN) == 89 and open_kes() == 6
    at(8)
    open_plan(tokens["Q"])
    at(9, 11)
    sweep_done()                                                       # Q's KES 6 is released by 11:00 on 9 June
    assert open_kes() == 0 and month_total() == 89
    standin.usage("0.03")
    at(10)
    tokens["T"] = submit()[0]                                          # check 99 passes
    assert recorded(JUN) == 92 and open_kes() == 6
    asked = standin.count()
    at(11)
    page = confirm(tokens["Q"])                                        # check 104 fails
    assert late(page) and standin.count() == asked
    q = row(tokens["Q"])
    assert q.state == Plan.STATE_PRELIMINARY and exists(tokens["Q"])
    assert recorded(JUN) == 92 and open_kes() == 6 and month_total() <= 100
    standin.usage("0.05")
    at(12)
    confirm(tokens["T"])
    assert is_step2(tokens["T"]) and recorded(JUN) == 97 and open_kes() == 0
    at(13)
    assert late(confirm(tokens["Q"])) and recorded(JUN) == 97 and open_kes() == 0      # check 103 fails
    clock.set(clock.eat(2027, 7, 2, 10, 0))
    assert not late(confirm(tokens["Q"])) and is_step2(tokens["Q"])                    # check 6 passes
    assert recorded(JUN) == 97 and recorded(JUL) == 5 and open_kes() == 0


# ------------------------------------------------------------------ AC3

def test_ac3_a_release_time_belongs_to_the_entry_not_the_plans_state():
    state(0)
    start = clock.now()
    tokens = [submit()[0] for _ in range(3)]
    release = start + dt.timedelta(days=7)
    for day in (5, 6):
        clock.set(start + dt.timedelta(days=day))
        open_plan(tokens[0])
    ClaudeRate.objects.all().delete()                                  # a Confirm refused by the locked step
    clock.set(start + dt.timedelta(days=6))
    page = confirm(tokens[1])
    assert wording.text("message_busy", "en") in _plain(page)
    ClaudeRate.objects.create(kes_per_usd=100)
    assert aside(tokens[1]).release_at == release                       # nothing moved it
    standin.behave("error")
    confirm(tokens[2])                                                 # let through on day 6, step 2 fails: kept
    standin.reset()
    standin.usage("0.03")
    assert aside(tokens[2]).release_at is None
    clock.set(release + dt.timedelta(minutes=30))
    sweep_done()                                                       # the job: no later than an hour after
    assert aside(tokens[0]).state == ClaudeEntry.RELEASED and aside(tokens[1]).state == ClaudeEntry.RELEASED
    assert aside(tokens[2]).state == ClaudeEntry.OPEN                  # kept past day 7
    assert events(ClaudeEvent.BY_JOB).count() == 2
    assert all(0 <= fact.late_seconds <= 3600 for fact in events(ClaudeEvent.BY_JOB))


def test_ac3_a_new_start_just_after_the_release_time_finds_the_due_set_asides_released_with_the_job_stopped():
    state(0)
    start = clock.now()
    tokens = [submit()[0] for _ in range(2)]
    clock.set(start + dt.timedelta(days=7, minutes=1))
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN, release_at__lte=clock.now()).count() == 2
    submit()
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN, release_at__lte=clock.now()).count() == 0
    assert aside(tokens[0]).state == ClaudeEntry.RELEASED
    assert events(ClaudeEvent.BY_LOCKED_STEP).count() == 2
    assert all(fact.late_seconds == 60 for fact in events(ClaudeEvent.BY_LOCKED_STEP))


def test_ac3_the_sweep_return_and_run_record_keep_exactly_the_two_numbers():
    state(0)
    submit()
    clock.advance(days=8)
    done = sweep_done()
    assert set(done) == {"deleted", "cleared"}
    assert open_kes() == 0


# ------------------------------------------------------------------ AC4

def test_ac4_on_day_8_with_room_a_confirm_writes_a_new_kept_set_aside_and_step_2_is_made():
    state(0)
    token, _ = submit()
    old = aside(token)
    clock.advance(days=8)
    assert not late(confirm(token)) and is_step2(token)
    new = ClaudeEntry.objects.get(ref=row(token).set_aside_ref)
    assert new.ref != old.ref and new.release_at is None
    assert ClaudeEntry.objects.get(ref=old.ref).state == ClaudeEntry.RELEASED
    assert events(ClaudeEvent.KEPT).filter(entry_ref=new.ref).count() == 1
    assert row(token).kept_at is not None


def test_ac4_without_room_a_late_confirm_writes_nothing_makes_no_request_and_a_later_press_passes():
    state(0)
    token, _ = submit()
    clock.advance(days=8)
    month = clock.now().date().replace(day=1)
    ClaudeMonth.objects.update_or_create(month=month, defaults={"recorded_kes": Decimal(95)})
    asked, entries, costs = standin.count(), ClaudeEntry.objects.count(), ClaudeCost.objects.count()
    before = (events(ClaudeEvent.KEPT).count(), recorded(month), row(token).last_visit)
    page = confirm(token)
    assert late(page) and "Confirm" in page
    assert row(token).state == Plan.STATE_PRELIMINARY and row(token).set_aside_ref is not None
    assert (standin.count(), ClaudeEntry.objects.count(), ClaudeCost.objects.count()) == (asked, entries, costs)
    assert (events(ClaudeEvent.KEPT).count(), recorded(month), row(token).last_visit) == before
    clock.advance(days=2)
    ClaudeMonth.objects.filter(month=month).update(recorded_kes=Decimal(40))
    assert not late(confirm(token)) and is_step2(token)


def test_ac4_a_plan_with_no_ledger_entry_is_checked_the_same_way_at_its_press():
    state(0)
    token, _ = submit()
    ClaudeEntry.objects.all().delete()
    with policy.system_scope("planner test: a plan made before the ledger"):
        Plan.objects.filter(pk=row(token).pk).update(set_aside_ref=None, first_start_at=None)
    assert not late(confirm(token)) and is_step2(token)
    token2, _ = submit()
    ClaudeEntry.objects.all().delete()
    with policy.system_scope("planner test: a plan made before the ledger"):
        Plan.objects.filter(pk=row(token2).pk).update(set_aside_ref=None)
    month = clock.now().date().replace(day=1)
    ClaudeMonth.objects.filter(month=month).update(recorded_kes=Decimal(95))
    assert late(confirm(token2)) and row(token2).state == Plan.STATE_PRELIMINARY


def test_ac4_a_confirm_just_before_the_release_time_is_kept_and_at_it_is_late_checked():
    state(0)
    start = clock.now()
    early, _ = submit()
    exact, _ = submit()
    clock.set(start + dt.timedelta(days=7) - dt.timedelta(seconds=1))
    confirm(early)
    clock.set(start + dt.timedelta(days=7))
    confirm(exact)
    first, second = ClaudeEntry.objects.get(ref=row(early).set_aside_ref), None
    assert events(ClaudeEvent.KEPT).filter(entry_ref=first.ref).count() == 1
    assert not events().filter(entry_ref=first.ref, kind__startswith="released_locked").exists()
    second = ClaudeEntry.objects.get(ref=row(exact).set_aside_ref)
    assert second.created_at == start + dt.timedelta(days=7)           # a new set-aside: the old one was due


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac4_a_confirm_racing_the_release_is_either_kept_or_late_checked_never_both():
    for _ in range(4):
        _wipe()
        ClaudeEvent.objects.all().delete()
        state(0)
        start = clock.now()
        token, _ = submit()
        entry = aside(token)
        clock.set(start + dt.timedelta(days=7))        # the release time itself
        _run_together([lambda: confirm(token), claude_money.release_due])
        assert is_step2(token)
        kept_old = events(ClaudeEvent.KEPT).filter(entry_ref=entry.ref).count()
        released_old = events().filter(entry_ref=entry.ref, kind__startswith="released_").exclude(
            kind=ClaudeEvent.BY_SHOWN).count()
        # at the release time the entry is due: late-checked (released), never also kept
        assert (kept_old, released_old) == (0, 1), (kept_old, released_old)
        assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).count() == 0


# ------------------------------------------------------------------ AC5

def test_ac5_a_failed_plan_row_write_leaves_the_entries_kept_and_the_next_press_continues(monkeypatch):
    state(0)
    token, _ = submit()
    entry = aside(token)
    clock.advance(days=2)

    def broken(*args, **kwargs):
        raise RuntimeError("the plan row could not be written")

    with monkeypatch.context() as patch:
        patch.setattr(plans, "_write_confirm", broken)
        page = confirm(token)
    assert wording.text("message_busy", "en") in _plain(page)
    assert row(token).state == Plan.STATE_PRELIMINARY and row(token).kept_at is None
    kept = ClaudeEntry.objects.get(ref=entry.ref)
    assert kept.state == ClaudeEntry.OPEN and kept.release_at is None and kes(kept) == 6
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN).count() == 0
    fact = events(ClaudeEvent.KEPT).get(entry_ref=entry.ref)
    done = sweep_done()                                                # the hourly tidy-up copies it back
    assert set(done) == {"deleted", "cleared"} and row(token).kept_at == fact.at
    assert not late(confirm(token)) and is_step2(token)                # the next press finds them kept
    assert ClaudeEntry.objects.filter(kind=ClaudeEntry.SET_ASIDE).count() == 1
    assert events(ClaudeEvent.KEPT).count() == 1 and row(token).kept_at == fact.at


def test_ac5_the_next_press_continues_even_before_the_tidy_up_has_run(monkeypatch):
    state(0)
    token, _ = submit()
    entry = aside(token)
    clock.advance(days=2)
    with monkeypatch.context() as patch:
        patch.setattr(plans, "_write_confirm", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
        confirm(token)
    assert row(token).kept_at is None
    clock.advance(days=9)                                              # past the old release time
    assert not late(confirm(token)) and is_step2(token)
    assert row(token).set_aside_ref == entry.ref and row(token).kept_at == events(ClaudeEvent.KEPT).get().at


def test_ac5_a_late_set_aside_made_by_a_press_whose_plan_write_failed_is_released(monkeypatch):
    state(0)
    token, _ = submit()
    clock.advance(days=8)
    with monkeypatch.context() as patch:
        patch.setattr(plans, "_write_confirm", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
        confirm(token)
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).count() == 0   # nothing links it, so nothing stays open


# ------------------------------------------------------------------ AC6

@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac6_a_second_confirm_while_one_runs_gets_the_busy_message_and_touches_no_money():
    state(0)
    token, _ = submit()
    standin.slow(1.0)
    results = {}

    def first_press():
        try:
            results.update(first=confirm(token))
        finally:
            connections.close_all()

    thread = threading.Thread(target=first_press)
    thread.start()
    for _ in range(100):
        if standin.count() == 2:
            break
        threading.Event().wait(0.05)
    entries = list(ClaudeEntry.objects.order_by("ref").values_list("ref", "usd", "state"))
    costs = ClaudeCost.objects.count()
    second = confirm(token)
    assert wording.text("message_busy", "en") in _plain(second)
    assert list(ClaudeEntry.objects.order_by("ref").values_list("ref", "usd", "state")) == entries
    assert ClaudeCost.objects.count() == costs and not late(second)
    thread.join(30)
    assert standin.count() == 2 and is_step2(token)
    connections.close_all()


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac6_a_confirm_and_a_new_submit_competing_for_the_last_room_never_pass_the_cap():
    state(0)
    token, _ = submit()                                  # the plan that will confirm late
    month = clock.now().date().replace(day=1)
    ClaudeEntry.objects.filter(ref=row(token).set_aside_ref).update(state=ClaudeEntry.RELEASED)
    ClaudeMonth.objects.filter(month=month).update(recorded_kes=Decimal(86))
    standin.slow(0.6)
    fresh = token_from(Client())
    with _Watch(100) as watch:
        results = _run_together([lambda: confirm(token), lambda: submit(token=fresh)[1]])
    won = [is_step2(token), exists(fresh)]
    assert sorted(won) == [False, True], won              # exactly one gets the last room
    assert watch.worst <= 100 and recorded(month) + open_kes() <= 100
    assert len(results) == 2


# ------------------------------------------------------------------ AC7

def test_ac7_the_late_confirmer_line_is_a_new_unapproved_entry_in_both_languages():
    entry = wording.ENTRIES["message_late"]
    assert set(entry) == {"en", "sw"}
    assert entry["en"] == ("Your full plan cannot be made just now. Please press Confirm again in a few days; "
                           "if it still cannot be made, press it again early next month.")
    assert entry["sw"].strip() and entry["sw"] != entry["en"]
    assert wording.DATA["approval"]["status"] == "unapproved"
    assert wording.ENTRIES["message_pause"]["en"] != entry["en"]
    assert not re.search(r"\b(fee|pay|charge|price)\b", entry["en"], re.I)


def test_ac7_the_new_platform_table_holds_only_references_kinds_times_and_numbers():
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT column_name FROM information_schema.columns "
                       "WHERE table_schema = 'public' AND table_name = 'planner_claudeevent'")
        names = {name for (name,) in cursor.fetchall()}
    assert names == {"ref", "entry_ref", "kind", "at", "late_seconds"}
    with connections["planner"].cursor() as cursor:
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        assert not [n for (n,) in cursor.fetchall() if n.startswith("planner_claude")]
