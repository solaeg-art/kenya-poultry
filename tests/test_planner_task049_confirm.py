"""TASK-049 (VER-220 (1) to (3), picture pot): a picture set-aside is released
on the entry, not the state of the plan, and a late confirmation is judged
once. AC3.

Made-up values only (CON-004): a picture budget of KES 300 and the per-plan
limit of KES 20; Claude's cap far above, at the made-up rate of KES 100.
"""
import datetime as dt
from decimal import Decimal

import pytest
from django.test import Client

from apps.core import clock
from apps.planner import claude_money, jobs, picture_money, picture_status, plans, standin
from apps.planner.models import ClaudeEntry, ClaudeRate, PictureDay, PictureEntry, PictureMonth, Plan
from tests.test_planner_task036 import _run_together, _wipe, busy, shown, submit
from tests.test_planner_task037 import confirm, is_step2, late, open_plan, row

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

MAR = dt.date(2027, 3, 1)
BAD_REPLY = "[money_meaning]\nYou will make 5000 shillings."


@pytest.fixture(autouse=True)
def pot_world(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100000"
    settings.PLANNER_CLAUDE_STEP1_MOST_USD = "0.04"
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    standin.reset()
    standin.usage("0.03")
    _wipe()
    yield
    standin.reset()
    _wipe()


def at(day, hour=10, minute=0):
    clock.set(clock.eat(2027, 3, day, hour, minute))


def start(**sent):
    token, html = submit(Client(**sent))
    assert shown(html)
    return token


def entry(token):
    return PictureEntry.objects.filter(ref=row(token).set_aside_ref).first()


def fill_month(kes):
    PictureMonth.objects.update_or_create(
        month=MAR, defaults={"recorded_kes": Decimal(kes), "budget_kes": Decimal(300)})


def test_ac3_opened_and_refused_plans_are_released_within_an_hour_of_the_release_time():
    at(1)
    opened, refused = start(), start()
    at(5)
    open_plan(opened)
    at(6)
    open_plan(opened)
    ClaudeRate.objects.all().delete()                        # the locked step refuses this Confirm
    assert busy(confirm(refused))
    ClaudeRate.objects.create(kes_per_usd=Decimal(100), set_at=clock.now())
    assert entry(refused).release_at == clock.eat(2027, 3, 8, 10, 0)
    at(8, 10, 59)
    jobs.sweep()
    for token in (opened, refused):
        assert entry(token).state == PictureEntry.RELEASED
        assert ClaudeEntry.objects.get(ref=entry(token).ref).state == ClaudeEntry.RELEASED


def test_ac3_with_the_sweep_stopped_the_next_start_releases_them_in_its_own_locked_step():
    at(1)
    old = start()
    ref = row(old).set_aside_ref
    fill_month(260)                                          # room only once the old one is released
    at(8, 10, 1)
    assert claude_money.admit()[0] == claude_money.OK
    done = PictureEntry.objects.get(ref=ref)
    assert (done.state, done.closed_at) == (PictureEntry.RELEASED, clock.now())
    assert PictureEntry.objects.filter(state=PictureEntry.OPEN).count() == 1


@pytest.mark.parametrize("shown_step2", [True, False])
def test_ac3_a_day_8_confirm_with_room_gets_both_kept_set_asides(shown_step2):
    at(1)
    token = start()
    old = row(token).set_aside_ref
    at(8, 11)
    if not shown_step2:
        standin.script(BAD_REPLY)
    assert not late(confirm(token))
    assert is_step2(token) is shown_step2
    new = entry(token)
    assert new.ref != old and (new.state, new.kes, new.release_at) == (PictureEntry.OPEN, 20, None)
    assert (new.shown_at is not None) is shown_step2
    claude = ClaudeEntry.objects.get(ref=new.ref)
    assert claude.release_at is None
    assert claude.state == (ClaudeEntry.RELEASED if shown_step2 else ClaudeEntry.OPEN)
    assert PictureEntry.objects.get(ref=old).state == PictureEntry.RELEASED
    assert PictureDay.objects.get().late_pictures == 1
    assert not row(token).no_pictures


def test_ac3_claude_room_but_no_picture_room_gives_step_2_with_no_pictures_for_good():
    at(1)
    token = start()
    at(8, 11)
    fill_month(281)
    standin.script(BAD_REPLY)
    assert not late(confirm(token)) and row(token).no_pictures
    fill_month(0)                                            # room returns: judged once all the same
    standin.reset()
    standin.usage("0.03")
    assert not late(confirm(token)) and is_step2(token)
    assert row(token).no_pictures and entry(token) is None
    assert not PictureEntry.objects.filter(state=PictureEntry.OPEN).exists()
    assert PictureDay.objects.get().late_no_room == 1


def test_ac3_with_no_claude_room_nothing_is_written_and_no_picture_check_is_made(settings):
    at(1)
    token = start()
    at(8, 11)
    jobs.sweep()
    before = sorted(PictureEntry.objects.values_list("ref", "state", "release_at"))
    settings.PLANNER_CLAUDE_CAP_KES = "1"
    assert late(confirm(token))
    assert sorted(PictureEntry.objects.values_list("ref", "state", "release_at")) == before
    assert not row(token).no_pictures and not PictureDay.objects.exists()


@pytest.mark.parametrize("room", [True, False])
def test_ac3_a_plan_with_no_picture_entry_is_checked_as_a_late_confirmer(room):
    at(1)
    token = start()
    PictureEntry.objects.all().delete()                      # made before this release
    if not room:
        fill_month(300)
    at(3)
    assert not late(confirm(token)) and is_step2(token)
    assert row(token).no_pictures is not room
    assert (entry(token) is not None) is room
    if room:
        assert (entry(token).kes, entry(token).release_at) == (20, None)


def test_ac3_a_stopped_gate_at_a_late_confirm_marks_the_plan_and_keeps_a_kept_one(monkeypatch):
    at(1)
    kept, late_one = start(), start()
    at(2)
    standin.script(BAD_REPLY)
    confirm(kept)
    at(8, 11)
    monkeypatch.setattr(picture_status, "gate", lambda record=None, now=None: picture_status.STOPPED)
    confirm(kept)
    confirm(late_one)
    assert not row(kept).no_pictures and entry(kept).state == PictureEntry.OPEN
    assert row(late_one).no_pictures and entry(late_one) is None


@pytest.mark.parametrize("before", [True, False])
def test_ac3_a_confirm_at_the_release_time_is_kept_or_late_checked_never_both(before):
    at(1)
    token = start()
    old = row(token).set_aside_ref
    clock.set(clock.eat(2027, 3, 8, 10, 0) - dt.timedelta(seconds=1 if before else 0))
    standin.script(BAD_REPLY)
    confirm(token)
    assert PictureEntry.objects.filter(state=PictureEntry.OPEN).count() == 1
    assert (entry(token).ref == old) is before
    assert PictureDay.objects.filter(late_pictures=1).exists() is not before


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac3_the_sweep_and_confirms_together_never_keep_and_release_one():
    at(1)
    tokens = [start(REMOTE_ADDR=f"192.0.2.{n // 5 + 1}") for n in range(6)]
    refs = [row(token).set_aside_ref for token in tokens]
    clock.set(clock.eat(2027, 3, 8, 10, 0) - dt.timedelta(seconds=1))

    def press(ref):
        return lambda: claude_money.confirm_admit(ref)

    def sweep():
        clock.set(clock.eat(2027, 3, 8, 10, 0))
        return claude_money.release_due()

    results = _run_together([press(ref) for ref in refs] + [sweep])
    for ref, (verdict, admission) in zip(refs, results):
        assert verdict == claude_money.OK
        old = PictureEntry.objects.get(ref=ref)
        kept = PictureEntry.objects.get(ref=admission.set_aside)
        assert kept.state == PictureEntry.OPEN and kept.release_at is None
        if admission.set_aside != ref:                       # late checked: the old one was released
            assert old.state == PictureEntry.RELEASED
    assert PictureEntry.objects.filter(state=PictureEntry.OPEN).count() == 6


@pytest.mark.parametrize("released", [True, False])
def test_a_failed_plan_write_gives_the_picture_side_back(monkeypatch, released):
    at(1)
    token = start()
    ref = row(token).set_aside_ref
    at(8 if released else 3, 11)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up plan write failure")

    monkeypatch.setattr(plans, "_write_confirm", broken)
    assert busy(confirm(token))
    open_entries = list(PictureEntry.objects.filter(state=PictureEntry.OPEN))
    if released:
        assert open_entries == []                            # nothing links the new one
    else:
        assert [(e.ref, e.release_at) for e in open_entries] == [(ref, None)]   # stays kept
    assert row(token).state == Plan.STATE_PRELIMINARY
