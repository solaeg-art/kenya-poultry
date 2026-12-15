"""TASK-038 (I-002 SLICE-011, FR-008, BR-006, ADR-007, VER-206, VER-210):
stopped attempts, deletions during a request, a lost planner database and a
money-settings change keep Claude's money exact.

Made-up values only (CON-004): a cap of KES 100, most-costs of KES 4 (step
1) and KES 6 (step 2) at the made-up rate of KES 100 for one US dollar (the
shared fixture in tests/conftest.py); the stand-in's made-up cost of USD
0.03 (KES 3). No network, no key. A killed process is built as the state it
leaves behind (the money step done, the rest not); a slowed request is a
stand-in call that moves the clock and runs the job or a delete before it
answers; an unreachable planner database is a planner connection that
refuses to open.
"""
import datetime as dt
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError, connections
from django.test import Client

from apps.core import clock, policy
from apps.core.models import Alert
from apps.planner import claude_money, client, jobs, limits, plans, standin
from apps.planner.models import (
    ClaudeCost, ClaudeDrawLink, ClaudeEntry, ClaudeEvent, ClaudeMonth, ClaudeSettings, ClaudeTidyRun, Plan,
    Step2Count,
)
from tests.test_planner_task036 import (
    JAN, VALUES, busy, open_kes, plan_rows, recorded, shown, state, submit, token_from,
    total_kes, _wipe,
)
from tests.test_planner_task037 import confirm, is_step2, row, exists, late

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])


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
    ClaudeTidyRun.objects.all().delete()
    Alert.objects.all().delete()
    yield
    standin.reset()
    _wipe()
    ClaudeEvent.objects.all().delete()
    ClaudeTidyRun.objects.all().delete()


# ---------------------------------------------------------------- helpers

def not_made():
    return limits.totals()["not_made"]


def costs():
    return list(ClaudeCost.objects.order_by("recorded_at").values_list("kes", flat=True))


def entry(ref):
    return ClaudeEntry.objects.filter(ref=ref).first()


def make_plan():
    token, html = submit()
    assert shown(html)
    return token


def killed_step1():
    """A process killed after the money step and the plan row's first start,
    before or during the call (the ledger and the row are the same): a hold
    of KES 4, a set-aside of KES 6 and a plan row still "writing"."""
    token = token_from(Client())
    plan, created = plans.claim(token, VALUES)
    assert created
    verdict, admission = claude_money.admit()
    assert verdict == claude_money.OK
    plans.record_first_start(plan, admission.at, admission.set_aside)
    return token, admission


def killed_confirm():
    """A process killed after a Confirm's money step and plan write: the row
    is "confirming", the draw is a hold of KES 6 and the kept set-aside is empty."""
    token = make_plan()
    attempt, verdict, admission = plans.begin_confirm_money(row(token))
    assert verdict == claude_money.OK and attempt is not None
    return token, admission


def killing(monkeypatch, name):
    """The process dies before this settle runs: it records nothing."""
    monkeypatch.setattr(claude_money, name, lambda *args, **kwargs: True)


def during_ask(monkeypatch, action):
    """The stand-in call is slowed: `action` happens while the request waits,
    then the stand-in answers as usual."""
    real = client.ask

    def slowed(*args, **kwargs):
        action()
        return real(*args, **kwargs)

    monkeypatch.setattr(client, "ask", slowed)


def planner_database_lost(monkeypatch):
    def unreachable(*args, **kwargs):
        raise OperationalError("made-up: the planner database cannot be reached")

    monkeypatch.setattr(connections["planner"], "ensure_connection", unreachable)


def sweep_fails():
    with pytest.raises(OperationalError):
        jobs.sweep()


def empty_planner_database():
    with policy.system_scope("planner test: the planner database is recreated empty"):
        Plan.objects.all().delete()


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("via", ["press", "job"])
def test_ac1_a_stopped_first_attempt_is_cleared_and_its_hold_recorded_at_its_most_cost_once(via):
    state(0)
    token, admission = killed_step1()
    assert open_kes() == 10 and total_kes() <= 100
    clock.advance(minutes=6)
    if via == "press":
        _, html = submit(token=token)
        assert busy(html)
    else:
        assert jobs.sweep() == {"deleted": 0, "cleared": 1}
    # within 5 minutes' reach the row is gone, counted once, its set-aside is given back
    assert not exists(token) and not_made() == 1
    assert entry(admission.set_aside).state == ClaudeEntry.RELEASED
    assert entry(admission.hold).state == ClaudeEntry.OPEN and total_kes() <= 100
    clock.advance(minutes=6)       # now older than its budget (90 s) plus 10 minutes
    jobs.sweep()
    assert entry(admission.hold).state == ClaudeEntry.SETTLED
    assert costs() == [Decimal(4)] and recorded() == 4 and open_kes() == 0
    jobs.sweep()
    jobs.sweep()
    assert costs() == [Decimal(4)] and not_made() == 1
    # a further press with the same token runs
    _, html = submit(token=token)
    assert shown(html) and total_kes() <= 100


@pytest.mark.parametrize("via", ["press", "job"])
def test_ac1_a_stopped_confirm_goes_back_to_step_1_with_its_set_aside_kept_and_a_further_confirm_runs(via):
    state(0)
    token, admission = killed_confirm()
    assert row(token).state == Plan.STATE_CONFIRMING and open_kes() == 6
    clock.advance(minutes=6)
    if via == "press":
        assert busy(confirm(token))
    else:
        assert jobs.sweep() == {"deleted": 0, "cleared": 1}
    assert row(token).state == Plan.STATE_PRELIMINARY and not_made() == 1
    assert entry(admission.set_aside).state == ClaudeEntry.OPEN and row(token).kept_at is not None
    assert entry(admission.hold).state == ClaudeEntry.OPEN
    clock.advance(minutes=6)
    jobs.sweep()
    assert entry(admission.hold).state == ClaudeEntry.SETTLED
    assert costs() == [Decimal(3), Decimal(6)]           # the plan's step 1, then the stopped draw
    jobs.sweep()
    assert costs() == [Decimal(3), Decimal(6)] and not_made() == 1
    page = confirm(token)
    assert is_step2(token) and not late(page) and total_kes() <= 100


def test_ac1_a_process_killed_between_the_reply_and_the_settle_leaves_a_hold_the_job_records_once(monkeypatch):
    state(0)
    killing(monkeypatch, "settle")
    token = make_plan()
    monkeypatch.undo()
    assert open_kes() == 10 and not costs()
    jobs.sweep()
    assert open_kes() == 10                  # younger than its budget plus 10 minutes: left alone
    clock.advance(minutes=12)
    jobs.sweep()
    jobs.sweep()
    assert costs() == [Decimal(4)] and exists(token) and not_made() == 0
    assert open_kes() == 6                   # the shown plan's own set-aside


def test_ac1_a_confirm_killed_between_the_reply_and_the_settle_is_recorded_and_released_by_the_job(monkeypatch):
    state(0)
    token = make_plan()
    killing(monkeypatch, "settle_step2")
    confirm(token)
    monkeypatch.undo()
    assert is_step2(token) and open_kes() == 6 and costs() == [Decimal(3)]
    clock.advance(minutes=12)
    jobs.sweep()
    assert costs() == [Decimal(3), Decimal(6)] and open_kes() == 0
    assert total_kes() <= 100


def test_ac1_a_slowed_first_request_past_5_minutes_settles_only_its_own_hold_and_its_result_is_never_shown(monkeypatch):
    state(0)
    token = token_from(Client())
    during_ask(monkeypatch, lambda: (clock.advance(minutes=6), jobs.sweep()))
    _, html = submit(token=token)
    assert busy(html) and not shown(html) and not exists(token) and plan_rows() == 0
    assert not_made() == 1                                # counted once, by the clearing
    assert costs() == [Decimal(3)] and open_kes() == 0 and total_kes() <= 100
    jobs.sweep()
    assert costs() == [Decimal(3)]


def test_ac1_a_request_slowed_past_the_job_settles_nothing_more(monkeypatch):
    state(0)
    token = token_from(Client())
    during_ask(monkeypatch, lambda: (clock.advance(minutes=13), jobs.sweep()))
    _, html = submit(token=token)
    assert busy(html) and not shown(html) and plan_rows() == 0
    assert costs() == [Decimal(4)]                        # the job recorded the hold at its most-cost
    assert open_kes() == 0 and total_kes() <= 100


def test_ac1_a_slowed_confirm_past_5_minutes_settles_only_its_own_hold_and_stores_nothing(monkeypatch):
    state(0)
    token = make_plan()
    during_ask(monkeypatch, lambda: (clock.advance(minutes=6), jobs.sweep()))
    page = confirm(token)
    assert busy(page) and not is_step2(token)
    assert row(token).state == Plan.STATE_PRELIMINARY and not Step2Count.objects.exists()
    assert costs() == [Decimal(3), Decimal(3)]
    assert entry(row(token).set_aside_ref).state == ClaudeEntry.OPEN
    assert total_kes() <= 100
    # a further confirm runs
    monkeypatch.undo()
    assert not late(confirm(token)) and is_step2(token)


# ------------------------------------------------------------------ AC2

def test_ac2_delete_now_during_a_step_2_request_releases_at_once_and_the_request_settles_its_own_hold(monkeypatch):
    state(0)
    token = make_plan()
    aside_ref = row(token).set_aside_ref
    deleted = []
    during_ask(monkeypatch, lambda: deleted.append(plans.delete_now(row(token))))
    page = confirm(token)
    assert deleted == [True] and busy(page) and not exists(token)
    released = entry(aside_ref)
    assert released.state == ClaudeEntry.RELEASED and released.usd == 0     # nothing given back to it
    assert ClaudeEvent.objects.filter(entry_ref=aside_ref, kind=ClaudeEvent.BY_DELETE).count() == 1
    assert costs() == [Decimal(3), Decimal(3)] and open_kes() == 0 and total_kes() <= 100
    assert not Step2Count.objects.exists()


def test_ac2_the_30_day_deletion_during_a_step_2_request_does_the_same(monkeypatch):
    state(0)
    token = make_plan()
    aside_ref = row(token).set_aside_ref

    def old_and_gone():
        with policy.system_scope("planner test: the last visit is old"):
            Plan.objects.filter(pk=row(token).pk).update(last_visit=clock.now() - dt.timedelta(days=31))
        assert plans.delete_expired() == 1

    during_ask(monkeypatch, old_and_gone)
    page = confirm(token)
    assert busy(page) and not exists(token)
    assert entry(aside_ref).state == ClaudeEntry.RELEASED and entry(aside_ref).usd == 0
    assert costs() == [Decimal(3), Decimal(3)] and open_kes() == 0 and total_kes() <= 100
    assert not Step2Count.objects.exists()


def test_ac2_the_30_day_deletion_during_a_step_1_request_stores_and_shows_nothing_and_settles_its_own_hold(monkeypatch):
    state(0)
    token = token_from(Client())

    def old_and_gone():
        with policy.system_scope("planner test: the last visit is old"):
            Plan.objects.filter(token_hash=plans.token_hash(token)).update(
                last_visit=clock.now() - dt.timedelta(days=31))
        assert plans.delete_expired() == 1

    during_ask(monkeypatch, old_and_gone)
    _, html = submit(token=token)
    assert busy(html) and not shown(html) and plan_rows() == 0
    assert costs() == [Decimal(3)] and open_kes() == 0 and total_kes() <= 100
    assert ClaudeEvent.objects.filter(kind=ClaudeEvent.BY_DELETE).count() == 1


# ------------------------------------------------------------------ AC3

def test_ac3_a_kill_between_the_money_step_and_the_plan_step_leaves_nothing_after_the_next_runs():
    state(0)
    verdict, admission = claude_money.admit()          # killed before any plan row was made
    assert verdict == claude_money.OK and open_kes() == 10
    clock.advance(hours=1)
    jobs.sweep()
    assert entry(admission.set_aside).state == ClaudeEntry.OPEN       # younger than 2 hours: left alone
    assert entry(admission.hold).state == ClaudeEntry.SETTLED         # older than its budget plus 10 minutes
    clock.advance(hours=2)
    jobs.sweep()
    assert open_kes() == 0 and costs() == [Decimal(4)] and total_kes() <= 100
    clock.advance(hours=1)
    jobs.sweep()
    assert not ClaudeEntry.objects.filter(state=ClaudeEntry.RELEASED).exists()
    assert ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).count() == 0


def test_ac3_a_kill_between_the_deletion_and_the_release_leaves_no_open_set_aside():
    state(0)
    token = make_plan()
    aside_ref = row(token).set_aside_ref
    with policy.system_scope("planner test: the row went, the release did not"):
        Plan.objects.all().delete()
    assert entry(aside_ref).state == ClaudeEntry.OPEN
    clock.advance(hours=3)
    jobs.sweep()
    assert entry(aside_ref).state == ClaudeEntry.RELEASED and open_kes() == 0
    assert ClaudeEvent.objects.filter(entry_ref=aside_ref, kind=ClaudeEvent.BY_JOB).count() == 1
    clock.advance(hours=1)
    jobs.sweep()
    assert not ClaudeEntry.objects.filter(state=ClaudeEntry.RELEASED).exists()


def test_ac3_a_kill_after_step_2_is_shown_and_before_its_release_is_repaired_by_the_job(monkeypatch):
    state(0)
    token = make_plan()
    killing(monkeypatch, "settle_step2")
    confirm(token)
    monkeypatch.undo()
    aside_ref = row(token).set_aside_ref
    assert is_step2(token) and entry(aside_ref).state == ClaudeEntry.OPEN
    jobs.sweep()
    assert entry(aside_ref).state == ClaudeEntry.RELEASED               # no open set-aside of a shown plan
    assert ClaudeEvent.objects.filter(entry_ref=aside_ref, kind=ClaudeEvent.BY_SHOWN).count() == 1
    clock.advance(minutes=12)
    jobs.sweep()
    assert not ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN).exists()
    assert costs() == [Decimal(3), Decimal(6)] and total_kes() <= 100


def test_ac3_a_kill_between_a_confirms_money_step_and_its_plan_write_is_repaired_by_the_job():
    state(0)
    token = make_plan()
    verdict, admission = claude_money.confirm_admit(row(token).set_aside_ref)   # killed before the row write
    assert verdict == claude_money.OK and open_kes() == 6
    # a late confirmer's press that died the same way: a new kept set-aside no plan names
    verdict, stray = claude_money.confirm_admit(None)
    assert verdict == claude_money.OK and entry(stray.set_aside).state == ClaudeEntry.OPEN
    clock.advance(hours=3)
    jobs.sweep()
    assert entry(admission.hold).state == ClaudeEntry.SETTLED and entry(stray.hold).state == ClaudeEntry.SETTLED
    assert entry(stray.set_aside).state == ClaudeEntry.RELEASED
    assert open_kes() == 0 and total_kes() <= 100
    assert not ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN).exists()


def test_a_settle_that_failed_leaves_a_hold_the_job_records_at_its_most_cost(monkeypatch):
    state(0)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up settle failure")

    monkeypatch.setattr(claude_money, "settle", broken)
    with pytest.raises(RuntimeError):
        submit(Client(raise_request_exception=True))
    monkeypatch.undo()
    assert open_kes() == 10 and not costs()
    clock.advance(minutes=12)
    jobs.sweep()
    jobs.sweep()
    assert costs() == [Decimal(4)] and open_kes() == 6 and total_kes() <= 100


def test_the_hold_of_a_stopped_attempt_is_recorded_in_the_month_of_its_admission():
    clock.set(clock.eat(2027, 1, 31, 23, 55))
    state(0)
    verdict, admission = claude_money.admit()
    assert verdict == claude_money.OK
    clock.set(clock.eat(2027, 2, 1, 0, 30))
    jobs.sweep()
    assert recorded(JAN) == 4
    assert not ClaudeMonth.objects.filter(month=dt.date(2027, 2, 1), recorded_kes__gt=0).exists()
    assert ClaudeCost.objects.get().month == JAN


def test_the_job_keeps_its_return_and_writes_its_counts_to_the_platform_database_without_plan_data():
    state(0)
    claude_money.admit()
    clock.advance(hours=3)
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}
    run = ClaudeTidyRun.objects.get()
    assert run.planner_reached and run.holds_recorded == 1 and run.orphans_released == 1
    names = {field.name for field in ClaudeTidyRun._meta.get_fields()}
    assert names == {"ref", "at", "planner_reached", "due_released", "holds_recorded", "orphans_released",
                     "shown_released", "entries_deleted", "cleared", "deleted"}


# ------------------------------------------------------------------ AC4

def test_ac4_a_lost_planner_database_releases_nothing_for_lack_of_a_plan_but_holds_and_due_set_asides_still_go(
        monkeypatch):
    state(0)
    token = make_plan()
    live = row(token).set_aside_ref
    stray = claude_money.admit()[1]                       # a set-aside no plan names, with an old hold
    due_token = make_plan()
    due = row(due_token).set_aside_ref
    ClaudeEntry.objects.filter(ref=due).update(release_at=clock.now() + dt.timedelta(hours=1))
    ClaudeEntry.objects.filter(ref=entry(live).ref).update(release_at=clock.now() + dt.timedelta(days=6))
    planner_database_lost(monkeypatch)
    for hour in range(1, 4):
        clock.advance(hours=1)
        sweep_fails()
        run = ClaudeTidyRun.objects.order_by("-at", "-ref").first()
        assert run.planner_reached is False
        assert entry(stray.set_aside).state == ClaudeEntry.OPEN          # no plan is not a reason now
        assert entry(live).state == ClaudeEntry.OPEN
        assert entry(stray.hold).state == ClaudeEntry.SETTLED            # holds past their budget still are
        assert total_kes() <= 100
    assert not ClaudeEntry.objects.filter(ref=due, state=ClaudeEntry.OPEN).exists()   # past their release time: released
    assert ClaudeEvent.objects.filter(entry_ref=due, kind=ClaudeEvent.BY_JOB).count() == 1
    assert ClaudeTidyRun.objects.filter(planner_reached=False).count() == 3
    monkeypatch.undo()                                 # the planner database is back for the clean-up


def test_ac4_recreated_empty_its_set_asides_are_released_by_the_first_run_older_than_2_hours(monkeypatch):
    state(0)
    token = make_plan()
    ref = row(token).set_aside_ref
    ClaudeEntry.objects.filter(ref=ref).update(release_at=clock.now() + dt.timedelta(days=6))
    clock.advance(minutes=30)
    planner_database_lost(monkeypatch)
    sweep_fails()
    monkeypatch.undo()
    empty_planner_database()                               # recreated at 00:30 after the start
    clock.advance(minutes=30)
    jobs.sweep()
    assert entry(ref).state == ClaudeEntry.OPEN            # 1 hour old
    clock.advance(hours=1)
    jobs.sweep()
    assert entry(ref).state == ClaudeEntry.OPEN            # exactly 2 hours old: not yet older
    clock.advance(hours=1)
    jobs.sweep()
    assert entry(ref).state == ClaudeEntry.RELEASED and open_kes() == 0
    assert ClaudeTidyRun.objects.filter(planner_reached=True).count() == 3


# ------------------------------------------------------------------ AC5

def waiting_plans_and_a_running_hold():
    """Two waiting plans (untouched set-asides), one plan whose failed step 2
    left a kept set-aside drawn on, and a running hold with its set-aside."""
    state(0)
    first, second, third = make_plan(), make_plan(), make_plan()
    standin.behave(standin.ERROR)
    confirm(third)                                    # a failed attempt: its set-aside is kept
    standin.reset()
    standin.usage("0.03")
    assert row(third).kept_at is not None
    verdict, running = claude_money.admit()
    assert verdict == claude_money.OK
    return first, second, third, running


def sizes():
    return {str(entry.ref): (entry.kind, entry.state, entry.usd, entry.release_at)
            for entry in ClaudeEntry.objects.all()}


def test_ac5_higher_most_costs_that_fit_resize_untouched_set_asides_and_each_waiting_plans_confirm_then_starts(
        settings):
    first, second, third, running = waiting_plans_and_a_running_hold()
    before = sizes()
    drawn = row(third).set_aside_ref
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.08"
    assert claude_money.resize() == (claude_money.RESIZED, 3)       # first, second and the running one's
    after = sizes()
    for token in (first, second):
        assert entry(row(token).set_aside_ref).usd == Decimal("0.08")
    assert entry(running.set_aside).usd == Decimal("0.08")
    assert str(drawn) in after and after[str(drawn)] == before[str(drawn)]
    assert after[str(running.hold)] == before[str(running.hold)]
    assert ClaudeSettings.objects.get(id=1).fingerprint == claude_money.fingerprint()
    assert total_kes() <= 100
    assert claude_money.resize() == (claude_money.UNCHANGED, 0)
    for token in (first, second):
        page = confirm(token)
        assert is_step2(token) and not late(page)
        assert total_kes() <= 100


def test_ac5_higher_most_costs_that_would_not_fit_change_nothing_and_the_step_refuses(settings):
    first, second, third, running = waiting_plans_and_a_running_hold()
    before, old_fingerprint = sizes(), ClaudeSettings.objects.get(id=1).fingerprint
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.30"
    assert claude_money.resize() == (claude_money.REFUSED, 0)
    assert sizes() == before
    assert ClaudeSettings.objects.get(id=1).fingerprint == old_fingerprint
    out = StringIO()
    with pytest.raises(CommandError):
        call_command("resize_claude_money", stdout=out)
    assert sizes() == before
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"       # the old settings stay in use
    assert is_step2(first) is False and not late(confirm(first)) and is_step2(first)


def test_ac5_lower_most_costs_shrink_untouched_set_asides(settings):
    first, second, third, running = waiting_plans_and_a_running_hold()
    drawn_before = entry(row(third).set_aside_ref).usd
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.03"
    out = StringIO()
    call_command("resize_claude_money", stdout=out)
    assert "3" in out.getvalue()
    for token in (first, second):
        assert entry(row(token).set_aside_ref).usd == Decimal("0.03")
    assert entry(row(third).set_aside_ref).usd == drawn_before
    assert entry(running.hold).usd == Decimal("0.04") and entry(running.hold).state == ClaudeEntry.OPEN
    assert total_kes() <= 100


# ------------------------------------------------------------------ AC6

def test_ac6_a_process_with_other_settings_gives_the_busy_message_starts_nothing_and_alerts_komy(settings):
    state(0)
    make_plan()                                            # the first start records the fingerprint
    token = make_plan()
    before = sizes()
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.07"
    _, html = submit()
    assert busy(html) and not shown(html) and plan_rows() == 2
    assert busy(confirm(token)) and not is_step2(token)
    assert sizes() == before and standin.count() == 2
    alerts = Alert.objects.filter(kind="planner_settings_changed")
    assert alerts.count() == 1                             # once a day, however many presses
    text = alerts.get().message
    assert "token" not in text and "plan" in text.lower() and len(text) < 300
    assert total_kes() <= 100


def test_ac6_a_process_still_on_the_old_settings_is_refused_after_the_resizing_step_and_writes_nothing_at_old_amounts(
        settings):
    state(0)
    token = make_plan()
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.07"
    assert claude_money.resize()[0] == claude_money.RESIZED
    resized = sizes()
    assert entry(row(token).set_aside_ref).usd == Decimal("0.07")
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"        # the old process, still running
    verdict, admission = claude_money.admit()
    assert verdict == claude_money.SETTINGS_CHANGED and admission is None
    verdict, admission = claude_money.confirm_admit(None)
    assert verdict == claude_money.SETTINGS_CHANGED and admission is None
    _, html = submit()
    assert busy(html) and plan_rows() == 1
    assert sizes() == resized                              # nothing written at the old amounts
    assert not ClaudeEntry.objects.filter(usd=Decimal("0.06")).exclude(state=ClaudeEntry.RELEASED).exists()
    assert total_kes() <= 100
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.07"        # the new process runs
    assert not late(confirm(token)) and is_step2(token)
    assert total_kes() <= 100


def test_the_resizing_step_with_no_rate_changes_nothing(settings):
    state(0)
    make_plan()
    from apps.planner.models import ClaudeRate
    ClaudeRate.objects.all().delete()
    before = sizes()
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.07"
    assert claude_money.resize() == (claude_money.NO_RATE, 0)
    assert sizes() == before


# ------------------------------------------- pass 2 (review findings 1 to 3)

def broken_settle_step2(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("made-up: the step 2 settle could not be written")

    monkeypatch.setattr(claude_money, "settle_step2", broken)


def test_finding_1_a_failed_step_2_settle_is_not_over_reserved_after_the_tidy_up_the_plan_back_in_step_1(
        monkeypatch):
    state(0)
    token = make_plan()                                    # recorded 3, set-aside 6
    standin.behave(standin.ERROR)                          # step 2 shows nothing: the plan goes back to step 1
    broken_settle_step2(monkeypatch)
    with pytest.raises(RuntimeError):
        confirm(token)
    monkeypatch.undo()
    standin.reset()
    standin.usage("0.03")
    holds = ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN)
    aside = entry(row(token).set_aside_ref)
    assert holds.count() == 1 and holds.get().usd == Decimal("0.06")      # the hold stays open at its most-cost
    assert aside.usd == Decimal("0.06") and aside.release_at is None      # the set-aside restored
    assert recorded(JAN) + open_kes() == 3 + 12             # before the tidy-up: one step 2 most-cost more
    clock.advance(minutes=12)
    jobs.sweep()
    assert recorded(JAN) == 3 + 6 and open_kes() == 0       # after: recorded cost plus nothing more reserved
    assert entry(row(token).set_aside_ref).usd == 0
    assert recorded(JAN) + open_kes() == 9 and total_kes() <= 100
    jobs.sweep()
    assert recorded(JAN) + open_kes() == 9                  # a second run changes nothing
    assert not ClaudeDrawLink.objects.exists()


def test_finding_1_the_same_state_with_step_2_shown_is_9_after_the_tidy_up(monkeypatch):
    state(0)
    token = make_plan()
    broken_settle_step2(monkeypatch)
    with pytest.raises(RuntimeError):
        confirm(token)
    monkeypatch.undo()
    assert is_step2(token) and recorded(JAN) + open_kes() == 3 + 12
    clock.advance(minutes=12)
    jobs.sweep()
    assert recorded(JAN) + open_kes() == 9 and open_kes() == 0 and total_kes() <= 100


def test_finding_1_a_set_aside_drawn_only_in_part_gives_back_only_what_it_gave(monkeypatch):
    state(0)
    token = make_plan()
    standin.script("[money_meaning]\nYou will make 5000 shillings.")
    confirm(token)                                          # cost 3: the set-aside is back to 3 of 6
    standin.reset()
    standin.usage("0.03")
    ref = row(token).set_aside_ref
    assert entry(ref).usd == Decimal("0.03") and recorded(JAN) == 3 + 3
    broken_settle_step2(monkeypatch)
    with pytest.raises(RuntimeError):
        confirm(token)                                      # the set-aside gives 3, free room 3
    monkeypatch.undo()
    assert entry(ref).usd == Decimal("0.03")                # restored
    assert recorded(JAN) + open_kes() == 6 + 3 + 6
    clock.advance(minutes=12)
    jobs.sweep()
    assert entry(ref).usd == 0 and recorded(JAN) == 6 + 6 and open_kes() == 0
    assert recorded(JAN) + open_kes() == 12 and total_kes() <= 100


def test_finding_1_a_link_left_by_a_released_hold_is_removed_and_a_released_set_aside_is_left_alone(monkeypatch):
    state(0)
    token = make_plan()
    ref = row(token).set_aside_ref
    standin.behave(standin.ERROR)
    broken_settle_step2(monkeypatch)
    with pytest.raises(RuntimeError):
        confirm(token)
    monkeypatch.undo()
    standin.reset()
    assert plans.delete_now(row(token))                     # the plan goes: its set-aside is released at once
    assert entry(ref).state == ClaudeEntry.RELEASED
    clock.advance(minutes=12)
    jobs.sweep()
    assert entry(ref).state == ClaudeEntry.RELEASED and recorded(JAN) == 3 + 6
    assert not ClaudeDrawLink.objects.exists() and open_kes() == 0 and total_kes() <= 100


def test_finding_2_a_platform_database_error_is_not_recorded_as_a_failed_planner_reach(monkeypatch):
    state(0)

    def platform_failure(*args, **kwargs):
        raise OperationalError("made-up: the platform database failed")

    monkeypatch.setattr(claude_money, "release_without_plan", platform_failure)
    with pytest.raises(OperationalError):
        jobs.sweep()
    monkeypatch.undo()
    assert ClaudeTidyRun.objects.get().planner_reached is True


def test_finding_3_a_set_aside_already_due_is_not_counted_when_the_resizing_step_checks_the_fit(settings):
    state(0)
    due_token, waiting = make_plan(), make_plan()           # recorded 3 + 3, set-asides 6 + 6
    due = row(due_token).set_aside_ref
    ClaudeEntry.objects.filter(ref=due).update(release_at=clock.now() - dt.timedelta(minutes=1))
    settings.PLANNER_CLAUDE_CAP_KES = "18"                  # 6 + (6 -> 8) = 14 fits; 6 + 6 + 6 + 2 = 20 would not
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.08"
    assert claude_money.resize() == (claude_money.RESIZED, 1)
    assert entry(due).state == ClaudeEntry.RELEASED
    assert ClaudeEvent.objects.filter(entry_ref=due, kind=ClaudeEvent.BY_LOCKED_STEP).count() == 1
    assert entry(row(waiting).set_aside_ref).usd == Decimal("0.08")
    assert recorded(JAN) + open_kes() == 6 + 8 and total_kes() <= 18
