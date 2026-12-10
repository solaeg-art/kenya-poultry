"""TASK-015 (T-033) AC4, runtime half: the worker's limits list check, the
status record, the gate that closes only new submits, the test fallback,
the ready step's decision and the daily run (ADR-016 (7), (8); packet
Constraints (i) to (x), readiness-028 F-092 and F-093). Made-up tables,
copies and alert channels only (CON-004).
"""
import datetime as dt
import logging
import re
import sys

import pytest
from django.apps import apps as django_apps
from django.core import mail
from django.test import Client

from apps.core import alerts, clock, jobs, policy
from apps.core.models import Alert
from apps.planner import apps as planner_apps
from apps.planner import driftcheck, limitsgate, plans, standin, tables, wording
from apps.planner.models import LimitsCheckStatus, LimitsCount, Plan
from tests.planner_limits_helpers import change_table, clean_overrides, use_copy  # noqa: F401
from tests.test_content_backoffice import komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

VALID = {
    "length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
    "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
    "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
    "ground": "flat_dry", "experience": "first_time",
}


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch, clean_overrides):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()


@pytest.fixture(autouse=True)
def migration_state_restored():
    """Calling the ready step with a migration command's argv switches
    Django's migration state on process-wide (T-026); put it back."""
    yield
    planner_apps._switch_off()


@pytest.fixture
def fallback_off(settings):
    """A copy that is not the test settings: the fallback never applies."""
    settings.ENVIRONMENT = "staging"


def _paragraphs(page):
    main = re.search(r"<main>(.*?)</main>", page, re.S).group(1)
    return re.findall(r"<p>(.*?)</p>", main, re.S)


def _form_open(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return 'name="form_token"' in page


def _submit(lang="en", values=VALID):
    page = Client().get(f"/planner/{lang}/").content.decode()
    found = re.search(r'name="form_token" value="([0-9a-f]{64})"', page)
    token = found.group(1) if found else "0" * 64
    response = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": token})
    return response, token


def _busy(lang="en"):
    return [wording.text("message_busy", lang)]


def _turned_away():
    row = LimitsCount.objects.filter(day=clock.today_eat()).first()
    return row.limits_check_failed if row else 0


def _alerts():
    return Alert.objects.filter(kind="limits list check failed")


def _record():
    return LimitsCheckStatus.objects.filter(fingerprint=limitsgate.current_fingerprint()).first()


# ---------------------------------------------------------- the gate

def test_with_no_record_and_the_fallback_off_the_form_and_the_submit_show_the_busy_message(fallback_off):
    """"Worker not run after a release": no record for the fingerprint."""
    assert not _form_open()
    assert _turned_away() == 1
    page = Client().get("/planner/en/").content.decode()
    assert _paragraphs(page) == _busy()
    assert _turned_away() == 2
    response, _ = _submit()
    assert _paragraphs(response.content.decode()) == _busy()
    assert _turned_away() == 4  # the form page the helper opened, and the submit
    with policy.system_scope("planner test: counting"):
        assert Plan.objects.count() == 0
    assert standin.count() == 0


@pytest.mark.parametrize("environment", ["staging", "production", "local", ""])
def test_with_any_environment_but_test_the_fallback_never_opens_submits(settings, environment):
    settings.ENVIRONMENT = environment
    assert limitsgate.fallback_applies() is False
    assert limitsgate.submits_open() is False
    assert not _form_open()


def test_in_the_plain_test_run_the_sessions_in_process_result_stands_with_no_setup():
    assert limitsgate.fallback_applies() is True
    assert limitsgate._session["result"] is True
    assert limitsgate.submits_open() is True and _form_open()
    response, _ = _submit()
    assert wording.text("plan_title", "en") in response.content.decode()


def test_the_fallback_needs_a_pytest_session_and_no_management_command(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["manage.py", "shell"])
    assert limitsgate.fallback_applies() is False
    monkeypatch.setattr(sys, "argv", ["/usr/bin/django-admin", "check"])
    assert limitsgate.fallback_applies() is False
    monkeypatch.setattr(sys, "argv", ["pytest", "tests"])
    assert limitsgate.fallback_applies() is True
    monkeypatch.delitem(sys.modules, "pytest")
    assert limitsgate.fallback_applies() is False
    monkeypatch.undo()


def test_a_record_for_the_fingerprint_wins_over_the_fallback(settings):
    limitsgate.write_record(limitsgate.current_fingerprint(), False, "copy: length number")
    assert limitsgate.submits_open() is False  # fallback applies, the fail record decides
    limitsgate.write_record(limitsgate.current_fingerprint(), True, "")
    assert limitsgate.submits_open() is True


def test_web_processes_only_read_the_status_they_never_run_the_check(fallback_off, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("a web request ran the check")

    monkeypatch.setattr(driftcheck, "run", forbidden)
    limitsgate.write_record(limitsgate.current_fingerprint(), True, "")
    assert _form_open()
    response, _ = _submit()
    assert wording.text("plan_title", "en") in response.content.decode()


def test_a_pass_opens_a_fail_closes_and_a_later_pass_reopens_with_no_restart(fallback_off):
    assert limitsgate.execute("test") == "pass"
    assert _record().passed and _record().reason == "" and _form_open()
    use_copy(("length,metres,3,30", "length,metres,4,30"))  # a drifted copy: a new fingerprint
    assert not _form_open()  # no record for the new fingerprint yet
    assert limitsgate.execute("test") == "fail"
    assert not _record().passed and _record().reason == "copy: length number"
    assert not _form_open()
    assert _turned_away() == 2
    from apps.planner import validator

    validator.set_copy_override(None)  # a release that fixes the cause
    assert _form_open()  # the old fingerprint's pass still stands: no restart, no wait
    # the same fingerprint failing and then passing again
    limitsgate.write_record(limitsgate.current_fingerprint(), False, "copy: width number")
    assert not _form_open()
    assert limitsgate.execute("daily check") == "pass"
    assert _form_open()


def test_a_new_fingerprint_after_a_release_stays_closed_until_the_worker_passes_it(fallback_off):
    limitsgate.execute("start-up check")
    assert _form_open()
    change_table("house", "space_per_bird,m2_per_bird,0.15", "space_per_bird,m2_per_bird,0.2")
    use_copy(unaffected=("house",))
    assert not _form_open()  # a new fingerprint with no record: the worker has not run
    assert limitsgate.execute("start-up check") == "pass"
    assert _form_open()


def test_only_new_submits_are_closed_every_other_page_and_the_jobs_keep_working(fallback_off, world):
    # a plan made while the gate is open
    limitsgate.execute("start-up check")
    response, token = _submit()
    assert wording.text("plan_title", "en") in response.content.decode()
    LimitsCheckStatus.objects.all().delete()  # now no current pass
    assert not _form_open()
    link = Client().get(f"/planner/en/p/{token}/")
    assert wording.text("link_open_button", "en") in link.content.decode()
    opened = Client().post("/planner/en/open/", {"form_token": token})
    assert wording.text("plan_title", "en") in opened.content.decode()
    helped = Client().post("/planner/en/help/", {"form_token": token})
    assert wording.text("plan_title", "en") in helped.content.decode()
    page = komy_client(Client(), world.komy).get("/komy/planner/")
    assert page.status_code == 200 and "no current pass" in page.content.decode()
    assert Client().get("/").status_code == 200
    assert jobs.run_now("planner_sweep")["deleted"] == 0
    assert _turned_away() >= 1


def test_the_same_holds_with_the_environment_overridden_to_production(settings):
    settings.ENVIRONMENT = "production"
    assert not _form_open() and _turned_away() == 1
    assert limitsgate.execute("start-up check") == "pass"
    assert _form_open()
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    assert limitsgate.execute("daily check") == "fail" and not _form_open()
    assert _alerts().count() == 1


# ------------------------------------------------ the record and the alert

def test_a_fail_writes_one_record_and_one_alert_a_day_with_the_dedupe_key(fallback_off):
    use_copy(("lowest_band,band,k200k_to_500k,", "lowest_band,band,over_500k,"))
    assert limitsgate.execute("start-up check") == "fail"
    record = _record()
    assert not record.passed and record.reason == "copy: lowest band" and record.release
    assert LimitsCheckStatus.objects.count() == 1
    alert = _alerts().get()
    assert alert.dedupe_key == f"limits list check failed:{clock.today_eat().isoformat()}"
    assert [m for m in mail.outbox if "limits list check failed" in m.subject]
    # a second release failing on the same day is not alerted again
    use_copy(("lowest_band,band,k200k_to_500k,", "lowest_band,band,over_500k,"), ("width,metres,2,12", "width,metres,3,12"))
    assert limitsgate.execute("start-up check") == "fail"
    assert _alerts().count() == 1 and LimitsCheckStatus.objects.count() == 2
    clock.advance(days=1)
    assert limitsgate.execute("daily check") == "fail"
    assert _alerts().count() == 2


def test_a_run_stopped_at_the_time_limit_writes_a_fail_and_alerts(fallback_off, monkeypatch):
    monkeypatch.setattr(limitsgate, "TIME_LIMIT", 0)
    assert limitsgate.execute("start-up check") == "fail"
    assert _record().reason == "time limit" and not _record().passed
    assert _alerts().count() == 1


def test_the_measured_run_on_the_made_up_tables_is_far_inside_five_minutes(fallback_off):
    import time

    started = time.monotonic()
    assert limitsgate.execute("start-up check") == "pass"
    seconds = time.monotonic() - started
    print(f"worker drift-check run (check, record): {seconds:.2f} seconds")
    assert seconds < limitsgate.TIME_LIMIT == 300


def _log_lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "apps.planner.limitsgate"]


def test_an_error_in_the_check_writes_a_fail_error_record_still_tries_the_alert_and_logs_one_line(
        fallback_off, monkeypatch, caplog):
    def boom(**kwargs):
        raise RuntimeError("secret detail that must not be logged")

    monkeypatch.setattr(driftcheck, "run", boom)
    with caplog.at_level(logging.INFO):
        assert limitsgate.execute("start-up check") == "fail"
    assert _record().reason == "fail: error" and not _record().passed
    assert _alerts().count() == 1  # F-092: the alert is still attempted
    assert _log_lines(caplog) == ["limits check step start-up check failed: RuntimeError"]
    assert "secret detail" not in caplog.text


def test_an_error_in_the_record_write_leaves_no_record_attempts_the_alert_and_logs_one_line(
        fallback_off, monkeypatch, caplog):
    def boom(*args, **kwargs):
        raise OSError("no table")

    monkeypatch.setattr(limitsgate, "write_record", boom)
    with caplog.at_level(logging.INFO):
        assert limitsgate.execute("start-up check") == "no record"  # the check passed, no record written
    assert _record() is None and not _form_open()  # no record: new submits stay closed
    assert _log_lines(caplog) == ["limits check step start-up check failed: OSError"]
    assert _alerts().count() == 1  # F-092: the alert is attempted though the check passed
    Alert.objects.all().delete()
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    caplog.clear()
    with caplog.at_level(logging.INFO):
        assert limitsgate.execute("start-up check") == "no record"
    assert _alerts().count() == 1  # a failed check is alerted though the record could not be written
    assert _log_lines(caplog) == ["limits check step start-up check failed: OSError"]


def test_an_error_in_the_alert_is_caught_too_and_the_record_stays(fallback_off, monkeypatch, caplog):
    def boom(*args, **kwargs):
        raise ConnectionError("mail down")

    monkeypatch.setattr(alerts, "send", boom)
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    with caplog.at_level(logging.INFO):
        assert limitsgate.execute("daily check") == "fail"
    assert not _record().passed and _record().reason == "copy: width number"
    assert _log_lines(caplog) == ["limits check step daily check failed: ConnectionError"]


def test_an_unreadable_copy_is_a_fail_error_with_no_record_to_key_but_an_alert(fallback_off, monkeypatch, caplog):
    from apps.planner import validator

    validator.set_copy_override(b"not a table at all")
    with caplog.at_level(logging.INFO):
        assert limitsgate.execute("start-up check") == "no record"
    assert LimitsCheckStatus.objects.count() == 0  # no fingerprint to key a record by
    assert _alerts().count() == 1 and not limitsgate.submits_open()
    assert len(_log_lines(caplog)) >= 1 and all("start-up check failed" in l for l in _log_lines(caplog))


def test_a_table_missing_for_the_record_is_caught_and_the_alert_goes_on(fallback_off, monkeypatch, caplog):
    monkeypatch.setattr(LimitsCheckStatus.objects, "update_or_create",
                        lambda **kw: (_ for _ in ()).throw(RuntimeError("relation does not exist")))
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    with caplog.at_level(logging.INFO):
        assert limitsgate.execute("start-up check") == "no record"
    assert _alerts().count() == 1
    assert _log_lines(caplog) == ["limits check step start-up check failed: RuntimeError"]


# ------------------------------------------------------------ komy's page

def test_komys_page_shows_the_latest_record_its_age_and_stale(fallback_off, world):
    komy = komy_client(Client(), world.komy)
    assert "Limits list check: no current pass." in komy.get("/komy/planner/").content.decode()
    limitsgate.execute("start-up check")
    text = komy.get("/komy/planner/").content.decode()
    assert "Limits list check: pass" in text and "age 0 h 0 min" in text and "stale" not in text
    assert limitsgate.current_fingerprint()[:12] in text
    clock.advance(hours=25)  # a new sign-in each time: komy's session is short
    komy = komy_client(Client(), world.komy)
    assert "age 25 h 0 min" in komy.get("/komy/planner/").content.decode()
    assert "stale" not in komy.get("/komy/planner/").content.decode()
    clock.advance(hours=2)
    komy = komy_client(Client(), world.komy)
    text = komy.get("/komy/planner/").content.decode()
    assert "age 27 h 0 min" in text and "stale" in text
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    limitsgate.execute("daily check")
    text = komy_client(Client(), world.komy).get("/komy/planner/").content.decode()
    assert "Limits list check: fail" in text and "copy: width number" in text


# --------------------------------------------------------- the ready step

@pytest.mark.parametrize("argv,process,environment,pytest_loaded,expected", [
    (["manage.py", "worker"], "worker", "staging", False, "worker"),
    (["manage.py", "worker", "--once"], "worker", "production", False, "worker"),
    (["manage.py", "worker"], "web", "staging", False, None),
    (["manage.py", "worker"], "owner", "staging", False, None),
    (["manage.py", "runserver"], "worker", "staging", False, None),  # a shell or other command in the worker
    (["manage.py", "shell"], "worker", "staging", False, None),
    (["gunicorn", "config.wsgi"], "web", "staging", False, None),
    (["manage.py", "migrate"], "worker", "test", True, None),
    (["manage.py", "makemigrations", "--check"], "owner", "test", True, None),
    (["manage.py", "sqlmigrate", "planner", "0006"], "owner", "test", True, None),
    (["manage.py", "migrate"], "owner", "staging", False, None),
    (["/venv/bin/pytest", "tests"], "owner", "test", True, "session"),
    (["manage.py", "check"], "owner", "test", True, None),  # the test settings, run by manage.py
    (["/venv/bin/pytest", "tests"], "owner", "staging", True, None),
    (["/venv/bin/pytest", "tests"], "owner", "production", True, None),
    (["/venv/bin/pytest", "tests"], "owner", "test", False, None),
])
def test_the_ready_steps_decision(argv, process, environment, pytest_loaded, expected):
    modules = {"pytest": object()} if pytest_loaded else {}
    assert planner_apps.startup_decision(argv, process, environment, modules) == expected


@pytest.fixture
def ready_probe(monkeypatch):
    calls = {"startup": 0, "session": 0}
    monkeypatch.setattr(limitsgate, "startup", lambda: calls.__setitem__("startup", calls["startup"] + 1))
    monkeypatch.setattr(limitsgate, "run_session", lambda: calls.__setitem__("session", calls["session"] + 1))
    return calls


@pytest.mark.parametrize("argv,process,expected", [
    (["manage.py", "worker"], "worker", 1), (["manage.py", "worker"], "web", 0),
    (["manage.py", "worker"], "owner", 0), (["manage.py", "migrate"], "worker", 0),
    (["manage.py", "shell"], "worker", 0)])
def test_the_ready_step_runs_the_start_up_check_only_for_the_worker_command_in_a_worker(
        ready_probe, monkeypatch, settings, argv, process, expected):
    settings.ENVIRONMENT = "staging"
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setenv("NAKURU_PROCESS", process)
    django_apps.get_app_config("planner").ready()
    assert ready_probe["startup"] == expected and ready_probe["session"] == 0


def test_the_ready_step_runs_the_session_check_only_under_the_test_settings_in_pytest(
        ready_probe, monkeypatch, settings):
    monkeypatch.setattr(sys, "argv", ["/venv/bin/pytest", "tests"])
    monkeypatch.setenv("NAKURU_PROCESS", "owner")
    django_apps.get_app_config("planner").ready()
    assert ready_probe == {"startup": 0, "session": 1}
    settings.ENVIRONMENT = "production"
    django_apps.get_app_config("planner").ready()
    assert ready_probe == {"startup": 0, "session": 1}


def test_an_error_in_the_start_up_step_never_stops_the_worker_loop(monkeypatch, settings, caplog):
    settings.ENVIRONMENT = "staging"
    monkeypatch.setattr(sys, "argv", ["manage.py", "worker"])
    monkeypatch.setenv("NAKURU_PROCESS", "worker")

    def boom():
        raise RuntimeError("worker start-up")

    monkeypatch.setattr(limitsgate, "startup", boom)
    with caplog.at_level(logging.INFO):
        django_apps.get_app_config("planner").ready()  # returns: the job loop then starts
    assert _log_lines(caplog) == ["limits check step start-up check failed: RuntimeError"]


def test_the_worker_start_up_check_writes_the_record_and_alerts_with_each_error_caught(
        monkeypatch, settings, caplog):
    """Through the real step: a pass record on a good copy, a fail record
    and one alert on a bad one, both with the process marker and command."""
    settings.ENVIRONMENT = "staging"
    monkeypatch.setattr(sys, "argv", ["manage.py", "worker", "--once"])
    monkeypatch.setenv("NAKURU_PROCESS", "worker")
    django_apps.get_app_config("planner").ready()
    assert _record().passed
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    django_apps.get_app_config("planner").ready()
    assert not _record().passed and _alerts().count() == 1


# --------------------------------------------------------------- the daily run

def _expired_plan():
    page = Client().get("/planner/en/").content.decode()
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    Client().post("/planner/en/submit/", {**VALID, "form_token": token})
    with policy.system_scope("planner test: ageing a plan"):
        Plan.objects.update(last_visit=clock.now() - dt.timedelta(days=31))
    return token


def test_the_daily_run_is_on_the_first_sweep_of_each_eat_day_only(fallback_off):
    first = jobs.run_now("planner_sweep")
    assert first == {"deleted": 0, "cleared": 0, "limits_check": "pass"}
    assert _record().passed
    assert jobs.run_now("planner_sweep") == {"deleted": 0, "cleared": 0}  # not again the same EAT day
    clock.advance(hours=3)
    assert "limits_check" not in jobs.run_now("planner_sweep")
    clock.advance(days=1)
    assert jobs.run_now("planner_sweep")["limits_check"] == "pass"


def test_the_daily_run_alerts_on_a_fail_and_a_later_pass_reopens(fallback_off):
    use_copy(("width,metres,2,12", "width,metres,3,12"))
    assert jobs.run_now("planner_sweep")["limits_check"] == "fail"
    assert not _form_open() and _alerts().count() == 1
    from apps.planner import validator

    validator.set_copy_override(None)
    clock.advance(days=1)
    assert jobs.run_now("planner_sweep")["limits_check"] == "pass"
    assert _form_open()


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_an_error_in_the_daily_run_does_not_stop_the_deletion_and_clearing(settings, monkeypatch, caplog, environment):
    settings.ENVIRONMENT = environment
    limitsgate.write_record(limitsgate.current_fingerprint(), True, "")
    token = _expired_plan()
    assert plans.lookup(token) is not None
    LimitsCheckStatus.objects.all().delete()

    def boom(**kwargs):
        raise RuntimeError("daily")

    monkeypatch.setattr(driftcheck, "run", boom)
    with caplog.at_level(logging.INFO):
        counts = jobs.run_now("planner_sweep")
    assert counts["deleted"] == 1 and counts["cleared"] == 0 and counts["limits_check"] == "fail"
    assert plans.lookup(token) is None
    assert _record().reason == "fail: error" and _alerts().count() == 1
    assert _log_lines(caplog) == ["limits check step daily check failed: RuntimeError"]


def test_the_daily_run_is_skipped_under_the_test_fallback_so_the_job_tests_are_unchanged():
    assert jobs.run_now("planner_sweep") == {"deleted": 0, "cleared": 0}
    assert LimitsCheckStatus.objects.count() == 0


def test_an_error_while_looking_up_the_record_does_not_stop_the_sweep(fallback_off, monkeypatch, caplog):
    monkeypatch.setattr(limitsgate, "read_record", lambda fingerprint: (_ for _ in ()).throw(RuntimeError("db")))
    with caplog.at_level(logging.INFO):
        counts = jobs.run_now("planner_sweep")
    assert counts["deleted"] == 0 and "limits_check" in counts


# --------------------------------------------------------------- the fingerprint

def test_the_fingerprint_follows_the_copy_and_the_four_engine_tables(fallback_off):
    base = limitsgate.current_fingerprint()
    assert limitsgate.current_fingerprint() == base and len(base) == 64
    change_table("budget_birds", "under_200k,50", "under_200k,60")
    assert limitsgate.current_fingerprint() == base  # a table the copy does not read
    tables.set_override("budget_birds", None)
    for name, old, new in (("house_ranges", "length,metres,2,30", "length,metres,2,29"),
                           ("sketch_sizes", "feed_store,3,2", "feed_store,3,3"),
                           ("placement", "sloping,feed_store,beside,bottom", "sloping,feed_store,far,bottom"),
                           ("house", "house_width,metres,6", "house_width,metres,7")):
        change_table(name, old, new)
        assert limitsgate.current_fingerprint() != base, name
        tables.set_override(name, None)
    use_copy(("length,metres,3,30", "length,metres,3,31"))
    assert limitsgate.current_fingerprint() != base
