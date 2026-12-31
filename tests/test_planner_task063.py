"""TASK-063 (I-002 SLICE-014, FR-008, FR-014, FR-025, ADR-007, ADR-012,
ADR-019, VER-024, VER-207, VER-220): a Confirm pressed during a harm pause
counts when pressed, and a result that was running when the report came is
held, with the money kept as the rules say.

AC1 the paused press within 7 days, with a failed plan-row write; AC2 after
the release; AC3 a held step 1 (in process, and two web processes); AC4 a held
step 1 over day 7 and a held step 2; AC5 the held-result fixture; the restore.
Made-up data only (CON-004); both stand-ins; no network, no key.
"""
import datetime as dt
import threading
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.test import Client

from apps.core import clock
from apps.planner import (
    claude_money, client, harm, jobs, picture_loop, picture_standin, plans, standin, wording,
)
from apps.planner.models import (
    AddressTurnAwayCount, ClaudeDay, ClaudeEntry, ClaudeEvent, ClaudeMonth, HarmPause,
    HarmTurnAwayCount, OutcomeCount, Picture, PictureDay, PictureEntry, PictureHold, PictureMonth,
    ReportCount, ResultMark, Step2Count,
)
from tests.test_content_backoffice import komy_client
from tests.test_planner_task036 import VALUES, _plain, busy, open_kes, plan_rows, shown, submit
from tests.test_planner_task037 import confirm, open_plan, row
from tests.test_planner_task051_money import CHEAP, states, tick, wipe
from tests.test_planner_task056 import OneWorker

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

RATE = Decimal("100")


def _clean():
    wipe()
    for model in (ResultMark, ReportCount, HarmPause, HarmTurnAwayCount, ClaudeDay, ClaudeEvent,
                  OutcomeCount, AddressTurnAwayCount, Step2Count):
        model.objects.all().delete()


@pytest.fixture(autouse=True)
def planner_world(settings, monkeypatch):
    for name in ("NAKURU_PLANNER_PUBLIC", "NAKURU_PLANNER_STANDIN_DELAY", "NAKURU_PLANNER_STANDIN_MODE",
                 "NAKURU_PLANNER_FRONT_DOOR"):
        monkeypatch.delenv(name, raising=False)
    settings.PLANNER_PUBLIC = True
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_CLAUDE_STEP1_MOST_USD = "0.04"
    settings.PLANNER_CLAUDE_STEP2_MOST_USD = "0.06"
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    settings.PLANNER_PICTURE_LIMIT_KES = "30"
    settings.PLANNER_PICTURE_HOLD_KES = "8"
    at(1, 9)
    picture_loop.stop()
    standin.reset()
    standin.usage("0.03")
    picture_standin.reset()
    picture_standin.configure(usage=CHEAP)
    _clean()
    yield
    picture_loop.stop()
    standin.reset()
    picture_standin.reset()
    _clean()


def at(day, hour, minute=0, month=9):
    clock.set(clock.eat(2027, month, day, hour, minute))


def says(html, key, lang="en"):
    return wording.text(key, lang) in _plain(html)


def held_page(html, token, lang="en"):
    """The held message and the private link, and no part of a result."""
    return (says(html, "message_held", lang) and says(html, "plan_link_line", lang)
            and f"/planner/{lang}/p/{token}/" in html and "<section" not in html
            and wording.text("plan_title", lang) not in _plain(html)
            and wording.text("step2.title", lang) not in _plain(html)
            and "KES" not in _plain(html) and "/confirm/" not in html)


def claude_entry(token):
    return ClaudeEntry.objects.get(ref=row(token).set_aside_ref)


def picture_entry(token):
    return PictureEntry.objects.get(ref=row(token).set_aside_ref)


def pair(token):
    """(state, amount in KES, release time) of the plan's two set-asides."""
    claude, picture = claude_entry(token), picture_entry(token)
    return ((claude.state, claude.usd * RATE, claude.release_at),
            (picture.state, picture.kes, picture.release_at))


def marks(token):
    return set(ResultMark.objects.filter(entry_ref=row(token).set_aside_ref).values_list("kind", flat=True))


def figures():
    """(Claude recorded, set aside, room; pictures recorded, set aside, room)."""
    recorded = ClaudeMonth.objects.get(month=dt.date(2027, 9, 1)).recorded_kes
    pictures_recorded = PictureMonth.objects.get(month=dt.date(2027, 9, 1)).recorded_kes
    pictures_open = sum((e.kes for e in PictureEntry.objects.filter(state=PictureEntry.OPEN)), Decimal(0))
    return (recorded, open_kes(ClaudeEntry.SET_ASIDE), 100 - recorded - open_kes(),
            pictures_recorded, pictures_open, 300 - pictures_recorded - pictures_open)


def money():
    return tuple(list(model.objects.order_by("pk").values()) for model in
                 (ClaudeEntry, PictureEntry, PictureHold, ClaudeMonth, PictureMonth, ClaudeDay, PictureDay))


def requests():
    return standin.count(), len(picture_standin.requests())


def report_during_request(monkeypatch, when=None, before=None):
    """A harm report is recorded while the request waits on the stand-in."""
    real = client.ask

    def ask(*args, **kwargs):
        if before:
            before()
        if when:
            clock.set(when)
        harm.record(harm.HARM)
        return real(*args, **kwargs)

    monkeypatch.setattr(client, "ask", ask)


def end_pause():
    """No resume exists until TASK-065: the test ends the pause itself."""
    HarmPause.objects.all().delete()


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("lang", ["en", "sw"])
def test_ac1_a_paused_confirm_keeps_both_set_asides_and_records_it_on_the_plan(lang):
    at(1, 10)
    token, _ = submit(lang=lang)
    harm.record(harm.HARM)
    at(3, 10)
    asked, recorded = requests(), list(ClaudeMonth.objects.values())
    html = confirm(token, lang)
    assert says(html, "message_pause_confirm", lang) and requests() == asked
    assert pair(token) == (("open", Decimal(6), None), ("open", Decimal(30), None))
    assert marks(token) == {ResultMark.KEPT_IN_PAUSE} and list(ClaudeMonth.objects.values()) == recorded
    plan = row(token)
    assert plan.kept_at == clock.now() == plan.last_visit and plan.outputs["confirm"] == "kept in pause"
    assert plan.state == plan.STATE_PRELIMINARY
    # a second press: the same message, nothing new, no late count
    before = money()
    at(4, 10)
    assert confirm(token, lang) == html and money() == before and row(token).kept_at == plan.kept_at
    at(8, 11)                                   # day 7 plus 1 hour
    jobs.sweep()
    assert money()[:2] == before[:2]


def test_ac1_a_lost_plan_row_write_leaves_both_kept_and_the_tidy_up_copies_the_kept_time(monkeypatch):
    at(1, 10)
    token, _ = submit()
    harm.record(harm.HARM)
    at(3, 10)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up fault")

    with monkeypatch.context() as patch:
        patch.setattr(plans, "_write_pause_confirm", broken)
        assert busy(confirm(token))
    assert pair(token) == (("open", Decimal(6), None), ("open", Decimal(30), None))
    assert row(token).kept_at is None
    jobs.sweep()
    assert row(token).kept_at == clock.eat(2027, 9, 3, 10, 0)
    before = money()
    assert says(confirm(token), "message_pause_confirm") and money() == before
    at(8, 11)
    jobs.sweep()
    assert money()[:2] == before[:2]


def test_ac1_an_open_pair_is_kept_with_no_rate_set():
    from apps.planner.models import ClaudeRate

    at(1, 10)
    token, _ = submit()
    harm.record(harm.HARM)
    ClaudeRate.objects.all().delete()
    assert says(confirm(token), "message_pause_confirm")
    assert claude_entry(token).release_at is None and picture_entry(token).release_at is None


# ------------------------------------------------------------------ AC2

def test_ac2_released_set_asides_get_the_late_checks_at_the_paused_press():
    at(1, 10)
    token, _ = submit()
    harm.record(harm.HARM)
    at(8, 11)
    jobs.sweep()
    old = row(token).set_aside_ref
    ClaudeMonth.objects.filter(month=dt.date(2027, 9, 1)).update(recorded_kes=95)
    before, asked = money(), requests()
    assert says(confirm(token), "message_late")
    after = money()
    assert after[:5] == before[:5] and after[6] == before[6] and requests() == asked
    assert after[5][0]["late_turned_away"] == 1
    assert row(token).state == "preliminary" and row(token).set_aside_ref == old and row(token).kept_at is None
    ClaudeMonth.objects.filter(month=dt.date(2027, 9, 1)).update(recorded_kes=3)
    assert says(confirm(token), "message_pause_confirm") and requests() == asked
    assert row(token).set_aside_ref != old and row(token).kept_at == clock.now()
    assert pair(token) == (("open", Decimal(6), None), ("open", Decimal(30), None))
    assert not ClaudeEntry.objects.filter(kind=ClaudeEntry.HOLD, state="open").exists()
    assert (ClaudeDay.objects.get().late_passed, PictureDay.objects.get().late_pictures) == (1, 1)
    before = money()
    assert says(confirm(token), "message_pause_confirm") and money() == before


def test_ac2_a_failed_picture_check_marks_the_plan_no_pictures_for_good():
    at(1, 10)
    token, _ = submit()
    harm.record(harm.HARM)
    at(8, 11)
    jobs.sweep()
    PictureMonth.objects.update(recorded_kes=280)
    assert says(confirm(token), "message_pause_confirm")
    assert row(token).no_pictures and not PictureEntry.objects.filter(state="open").exists()
    PictureMonth.objects.update(recorded_kes=0)
    confirm(token)
    assert not PictureEntry.objects.filter(state="open").exists()


# ------------------------------------------------------------------ AC3

def test_ac3_a_passing_step_1_reply_is_held(monkeypatch):
    at(1, 10)
    visitor = Client(REMOTE_ADDR="192.0.2.63")
    report_during_request(monkeypatch)
    token, html = submit(visitor)
    assert held_page(html, token)
    assert pair(token) == (("open", Decimal(6), None), ("open", Decimal(30), None))
    assert marks(token) == {ResultMark.HELD} and row(token).outputs["held"] is True
    assert ClaudeMonth.objects.get().recorded_kes == 3 and row(token).kept_at is None
    assert not ClaudeEvent.objects.filter(kind=ClaudeEvent.KEPT).exists()
    before, asked, visited = money(), requests(), row(token).last_visit
    clock.advance(minutes=1)
    assert held_page(visitor.post("/planner/en/help/", {"form_token": token}).content.decode(), token)
    assert held_page(confirm(token), token) and row(token).last_visit == visited
    assert held_page(submit(visitor, token=token)[1], token)
    assert held_page(open_plan(token), token) and row(token).last_visit > visited
    assert held_page(open_plan(token, "sw"), token, "sw")
    assert (money(), requests()) == (before, asked) and marks(token) == {ResultMark.HELD}
    # after the pause the held start still counts toward the address's 5
    monkeypatch.undo()
    end_pause()
    ClaudeMonth.objects.update(recorded_kes=0)
    at(1, 12)
    for _ in range(4):
        assert shown(submit(visitor)[1])
    assert says(submit(visitor)[1], "message_day_limit")


@pytest.mark.parametrize("mode", ["withheld", "error", "silent"])
def test_ac3_a_failed_request_during_the_pause_holds_nothing(settings, monkeypatch, mode):
    at(1, 10)
    if mode == "withheld":
        standin.script("this reply has no layout at all")
    else:
        settings.PLANNER_BUDGET_SECONDS = 1
        standin.behave(standin.ERROR if mode == "error" else standin.SILENT)
    report_during_request(monkeypatch)
    _, html = submit()
    assert busy(html) and plan_rows() == 0 and not ResultMark.objects.exists()
    assert not ClaudeEntry.objects.filter(state="open").exists()
    assert not PictureEntry.objects.filter(state="open").exists()
    counted = OutcomeCount.objects.get()
    assert (counted.withheld, counted.not_made) == ((1, 0) if mode == "withheld" else (0, 1))


def test_ac3_an_opening_while_the_settle_runs_shows_the_held_message(monkeypatch):
    at(1, 10)
    seen, real = [], claude_money.settle
    token = "a" * 64

    def settle(*args, **kwargs):
        seen.append(open_plan(token))
        seen.append(confirm(token))
        return real(*args, **kwargs)

    monkeypatch.setattr(claude_money, "settle", settle)
    report_during_request(monkeypatch)
    _, html = submit(token=token)
    assert held_page(html, token) and len(seen) == 2 and all(held_page(page, token) for page in seen)
    assert marks(token) == {ResultMark.HELD} and row(token).kept_at is None


def test_ac3_a_settle_that_fails_during_the_pause_shows_nothing_and_invents_no_mark(monkeypatch):
    at(1, 10)
    token = "b" * 64

    def broken(*args, **kwargs):
        raise RuntimeError("made-up fault")

    with monkeypatch.context() as patch:
        patch.setattr(claude_money, "settle", broken)
        report_during_request(patch)
        with pytest.raises(RuntimeError):
            submit(token=token)
    assert marks(token) == {ResultMark.PENDING}
    assert held_page(open_plan(token), token)
    assert claude_entry(token).release_at is not None


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac3_two_web_processes_a_report_while_one_waits_on_the_stand_in(monkeypatch):
    clock.reset()                               # the servers read the real clock
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", "6")
    results = {}
    with OneWorker() as first, OneWorker() as second:
        submitter = threading.Thread(target=lambda: results.update(page=first.submit()))
        submitter.start()
        deadline = 0
        while not ResultMark.objects.filter(kind=ResultMark.PENDING).exists():
            submitter.join(0.1)
            deadline += 1
            assert deadline < 300
        harm.record(harm.HARM)
        submitter.join(60)
        assert says(results["page"], "message_held") and not shown(results["page"])
        assert says(second.submit(), "message_pause")
    assert list(ResultMark.objects.values_list("kind", flat=True)) == [ResultMark.HELD]
    assert not ClaudeEntry.objects.filter(state="open", release_at__isnull=False).exists()
    assert not PictureEntry.objects.filter(state="open", release_at__isnull=False).exists()


# ------------------------------------------------------------------ AC4

def test_ac4_a_held_step_1_is_not_released_at_day_7(monkeypatch):
    at(1, 10)
    report_during_request(monkeypatch)
    token, _ = submit()
    before = money()
    at(8, 11)
    jobs.sweep()
    monkeypatch.undo()
    assert money()[:2] == before[:2]


def test_ac4_a_passing_step_2_reply_is_held_and_keeps_its_pictures(monkeypatch):
    at(1, 10)
    token, _ = submit()
    step1 = row(token)
    queue = []
    monkeypatch.setattr(picture_loop, "_dispatch", queue.append)

    def one_picture_made():
        tick()
        picture_loop.make(queue.pop(0))

    report_during_request(monkeypatch, before=one_picture_made)
    html = confirm(token)
    assert held_page(html, token)
    plan = row(token)
    assert plan.state == "preliminary" and "base" not in plan.outputs      # step 1's outputs stay
    assert (plan.result, plan.tables_used) == (step1.result, step1.tables_used)
    assert plan.outputs["held_step2"]["result"] and plan.outputs["held_step2"]["outputs"]["counted"]
    assert marks(token) == {ResultMark.HELD_STEP2}
    assert claude_entry(token).state == "open" and claude_entry(token).release_at is None
    assert claude_entry(token).usd * RATE == 3         # KES 6 less the step 2 cost
    assert ClaudeMonth.objects.get().recorded_kes == 6 and Step2Count.objects.get().count == 1
    while queue:
        picture_loop.make(queue.pop(0))
    assert [state for state, _ in states(token)] == [Picture.MADE] * 3
    sent = len(picture_standin.requests())
    before = money()
    for page in (open_plan(token), confirm(token), submit(token=token)[1]):
        assert held_page(page, token)
    at(9, 10)
    jobs.sweep()
    tick()
    assert money()[:2] == before[:2] and len(picture_standin.requests()) == sent and not queue
    assert Step2Count.objects.get().count == 1 and picture_entry(token).state == "open"
    assert claude_money.report()["held"] == [] and len(claude_money.report()["kept"]) == 1


def test_a_money_settings_change_sizes_a_held_set_aside_like_a_kept_one(settings, monkeypatch):
    at(1, 10)
    with monkeypatch.context() as patch:
        report_during_request(patch)
        held, _ = submit()
    end_pause()
    waiting, _ = submit()                       # unconfirmed: re-sized
    for most in ("0.02", "0.08"):
        settings.PLANNER_CLAUDE_STEP2_MOST_USD = most
        assert claude_money.resize() == (claude_money.RESIZED, 1)
        assert claude_entry(waiting).usd == Decimal(most)
        assert claude_entry(held).usd == Decimal("0.06") and claude_entry(held).release_at is None


def test_only_a_plans_first_step_1_settle_is_held():
    at(1, 10)
    token, _ = submit()                         # the first step 1 has settled
    ref = row(token).set_aside_ref
    before = pair(token)
    # a later step 1 request on the same set-aside (a remake, TASK-066), made up
    hold = ClaudeEntry.objects.create(kind=ClaudeEntry.HOLD, usd=Decimal("0.04"), created_at=clock.now())
    harm.record(harm.HARM)
    assert claude_money.settle(claude_money.Admission(hold.ref, ref, clock.now()), Decimal("0.03"))
    assert pair(token) == before and not marks(token)


def test_komys_page_shows_held_apart_from_kept(monkeypatch, komy):
    at(1, 10)
    token, _ = submit()
    report_during_request(monkeypatch)
    end_pause()
    submit()
    confirm(token)                              # kept during the pause
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    assert "Held until resume (a result kept back by a harm pause): 1, KES 6." in page
    assert "Kept (a Confirm was let through): 1, KES 6." in page
    assert "Picture set-asides held until resume: 1, KES 30." in page
    assert "Picture set-asides confirmed, step 2 not yet shown: 1, KES 30." in page


# ------------------------------------------------------------------ AC5

def test_ac5_the_held_result_fixture_up_to_17_september(monkeypatch):
    ClaudeMonth.objects.create(month=dt.date(2027, 9, 1), recorded_kes=67)
    PictureMonth.objects.create(month=dt.date(2027, 9, 1), budget_kes=300, recorded_kes=180)
    seen = []

    def check(label, *expected):
        got = figures()
        assert got == tuple(Decimal(n) for n in expected), label
        assert got[0] + open_kes() <= 100 and got[3] + got[4] <= 300
        seen.append(f"| {label} | " + " | ".join(format(n.normalize(), "f") for n in got) + " |")

    at(1, 10)
    m, _ = submit()
    check("1 Sep 10:00, M starts", 70, 6, 24, 180, 30, 90)
    at(8, 11)
    jobs.sweep()
    check("8 Sep 11:00, M released", 70, 0, 30, 180, 0, 120)
    at(8, 12)
    k, _ = submit()
    check("8 Sep 12:00, K starts", 73, 6, 21, 180, 30, 90)
    at(8, 12, 5)
    l, _ = submit()
    check("8 Sep 12:05, L starts", 76, 12, 12, 180, 60, 60)
    at(9, 9, 59)
    with monkeypatch.context() as patch:
        report_during_request(patch, when=clock.eat(2027, 9, 9, 10, 0))
        h, html = submit()
    assert held_page(html, h)
    check("9 Sep 10:00, H held", 79, 18, 3, 180, 90, 30)
    asked = requests()
    at(10, 10)
    assert says(confirm(m), "message_late") and row(m).kept_at is None
    check("10 Sep, M presses: late, not kept", 79, 18, 3, 180, 90, 30)
    at(11, 10)
    assert says(confirm(k), "message_pause_confirm")
    check("11 Sep, K presses: kept", 79, 18, 3, 180, 90, 30)
    at(15, 13, 5)
    jobs.sweep()
    check("15 Sep 13:05, L released", 79, 12, 9, 180, 60, 60)
    assert claude_entry(l).state != "open" and claude_entry(k).state == "open"
    at(16, 10, 59)
    jobs.sweep()
    check("16 Sep 10:59, H not released", 79, 12, 9, 180, 60, 60)
    assert claude_entry(h).state == picture_entry(h).state == "open"
    at(17, 10)
    assert says(confirm(l), "message_pause_confirm")
    check("17 Sep, L presses: late checks pass", 79, 18, 3, 180, 90, 30)
    assert requests() == asked
    print("\n".join(seen))


# ------------------------------------------------------- the restore

@pytest.mark.parametrize("lost", ["entries", "state"])
def test_the_restore_reconcile_gives_a_held_plan_its_held_state_back(monkeypatch, lost):
    at(1, 10)
    with monkeypatch.context() as patch:
        report_during_request(patch)
        token, _ = submit()
    ref = row(token).set_aside_ref
    ResultMark.objects.all().delete()
    if lost == "entries":
        ClaudeEntry.objects.filter(ref=ref).delete()
        PictureEntry.objects.filter(ref=ref).delete()
    else:
        ClaudeEntry.objects.filter(ref=ref).update(release_at=clock.now() + dt.timedelta(days=7))
        PictureEntry.objects.filter(ref=ref).update(release_at=clock.now() + dt.timedelta(days=7))
    at(9, 10)
    call_command("reconcile_claude_pot")
    call_command("reconcile_picture_pot")
    assert pair(token) == (("open", Decimal(6), None), ("open", Decimal(30), None))
    assert marks(token) == {ResultMark.HELD} and not ClaudeEvent.objects.filter(kind=ClaudeEvent.KEPT).exists()
    assert held_page(open_plan(token), token)
    before = money()
    call_command("reconcile_claude_pot")
    call_command("reconcile_picture_pot")
    assert money() == before
