"""TASK-066 (I-002 SLICE-014, FR-008, FR-010, FR-012, FR-014, FR-023, FR-025,
ADR-007, ADR-012, ADR-013, ADR-019, VER-024, VER-207, VER-220): after the
resume a removed or noticed result is remade at the farmer's next visit.

AC1 when a remake starts, its bounds and counts; AC2 the money; AC3 a remade
step 2's pictures and notice; AC4 VER-024's kept-then-noticed fixture; AC5 the
withdrawn and variant plans; AC6 a report between the checks, and two web
processes for the last picture room. Made-up data only (CON-004): made-up table
versions, both stand-ins; no network, no key.
"""
import datetime as dt
import threading
import time
from contextlib import contextmanager
from decimal import Decimal

import pytest
from django.db import connections, transaction
from django.test import Client

from apps.core import clock, policy
from apps.planner import (
    check, claude_money, client, findings, harm, jobs, limits, picture_loop, picture_money, picture_standin, plans, resume,
    standin, wording,
)
from apps.planner.models import (
    ClaudeEntry, ClaudeMonth, DailyLimitCount, HarmFinding, HarmPause, OutcomeCount, Picture, PictureEntry,
    PictureHold, PictureLoop, PictureMonth, Plan, RemakeCount, ResultMark, ResumeRun, Step2Count,
)
from tests.planner_plan_fixtures import case_by_name
from tests.test_planner_task036 import _plain, open_kes, state as set_recorded, submit
from tests.test_planner_task037 import confirm, is_step2, open_plan, row
from tests.test_planner_task051_money import states, tick
from tests.test_planner_task056 import OneWorker, _waiting_for_a_lock
from tests.test_planner_task063 import (
    at, figures, marks, money, pair, planner_world, report_during_request, requests, says,
)
from tests.test_planner_task065 import (
    TABLE, Pictures, help_plan, held_step1, held_step2, made_up_word_list, plan_of, signed, use, versions,
)

__all__ = ["planner_world", "signed", "versions"]

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

BROILERS = case_by_name("broilers_only")
NOTICE = "made_corrected_notice"


@pytest.fixture(autouse=True)
def clean(settings):
    settings.PLANNER_CLAUDE_CAP_KES = "1000"
    settings.PLANNER_PICTURE_BUDGET_KES = "3000"
    for model in (HarmFinding, ResumeRun, RemakeCount, DailyLimitCount):
        model.objects.all().delete()
    yield
    for model in (HarmFinding, ResumeRun, RemakeCount, DailyLimitCount):
        model.objects.all().delete()


# ------------------------------------------------------------------ helpers

def find_and_resume(versions, *tokens, held=()):
    """A harm pause, the finding that L1 (used by `tokens`) is wrong, L2
    approved, and the resume."""
    l1 = versions.add("made-up-L1")
    for token in tokens:
        use(token, l1)
    harm.record(harm.HARM)
    findings.record([l1])
    versions.add("made-up-L2")
    assert resume.press() == resume.ENDED


def set_outputs(token, **changes):
    with policy.system_scope("planner test: the plan row's outputs"):
        Plan.objects.filter(pk=row(token).pk).update(outputs={**row(token).outputs, **changes})


def change_inputs(token, **changes):
    """Made-up: the stored answers now give another house."""
    with policy.system_scope("planner test: other answers"):
        Plan.objects.filter(pk=row(token).pk).update(inputs={**row(token).inputs, **changes})


def pictures_of(token):
    with policy.system_scope("planner test: a plan's picture rows"):
        return list(Picture.objects.filter(plan_id=row(token).pk).order_by("number").values(
            "pk", "state", "details", "remake"))


def current(token):
    """No recorded version is one found wrong."""
    return not findings.noticed(row(token).tables_used) and all(v["table"] != TABLE for v in row(token).tables_used)


def remade(html, token, lang="en", step=1):
    title = "plan_title" if step == 1 else "step2.title"
    return (wording.text(title, lang) in _plain(html) and not says(html, "figure_corrected_notice", lang)
            and current(token) and row(token).state == (Plan.STATE_PRELIMINARY if step == 1 else Plan.STATE_STEP2))


def asked():
    return requests()[0]


def outcomes(field):
    return sum(getattr(o, field) for o in OutcomeCount.objects.all())


def remakes():
    return sum(r.count for r in RemakeCount.objects.all())


def within_caps(cap=100, budget=300):
    recorded = sum((m.recorded_kes for m in ClaudeMonth.objects.all()), Decimal(0))
    assert recorded + open_kes() <= cap
    pictures = sum((m.recorded_kes for m in PictureMonth.objects.all()), Decimal(0))
    opened = sum((e.kes for e in PictureEntry.objects.filter(state="open")), Decimal(0))
    held = sum((h.kes for h in PictureHold.objects.filter(state="open")), Decimal(0))
    assert pictures + opened + held <= budget


def made_step2(monkeypatch, token, lang="en"):
    confirm(token, lang)
    assert is_step2(token)
    Pictures(monkeypatch).make()
    assert [s for s, _ in states(token)] == [Picture.MADE] * 3


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("press", [open_plan, confirm], ids=["open", "confirm"])
@pytest.mark.parametrize("kind", ["held step 1", "noticed step 1", "held step 2", "noticed step 2"])
def test_ac1_each_kind_is_remade_at_the_first_counted_visit(monkeypatch, versions, press, kind):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    if kind == "held step 1":
        token = held_step1(monkeypatch, l1)
    elif kind == "held step 2":
        token = held_step2(monkeypatch, plan_of(), l1)
    else:
        token = plan_of()
        if kind == "noticed step 2":
            confirm(token)
        use(token, l1)
        harm.record(harm.HARM)
    findings.record([l1])
    versions.add("made-up-L2")
    assert resume.press() == resume.ENDED
    step = 2 if kind.endswith("2") else 1
    counted = list(Step2Count.objects.values_list("count", flat=True))
    before, requested = asked(), outcomes("requested")
    # neither help nor a link preview nor a repeated submit starts one
    help_plan(token)
    Client().get(f"/planner/en/p/{token}/")
    submit(token=token)
    assert asked() == before and remakes() == 0
    html = press(token)
    assert remade(html, token, step=step) and asked() == before + 1
    assert remakes() == 1 and outcomes("requested") == requested + 1
    assert list(Step2Count.objects.values_list("count", flat=True)) == counted     # FR-010
    assert "remake_due" not in row(token).outputs and "remaking" not in row(token).outputs
    assert (says(html, NOTICE)) == (step == 2)
    if step == 1:
        assert row(token).kept_at is None and "confirm" not in row(token).outputs
        assert "/confirm/" in html
    open_plan(token)
    assert asked() == before + 1 and remakes() == 1


def test_ac1_a_confirm_that_finds_the_remake_already_made_confirms_nothing(monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    real = plans.begin_remake

    def another_press_first(plan, step, mark):
        monkeypatch.setattr(plans, "begin_remake", real)
        open_plan(token)
        return real(plan, step, mark)

    monkeypatch.setattr(plans, "begin_remake", another_press_first)
    before = asked()
    assert "/confirm/" in confirm(token)
    assert asked() == before + 1 and not is_step2(token) and row(token).kept_at is None


@pytest.mark.parametrize("press", [open_plan, confirm], ids=["open", "confirm"])
def test_ac1_a_second_press_while_one_runs_starts_none(monkeypatch, versions, press):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    real, second = client.ask, []

    def while_running(*args, **kwargs):
        second.extend([open_plan(token), confirm(token)])
        return real(*args, **kwargs)

    monkeypatch.setattr(client, "ask", while_running)
    before = asked()
    press(token)
    assert asked() == before + 1 and remakes() == 1
    assert all(says(html, "message_busy") and "<section" not in html for html in second)


def test_ac1_at_most_three_a_plan_in_one_eat_day_and_a_failed_one_keeps_the_plan(versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    old, kept, before = row(token).result, pair(token), asked()
    standin.behave("error")
    for _ in range(4):
        html = open_plan(token)
        assert says(html, "figure_corrected_notice") and "/confirm/" not in html
    assert asked() == before + 3 and remakes() == 3 and outcomes("not_made") == 3
    assert row(token).result == old and [e[0] for e in pair(token)] == [e[0] for e in kept]
    assert confirm(token) and asked() == before + 3
    at(2, 0, 1)
    standin.behave("good")
    assert remade(open_plan(token), token) and asked() == before + 4


def test_ac1_during_a_later_pause_none_starts(versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    harm.record(harm.HARM)
    before, cost = asked(), money()
    for html in (open_plan(token), confirm(token)):
        assert says(html, "figure_corrected_notice") and "/confirm/" not in html
    assert (asked(), money()) == (before, cost) and remakes() == 0


def test_ac1_the_daily_limits_neither_stop_nor_count_a_remake(versions):
    at(1, 10)
    tokens = [plan_of() for _ in range(5)]          # the address is at 5
    find_and_resume(versions, tokens[0])
    day = clock.today_eat()
    DailyLimitCount.objects.update_or_create(day=day, defaults={"starts": limits.DAILY_STARTS})
    before = asked()
    assert remade(open_plan(tokens[0]), tokens[0]) and asked() == before + 1
    assert DailyLimitCount.objects.get(day=day).starts == limits.DAILY_STARTS
    assert says(submit()[1], "message_day_limit")
    from apps.planner import address_limit

    assert list(address_limit._today().values()) == [address_limit.PER_ADDRESS]


@contextmanager
def all_slots_taken():
    other = connections.create_connection("default")
    try:
        with other.cursor() as cursor:
            for slot in range(limits.MAX_CALLS):
                cursor.execute("SELECT pg_advisory_lock(%s, %s)", [limits.LOCK_SPACE, slot])
        yield
    finally:
        other.close()


def test_ac1_the_four_call_limit_applies(versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    before, cost = asked(), money()
    with all_slots_taken():
        assert says(open_plan(token), "figure_corrected_notice")
    assert (asked(), money()) == (before, cost) and remakes() == 0 and outcomes("turned_away") == 1
    assert remade(open_plan(token), token)


def test_ac1_komys_page_counts_remakes_per_day_and_month(versions, signed):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    assert "Plan remakes" not in _plain(signed.get())
    open_plan(token)
    text = _plain(signed.get())
    assert "Plan remakes in 2027-09: 1 requested." in text
    assert "Plan remakes on 2027-09-01: 1 requested." in text


def test_ac1_a_killed_remake_stops_counting_as_running_after_5_minutes_and_its_hold_is_recorded(
        monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)

    def killed(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(client, "ask", killed)
        patch.setattr(plans, "abandon_remake", lambda *a: None)       # a killed process runs nothing more
        patch.setattr(claude_money, "settle_step2", lambda *a, **k: None)
        with pytest.raises(KeyboardInterrupt):
            open_plan(token)
    assert "remaking" in row(token).outputs and ClaudeEntry.objects.filter(kind="hold", state="open").count() == 1
    before = asked()
    assert says(open_plan(token), "message_busy") and asked() == before
    at(1, 10, 20)
    jobs.sweep()
    assert "remaking" not in row(token).outputs and outcomes("not_made") == 1
    assert not ClaudeEntry.objects.filter(kind="hold", state="open").exists()
    assert remade(open_plan(token), token)


# ------------------------------------------------------------------ AC2

def test_ac2_a_released_plans_remade_step_1_takes_only_a_hold(versions):
    at(1, 10)
    token = plan_of()
    at(8, 11)
    jobs.sweep()
    assert open_kes(ClaudeEntry.SET_ASIDE) == 0
    find_and_resume(versions, token)
    recorded = ClaudeMonth.objects.get().recorded_kes
    assert remade(open_plan(token), token)
    assert ClaudeMonth.objects.get().recorded_kes == recorded + 3 and open_kes() == 0
    assert not ClaudeEntry.objects.filter(state="open").exists()


def test_ac2_a_report_during_a_remake_keeps_it_unshown_with_no_mark_and_no_date_changed(monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    old, kept = row(token).result, pair(token)
    with monkeypatch.context() as patch:
        report_during_request(patch)
        html = open_plan(token)
    assert says(html, "message_pause") and f"/planner/en/p/{token}/" in html and "<section" not in html
    assert not ResultMark.objects.exists() and [e[2] for e in pair(token)] == [e[2] for e in kept]
    assert row(token).result == old and row(token).outputs["remade_held"]["result"]
    before = asked()
    assert says(help_plan(token), "figure_corrected_notice")
    assert resume.press() == resume.ENDED
    assert "reply" not in row(token).outputs["remade_held"]
    html = open_plan(token)
    assert remade(html, token) and asked() == before and "remade_held" not in row(token).outputs
    assert [e[2] for e in pair(token)] == [e[2] for e in kept]


def test_ac2_a_kept_back_remake_that_fails_the_check_at_the_resume_is_due_again(monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    with monkeypatch.context() as patch:
        report_during_request(patch)
        open_plan(token)
    monkeypatch.setitem(check._PLAIN, "structural", check._withhold(["the"]))
    assert resume.press() == resume.ENDED and "remade_held" not in row(token).outputs
    assert findings.noticed(row(token).tables_used)


@pytest.mark.parametrize("step", [1, 2])
def test_ac2_a_remake_that_does_not_fit_shows_the_pause_message_with_no_request(monkeypatch, versions, step):
    at(1, 10)
    token = plan_of()
    if step == 2:
        made_step2(monkeypatch, token)
    find_and_resume(versions, token)
    ClaudeMonth.objects.update(recorded_kes=Decimal("999"))
    before, cost = asked(), money()
    html = open_plan(token)
    assert says(html, "message_pause") and f"/planner/en/p/{token}/" in html
    assert (asked(), money()) == (before, cost) and remakes() == 0


def test_ac2_a_remade_step_2_of_a_kept_set_aside_draws_rest_plus_free_room(monkeypatch, versions, settings):
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    at(1, 10)
    l1 = versions.add("made-up-L1")
    token = held_step2(monkeypatch, plan_of(), l1)          # rest KES 3 of the 6
    findings.record([l1])
    versions.add("made-up-L2")
    assert resume.press() == resume.ENDED and pair(token)[0][0] == "open"
    # room for the KES 3 short of the most-cost, and no more
    ClaudeMonth.objects.update(recorded_kes=Decimal("94"))
    standin.usage("0.05")
    assert remade(open_plan(token), token, step=2)
    assert ClaudeMonth.objects.get().recorded_kes == 99 and open_kes() == 0
    within_caps()


# ------------------------------------------------------------------ AC3

def remade_step2(monkeypatch, versions, lang="en", change=None):
    at(1, 10)
    token = plan_of(None, lang)
    made_step2(monkeypatch, token, lang)
    old = pictures_of(token)
    assert all(p["details"] for p in old)
    find_and_resume(versions, token)
    if change:
        change(token)
    sent = requests()[1]
    html = open_plan(token, lang)
    assert remade(html, token, lang, step=2)
    return token, old, sent, html


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_ac3_unchanged_house_details_keep_the_old_pictures_and_ask_for_none(monkeypatch, versions, lang):
    token, old, sent, html = remade_step2(monkeypatch, versions, lang)
    assert pictures_of(token) == old and requests()[1] == sent
    notice = wording.text(NOTICE, lang)
    assert f'<p class="flag">{notice}</p>' in html and html.index("<h1>") < html.index(notice) < html.index("<h2>")
    assert notice in _plain(help_plan(token, lang))
    entry = wording.ENTRIES[NOTICE]
    assert all(text.strip() and not any(c.isdigit() for c in text) for text in entry.values())


def test_ac3_changed_house_details_delete_the_old_pictures_and_want_new_ones(monkeypatch, versions):
    fields = set(picture_standin.requests()[0]) if picture_standin.requests() else None
    token, old, sent, _ = remade_step2(
        monkeypatch, versions, change=lambda t: change_inputs(t, layers="600", budget="3000000",
                                                              length="60", width="30"))
    rows = pictures_of(token)
    assert {p["pk"] for p in rows}.isdisjoint({p["pk"] for p in old}) and all(p["remake"] for p in rows)
    Pictures(monkeypatch).make()
    assert [s for s, _ in states(token)] == [Picture.MADE] * 3 and len(picture_standin.requests()) == sent + 3
    assert {p["details"] for p in pictures_of(token)}.isdisjoint({p["details"] for p in old})
    first, last = picture_standin.requests()[0], picture_standin.requests()[-1]
    assert set(first) == set(last) and (fields is None or set(first) == fields)
    # a shown plan's set-aside was released: each hold came from free room
    assert not PictureHold.objects.filter(state="closed", rest_kes__gt=0).exists()


def test_ac3_pictures_with_no_record_of_what_was_sent_are_made_again(monkeypatch, versions):
    def forget(token):
        with policy.system_scope("planner test: pictures made before this task"):
            Picture.objects.filter(plan_id=row(token).pk).update(details="")

    token, old, _, _ = remade_step2(monkeypatch, versions, change=forget)
    assert {p["pk"] for p in pictures_of(token)}.isdisjoint({p["pk"] for p in old})


def test_ac3_a_remade_picture_is_paid_from_the_rest_first_then_free_room(settings):
    at(1, 10)
    token = plan_of()
    ref = row(token).set_aside_ref
    now = clock.now()
    PictureEntry.objects.filter(ref=ref).update(kes=Decimal("5"))
    with claude_money.transaction.atomic(using="default"):
        claude_money._lock_month(now)
        hold, reason = picture_money.take_hold(ref, False, now, remake=True)
    assert reason is None and (hold.kes, hold.rest_kes) == (8, 5)
    assert PictureEntry.objects.get(ref=ref).kes == 0
    assert picture_money.settle_hold(hold.ref, Decimal("0.02"))            # KES 2
    assert PictureEntry.objects.get(ref=ref).kes == 3                      # the plan's part first


def test_ac3_a_no_pictures_plan_gets_none(monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    plans.mark_no_pictures(row(token))
    confirm(token)
    assert is_step2(token) and states(token) == []
    find_and_resume(versions, token)
    change_inputs(token, layers="600", budget="3000000", length="60", width="30")
    sent = requests()[1]
    assert remade(open_plan(token), token, step=2)
    assert states(token) == [] and requests()[1] == sent


def test_ac3_a_confirm_on_a_remade_step_1_replaces_pictures_of_another_house(monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    standin.behave("error")
    confirm(token)                                      # let through; pictures wanted, no step 2
    standin.behave("good")
    Pictures(monkeypatch).make()
    old = pictures_of(token)
    find_and_resume(versions, token)
    change_inputs(token, layers="600", budget="3000000", length="60", width="30")
    assert remade(open_plan(token), token)
    html = confirm(token)
    assert is_step2(token) and says(html, NOTICE)
    rows = pictures_of(token)
    assert {p["pk"] for p in rows}.isdisjoint({p["pk"] for p in old}) and all(p["remake"] for p in rows)


# ------------------------------------------------------------------ AC4

@pytest.mark.parametrize("confirms", [True, False], ids=["a-W-confirms", "b-W-does-not"])
def test_ac4_the_kept_then_noticed_fixture(monkeypatch, settings, versions, confirms):
    settings.PLANNER_CLAUDE_CAP_KES = "100"
    settings.PLANNER_PICTURE_BUDGET_KES = "300"
    picture_standin.configure(usage={"input_tokens": 10000, "output_tokens": 0})       # KES 8 a picture
    queue = Pictures(monkeypatch)
    month = dt.date(2027, 10, 1)
    ClaudeMonth.objects.create(month=month, recorded_kes=60)
    PictureMonth.objects.create(month=month, budget_kes=300, recorded_kes=150)
    seen = []

    def stated(label, *expected):
        recorded = ClaudeMonth.objects.get(month=month).recorded_kes
        pictures = PictureMonth.objects.get(month=month).recorded_kes
        opened = sum((e.kes for e in PictureEntry.objects.filter(state="open")), Decimal(0))
        got = (recorded, open_kes(ClaudeEntry.SET_ASIDE), 100 - recorded - open_kes(),
               pictures, opened, 300 - pictures - opened)
        assert got == tuple(Decimal(n) for n in expected), (label, got)
        within_caps()
        seen.append(f"| {label} | " + " | ".join(format(n.normalize(), "f") for n in got) + " |")

    def oct_(day, hour, minute=0):
        at(day, hour, minute, month=10)

    l1 = versions.add("made-up-L1")
    oct_(2, 10)
    w, _ = submit()
    use(w, l1)
    stated("2 Oct 10:00, W starts", 63, 6, 31, 150, 30, 120)
    oct_(2, 10, 30)
    v, _ = submit(values=BROILERS)
    stated("2 Oct 10:30, V starts", 66, 12, 22, 150, 60, 90)
    oct_(3, 9)
    harm.record(harm.HARM)
    oct_(4, 10)
    for token in (w, v):
        assert says(confirm(token), "message_pause_confirm")
    oct_(6, 10)
    findings.record([l1])
    assert says(help_plan(w), "figure_corrected_notice") and "withdrawn" in row(w).outputs
    assert "withdrawn" not in row(v).outputs
    oct_(7, 10)
    before = asked()
    html = open_plan(w)
    assert says(html, "figure_corrected_notice") and "/confirm/" not in html and asked() == before
    oct_(9, 11)
    jobs.sweep()
    stated("9 Oct 11:00, W not released", 66, 12, 22, 150, 60, 90)
    oct_(12, 9)
    versions.add("made-up-L2")
    assert resume.press() == resume.ENDED
    standin.usage("0.05")
    assert wording.text("step2.title", "en") in _plain(open_plan(v)) and is_step2(v)
    queue.make()
    assert [s for s, _ in states(v)] == [Picture.MADE] * 3 and states(w) == []
    stated("12 Oct 09:00, resumed; V made", 71, 6, 23, 174, 30, 96)
    assert [release for _, _, release in pair(w)] == [clock.eat(2027, 10, 19, 9)] * 2
    standin.usage("0.03")
    oct_(14, 10)
    before = asked()
    html = open_plan(w)
    assert remade(html, w) and "/confirm/" in html and asked() == before + 1 and states(w) == []
    stated("14 Oct, W's step 1 remade", 74, 6, 20, 174, 30, 96)
    standin.usage("0.05")
    if confirms:
        oct_(16, 10)
        html = confirm(w)
        assert is_step2(w) and says(html, NOTICE) and current(w)
        queue.make()
        assert [s for s, _ in states(w)] == [Picture.MADE] * 3 and marks(w) == set()
        stated("16 Oct, (a) W confirms", 79, 0, 21, 198, 0, 102)
    else:
        for day in (17, 18):
            oct_(day, 10)
            assert "/confirm/" in open_plan(w)
        assert not is_step2(w) and asked() == before + 1
        oct_(19, 10)
        jobs.sweep()
        stated("19 Oct 10:00, (b) W released", 74, 0, 26, 174, 0, 126)
        oct_(20, 10)
        html = confirm(w)
        assert is_step2(w) and says(html, NOTICE) and current(w)
        queue.make()
        assert [s for s, _ in states(w)] == [Picture.MADE] * 3
        stated("20 Oct, (b) W's late press", 79, 0, 21, 198, 0, 102)
    assert Step2Count.objects.count() == 2
    print("\n".join(seen))


# ------------------------------------------------------------------ AC5

def kept_then_noticed(versions):
    """P kept during the pause then withdrawn; Q kept and not noticed."""
    at(1, 10)
    l1 = versions.add("made-up-L1")
    p, q = plan_of(l1), plan_of()
    harm.record(harm.HARM)
    confirm(p)
    confirm(q)
    findings.record([l1])
    versions.add("made-up-L2")
    assert resume.press() == resume.ENDED
    return p, q


@pytest.mark.parametrize("press", [open_plan, confirm], ids=["open", "confirm"])
def test_ac5_a_withdrawn_plan_is_remade_first_and_q_gets_its_step_2(versions, press):
    p, q = kept_then_noticed(versions)
    kept = [e[2] for e in pair(p)]
    before = asked()
    html = press(p)
    assert remade(html, p) and "/confirm/" in html and asked() == before + 1 and states(p) == []
    assert [e[2] for e in pair(p)] == kept and "confirm" not in row(p).outputs
    open_plan(p)
    assert asked() == before + 1 and not is_step2(p)
    assert wording.text("step2.title", "en") in _plain(open_plan(q)) and is_step2(q)
    assert not says(open_plan(q), NOTICE)


def test_ac5_p_confirms_on_day_3_from_the_reserved_amounts_with_no_room_check(monkeypatch, versions):
    p, _ = kept_then_noticed(versions)
    open_plan(p)
    at(3, 10)
    ClaudeMonth.objects.update(recorded_kes=Decimal("5000"))            # far over the cap
    html = confirm(p)
    assert is_step2(p) and says(html, NOTICE) and marks(p) == set() and "withdrawn" not in row(p).outputs
    Pictures(monkeypatch).make()
    assert [s for s, _ in states(p)] == [Picture.MADE] * 3


def test_ac5_a_withdrawn_plan_confirmed_again_in_a_later_pause_is_kept_and_made_after_it(versions):
    p, _ = kept_then_noticed(versions)
    open_plan(p)
    harm.record(harm.HARM)
    assert says(confirm(p), "message_pause_confirm")
    assert marks(p) == {ResultMark.KEPT_IN_PAUSE} and row(p).outputs["confirm"] == "kept in pause"
    assert "withdrawn" not in row(p).outputs and [e[2] for e in pair(p)] == [None, None]
    assert resume.press() == resume.ENDED
    assert wording.text("step2.title", "en") in _plain(open_plan(p)) and is_step2(p)


def test_ac5_r_is_remade_and_released_7_days_after_pause_2(versions):
    at(1, 10)
    l1 = versions.add("made-up-L1")
    r = plan_of(l1)
    harm.record(harm.HARM)
    confirm(r)
    findings.record([])
    assert resume.press() == resume.ENDED
    at(2, 10)
    harm.record(harm.HARM)
    findings.record([l1])
    versions.add("made-up-L2")
    at(3, 10)
    assert resume.press() == resume.ENDED
    assert remade(open_plan(r), r) and not is_step2(r)
    at(10, 9)
    jobs.sweep()
    assert [e[0] for e in pair(r)] == ["open", "open"]
    at(10, 11)
    jobs.sweep()
    assert [e[0] for e in pair(r)] == ["released"] * 2


def test_ac5_a_plan_confirmed_outside_a_pause_is_remade_first_and_then_draws_on_the_kept_amounts(
        monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    standin.usage("0")                              # the failed step 2 costs nothing
    with monkeypatch.context() as patch:
        made_up_word_list(patch, "the")
        confirm(token)
    assert not is_step2(token) and row(token).kept_at and pair(token)[0][1] == 6
    standin.usage("0.03")
    find_and_resume(versions, token)
    before = asked()
    html = confirm(token)                           # the press remakes and confirms nothing
    assert remade(html, token) and asked() == before + 1
    open_plan(token)
    assert asked() == before + 1 and not is_step2(token)
    ClaudeMonth.objects.update(recorded_kes=Decimal("5000"))
    html = confirm(token)
    assert is_step2(token) and says(html, NOTICE) and current(token)


def test_ac5_a_remade_step_2_that_fails_shows_the_old_one_with_its_notice_and_asks_no_picture(
        monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    confirm(token)
    find_and_resume(versions, token)
    standin.behave("error")
    wanted = []
    monkeypatch.setattr("apps.planner.pictures.want_at_visit", lambda *a: wanted.append(a))
    for html in (open_plan(token), confirm(token)):
        assert says(html, "figure_corrected_notice") and not says(html, NOTICE) and is_step2(token)
    assert not wanted and remakes() == 2


@pytest.mark.parametrize("paused", [False, True], ids=["outside a pause", "in a pause"])
@pytest.mark.parametrize("remade_result", [False, True], ids=["not remade", "remade"])
def test_ac5_only_a_confirm_on_a_remade_result_clears_the_withdrawal(paused, remade_result):
    at(1, 10)
    token = plan_of()
    ref = row(token).set_aside_ref
    ResultMark.objects.create(entry_ref=ref, kind=ResultMark.WITHDRAWN, at=clock.now())
    if paused:
        harm.record(harm.HARM)
        verdict, _ = claude_money.confirm_in_pause(ref, remade=remade_result)
    else:
        verdict, _ = claude_money.confirm_admit(ref, remade=remade_result)
    assert verdict == claude_money.OK
    assert (ResultMark.WITHDRAWN in claude_money.marks_of(ref)) == (not remade_result)


# ------------------------------------------------------------------ AC6

def test_ac6_a_report_between_the_fast_checks_and_the_locked_step_stops_the_remake(monkeypatch, versions):
    at(1, 10)
    token = plan_of()
    find_and_resume(versions, token)
    real = claude_money.admit_remake

    def report_first(*args):
        harm.record(harm.HARM)
        return real(*args)

    monkeypatch.setattr(claude_money, "admit_remake", report_first)
    before, cost = asked(), money()
    assert says(open_plan(token), "figure_corrected_notice")
    assert (asked(), money()) == (before, cost) and remakes() == 0 and "remaking" not in row(token).outputs


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac6_two_web_processes_a_submit_and_a_picture_remake_for_the_last_room(monkeypatch, settings):
    clock.reset()                                   # the servers read the real clock
    # the servers run the default money settings; so does this process here
    for name in ("PLANNER_CLAUDE_CAP_KES", "PLANNER_CLAUDE_STEP1_MOST_USD", "PLANNER_CLAUDE_STEP2_MOST_USD",
                 "PLANNER_PICTURE_BUDGET_KES", "PLANNER_PICTURE_LIMIT_KES", "PLANNER_PICTURE_HOLD_KES"):
        setattr(settings, name, None)
    month = clock.now().astimezone(clock.EAT).date().replace(day=1)
    set_recorded(0, month=month)
    PictureMonth.objects.update_or_create(month=month, defaults={"budget_kes": 10000, "recorded_kes": 0})
    queue = []
    monkeypatch.setattr("apps.planner.picture_loop._dispatch", queue.append)

    def post(server, path, token):
        return server.request("POST", path, f"form_token={token}")[1]

    with OneWorker() as first, OneWorker() as second:
        page = first.submit()
        token = page.split('name="token" value="')[1][:64] if 'name="token" value="' in page else (
            page.split('name="form_token" value="')[1][:64])
        post(first, "/planner/en/confirm/", token)
        assert is_step2(token)
        # a finding names a version its step 2 used, and its house is another
        table, version, fingerprint = ("made_up_layer_table", "made-up-L1", "1" * 64)
        use(token, (table, version, fingerprint))
        HarmFinding.objects.create(
            at=clock.now(), versions=[{"table": table, "version": version, "fingerprint": fingerprint}])
        change_inputs(token, layers="600", budget="3000000", length="60", width="30")
        for _ in range(3):
            tick()
            while queue:
                picture_loop.make(queue.pop(0))
        assert [s for s, _ in states(token)] == [Picture.MADE] * 3
        post(first, "/planner/en/open/", token)
        assert not findings.noticed(row(token).tables_used) and [s for s, _ in states(token)] == [Picture.WANTED] * 3
        # One side of the plan's three pictures is left to make, and its plan has
        # no rest: the remake and the new plan both need free picture room.
        with policy.system_scope("planner test: one picture left to make"):
            Picture.objects.filter(plan_id=row(token).pk, number__gt=1).update(state=Picture.FAILED)
        PictureEntry.objects.filter(ref=row(token).set_aside_ref).update(kes=0)
        # free room: one new plan's KES 20 and no more; either side takes enough
        # of it to refuse the other
        opened = picture_money.open_kes(clock.now())
        PictureMonth.objects.update(recorded_kes=Decimal(10000) - opened - picture_money.limit_kes())
        assert picture_money.free_room(clock.now()) == picture_money.limit_kes() == 20
        generation = PictureLoop.objects.get(id=1).generation
        holds = PictureHold.objects.count()
        pages = {}

        def new_plan():
            pages["new"] = second.submit()

        def picture_remake():
            try:
                picture_loop.admit_wanted(generation)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=new_plan), threading.Thread(target=picture_remake)]
        # hold the month row: the submit (a web process) and the remake's
        # picture admission both meet at their locked step
        with transaction.atomic(using="default"):
            ClaudeMonth.objects.select_for_update().get(month=month)
            for thread in threads:
                thread.start()
            deadline = time.monotonic() + 30
            while _waiting_for_a_lock() < 2 and time.monotonic() < deadline:
                time.sleep(0.1)
            assert _waiting_for_a_lock() == 2, "the two do not meet at the money lock"
            assert not pages and PictureHold.objects.count() == holds
        for thread in threads:
            thread.join(60)
        # exactly one side got the last room
        got_plan = wording.text("plan_title", "en") in _plain(pages["new"])
        got_picture = PictureHold.objects.count() == holds + 1
        assert got_plan != got_picture, (got_plan, got_picture)
        if got_picture:
            assert says(pages["new"], "message_pause") and len(queue) == 1
        else:
            assert not queue and states(token)[0] == (Picture.FAILED, picture_money.DID_NOT_FIT)
        assert PictureMonth.objects.get().recorded_kes + picture_money.open_kes(clock.now()) <= 10000
        while queue:
            picture_loop.make(queue.pop(0))
    assert PictureMonth.objects.get().recorded_kes + picture_money.open_kes(clock.now()) <= 10000
