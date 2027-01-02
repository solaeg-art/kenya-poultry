"""TASK-067 (I-002 SLICE-014, FR-008, FR-014, FR-018, FR-023, ADR-007, ADR-013,
ADR-019, VER-013, VER-024, VER-206): the restore way.

AC1 today's count is set to 60 and nothing else changes; AC2 a made-up platform
restore and the runbook's planner steps in order; AC3 the reconcile gives every
plan its kept, held or withdrawn state back; AC4 new pictures after a remake
carry the press's language; AC5 a replaced running picture is counted as such;
AC6 unreadable stored answers at a remake are not a table error.

A platform restore is stood for by taking every row of the platform database's
planner tables at the restore point and writing those rows back later; the plan
and picture rows (planner database) are never touched. Made-up data only
(CON-004): made-up table versions, both stand-ins; no network, no key. The
counts of the rehearsal are printed (run with -s).
"""
import datetime as dt
import io
import logging
from decimal import Decimal

import pytest
from django.apps import apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connections
from django.test import Client

from apps.core import clock, policy
from apps.core.models import Alert
from apps.planner import (
    backoffice, claude_money, client, findings, harm, jobs, picture_client, picture_loop,
    picture_status, plans, resume, standin, step1, step2,
)
from apps.planner.models import (
    ClaudeEntry, ClaudeEvent, ClaudeMonth, ClaudeRate, DailyLimitCount, HarmFinding, HarmPause,
    Picture, PictureCompany, PictureCount, PictureEntry, PictureHold, PictureMonth, RemakeCount,
    ReportCount, ResultMark, ResumeRun, TableErrorCount,
)
from apps.planner.routers import PlannerRouter
from tests.test_planner_task036 import _plain, submit
from tests.test_planner_task037 import confirm, is_step2, open_plan, row
from tests.test_planner_task051_money import states, tick
from tests.test_planner_task063 import (
    RATE, at, marks, money, pair, planner_world, report_during_request, requests, says,
)
from tests.test_planner_task065 import (
    PAGE, Pictures, held_step1, held_step2, plan_of, signed, unpause, use, versions,
)
from tests.test_planner_task066 import change_inputs, find_and_resume, made_step2, remade

__all__ = ["planner_world", "signed", "versions"]

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

DAY = dt.date(2027, 9, 1)
KEPT = ResultMark.KEPT_IN_PAUSE
HELD = ResultMark.HELD
WITHDRAWN = ResultMark.WITHDRAWN
HELD2 = ResultMark.HELD_STEP2
NOTHING_DONE = (0, 0, 0, 0)


@pytest.fixture(autouse=True)
def clean():
    models = (HarmFinding, ResumeRun, RemakeCount, DailyLimitCount, TableErrorCount)
    for model in models:
        model.objects.all().delete()
    yield
    for model in models:
        model.objects.all().delete()


# ------------------------------------------------------------------ helpers

def run(name, *args):
    out = io.StringIO()
    call_command(name, *args, stdout=out)
    return out.getvalue().strip()


def reconciled(pot):
    """(re-created, kept again, released, cleared) as the command printed them;
    the line is the one built before this task."""
    text = run(f"reconcile_{pot}_pot")
    over = {"claude": "recorded cost plus open amounts is over the cap",
            "picture": "recorded picture cost plus open amounts is over the budget"}[pot]
    text = text.removesuffix(
        f"\nWarning: {over}. New plans stay paused until room returns; no confirmed plan was dropped.")
    first = "Picture set-asides" if pot == "picture" else "Set-asides"
    numbers = tuple(int(part.split(": ")[1]) for part in text.rstrip(".").split(". "))
    assert text == (f"{first} re-created: {numbers[0]}. Set-asides kept again: {numbers[1]}. "
                    f"Set-asides released: {numbers[2]}. Running attempts cleared: {numbers[3]}.")
    return numbers


def dump():
    """Every row of every table of both databases, as text."""
    found = {}
    for alias in ("default", "planner"):
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename")
            for (table,) in cursor.fetchall():
                with connections[alias].cursor() as rows:
                    rows.execute(f'SELECT t::text FROM "{table}" t ORDER BY 1')
                    found[alias, table] = [text for (text,) in rows.fetchall()]
    return found


def changed(before, after):
    return sorted(key for key in before if before[key] != after[key])


PLATFORM = [model for model in apps.get_app_config("planner").get_models()
            if model._meta.model_name in PlannerRouter.PLATFORM_MODELS]


def restore_point():
    return {model: list(model.objects.order_by("pk").values()) for model in PLATFORM}


def restore_to(point):
    for model in PLATFORM:
        model.objects.all().delete()
        model.objects.bulk_create([model(**values) for values in point[model]])


def state_of(token):
    """(state and release time of each pot's set-aside, marks)."""
    return tuple((state, release) for state, _, release in pair(token)), marks(token)


def both(state="open", release=None):
    return ((state, release), (state, release))


def kept_confirm(token):
    """A Confirm outside a pause whose step 2 failed: kept, still step 1."""
    standin.behave("error")
    confirm(token)
    standin.behave("good")
    assert not is_step2(token) and row(token).kept_at is not None


def lose(tokens, how):
    """The platform side after a restore to before these states: no mark, no
    kept fact, and each set-aside missing or as it was first written."""
    ResultMark.objects.all().delete()
    ClaudeEvent.objects.filter(kind=ClaudeEvent.KEPT).delete()
    for token in tokens:
        plan = row(token)
        if how == "entries":
            ClaudeEntry.objects.filter(ref=plan.set_aside_ref).delete()
            PictureEntry.objects.filter(ref=plan.set_aside_ref).delete()
        else:
            old = plan.first_start_at + claude_money.RELEASE_AFTER
            ClaudeEntry.objects.filter(ref=plan.set_aside_ref).update(state="open", release_at=old)
            PictureEntry.objects.filter(ref=plan.set_aside_ref).update(state="open", release_at=old)


# ------------------------------------------------------------------ AC1

def test_ac1_only_todays_count_changes_to_60(settings):
    at(1, 10)
    earlier = plan_of()
    yesterday = DAY - dt.timedelta(days=1)
    DailyLimitCount.objects.update_or_create(day=yesterday, defaults={"starts": 41, "turned_away": 2})
    DailyLimitCount.objects.filter(day=DAY).update(starts=23, turned_away=4)
    settings.PLANNER_PUBLIC = False                     # the switch is off
    before = dump()

    assert run("set_restore_day_count", "2027-09-01") == "2027-09-01: count of new plans was 23, now 60."
    after = dump()
    table = ("default", DailyLimitCount._meta.db_table)
    assert changed(before, after) == [table]
    assert len(set(before[table]) - set(after[table])) == 1 == len(set(after[table]) - set(before[table]))
    today = DailyLimitCount.objects.get(day=DAY)
    assert (today.starts, today.turned_away) == (60, 4)

    assert run("set_restore_day_count", "2027-09-01") == "2027-09-01: count of new plans was 60, now 60."
    assert dump() == after

    settings.PLANNER_PUBLIC = True
    asked = requests()
    assert says(submit()[1], "message_day_limit") and requests() == asked
    confirm(earlier)
    assert is_step2(earlier) and requests()[0] == asked[0] + 1
    assert DailyLimitCount.objects.get(day=DAY).starts == 60


@pytest.mark.parametrize("day", ["2027-08-31", "2027-09-02", "today", "2027-13-01"])
def test_ac1_any_other_day_is_refused_and_changes_nothing(day):
    at(1, 10)
    plan_of()
    DailyLimitCount.objects.filter(day=DAY).update(starts=23)
    before = dump()
    with pytest.raises(CommandError, match="Only today|year-month-day"):
        run("set_restore_day_count", day)
    assert dump() == before


def test_ac1_the_day_is_the_east_africa_one_and_a_day_with_no_row_gets_it_with_no_rate():
    at(2, 0, 30)                                        # still 1 September in UTC
    ClaudeRate.objects.all().delete()
    before = dump()
    with pytest.raises(CommandError):
        run("set_restore_day_count", "2027-09-01")
    assert run("set_restore_day_count", "2027-09-02") == "2027-09-02: count of new plans was 0, now 60."
    assert changed(before, dump()) == [("default", DailyLimitCount._meta.db_table)]
    new = DailyLimitCount.objects.get(day=dt.date(2027, 9, 2))
    assert (new.starts, new.turned_away) == (60, 0) and DailyLimitCount.objects.count() == 1


# ------------------------------------------------------------------ AC3

def states_world(monkeypatch, versions):
    """One made-up plan in each state a restore can lose."""
    v1, v2 = versions.add("made-up-L1"), versions.add("made-up-L2")
    at(1, 10)
    plan = {name: plan_of() for name in ("kept", "named", "unnamed", "withdrawn", "held2")}
    kept_confirm(plan["kept"])
    use(plan["withdrawn"], v1)
    use(plan["named"], v2)
    held_step2(monkeypatch, plan["held2"])
    unpause()
    at(2, 10)
    plan["held1"] = held_step1(monkeypatch)
    for name in ("named", "unnamed", "withdrawn"):
        assert says(confirm(plan[name]), "message_pause_confirm")
    findings.record([v1])
    expected = {"kept": set(), "named": {KEPT}, "unnamed": {KEPT}, "withdrawn": {HELD, WITHDRAWN},
                "held1": {HELD}, "held2": {HELD2}}
    for name, token in plan.items():
        assert state_of(token) == (both(), expected[name] | ({KEPT} if name == "withdrawn" else set()))
    return plan, expected, v2


@pytest.mark.parametrize("how", ["entries", "state"])
def test_ac3_the_reconcile_gives_every_plan_its_state_back(monkeypatch, versions, how):
    plan, expected, v2 = states_world(monkeypatch, versions)
    lose(plan.values(), how)
    at(10, 10)                                          # past every first start plus 7 days
    first = reconciled("claude"), reconciled("picture")
    print(f"{how}: first run {first}")
    assert first[0][2] == first[1][2] == 0
    assert (first[0][0], first[1][0]) == ((6, 6) if how == "entries" else (0, 0))
    after = money()
    assert reconciled("claude") == NOTHING_DONE and reconciled("picture") == NOTHING_DONE
    assert money() == after
    jobs.sweep()
    for name, token in plan.items():
        assert state_of(token) == (both(), expected[name]), name
        print(f"{how}: {name}: open, no release time, marks {sorted(expected[name])}")

    # step (5): the re-recorded finding withdraws the kept plan that names it
    findings.record([v2])
    assert state_of(plan["named"]) == (both(), {HELD, WITHDRAWN, KEPT})
    assert "confirm" not in row(plan["named"]).outputs
    assert state_of(plan["unnamed"]) == (both(), {KEPT})
    versions.add("made-up-L3")
    assert resume.press() == resume.ENDED
    # the other one makes step 2 at its first counted visit, with no room check
    ClaudeMonth.objects.update(recorded_kes=Decimal("5000"))
    asked = requests()[0]
    open_plan(plan["unnamed"])
    assert is_step2(plan["unnamed"]) and requests()[0] == asked + 1


def test_ac3_a_plan_the_resume_dated_is_not_held_or_marked_again(monkeypatch, versions):
    plan, _, _ = states_world(monkeypatch, versions)
    versions.add("made-up-L3")
    findings.record([])
    assert resume.press() == resume.ENDED
    before = {name: state_of(token) for name, token in plan.items()}
    money_before = money()
    assert reconciled("claude") == NOTHING_DONE and reconciled("picture") == NOTHING_DONE
    assert {name: state_of(token) for name, token in plan.items()} == before
    assert money() == money_before


# ------------------------------------------------------------------ AC2

def within_limits(label):
    recorded = sum((m.recorded_kes for m in ClaudeMonth.objects.all()), Decimal(0))
    opened = sum((e.usd for e in ClaudeEntry.objects.filter(state="open")), Decimal(0)) * RATE
    pictures = sum((m.recorded_kes for m in PictureMonth.objects.all()), Decimal(0))
    pictures_open = sum((e.kes for e in PictureEntry.objects.filter(state="open")), Decimal(0))
    held = sum((h.kes for h in PictureHold.objects.filter(state="open")), Decimal(0))
    print(f"after {label}: Claude recorded {recorded:.2f} + open {opened:.2f} of 100; "
          f"pictures recorded {pictures:.2f} + open {pictures_open + held:.2f} of 300")
    assert recorded + opened <= 100 and pictures + pictures_open + held <= 300


def harm_records():
    return (list(ReportCount.objects.order_by("pk").values()), list(HarmFinding.objects.order_by("pk").values()),
            list(HarmPause.objects.values()))


def held_both(monkeypatch, token):
    """One report comes while a step 2 of `token` and a new step 1 both run."""
    real, made = client.ask, []

    def during_step2(*args, **kwargs):
        with monkeypatch.context() as patch:
            patch.setattr(client, "ask", real)
            report_during_request(patch)
            made.append(submit()[0])
        return real(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(client, "ask", during_step2)
        confirm(token)
    return made[0]


def found_field(version):
    table, name, fingerprint = version
    return f"{backoffice.FOUND}{table}|{name}|{backoffice._grouped(fingerprint)}"


def test_ac2_the_runbooks_planner_steps_after_a_restore(monkeypatch, settings, versions, signed):
    v1 = versions.add("made-up-L1")
    # a made-up launch record, and a harm record older than the restore point
    with connections["planner"].cursor() as cursor:
        cursor.execute("INSERT INTO planner_picturelaunch (id, launch_time, first_sending_time) "
                       "VALUES (1, '2027-08-20 09:00+00', '2027-08-21 09:00+00')")
    PictureCompany.objects.all().delete()
    at(1, 8)
    harm.record(harm.WRONG_PLAN)
    harm.record(harm.HARM)
    findings.record([])
    assert resume.press() == resume.ENDED
    at(1, 9)
    plan = {name: plan_of() for name in ("unconfirmed", "kept", "withdrawn", "unnamed", "held2")}
    use(plan["withdrawn"], v1)
    at(3, 8)
    plan["today"] = plan_of()
    at(3, 9)
    point = restore_point()
    records_at_point = harm_records()

    # after the restore point: a kept Confirm, a report while two requests run,
    # two Confirms in the pause and a finding
    at(3, 10)
    kept_confirm(plan["kept"])
    plan["held1"] = held_both(monkeypatch, plan["held2"])
    for name in ("withdrawn", "unnamed"):
        assert says(confirm(plan[name]), "message_pause_confirm")
    findings.record([v1])
    expected = {
        "unconfirmed": {()}, "today": {()}, "kept": {()}, "held1": {(HELD,)}, "held2": {(HELD2,)},
        "unnamed": {(KEPT,)}, "withdrawn": {(HELD, WITHDRAWN)}}
    releases = {name: state_of(token)[0] for name, token in plan.items()}
    assert releases["kept"] == releases["held1"] == releases["unnamed"] == both()
    assert releases["unconfirmed"][0][1] == row(plan["unconfirmed"]).first_start_at + claude_money.RELEASE_AFTER

    at(3, 12)
    restore_to(point)
    within_limits("the restore")
    assert harm_records() == records_at_point and not harm.paused()

    # step (1): the switch off, and off until step (7)
    settings.PLANNER_PUBLIC = False
    asked = requests()
    assert "<form" not in submit_closed()

    # step (2): both pots
    first = reconciled("claude"), reconciled("picture")
    second = reconciled("claude"), reconciled("picture")
    print(f"step (2): first run {first}; second run {second}")
    assert second == (NOTHING_DONE, NOTHING_DONE) and first[0][2] == first[1][2] == 0
    for name, token in plan.items():
        assert state_of(token)[0] == releases[name], name
        assert {tuple(sorted(marks(token)))} == {tuple(sorted(kind)) for kind in expected[name]}, name
    within_limits("step (2)")

    # step (3): each UTC day from the restore point's day, for both pots
    for line in (run("record_restore_correction", "2027-09-03", "0.07"),
                 run("record_picture_restore_correction", "2027-09-03", "0.10")):
        print(f"step (3): {line}")
        assert line.startswith("Recorded KES ")
    within_limits("step (3)")

    # step (4): the exact line
    line = run("set_restore_day_count", "2027-09-03")
    print(f"step (4): {line}")
    assert line == "2027-09-03: count of new plans was 1, now 60."
    within_limits("step (4)")

    # step (5): on komy's page: the rate, the harm report and the finding
    assert harm_records() == records_at_point
    for posted in ({"rate": "100"}, {"report": "harm"}, {"finding": "yes", found_field(v1): "on"}):
        assert signed.browser().post(PAGE, posted).status_code == 302
    assert harm.paused() and claude_money.current_rate() == 100
    reports, found, _ = harm_records()
    assert reports[0]["harm"] == records_at_point[0][0]["harm"] + 1
    assert reports[0]["wrong_plan"] == records_at_point[0][0]["wrong_plan"] == 1
    assert found[:-1] == records_at_point[1] and len(found) == len(records_at_point[1]) + 1
    before = money(), {name: state_of(token) for name, token in plan.items()}
    assert findings.run_step() == 0 and findings.finished()
    assert (money(), {name: state_of(token) for name, token in plan.items()}) == before
    within_limits("step (5)")

    # step (6): the times shown are the launch record's; the copy-back writes no later one
    page = _plain(signed.get())
    assert "Launch time held: 2027-08-20T09:00:00Z." in page
    assert "First real sending time held: 2027-08-21T09:00:00Z." in page
    picture_status.record_first_sending()
    assert PictureCompany.objects.get().first_sending_time == dt.datetime(
        2027, 8, 21, 9, tzinfo=dt.timezone.utc)
    print("step (6): launch 2027-08-20T09:00:00Z, first sending 2027-08-21T09:00:00Z, copied back unchanged")
    within_limits("step (6)")

    # step (7): the switch on; the pause is in force and admits nothing
    assert requests() == asked
    settings.PLANNER_PUBLIC = True
    assert says(submit()[1], "message_pause")
    assert says(confirm(plan["unconfirmed"]), "message_pause_confirm") and requests() == asked
    assert DailyLimitCount.objects.get(day=dt.date(2027, 9, 3)).starts == 60
    within_limits("step (7)")

    # later that day komy resumes: the next new plan gets the daily-limit
    # message while a Confirm still runs
    versions.add("made-up-L2")
    assert resume.press() == resume.ENDED
    asked = requests()
    assert says(submit()[1], "message_day_limit") and requests() == asked
    confirm(plan["today"])
    assert is_step2(plan["today"]) and requests()[0] == asked[0] + 1
    assert DailyLimitCount.objects.get(day=dt.date(2027, 9, 3)).starts == 60
    within_limits("the resume, a refused new plan and a Confirm")


def submit_closed():
    """The planner's form address while the switch is off."""
    return Client().get("/planner/en/").content.decode()


# ------------------------------------------------------------------ AC4

def picture_rows(token):
    with policy.system_scope("planner test: a plan's picture rows"):
        return list(Picture.objects.filter(plan_id=row(token).pk).order_by("number")
                    .values("pk", "number", "lang", "state", "remake", "details"))


@pytest.mark.parametrize("house_changes", [True, False], ids=["changed", "unchanged"])
@pytest.mark.parametrize("old,new", [("en", "sw"), ("sw", "en")])
def test_ac4_new_pictures_carry_the_language_of_the_press_that_remade(
        monkeypatch, versions, old, new, house_changes):
    at(1, 10)
    token = plan_of(None, old)
    made_step2(monkeypatch, token, old)
    before = picture_rows(token)
    assert {p["lang"] for p in before} == {old}
    find_and_resume(versions, token)
    if house_changes:
        change_inputs(token, layers="600", budget="3000000", length="60", width="30")
    assert remade(open_plan(token, new), token, new, step=2)
    after = picture_rows(token)
    if house_changes:
        assert [(p["number"], p["lang"], p["remake"]) for p in after] == [(n, new, True) for n in (1, 2, 3)]
        assert {p["pk"] for p in after}.isdisjoint({p["pk"] for p in before})
    else:
        assert after == before


# ------------------------------------------------------------------ AC5

def running_pictures(monkeypatch, versions):
    """A confirmed plan whose pictures are admitted and still being made."""
    at(1, 10)
    token = plan_of()
    confirm(token)
    queue = Pictures(monkeypatch).queue
    tick()
    assert queue and len(queue) == [s for s, _ in states(token)].count(Picture.RUNNING)
    return token, queue


def outcome_counts():
    found = {}
    for outcome, number in PictureCount.objects.values_list("outcome", "count"):
        found[outcome] = found.get(outcome, 0) + number
    return found


def picture_cost():
    return sum((m.recorded_kes for m in PictureMonth.objects.all()), Decimal(0))


def finish_late(monkeypatch, running, outcome=None):
    """The calls held running end now, with a picture or with this failure."""
    if outcome:
        monkeypatch.setattr(picture_client, "send", lambda request: picture_client.Result(outcome, 400))
    for job in running:
        picture_loop.make(job)


@pytest.mark.parametrize("ends", ["made", "own reason"])
def test_ac5_a_picture_a_remake_replaced_is_not_counted_as_its_plan_deleted(
        monkeypatch, versions, signed, ends):
    token, queue = running_pictures(monkeypatch, versions)
    held = list(queue)
    queue.clear()
    find_and_resume(versions, token)
    change_inputs(token, layers="600", budget="3000000", length="60", width="30")
    assert remade(open_plan(token), token, step=2)
    new = picture_rows(token)
    assert not {job.picture_id for job in held} & {p["pk"] for p in new}
    cost, counted = picture_cost(), outcome_counts()
    finish_late(monkeypatch, held, picture_client.CONTENT if ends == "own reason" else None)
    now = outcome_counts()
    added = {name: now[name] - counted.get(name, 0) for name in now if now[name] != counted.get(name, 0)}
    reason = "content" if ends == "own reason" else "picture replaced"
    assert added == {reason: len(held)}
    assert picture_rows(token) == new and not PictureHold.objects.filter(state="open").exists()
    if ends == "made":
        assert picture_cost() > cost
        text = _plain(signed.get())
        assert f"{len(held)} not made ({len(held)} picture replaced)" in text


def test_ac5_a_running_picture_of_a_deleted_plan_is_still_plan_deleted(monkeypatch, versions):
    token, queue = running_pictures(monkeypatch, versions)
    held = list(queue)
    queue.clear()
    assert plans.delete_now(row(token))
    cost = picture_cost()
    finish_late(monkeypatch, held)
    found = outcome_counts()
    assert found["plan deleted"] == len(held) and "picture replaced" not in found
    assert picture_cost() > cost and not PictureHold.objects.filter(state="open").exists()
    with policy.system_scope("planner test: no picture is left"):
        assert not Picture.objects.filter(pk__in=[job.picture_id for job in held]).exists()


# ------------------------------------------------------------------ AC6

FIXED_LINE = "planner remake not made: the stored answers no longer read"


def table_errors():
    return sum(r.count for r in TableErrorCount.objects.all())


def table_alerts():
    return Alert.objects.filter(kind="planner_table_error").count()


@pytest.mark.parametrize("number", [1, 2])
def test_ac6_unreadable_stored_answers_at_a_remake_are_no_table_error(
        monkeypatch, versions, caplog, number):
    at(1, 10)
    token = plan_of()
    if number == 2:
        made_step2(monkeypatch, token)
    find_and_resume(versions, token)
    stored = row(token).inputs
    change_inputs(token, layers="made-up words")
    before = requests(), money(), row(token).outputs, row(token).result
    with caplog.at_level(logging.WARNING):
        page = open_plan(token)
    assert (requests(), money(), row(token).outputs, row(token).result) == before
    assert table_errors() == 0 and table_alerts() == 0
    assert not RemakeCount.objects.exists()
    lines = [r for r in caplog.records if r.name == "apps.planner.remake"]
    assert [r.getMessage() for r in lines] == [FIXED_LINE]
    assert not lines[0].args and not lines[0].exc_info
    assert says(page, "figure_corrected_notice")

    # any other failure of the same computation is still a table gap, same page
    change_inputs(token, **stored)

    def gap(*args, **kwargs):
        raise KeyError("made-up gap")

    monkeypatch.setattr(step1 if number == 1 else step2, "build", gap)
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        assert _plain(open_plan(token)) == _plain(page)
    assert table_errors() == 1 and table_alerts() == 1
    assert FIXED_LINE not in [r.getMessage() for r in caplog.records]
