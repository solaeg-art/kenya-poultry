"""TASK-011 (T-021) AC4: the daily log-age job. With a made-up status file it
raises exactly one alert, through the existing alert function, when the
oldest log entry is over 6 days old, when the file is missing, or when the
timer's run time is over 2 days old; none at the limits; the alert and the
run record carry ages and times only; one run record per run, none removed;
the job is in the worker's list and the existing heartbeat covers it.
Made-up data and the test clock only.
"""
import datetime as dt
import re

import pytest

from apps.content import logage
from apps.core import clock, jobs
from apps.core.models import Alert, JobRun

pytestmark = pytest.mark.django_db

SECOND = dt.timedelta(seconds=1)
DAY = dt.timedelta(days=1)


@pytest.fixture
def status(tmp_path, monkeypatch):
    path = tmp_path / "status"
    monkeypatch.setenv("NAKURU_LOG_STATUS_FILE", str(path))

    def write(age, ran):
        path.write_text(f"oldest_entry_age_seconds={int(age.total_seconds())}\n"
                        f"run_at={ran.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")
    return write


def alerts():
    return list(Alert.objects.filter(kind="log_age"))


def test_it_is_one_daily_entry_in_the_workers_list():
    interval, offset, path = jobs.JOBS["log_age"]
    assert (interval, path) == (jobs.DAY, "apps.content.logage.check")
    assert offset == 4 * jobs.HOUR  # after the timer's 03:30 Nairobi run


def test_no_alert_at_the_limits(status):
    status(dt.timedelta(days=6), clock.now() - 2 * DAY)
    counts = jobs.run_now("log_age")
    assert alerts() == [] and counts["alerted"] is False


@pytest.mark.parametrize("age,ran_ago", [
    (dt.timedelta(days=6) + SECOND, dt.timedelta(hours=3)),
    (dt.timedelta(days=1), 2 * DAY + SECOND),
])
def test_one_alert_over_a_limit(status, age, ran_ago):
    status(age, clock.now() - ran_ago)
    counts = jobs.run_now("log_age")
    assert len(alerts()) == 1 and counts["alerted"] is True


def test_one_alert_when_the_file_is_missing_and_the_record_says_so(status):
    counts = jobs.run_now("log_age")
    assert len(alerts()) == 1
    assert counts == {"oldest_entry_age_seconds": "missing", "timer_run_at": "missing", "alerted": True}


def test_an_unreadable_file_counts_as_missing(status, tmp_path):
    (tmp_path / "status").write_text("oldest_entry_age_seconds=abc\nrun_at=yesterday\n")
    assert jobs.run_now("log_age")["timer_run_at"] == "missing" and len(alerts()) == 1


def test_both_problems_still_raise_one_alert(status):
    status(7 * DAY, clock.now() - 3 * DAY)
    jobs.run_now("log_age")
    assert len(alerts()) == 1


def test_alert_text_holds_no_address_and_no_personal_data(status):
    status(7 * DAY, clock.now() - 3 * DAY)
    jobs.run_now("log_age")
    text = alerts()[0].message
    assert not re.search(r"\d+\.\d+\.\d+\.\d+|[0-9a-f:]{2,}:[0-9a-f:]{2,}|\+\d{6,}|@", text)
    assert "7 days" in text and "3 days" in text


def test_every_run_keeps_its_own_record_with_what_it_read(status):
    ran = clock.now() - dt.timedelta(hours=1)
    status(dt.timedelta(days=3), ran)
    jobs.run_due(only={"log_age"})
    first = JobRun.objects.get(job="log_age")
    assert first.ok and first.counts == {"oldest_entry_age_seconds": 3 * 86400,
                                          "timer_run_at": ran.astimezone(dt.timezone.utc).isoformat(),
                                          "alerted": False}
    clock.advance(days=1)
    jobs.run_due(only={"log_age"})  # now no file update: the run time is 1 day 1 hour old, still fine
    clock.advance(days=2)
    jobs.run_due(only={"log_age"})  # run time 3 days 1 hour old: alert
    runs = list(JobRun.objects.filter(job="log_age").order_by("started_at"))
    assert len(runs) == 3 and runs[0].id == first.id
    assert [r.counts["alerted"] for r in runs] == [False, False, True]
    assert len(alerts()) == 1


def test_recent_runs_are_listed_in_plain_words(status):
    assert "No run yet" in logage.recent_runs_text()
    status(dt.timedelta(days=3, hours=5), clock.now() - dt.timedelta(hours=1))
    jobs.run_due(only={"log_age"})
    text = logage.recent_runs_text()
    assert "finished" in text and "3 days 5 hours" in text and "no alert" in text


def test_the_existing_heartbeat_alerts_when_the_job_stops(status):
    status(dt.timedelta(days=1), clock.now())
    jobs.run_due(only={"log_age"})
    clock.advance(days=1, hours=2)
    jobs.heartbeats()
    assert not Alert.objects.filter(kind="job_heartbeat_missed", dedupe_key="log_age").exists()
    clock.advance(seconds=1)
    jobs.heartbeats()
    assert Alert.objects.filter(kind="job_heartbeat_missed", dedupe_key="log_age").count() == 1
