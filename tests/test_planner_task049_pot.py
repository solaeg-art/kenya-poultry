"""TASK-049 (I-002 SLICE-012, FR-025, NFR-007, ADR-019, VER-037, VER-220): the
picture pot. AC1 (start, pause, releases, stopped gate, budget pass), AC2 (the
7-day fixture) and AC5 (komy's page equals the ledger).

Made-up values only (CON-004): a picture budget of KES 300, a per-plan limit
of KES 30 and a hold of KES 6; Claude's cap far above what these tests use, at
the made-up rate of KES 100 for one US dollar (tests/conftest.py). Picture
costs are written by `pay`, the test helper standing in for TASK-051's settle.
No network, no key, both stand-ins.
"""
import datetime as dt
from decimal import Decimal

import pytest
from django.core import mail  # noqa: F401 - the alert also goes out by the test mail backend
from django.test import Client

from apps.core import clock
from apps.core.models import Alert
from apps.planner import claude_money, jobs, picture_money, picture_provider, picture_status, standin, wording
from apps.planner.models import ClaudeEntry, PictureEntry, PictureMonth, PicturePass
from tests.test_planner_task036 import _plain, _wipe, paused, plan_rows, shown, submit
from tests.test_planner_task037 import confirm, is_step2, late, open_plan, row
from tests.test_planner_task039 import main_text
from tests.test_planner_task048_gate import record

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

MAR = dt.date(2027, 3, 1)
APR = dt.date(2027, 4, 1)


def _clean():
    _wipe()
    for model in (PictureEntry, PictureMonth, PicturePass):
        model.objects.all().delete()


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
    settings.PLANNER_PICTURE_LIMIT_KES = "30"
    standin.reset()
    standin.usage("0.03")
    _clean()
    yield
    standin.reset()
    _clean()


# ---------------------------------------------------------------- helpers

def at(day, hour=10, minute=0, month=3):
    clock.set(clock.eat(2027, month, day, hour, minute))


def recorded(month=MAR):
    found = PictureMonth.objects.filter(month=month).first()
    return Decimal(0) if found is None else found.recorded_kes


def open_total():
    return sum((e.kes for e in PictureEntry.objects.filter(state=PictureEntry.OPEN)), Decimal(0))


def record_month(kes, month=MAR):
    PictureMonth.objects.update_or_create(
        month=month, defaults={"recorded_kes": Decimal(kes), "budget_kes": Decimal(300)})


def pot(month=MAR):
    """(recorded, open), after checking the budget holds."""
    values = (recorded(month), open_total())
    assert sum(values) <= 300, values
    return values


def entry(token):
    return PictureEntry.objects.filter(ref=row(token).set_aside_ref).first()


def pay(token, kes):
    """Stands in for TASK-051's settle of a plan whose pictures are all made:
    records the real cost, then releases the rest of the set-aside."""
    ref = row(token).set_aside_ref
    over = picture_money.record_cost(ref, Decimal(kes))
    picture_money.release([ref])
    return over


def start():
    token, html = submit()
    assert shown(html)
    return token


def delete(token):
    response = Client().post("/planner/en/delete/confirm/", {"form_token": token})
    assert response.status_code == 200


# ------------------------------------------------------------------ AC1

def test_ac1_plans_start_until_the_pot_pauses_new_ones_and_the_budget_holds_after_each():
    at(1)
    record_month(200)
    for number in range(1, 4):
        token = start()
        assert pot() == (200, 30 * number)
        held = entry(token)
        claude = ClaudeEntry.objects.get(ref=held.ref)
        assert (held.kes, held.release_at) == (30, claude.release_at)
        assert not row(token).no_pictures
    _, html = submit()
    assert paused(html) and not shown(html)
    text = wording.text("message_pause", "en")
    assert "until" not in text.lower() and "next month" not in text.lower()
    assert plan_rows() == 3 and pot() == (200, 90)
    form = Client().get("/planner/en/").content.decode()
    assert paused(form) and 'type="submit"' not in form


def test_ac1_the_fast_check_and_the_locked_step_agree_and_a_refused_step_writes_nothing():
    at(1)
    record_month("270.000001")
    assert claude_money.fast_verdict() == claude_money.PAUSED
    assert claude_money.admit() == (claude_money.PAUSED, None)
    assert ClaudeEntry.objects.count() == 0 and PictureEntry.objects.count() == 0
    record_month(270)                                       # exactly the budget fits
    assert claude_money.fast_verdict() == claude_money.OK
    assert claude_money.admit()[0] == claude_money.OK and pot() == (270, 30)


def test_ac1_a_start_that_shows_nothing_and_delete_now_release_at_once():
    at(1)
    standin.script("this reply has no layout at all")
    _, html = submit()
    assert not shown(html) and pot() == (0, 0)
    assert PictureEntry.objects.get().state == PictureEntry.RELEASED
    standin.reset()
    standin.usage("0.03")
    token = start()
    assert pot() == (0, 30)
    ref = row(token).set_aside_ref
    delete(token)
    assert PictureEntry.objects.get(ref=ref).state == PictureEntry.RELEASED and pot() == (0, 0)


def test_ac1_a_stopped_gate_starts_a_plan_with_no_pictures_and_keeps_earlier_set_asides(settings, monkeypatch):
    at(1)
    record_month(270)
    earlier = start()
    assert pot() == (270, 30)
    made = record(launch_time="2026-01-01T00:00:00Z", lawyer_view={"reference": "MADE-UP", "date": "2026-01-01"})
    settings.PLANNER_PICTURE_CREDENTIAL = "made-up-not-a-key"
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: made)
    with picture_provider.use_test_provider():
        assert picture_status.gate() == picture_status.STOPPED
        token = start()
    assert row(token).no_pictures and entry(token) is None
    assert entry(earlier).state == PictureEntry.OPEN and pot() == (270, 30)


def alerts_of(kind):
    return Alert.objects.filter(kind=kind)


def test_ac1_a_pass_is_recorded_alerted_and_pauses_until_a_release_brings_the_pot_back():
    at(1)
    record_month(180)
    tokens = [start() for _ in range(4)]
    assert pot() == (180, 120)
    over = picture_money.record_cost(row(tokens[0]).set_aside_ref, Decimal(70))
    assert over == 40                                        # 30 from the rest, no free room
    assert (recorded(), open_total()) == (250, 90)
    passed = PicturePass.objects.get()
    assert (passed.month, passed.kes, passed.at) == (MAR, 40, clock.now())
    assert alerts_of(picture_money.ALERT_PASSED).count() == 1
    assert paused(submit()[1])
    for token in tokens[1:]:
        delete(token)
    assert pot() == (250, 0)
    start()
    assert pot() == (250, 30)


def test_ac1_the_month_change_also_brings_the_pot_back():
    at(30, 10)
    record_month(180)
    tokens = [start() for _ in range(4)]
    picture_money.record_cost(row(tokens[0]).set_aside_ref, Decimal(70))
    assert paused(submit()[1])
    at(1, 10, month=4)
    start()
    assert pot(APR) == (0, 120)                              # carried set-asides and the new one


def test_ac1_a_cost_the_free_room_covers_records_no_pass():
    at(1)
    token = start()
    assert picture_money.record_cost(row(token).set_aside_ref, Decimal(40)) == 0
    assert pot() == (40, 0) and not PicturePass.objects.exists() and not alerts_of(picture_money.ALERT_PASSED)


@pytest.mark.parametrize("by", ["settle", "restore correction"])
def test_a_due_set_aside_the_sweep_has_not_released_is_released_before_the_pass_is_measured(by):
    at(1)
    record_month(240)
    waiting = start()                                        # never confirmed
    at(3)
    kept = start()
    assert not late(confirm(kept))
    at(8, 10, 30)                                            # past the first plan's time; no sweep ran
    assert entry(waiting).state == PictureEntry.OPEN and pot() == (240, 60)
    if by == "settle":
        over = picture_money.record_cost(row(kept).set_aside_ref, Decimal(70))
        assert over == 10
    else:
        picture_money.record_restore_correction(dt.date(2027, 3, 8), Decimal("0.4"))   # KES 40
    assert entry(waiting).state == PictureEntry.RELEASED
    assert ClaudeEntry.objects.get(ref=entry(waiting).ref).state == ClaudeEntry.RELEASED
    real_overrun = recorded() + open_total() - 300
    assert real_overrun == 10
    assert PicturePass.objects.get().kes == real_overrun
    assert f"KES {claude_money._num(real_overrun)} over" in alerts_of(picture_money.ALERT_PASSED).get().message


def test_the_tidy_up_releases_a_picture_set_aside_no_plan_names_and_deletes_it_later():
    at(1)
    claude_money.admit()                                     # killed before any plan row was made
    assert pot() == (0, 30)
    at(1, 13)
    jobs.sweep()
    assert pot() == (0, 0) and PictureEntry.objects.get().state == PictureEntry.RELEASED
    at(1, 15)
    jobs.sweep()
    assert not PictureEntry.objects.exists()


# ------------------------------------------------------------- AC2 and AC5

def _figures(text):
    """komy's picture figures against the ledger as it stands."""
    rows = list(PictureEntry.objects.filter(state=PictureEntry.OPEN, kes__gt=0))
    num = claude_money._num
    total = sum((r.kes for r in rows), Decimal(0))
    month = picture_money._month_of(clock.now())
    assert f"Picture cost recorded: KES {num(recorded(month))}." in text
    assert f"Picture set-asides open: KES {num(total)}. Free picture room: KES {num(300 - recorded(month) - total)}." in text
    for label, group in (
            ("awaiting a Confirm", [r for r in rows if r.release_at is not None]),
            ("confirmed, step 2 not yet shown", [r for r in rows if r.release_at is None and r.shown_at is None]),
            ("of confirmed plans with pictures missing", [r for r in rows if r.shown_at is not None])):
        assert f"Picture set-asides {label}: {len(group)}, KES {num(sum((r.kes for r in group), Decimal(0)))}." in text
    waiting = sorted(r.release_at for r in rows if r.release_at is not None)
    for r in rows:
        if r.release_at is not None:
            assert f"KES {num(r.kes)}, release time {r.release_at.astimezone(clock.EAT):%Y-%m-%d %H:%M}" in text
    after = f"{waiting[0].astimezone(clock.EAT):%Y-%m-%d %H:%M}" if waiting else "none waiting"
    assert f"Picture pot next release time: {after}." in text


def test_ac2_and_ac5_the_7_day_fixture_amount_by_amount_with_komys_page(world):
    at(1)
    record_month(180)
    at(2, 10)
    a, b, c, d = [start() for _ in range(4)]
    assert pot() == (180, 120)
    at(2, 11)
    assert paused(submit()[1])                               # 330 would be over
    assert pot() == (180, 120)
    text = main_text(world)
    _figures(text)
    assert "Picture budget this month: KES 300." in text
    assert "Picture set-asides awaiting a Confirm: 4, KES 120." in text
    assert "release time 2027-03-09 10:00" in text
    assert "either pot paused new plans: 1." in text
    assert "Picture pot warning: free room is under KES 1000." in text

    at(4)
    assert not late(confirm(a)) and is_step2(a)
    assert pot() == (180, 120)
    _figures(main_text(world))
    assert "pictures missing: 1, KES 30." in main_text(world)
    pay(a, 24)
    assert pot() == (204, 90)

    at(5)
    open_plan(b)
    at(7)
    assert not late(confirm(d)) and is_step2(d)
    pay(d, 24)
    assert pot() == (228, 60)
    at(8)
    open_plan(b)
    assert pot() == (228, 60)
    _figures(main_text(world))

    at(9, 11)
    jobs.sweep()
    assert pot() == (228, 0) and picture_money.free_room(clock.now()) == 72
    _figures(main_text(world))
    at(10)
    f = start()
    assert pot() == (228, 30) and picture_money.free_room(clock.now()) == 42
    _figures(main_text(world))

    at(11)
    assert not late(confirm(b)) and is_step2(b)              # 228 + 30 + 30 = 288
    assert entry(b).kes == 30 and entry(b).release_at is None and not row(b).no_pictures
    assert pot() == (228, 60)
    pay(b, 24)
    assert pot() == (252, 30) and picture_money.free_room(clock.now()) == 18

    at(12)
    assert not late(confirm(c)) and is_step2(c)              # 252 + 30 + 30 = 312
    assert row(c).no_pictures and entry(c) is None
    assert pot() == (252, 30)
    at(13)
    open_plan(c)
    confirm(c)
    assert row(c).no_pictures and entry(c) is None and pot() == (252, 30)
    assert entry(f).state == PictureEntry.OPEN
    text = main_text(world)
    _figures(text)
    assert "Late picture confirmations this month: 1 given pictures, 1 with no room, 0 turned away for Claude." in text


def test_ac5_claude_turned_away_passes_and_both_warnings(world, settings):
    settings.PLANNER_PICTURE_BUDGET_KES = "20000"
    at(1)
    token = start()
    text = main_text(world)
    assert "Picture pot warning" not in text
    at(9)
    settings.PLANNER_CLAUDE_CAP_KES = "1"
    assert late(confirm(token))
    for day in (9, 10, 11):
        at(day)
        assert paused(submit()[1])                           # the Claude pot alone pauses
    text = main_text(world)
    assert "0 given pictures, 0 with no room, 1 turned away for Claude." in text
    assert "either pot paused new plans: 3." in text
    assert "Picture pot warning: either pot paused new plans on 3 of the last 7 days." in text
    picture_money.record_cost(None, Decimal(20001))
    text = main_text(world)
    assert "Picture budget passed by KES 1 on 2027-03-11 10:00." in text
    assert "Free picture room: KES -1." in text


def test_ac5_exactly_1000_of_free_room_does_not_warn(world, settings):
    settings.PLANNER_PICTURE_BUDGET_KES = "1000"
    at(1)
    assert "free room is under" not in main_text(world)
    start()
    assert "free room is under KES 1000" in main_text(world)
