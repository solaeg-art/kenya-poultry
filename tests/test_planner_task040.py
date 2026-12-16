"""TASK-040 (I-002 SLICE-011, FR-008, BR-006, ADR-007, VER-206 restore part,
design "Rollback" steps (2) and (3)): after a platform database restore the
Claude pot's set-asides are rebuilt from what each plan row holds, every
running text attempt is cleared, and komy's "restore correction" cost can be
entered.

Made-up values only (CON-004): a cap of KES 100, most-costs of KES 4 (step 1)
and KES 6 (step 2) at the made-up rate of KES 100 for one US dollar (the
shared fixture in tests/conftest.py); a made-up restore point on a made-up
day, a moved clock. No network, no key. The restore is built as the state it
leaves behind: the ledger rows of the restore point exist, the later ones do
not, and the plan rows (never restored) carry on.
"""
import datetime as dt
import io
import uuid
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

from apps.core import clock, policy
from apps.planner import claude_money, jobs, limits, plans, standin
from apps.planner.models import (
    ClaudeCost, ClaudeDrawLink, ClaudeEntry, ClaudeEvent, ClaudeMonth, ClaudeRate, Plan,
)
from tests.test_planner_task036 import _wipe

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

NOW = clock.eat(2027, 6, 14, 12, 0)
RATE = Decimal("100")
SEVEN = dt.timedelta(days=7)


@pytest.fixture(autouse=True)
def restore_world(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_CLAUDE_STEP1_MOST_USD = "0.04"
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"
    standin.reset()
    _wipe()
    ClaudeEvent.objects.all().delete()
    ClaudeDrawLink.objects.all().delete()
    clock.set(NOW)
    yield
    clock.reset()
    standin.reset()
    _wipe()
    ClaudeEvent.objects.all().delete()
    ClaudeDrawLink.objects.all().delete()


# ---------------------------------------------------------------- helpers

def make_plan(state=Plan.STATE_PRELIMINARY, first_start=None, kept=None, ref="new", started=None):
    ref = uuid.uuid4() if ref == "new" else ref
    with policy.system_scope("planner test: a made-up plan row"):
        plan = Plan.objects.create(
            token_hash=uuid.uuid4().hex + uuid.uuid4().hex, state=state, inputs={},
            first_start_at=first_start, set_aside_ref=ref, kept_at=kept,
            attempt_started_at=started)
    return plan


def make_entry(ref, release_at, usd="0.06", state=ClaudeEntry.OPEN):
    return ClaudeEntry.objects.create(
        ref=ref, kind=ClaudeEntry.SET_ASIDE, usd=Decimal(usd), release_at=release_at,
        created_at=NOW - dt.timedelta(days=3), state=state,
        closed_at=None if state == ClaudeEntry.OPEN else NOW)


def entry(ref):
    return ClaudeEntry.objects.filter(ref=ref).first()


def plan_state(plan):
    with policy.system_scope("planner test: read a plan"):
        row = Plan.objects.filter(pk=plan.pk).first()
    return None if row is None else row.state


def run():
    return plans.reconcile_claude_pot()


def snapshot():
    with policy.system_scope("planner test: snapshot"):
        rows = sorted(map(str, Plan.objects.values_list("pk", "state", "set_aside_ref", "kept_at")))
    return (
        rows,
        sorted(map(str, ClaudeEntry.objects.values_list("ref", "state", "usd", "release_at", "closed_at"))),
        sorted(map(str, ClaudeEvent.objects.values_list("entry_ref", "kind", "at"))),
        sorted(map(str, ClaudeCost.objects.values_list("ref"))),
        sorted(map(str, ClaudeMonth.objects.values_list("month", "recorded_kes"))),
        limits.totals()["not_made"],
    )


def restored_world():
    """A made-up restore point at 2027-06-14 06:00 EAT. The plan rows kept
    going; the restored ledger lost what was written after the point."""
    made = {}
    # kept plan whose entry was lost
    made["kept_lost"] = make_plan(first_start=NOW - dt.timedelta(days=2), kept=NOW - dt.timedelta(days=1))
    # kept plan whose restored entry still carries a release time (the kept fact was lost)
    made["kept_unkept"] = make_plan(first_start=NOW - dt.timedelta(days=3), kept=NOW - dt.timedelta(hours=3))
    make_entry(made["kept_unkept"].set_aside_ref, NOW + dt.timedelta(days=4))
    # kept plan, restored entry already kept (nothing to do)
    made["kept_ok"] = make_plan(first_start=NOW - dt.timedelta(days=5), kept=NOW - dt.timedelta(days=4))
    make_entry(made["kept_ok"].set_aside_ref, None)
    ClaudeEvent.objects.create(
        entry_ref=made["kept_ok"].set_aside_ref, kind=ClaudeEvent.KEPT, at=NOW - dt.timedelta(days=4))
    # unconfirmed plan past its release time, entry restored open
    made["past"] = make_plan(first_start=NOW - dt.timedelta(days=9))
    make_entry(made["past"].set_aside_ref, NOW - dt.timedelta(days=2))
    # unconfirmed plan inside its release time, entry lost
    made["inside_lost"] = make_plan(first_start=NOW - dt.timedelta(days=1))
    # unconfirmed plan inside its release time, entry present
    made["inside_ok"] = make_plan(first_start=NOW - dt.timedelta(days=2))
    make_entry(made["inside_ok"].set_aside_ref, NOW - dt.timedelta(days=2) + SEVEN)
    # a plan showing step 2 and a plan made before the ledger
    made["step2"] = make_plan(state=Plan.STATE_STEP2, first_start=NOW - dt.timedelta(days=1))
    made["old"] = make_plan(first_start=None, ref=None)
    # running attempts, one fresh (2 minutes) and one old
    made["writing"] = make_plan(state=Plan.STATE_WRITING, ref=None, started=NOW - dt.timedelta(minutes=2))
    made["confirming"] = make_plan(
        state=Plan.STATE_CONFIRMING, first_start=NOW - dt.timedelta(days=1),
        kept=NOW - dt.timedelta(minutes=3), started=NOW - dt.timedelta(minutes=3))
    made["confirming_old"] = make_plan(
        state=Plan.STATE_CONFIRMING, first_start=NOW - dt.timedelta(days=1), started=NOW - dt.timedelta(hours=2))
    return made


# ---------------------------------------------------------------- AC1

def test_reconciliation_after_a_restore():
    made = restored_world()
    before = limits.totals()["not_made"]
    verdict, counts = run()
    assert verdict == claude_money.RECONCILED
    # kept again: the entry the restore point lost, and the one that lost its kept state
    lost = entry(made["kept_lost"].set_aside_ref)
    assert lost.state == ClaudeEntry.OPEN and lost.release_at is None and lost.usd == Decimal("0.06")
    assert ClaudeEvent.objects.filter(
        entry_ref=lost.ref, kind=ClaudeEvent.KEPT, at=made["kept_lost"].kept_at).count() == 1
    unkept = entry(made["kept_unkept"].set_aside_ref)
    assert unkept.state == ClaudeEntry.OPEN and unkept.release_at is None
    assert ClaudeEvent.objects.filter(entry_ref=unkept.ref, kind=ClaudeEvent.KEPT).count() == 1
    ok = entry(made["kept_ok"].set_aside_ref)
    assert ok.state == ClaudeEntry.OPEN and ok.release_at is None
    # released: past its release time and not kept
    past = entry(made["past"].set_aside_ref)
    assert past.state == ClaudeEntry.RELEASED and past.closed_at == NOW
    assert ClaudeEvent.objects.filter(entry_ref=past.ref, kind=ClaudeEvent.BY_JOB).count() == 1
    # re-created inside its release time, with that time
    inside = entry(made["inside_lost"].set_aside_ref)
    assert inside.state == ClaudeEntry.OPEN
    assert inside.release_at == made["inside_lost"].first_start_at + SEVEN
    assert entry(made["inside_ok"].set_aside_ref).release_at == made["inside_ok"].first_start_at + SEVEN
    # step 2 and no-ledger plans get none; no entry is invented for them
    assert entry(made["step2"].set_aside_ref) is None
    # the 6 plans above plus the two confirming plans whose kept or in-time entries were lost
    assert ClaudeEntry.objects.count() == 8
    # every running attempt cleared: the writing row is gone, the confirming rows are step 1 again
    assert plan_state(made["writing"]) is None
    assert plan_state(made["confirming"]) == Plan.STATE_PRELIMINARY
    assert plan_state(made["confirming_old"]) == Plan.STATE_PRELIMINARY
    assert counts == {"recreated": 4, "rekept": 1, "released": 1, "cleared": 3, "over_cap": False}
    assert limits.totals()["not_made"] == before + 3
    # the confirming plan holds a kept time but its entry was lost: it was re-created kept
    assert entry(made["confirming"].set_aside_ref).release_at is None


def test_counts_of_the_first_run_are_exact():
    made = restored_world()
    _, counts = run()
    # re-created: kept_lost, confirming (kept), confirming_old and inside_lost (inside);
    # re-kept: kept_unkept; released: past; cleared: writing, confirming, confirming_old
    assert counts["recreated"] == 4 and counts["rekept"] == 1 and counts["released"] == 1
    assert counts["cleared"] == 3
    assert entry(made["confirming_old"].set_aside_ref).release_at == made["confirming_old"].first_start_at + SEVEN


def test_a_second_run_changes_nothing():
    restored_world()
    run()
    after_first = snapshot()
    verdict, counts = run()
    assert verdict == claude_money.RECONCILED
    assert counts == {"recreated": 0, "rekept": 0, "released": 0, "cleared": 0, "over_cap": False}
    assert snapshot() == after_first


def test_a_released_entry_of_a_live_plan_inside_its_time_is_reopened():
    plan = make_plan(first_start=NOW - dt.timedelta(days=1))
    make_entry(plan.set_aside_ref, NOW + dt.timedelta(days=6), state=ClaudeEntry.RELEASED)
    _, counts = run()
    assert counts["recreated"] == 1
    again = entry(plan.set_aside_ref)
    assert again.state == ClaudeEntry.OPEN and again.closed_at is None


def test_the_moved_clock_decides_the_release_time():
    plan = make_plan(first_start=NOW - dt.timedelta(days=1))
    make_entry(plan.set_aside_ref, plan.first_start_at + SEVEN)
    clock.set(plan.first_start_at + SEVEN + dt.timedelta(seconds=1))
    _, counts = run()
    assert counts["released"] == 1 and entry(plan.set_aside_ref).state == ClaudeEntry.RELEASED
    clock.set(plan.first_start_at + SEVEN - dt.timedelta(seconds=1))
    # (a fresh plan one second before its time keeps its entry)
    other = make_plan(first_start=clock.now() - SEVEN + dt.timedelta(seconds=1))
    make_entry(other.set_aside_ref, other.first_start_at + SEVEN)
    _, counts = run()
    assert entry(other.set_aside_ref).state == ClaudeEntry.OPEN


def test_open_holds_and_draw_links_are_left_to_the_hourly_tidy_up():
    hold = ClaudeEntry.objects.create(kind=ClaudeEntry.HOLD, usd=Decimal("0.04"), created_at=NOW)
    link = ClaudeDrawLink.objects.create(hold_ref=hold.ref, set_aside_ref=uuid.uuid4(), usd=Decimal("0.01"))
    run()
    assert entry(hold.ref).state == ClaudeEntry.OPEN
    assert ClaudeDrawLink.objects.filter(pk=link.pk).exists()


def test_the_run_before_the_sweep_and_after_it_agree():
    """The worker's hourly sweep runs against the restored database before the
    reconciliation (design "Rollback"): the reconciliation repairs what it
    then finds, and the sweep after it leaves the rebuilt entries alone."""
    made = restored_world()
    jobs.sweep()
    run()
    after = snapshot()
    result = jobs.sweep()
    assert set(result) == {"deleted", "cleared"}
    assert entry(made["kept_lost"].set_aside_ref).state == ClaudeEntry.OPEN
    assert entry(made["inside_lost"].set_aside_ref).state == ClaudeEntry.OPEN
    assert snapshot()[2:5] == after[2:5]


def test_over_the_cap_is_reported_and_no_confirmed_plan_is_dropped():
    # 3 kept plans with lost entries: 3 x KES 6 over a recorded KES 90
    ClaudeMonth.objects.create(month=dt.date(2027, 6, 1), recorded_kes=Decimal("90"))
    refs = [make_plan(first_start=NOW - dt.timedelta(days=1), kept=NOW - dt.timedelta(hours=2)).set_aside_ref
            for _ in range(3)]
    _, counts = run()
    assert counts["recreated"] == 3 and counts["over_cap"] is True
    assert all(entry(ref).state == ClaudeEntry.OPEN for ref in refs)
    assert ClaudeMonth.objects.get(month=dt.date(2027, 6, 1)).recorded_kes == Decimal("90")


def test_no_rate_changes_nothing():
    made = restored_world()
    ClaudeRate.objects.all().delete()
    before = snapshot()
    verdict, counts = run()
    assert verdict == claude_money.NO_RATE and counts["cleared"] == 0
    assert snapshot() == before
    with pytest.raises(CommandError):
        call_command("reconcile_claude_pot", stdout=io.StringIO())
    assert plan_state(made["writing"]) == Plan.STATE_WRITING


# ---------------------------------------------------------------- the commands

def test_the_reconcile_command_prints_counts_only():
    made = restored_world()
    out = io.StringIO()
    call_command("reconcile_claude_pot", stdout=out)
    text = out.getvalue()
    assert ("Set-asides re-created: 4. Set-asides kept again: 1. Set-asides released: 1. "
            "Running attempts cleared: 3.") in text
    for plan in made.values():
        assert str(plan.pk) not in text and str(plan.set_aside_ref) not in text
    again = io.StringIO()
    call_command("reconcile_claude_pot", stdout=again)
    assert ("re-created: 0. Set-asides kept again: 0. Set-asides released: 0. "
            "Running attempts cleared: 0.") in again.getvalue()


def test_the_reconcile_command_warns_when_over_the_cap():
    ClaudeMonth.objects.create(month=dt.date(2027, 6, 1), recorded_kes=Decimal("99"))
    make_plan(first_start=NOW - dt.timedelta(days=1), kept=NOW - dt.timedelta(hours=2))
    out = io.StringIO()
    call_command("reconcile_claude_pot", stdout=out)
    assert "over the cap" in out.getvalue()


def test_the_correction_enters_the_figure_in_full():
    out = io.StringIO()
    call_command("record_restore_correction", "2027-06-14", "0.25", stdout=out)
    cost = ClaudeCost.objects.get()
    assert cost.month == dt.date(2027, 6, 1) and cost.usd == Decimal("0.25")
    assert cost.kes_per_usd == RATE and cost.kes == Decimal("25")
    assert ClaudeMonth.objects.get(month=dt.date(2027, 6, 1)).recorded_kes == Decimal("25")
    assert "Recorded KES 25 for 2027-06-14" in out.getvalue() and "now KES 25" in out.getvalue()
    # a second day adds; the month total is the sum
    call_command("record_restore_correction", "2027-06-13", "0.1", stdout=io.StringIO())
    assert ClaudeMonth.objects.get(month=dt.date(2027, 6, 1)).recorded_kes == Decimal("35")


def test_the_correction_goes_to_the_month_of_its_utc_day():
    clock.set(clock.eat(2027, 7, 2, 12, 0))
    call_command("record_restore_correction", "2027-06-30", "0.5", stdout=io.StringIO())
    assert ClaudeMonth.objects.get(month=dt.date(2027, 6, 1)).recorded_kes == Decimal("50")
    assert ClaudeMonth.objects.filter(month=dt.date(2027, 7, 1)).count() <= 1
    assert claude_money.report()["recorded_kes"] == Decimal(0)


def test_the_correction_raises_the_figure_the_pot_checks():
    call_command("record_restore_correction", "2027-06-14", "0.97", stdout=io.StringIO())
    assert claude_money.fast_verdict() == claude_money.PAUSED


@pytest.mark.parametrize("day, usd", [
    ("2027-06-15", "1"),      # a UTC day that has not come
    ("2027-06-14", "0"),
    ("2027-06-14", "-1"),
    ("2027-06-14", "abc"),
    ("2027-06-14", "NaN"),
    ("2027-06-14", "1.1234567"),
    ("14 June", "1"),
])
def test_the_correction_refuses_what_cannot_be_used(day, usd):
    with pytest.raises(CommandError):
        call_command("record_restore_correction", day, usd, stdout=io.StringIO())
    assert ClaudeCost.objects.count() == 0 and ClaudeMonth.objects.count() == 0


def test_the_correction_needs_a_rate():
    ClaudeRate.objects.all().delete()
    with pytest.raises(CommandError):
        call_command("record_restore_correction", "2027-06-14", "1", stdout=io.StringIO())
    assert ClaudeCost.objects.count() == 0


# ---------------------------------------------------------------- S10, switch

def test_no_plan_data_reaches_the_platform_database():
    made = restored_world()
    run()
    call_command("record_restore_correction", "2027-06-14", "0.25", stdout=io.StringIO())
    seen = " ".join(
        str(row) for model in (ClaudeEntry, ClaudeEvent, ClaudeCost, ClaudeMonth, ClaudeDrawLink)
        for row in model.objects.values_list())
    for plan in made.values():
        assert str(plan.pk) not in seen and plan.token_hash not in seen
    with policy.system_scope("planner test: tokens"):
        assert Plan.objects.exclude(state=Plan.STATE_WRITING).count() > 0
    # the entry reference is the only link, and it is a random reference
    assert str(made["kept_lost"].set_aside_ref) in seen


def test_the_commands_run_with_the_switch_off_and_change_no_planner_page(settings):
    settings.PLANNER_PUBLIC = False
    page = Client().get("/planner/en/")
    assert page.status_code == 200
    restored_world()
    call_command("reconcile_claude_pot", stdout=io.StringIO())
    call_command("record_restore_correction", "2027-06-14", "0.25", stdout=io.StringIO())
    after = Client().get("/planner/en/")
    assert after.status_code == 200 and after.content == page.content


# ---------------------------------------------------------------- AC2 rehearsal

def _totals():
    recorded = claude_money._month_recorded(NOW)
    open_kes = claude_money._open_usd(NOW, include_due=True) * claude_money.current_rate()
    return recorded, open_kes


def test_rehearsal_of_the_runbook_block(settings, capsys):
    """AC2 on a throwaway test copy, following the block as written: switch off
    after the restore (step 1), worker and web start with the planner closed,
    steps (2) and (3) put the pot right, the rate is re-recorded (step 5),
    step (7) turns the switch on. Made-up day: the restore point is 06:00 EAT
    on the same day; the made-up console figure for the gap is USD 0.30 and
    komy enters USD 0.35, more than the figure (the safe side)."""
    lines = []

    def note(step):
        recorded, open_kes = _totals()
        lines.append(f"{step}: recorded KES {recorded}, open KES {open_kes}, "
                     f"total KES {recorded + open_kes}, cap KES {claude_money.cap_kes()}")
        assert recorded + open_kes <= claude_money.cap_kes(), lines[-1]

    # the restored platform database: recorded cost as at the restore point
    ClaudeMonth.objects.create(month=dt.date(2027, 6, 1), recorded_kes=Decimal("30"))
    kept = [make_plan(first_start=NOW - dt.timedelta(days=1), kept=NOW - dt.timedelta(hours=3))
            for _ in range(3)]
    waiting = [make_plan(first_start=NOW - dt.timedelta(days=2)) for _ in range(2)]
    make_plan(state=Plan.STATE_WRITING, ref=None, started=NOW - dt.timedelta(minutes=1))
    note("after the database restore (steps 1 to 4 of Restore)")
    # runbook step 1 of the block: the switch is off before the worker and web start
    settings.PLANNER_PUBLIC = False
    before = snapshot()
    closed = Client().get("/planner/en/").content
    for address in ("/planner/en/", "/planner/sw/", "/planner/en/confirm/", "/planner/en/open/"):
        reply = Client().get(address)
        assert reply.status_code == 200 and reply.content == closed
        assert Client().post(address, {"form_token": "x"}).content == closed
    assert snapshot() == before            # 0 planner requests reached the planner
    note("block step (1): switch off, web started")
    # the worker starts: the hourly job runs in every switch state
    jobs.sweep()
    note("runbook step 5: worker running, planner closed")
    # step (2)
    out = io.StringIO()
    call_command("reconcile_claude_pot", stdout=out)
    lines.append("reconcile_claude_pot said: " + out.getvalue().strip())
    note("block step (2): reconciliation")
    for plan in kept + waiting:
        assert entry(plan.set_aside_ref).state == ClaudeEntry.OPEN
    # step (3)
    out = io.StringIO()
    call_command("record_restore_correction", "2027-06-14", "0.35", stdout=out)
    lines.append("record_restore_correction said: " + out.getvalue().strip())
    assert Decimal("0.35") >= Decimal("0.30")      # at least the made-up console figure
    note("block step (3): restore correction")
    # step (5): the rate is re-recorded (the same made-up rate)
    claude_money.set_rate("100")
    note("block step (5): rate re-recorded")
    assert Client().get("/planner/en/").content == closed
    # step (7): komy turns the switch on
    settings.PLANNER_PUBLIC = True
    assert Client().get("/planner/en/").content != closed
    note("block step (7): switch on")
    with capsys.disabled():
        print("\nREHEARSAL RECORD")
        print("\n".join(lines))
