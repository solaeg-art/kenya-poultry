"""TASK-008 (T-019) AC3: the hourly planner job. Plans are deleted 30 days
after the last visit; a "writing" attempt older than 5 minutes is cleared
and counted once as not made, by the job or by a repeat submit or press;
the job runs in every switch state; its run row holds the numbers; the
existing heartbeat alerts when it has not completed for 3 hours. A moved
clock, made-up plans and the stand-in only.
"""
import datetime as dt
import re

import pytest
from django.test import Client

from apps.core import clock, jobs, policy
from apps.core.models import Alert, JobRun
from apps.planner import limits, plans, standin, wording
from apps.planner.models import OutcomeCount, Plan
from tests.planner_plan_fixtures import case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

VALUES = case_by_name("fr002_example")
MINUTE = dt.timedelta(minutes=1)
THIRTY_DAYS = dt.timedelta(days=30)


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    _wipe()
    yield
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def make_plan():
    token = _token()
    Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    return token


def stuck_attempt(token):
    """A row left in "writing" by a worker that died."""
    plan, created = plans.claim(token, VALUES)
    assert created
    return plan


def rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def exists(token):
    return plans.lookup(token) is not None


def not_made():
    return limits.totals()["not_made"]


def run_job():
    return jobs.run_now("planner_sweep")


# ------------------------------------------------------ the table entry

def test_the_job_is_one_hourly_entry_whose_body_lives_in_the_planner_app():
    interval, offset, path = jobs.JOBS["planner_sweep"]
    assert (interval, offset, path) == (jobs.HOUR, 0, "apps.planner.jobs.sweep")


# --------------------------------------------------- 30 days after a visit

def test_plans_more_than_30_days_after_the_last_visit_are_gone_and_younger_ones_stay():
    old, edge, young = make_plan(), make_plan(), make_plan()
    start = clock.now()
    with policy.system_scope("planner test: ageing plans"):
        Plan.objects.filter(token_hash=plans.token_hash(old)).update(last_visit=start - THIRTY_DAYS - MINUTE)
        Plan.objects.filter(token_hash=plans.token_hash(edge)).update(last_visit=start - THIRTY_DAYS + MINUTE)
        Plan.objects.filter(token_hash=plans.token_hash(young)).update(last_visit=start - dt.timedelta(days=1))
    assert run_job() == {"deleted": 1, "cleared": 0}
    assert not exists(old) and exists(edge) and exists(young)
    assert run_job() == {"deleted": 0, "cleared": 0}  # idempotent
    clock.advance(minutes=2)
    assert run_job()["deleted"] == 1 and not exists(edge) and exists(young)


def test_a_visit_keeps_a_plan_alive_for_30_more_days_and_a_link_preview_does_not():
    token = make_plan()
    clock.advance(days=20)
    Client().get(f"/planner/en/p/{token}/", HTTP_USER_AGENT="WhatsApp/2.23.20.0 A")
    Client().post("/planner/en/help/", {"form_token": token})
    clock.advance(days=11)  # 31 days after the submit, 11 after the previews
    run_job()
    assert not exists(token)
    token = make_plan()
    clock.advance(days=20)
    assert wording.text("plan_title", "en") in Client().post(
        "/planner/en/open/", {"form_token": token}).content.decode()
    clock.advance(days=29)  # 49 days after the submit, 29 after the press
    run_job()
    assert exists(token)
    clock.advance(days=2)
    run_job()
    assert not exists(token)


def test_a_large_backlog_is_deleted_in_batches(monkeypatch):
    monkeypatch.setattr(plans, "BATCH", 2)
    for _ in range(5):
        make_plan()
    clock.advance(days=31)
    assert run_job() == {"deleted": 5, "cleared": 0}
    assert rows() == 0


# ------------------------------------------------------ stuck attempts

def test_a_writing_attempt_older_than_5_minutes_is_cleared_once_and_a_younger_one_stays():
    old, young = "a1" * 32, "b2" * 32
    stuck_attempt(old)
    clock.advance(minutes=3)
    stuck_attempt(young)
    clock.advance(minutes=2, seconds=30)  # old: 5.5 minutes, young: 2.5 minutes
    assert run_job() == {"deleted": 0, "cleared": 1}
    assert not exists(old) and exists(young)
    assert not_made() == 1
    assert run_job() == {"deleted": 0, "cleared": 0} and not_made() == 1
    clock.advance(minutes=4)
    assert run_job()["cleared"] == 1 and not exists(young) and not_made() == 2


def test_exactly_inside_5_minutes_stays():
    token = "c3" * 32
    stuck_attempt(token)
    clock.advance(minutes=4, seconds=59)
    assert run_job()["cleared"] == 0 and exists(token) and not_made() == 0


def test_a_repeat_submit_that_meets_a_stuck_attempt_clears_it_counts_it_once_and_asks_for_nothing():
    token = "d4" * 32
    stuck_attempt(token)
    clock.advance(minutes=6)
    response = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert wording.text("message_busy", "en") in response.content.decode()
    assert not exists(token) and not_made() == 1 and standin.count() == 0
    assert limits.totals()["requested"] == 0 and limits.in_use() == 0
    assert run_job()["cleared"] == 0 and not_made() == 1
    # the farmer's next press is a new submit and makes the plan
    response = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert wording.text("plan_title", "en") in response.content.decode()
    assert standin.count() == 1 and exists(token)


def test_a_repeat_submit_meeting_a_younger_attempt_leaves_it_untouched():
    token = "e5" * 32
    plan = stuck_attempt(token)
    clock.advance(minutes=4)
    response = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert wording.text("message_busy", "en") in response.content.decode()
    assert exists(token) and not_made() == 0 and standin.count() == 0
    assert plans.lookup(token).attempt_started_at == plan.attempt_started_at


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_an_open_my_plan_press_that_meets_a_stuck_attempt_clears_it_and_shows_busy(lang):
    token = "f6" * 32
    stuck_attempt(token)
    clock.advance(minutes=6)
    response = Client().post(f"/planner/{lang}/open/", {"form_token": token})
    assert wording.text("message_busy", lang) in response.content.decode()
    assert not exists(token) and not_made() == 1
    again = Client().post(f"/planner/{lang}/open/", {"form_token": token})
    assert wording.text("message_busy", lang) not in again.content.decode() and not_made() == 1


def test_an_open_for_help_press_writes_nothing_even_on_a_stuck_attempt():
    token = "a8" * 32
    stuck_attempt(token)
    clock.advance(minutes=6)
    response = Client().post("/planner/en/help/", {"form_token": token})
    assert wording.text("message_busy", "en") in response.content.decode()
    assert exists(token) and not_made() == 0


def test_the_job_and_a_press_racing_count_one_not_made():
    token = "b9" * 32
    plan = stuck_attempt(token)
    clock.advance(minutes=6)
    # both callers hold the same stale row; only the delete that removed it counts
    assert plans.clear_if_stale(plan) is True
    assert plans.clear_if_stale(plan) is False
    assert run_job()["cleared"] == 0
    assert not_made() == 1


# ------------------------------------------------ the run row, every state

def test_the_job_completes_with_the_switch_off_and_its_run_row_records_the_numbers(settings):
    make_plan()
    stuck_attempt("c0" * 32)
    clock.advance(days=31)
    settings.PLANNER_PUBLIC = False
    assert jobs.run_due(only=["planner_sweep"]) == {"planner_sweep": True}
    run = JobRun.objects.get(job="planner_sweep")
    assert run.ok and run.finished_at is not None
    assert run.counts == {"deleted": 1, "cleared": 1}
    assert rows() == 0 and not_made() == 1


def test_the_job_never_reads_the_switch_and_never_takes_a_call_slot(monkeypatch):
    from apps.planner import views

    def refuse(*args, **kwargs):
        raise AssertionError("the job must not touch this")

    make_plan()
    monkeypatch.setattr(views, "public_on", refuse)
    monkeypatch.setattr(limits, "try_acquire", refuse)
    clock.advance(days=31)
    assert run_job()["deleted"] == 1
    assert limits.in_use() == 0


def test_the_job_runs_once_per_hourly_slot_and_catches_up_later():
    clock.set(clock.eat(2027, 1, 11, 9, 5))
    assert jobs.run_due(only=["planner_sweep"]) == {"planner_sweep": True}
    assert jobs.run_due(only=["planner_sweep"]) == {}
    clock.advance(hours=1)
    assert jobs.run_due(only=["planner_sweep"]) == {"planner_sweep": True}
    assert JobRun.objects.filter(job="planner_sweep", ok=True).count() == 2


# ------------------------------------------------------------ heartbeat

def alerts_of_planner():
    return [a for a in Alert.objects.filter(kind="job_heartbeat_missed") if "planner_sweep" in a.message]


def test_the_existing_heartbeat_alerts_once_3_hours_pass_without_a_completed_run():
    clock.set(clock.eat(2027, 1, 11, 9, 5))
    jobs.run_due(only=["planner_sweep"])
    last = JobRun.objects.filter(job="planner_sweep").latest("started_at").started_at
    limit = last + dt.timedelta(hours=3)
    clock.set(limit - MINUTE)
    jobs.run_now("heartbeats")
    assert alerts_of_planner() == []
    clock.set(limit + MINUTE)
    jobs.run_now("heartbeats")
    assert len(alerts_of_planner()) == 1
