"""TASK-071 (I-002 SLICE-015, ADR-025, VER-221, VER-202, F-149): every SMTP
send gives up after 10 silent seconds; a planner alert sent inside a farmer's
request is whole or nothing; each web process sends one alert of a kind at a
time and holds a failed kind back for 15 minutes.

Made-up data only, made-up mail servers on loopback, both AI stand-ins, no
key and no network. AC1 to AC4 run in the build. The two timed server runs
(AC5 and AC6, about 12 minutes) run only when asked:

    NAKURU_PLANNER_ALERT_RUNS=1 NAKURU_ENV_FILE=... python -m pytest \\
        tests/test_planner_task071.py -k server_run -s --create-db
"""
import datetime as dt
import http.client
import importlib
import logging
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

import pytest
from django.apps import apps
from django.db import connections

from apps.core import alerts as core_alerts, clock, jobs, policy
from apps.core.models import Alert, JobRun
from apps.planner import (
    address_limit, alert_hold, claude_alerts, claude_money, client, limits, standin, step1, tableerror,
)
from apps.planner.models import (
    AddressTurnAwayCount, ClaudeSettings, DailyLimitCount, OutcomeCount, TableErrorCount,
)
from apps.sms.models import OutboxMessage
from tests import factories
from tests.planner_task071_mail import HOST, AnsweringServer, SilentServer, point_at
from tests.planner_task071_server import REFUSAL, UNKNOWN_DOOR
from tests.test_planner_concurrency import ROOT
from tests.test_planner_logs import LoggedServer
from tests.test_planner_task036 import VALUES, _wipe, busy, submit
from tests.test_planner_task057 import DOOR, FIRST, visitor
from tests.test_planner_threads import (
    ENV_VALUES, Browser, helper_phone, server_process_report, sign_in,
)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)

RUN = os.environ.get("NAKURU_PLANNER_ALERT_RUNS") == "1"
FRONT_DOOR_KINDS = (address_limit.MISSING_KIND, address_limit.UNKNOWN_KIND)
REQUEST_KINDS = (claude_alerts.KIND_REFUSAL, *FRONT_DOOR_KINDS, "planner_table_error",
                 "planner_settings_changed")
MINUTES_16 = dt.timedelta(minutes=16)


def _clean():
    _wipe()
    for model in (OutcomeCount, DailyLimitCount, AddressTurnAwayCount, TableErrorCount, ClaudeSettings, Alert):
        model.objects.all().delete()
    with policy.system_scope("planner test cleanup"):
        OutboxMessage.objects.filter(template_id="ops.alert").delete()


@pytest.fixture(autouse=True)
def planner_world(settings, monkeypatch):
    for name in ("NAKURU_PLANNER_PUBLIC", "NAKURU_PLANNER_STANDIN_DELAY", "NAKURU_PLANNER_STANDIN_MODE",
                 "NAKURU_PLANNER_FRONT_DOOR"):
        monkeypatch.delenv(name, raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    _clean()
    yield
    standin.reset()
    _clean()


def sms_count():
    with policy.system_scope("planner test: counting the alert's text messages"):
        return OutboxMessage.objects.filter(template_id="ops.alert").count()


def refusal_form():
    return client._form(418, "made_up_error", None, False)


def in_thread(function):
    def run():
        try:
            function()
        finally:
            connections.close_all()

    thread = threading.Thread(target=run)
    thread.start()
    return thread


def wait_for(condition, seconds=10):
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert condition()


def timed(function):
    began = time.monotonic()
    result = function()
    return time.monotonic() - began, result


# ------------------------------------------------------------------ AC1

def test_ac1_production_sends_by_smtp_and_gives_up_after_10_seconds():
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.production",
           "NAKURU_SECRET_KEY": "made-up-not-a-real-key", "NAKURU_ALLOWED_HOSTS": "made-up.invalid",
           "NAKURU_SMS_ADAPTER": "made.up.Sms", "NAKURU_LEDGER_ADAPTER": "made.up.Ledger",
           "NAKURU_SMS_WEBHOOK_ALLOWED_IPS": "192.0.2.1"}
    env.pop("NAKURU_EMAIL_BACKEND", None)
    program = ("from django.conf import settings; "
               "print(settings.ENVIRONMENT, settings.EMAIL_TIMEOUT, settings.EMAIL_BACKEND)")
    done = subprocess.run([sys.executable, "-c", program], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=60)
    assert done.stdout.split() == ["production", "10", "django.core.mail.backends.smtp.EmailBackend"], done.stderr
    lines = (ROOT / "config/settings/base.py").read_text(encoding="utf-8").splitlines()
    assert lines[-1] == "EMAIL_TIMEOUT = 10"
    assert sum(line.startswith("EMAIL_TIMEOUT") for line in lines) == 1


# ------------------------------------------------------------------ AC2

def test_ac2_a_send_to_a_silent_server_raises_within_15_seconds_and_queues_no_text(settings):
    with SilentServer() as silent:
        point_at(settings, silent)          # the time limit is the shipped one
        assert settings.EMAIL_TIMEOUT == 10

        def send():
            with pytest.raises(OSError):
                core_alerts.send("made_up_kind", "made-up message")

        took, _ = timed(send)
        assert silent.connections == 1
    print(f"\nAC2: alerts.send against the silent server raised after {took:.1f}s")
    assert 9 <= took < 15
    assert sms_count() == 0


def test_ac2_a_job_ends_within_the_bound_and_the_next_job_runs_at_its_slot(settings, monkeypatch):
    class Ledger:
        def sequence_check(self):
            return ["made-up problem"]

    monkeypatch.setattr("apps.ledger.adapter.get_ledger", lambda: Ledger())
    OutcomeCount.objects.create(day=clock.today_eat() - dt.timedelta(days=1), requested=4, withheld=4)
    now = clock.now()
    with SilentServer() as silent:
        point_at(settings, silent)
        # one job whose alert's error is recorded, one whose alert catches it, and the next
        for name in ("ledger_sequence_check", "planner_sweep", "heartbeats"):
            took, results = timed(lambda: jobs.run_due(now, only={name}))
            run = JobRun.objects.get(job=name)
            print(f"\nAC2: job {name} ended after {took:.1f}s, ok={run.ok}")
            assert took < 15 and results == {name: name != "ledger_sequence_check"}
            interval, offset, _ = jobs.JOBS[name]
            assert run.scheduled_for == jobs._slot(now, interval, offset) and run.finished_at
        assert silent.connections == 2
    assert sms_count() == 0


# ------------------------------------------------------------------ AC3

def _trigger(kind, settings, monkeypatch):
    """Set up what makes a farmer's submit meet this kind of alert."""
    if kind == address_limit.MISSING_KIND:
        settings.PLANNER_FRONT_DOOR = DOOR
        return lambda: submit(visitor(DOOR))[1]
    if kind == address_limit.UNKNOWN_KIND:
        settings.PLANNER_FRONT_DOOR = UNKNOWN_DOOR
        real = socket.getaddrinfo

        def look(host, *args, **kwargs):
            if host == UNKNOWN_DOOR:
                raise socket.gaierror("made-up: no such name")
            return real(host, *args, **kwargs)

        monkeypatch.setattr(socket, "getaddrinfo", look)
        monkeypatch.setattr(address_limit, "CACHE_SECONDS", 0)
    elif kind == claude_alerts.KIND_REFUSAL:
        standin.answer(401, "authentication_error")
    elif kind == "planner_table_error":
        def gap(*args, **kwargs):
            raise KeyError("made-up gap")

        monkeypatch.setattr(step1, "build", gap)
    else:
        ClaudeSettings.objects.create(fingerprint="made-up-other-settings", recorded_at=clock.now())
    return lambda: submit(visitor(FIRST))[1]


def _same(html):
    return re.sub(r"[0-9A-Za-z]{64}|[0-9a-f]{32}", "#", html)


LINES = {kind: f"planner: the {kind} alert could not be sent" for kind in (*FRONT_DOOR_KINDS,
                                                                           "planner_settings_changed")}
LINES["planner_table_error"] = "planner table error alert could not be sent"
LINES[claude_alerts.KIND_REFUSAL] = f"the {claude_alerts.KIND_REFUSAL} alert could not be raised: "


@pytest.mark.parametrize("kind", REQUEST_KINDS)
def test_ac3_a_silent_server_changes_no_page_leaves_no_record_and_the_alert_goes_once_later(
        settings, monkeypatch, caplog, kind):
    press = _trigger(kind, settings, monkeypatch)
    start = clock.now()
    with SilentServer() as silent:
        point_at(settings, silent)
        with caplog.at_level(logging.DEBUG):
            took, unsent = timed(press)
        assert silent.connections == 1
    print(f"\nAC3: {kind}: the farmer's page came after {took:.1f}s against the silent server")
    assert 9 <= took < 120
    assert not Alert.objects.exists() and sms_count() == 0
    assert any(record.getMessage().startswith(LINES[kind]) for record in caplog.records)
    written = "\n".join(f"{record.getMessage()} {record.exc_text or ''}" for record in caplog.records)
    assert not any(record.exc_info for record in caplog.records)
    for secret in (DOOR, FIRST, HOST, UNKNOWN_DOOR, "example.invalid", *VALUES.values()):
        assert len(secret) < 4 or secret not in written, secret

    clock.set(start + MINUTES_16)
    with AnsweringServer() as answering:
        point_at(settings, answering)
        sent = press()
        assert _same(sent) == _same(unsent), "the same page as with a working server"
        assert Alert.objects.filter(kind=kind).count() == 1 == Alert.objects.count()
        assert len(answering.messages) == 1 and sms_count() == 1
        press()
        # the de-duplication window holds the next one back as today; the
        # table-error alert has none
        again = 2 if kind == "planner_table_error" else 1
        assert Alert.objects.count() == again and len(answering.messages) == again == sms_count()


# ------------------------------------------------------------------ AC4

def test_ac4_while_one_send_runs_the_same_kind_skips_at_once_and_other_kinds_are_tried(settings, caplog):
    with SilentServer() as silent:
        point_at(settings, silent, timeout=3)
        running = in_thread(lambda: claude_alerts.refusal(refusal_form()))
        wait_for(lambda: silent.connections == 1)
        with caplog.at_level(logging.INFO):
            took, _ = timed(lambda: claude_alerts.refusal(refusal_form()))
        assert took < 1 and silent.connections == 1 and not Alert.objects.exists()
        assert f"planner: the {claude_alerts.KIND_REFUSAL} alert is already being sent" in caplog.text
        assert "alert is held" not in caplog.text
        other = in_thread(lambda: tableerror.record(tableerror.GAP))
        wait_for(lambda: silent.connections == 2)
        running.join(20)
        other.join(20)
    assert set(alert_hold._held) == {claude_alerts.KIND_REFUSAL, "planner_table_error"}


def test_ac4_a_failed_kind_is_held_15_minutes_as_a_kind_and_a_time_only(settings):
    start = clock.now()
    with SilentServer() as silent:
        point_at(settings, silent, timeout=1)
        claude_alerts.refusal(refusal_form())
        assert alert_hold._held == {claude_alerts.KIND_REFUSAL: start} and not alert_hold._running
        for later in (dt.timedelta(0), dt.timedelta(minutes=14, seconds=59)):
            clock.set(start + later)
            took, _ = timed(lambda: claude_alerts.refusal(refusal_form()))
            assert took < 0.5 and silent.connections == 1
        tableerror.record(tableerror.GAP)
        assert silent.connections == 2, "another kind is still tried"
        clock.set(start + dt.timedelta(minutes=15))
        claude_alerts.refusal(refusal_form())
        assert silent.connections == 3
        clock.set(start - dt.timedelta(hours=1))        # a held time later than now holds nothing
        claude_alerts.refusal(refusal_form())
        assert silent.connections == 4
    assert not Alert.objects.exists()


def test_ac4_a_held_kind_is_logged_as_held(caplog):
    alert_hold._held["made_up_kind"] = clock.now()
    calls = []
    alert_hold.send("made_up_kind", lambda: calls.append(1))
    assert not calls
    assert [record.getMessage() for record in caplog.records] == ["planner: the made_up_kind alert is held"]


def test_ac4_a_reset_while_a_send_runs_forgets_holds_but_not_the_running_send():
    calls = []

    def call():
        alert_hold._held["made_up_other_kind"] = clock.now()
        alert_hold.reset()
        assert not alert_hold._held
        alert_hold.send("made_up_kind", lambda: calls.append("second"))
        calls.append("first")

    alert_hold.send("made_up_kind", call)
    assert calls == ["first"] and not alert_hold._running


def test_ac3_a_failed_settings_alert_in_a_request_logs_the_error_class_and_no_text(monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise ConnectionRefusedError("made-up mail server text")

    monkeypatch.setattr(core_alerts, "send", fail)
    ClaudeSettings.objects.create(fingerprint="made-up-other-settings", recorded_at=clock.now())
    claude_money.settings_alert(in_request=True)
    assert [record.getMessage() for record in caplog.records] == [
        "planner: the planner_settings_changed alert could not be sent: ConnectionRefusedError"]
    assert not any(record.exc_info for record in caplog.records)
    assert "made-up mail server text" not in caplog.text


def test_ac4_a_call_that_sends_nothing_starts_no_hold(settings):
    with AnsweringServer() as answering:
        point_at(settings, answering)
        for _ in range(2):          # the second meets the de-duplication window
            claude_alerts.refusal(refusal_form())
        assert len(answering.messages) == 1 and not alert_hold._held and not alert_hold._running


def test_ac4_a_new_process_starts_with_an_empty_hold():
    program = ("import django; django.setup(); from apps.planner import alert_hold; "
               "print(len(alert_hold._held), len(alert_hold._running))")
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"}
    alert_hold._held["made-up kind"] = clock.now()
    done = subprocess.run([sys.executable, "-c", program], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=60)
    assert done.stdout.split() == ["0", "0"], done.stderr


def test_ac4_the_alerts_of_jobs_are_neither_held_nor_skipped(settings):
    OutcomeCount.objects.create(day=clock.today_eat() - dt.timedelta(days=1), requested=4,
                                withheld=4, not_made=4)
    ClaudeSettings.objects.create(fingerprint="made-up-other-settings", recorded_at=clock.now())
    alert_hold._held.update({kind: clock.now() for kind in (
        claude_alerts.KIND_WITHHELD, claude_alerts.KIND_NOT_MADE, "planner_settings_changed")})
    held = dict(alert_hold._held)
    with SilentServer() as silent:
        point_at(settings, silent, timeout=1)
        for _ in range(2):
            claude_alerts.judge_ended_day()          # alerts (a) and (b)
            claude_money.settings_alert()            # the picture job's call
        # (a) and (b) try twice each; the picture job's call keeps today's
        # form, whose record holds its own second try back
        assert silent.connections == 5
    assert alert_hold._held == held
    assert [alert.kind for alert in Alert.objects.all()] == ["planner_settings_changed"]


# ------------------------------------------------- AC5 and AC6: server runs

class AlertServer(LoggedServer):
    """The unchanged compose web command with ADR-006's thread and timeout
    values, its mail going to the made-up silent server."""

    def __init__(self, directory, mail_port, **extra):
        super().__init__(directory)
        self.env.update({"DJANGO_SETTINGS_MODULE": "tests.planner_task071_settings",
                         "NAKURU_TASK071_MAIL_PORT": str(mail_port), **extra})


def call(server, method, path, fields=None, forwarded=None, cookies=None):
    """One request: (status, text, headers, seconds)."""
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=130)
    try:
        headers = {"Host": "localhost", "Connection": "close"}
        if forwarded:
            headers["X-Forwarded-For"] = forwarded
        if cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
        body = None
        if fields is not None:
            body = urllib.parse.urlencode(fields)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        began = time.monotonic()
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        text = response.read().decode(errors="replace")
        return response.status, text, response, time.monotonic() - began
    finally:
        connection.close()


class Member(Browser):
    """A browser that also keeps each request's time and serving process."""

    def __init__(self, server, seen):
        super().__init__(server)
        self.seen = seen

    def request(self, method, path, fields=None):
        status, text, response, took = call(self.server, method, path, fields, cookies=self.cookies)
        for name, value in response.getheaders():
            if name.lower() == "set-cookie":
                key, _, content = value.split(";")[0].partition("=")
                self.cookies[key] = content
        self.seen.append((path, status, took, response.getheader("X-Closed-Copy-Process")))
        return status, text


class Pages:
    """Asks for the sign-in and group-buying pages over and over, until told
    to stop and both web processes have answered."""

    def __init__(self, server, phone, order_path):
        self.server, self.phone, self.order_path = server, phone, order_path
        self.seen, self.failure = [], None
        self.stop = threading.Event()

    def __enter__(self):
        self.member = Member(self.server, self.seen)
        sign_in(self.member, self.phone, lambda *a: None)
        self.thread = in_thread(self._run)
        return self

    def _run(self):
        try:
            rounds = 0
            while not (self.stop.is_set() and len(self.served()) == 2):
                if rounds % 10 == 0:            # a whole sign-in, phone step and code step
                    sign_in(Member(self.server, self.seen), self.phone, lambda *a: None)
                for path in ("/signin/", "/orders/", self.order_path):
                    self.member.request("GET", path)
                rounds += 1
                time.sleep(0.5)
        except Exception as error:  # noqa: BLE001 - shown by the test
            self.failure = error

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join(60)

    def served(self):
        return {who for _, _, _, who in self.seen}

    def check(self):
        assert self.failure is None and len(self.served()) == 2, self.failure
        assert {status for _, status, _, _ in self.seen} <= {200, 302}
        paths = {path for path, _, _, _ in self.seen}
        assert {"/signin/", "/signin/code/", "/orders/", self.order_path} <= paths
        slowest = max(took for _, _, took, _ in self.seen)
        assert slowest < 2, slowest
        return len(self.seen), slowest


def press(server, results, forwarded=None):
    """One submit: (seconds, page text, serving process)."""
    page = call(server, "GET", "/planner/en/")[1]
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    status, text, response, took = call(server, "POST", "/planner/en/submit/",
                                        {**VALUES, "form_token": token}, forwarded)
    assert status == 200
    results.append((took, text, response.getheader("X-Closed-Copy-Process")))


def twenty(server, over):
    """20 submits: 8 at once, then 12 spread over `over` seconds; more, one
    at a time, only if one web process has not yet served any."""
    results = []
    gate = threading.Barrier(8)

    def at_once():
        gate.wait(30)
        press(server, results)

    threads = [in_thread(at_once) for _ in range(8)]
    for _ in range(12):
        time.sleep(over / 12)
        threads.append(in_thread(lambda: press(server, results)))
    for thread in threads:
        thread.join(200)
    assert len(results) == 20
    extra = 0
    while len({who for _, _, who in results}) < 2 and extra < 20:
        press(server, results)
        extra += 1
    assert len({who for _, _, who in results}) == 2
    return results


def read_back(server):
    report = server_process_report(server)
    command = report["command"]
    assert report["worker_type"] == "gthread" and report["GUNICORN_CMD_ARGS"] == ENV_VALUES
    assert report["workers_running"] == 2 == report["booted"]
    assert command[command.index("--workers") + 1] == "2"
    return (f"workers {report['workers_running']}, worker type {report['worker_type']}, "
            f"GUNICORN_CMD_ARGS {report['GUNICORN_CMD_ARGS']!r}")


def nothing_left(server):
    assert not Alert.objects.exists() and sms_count() == 0
    log = server.captured()
    assert "Traceback" not in log and "WORKER TIMEOUT" not in log
    for secret in ("example.invalid", UNKNOWN_DOOR, *VALUES.values()):
        assert len(secret) < 4 or secret not in log, secret
    for line in log.splitlines():
        if " apps." in line:
            assert not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", line), line


TRIGGERS = {
    address_limit.MISSING_KIND: {"NAKURU_PLANNER_FRONT_DOOR": "127.0.0.1"},
    address_limit.UNKNOWN_KIND: {"NAKURU_PLANNER_FRONT_DOOR": UNKNOWN_DOOR},
    claude_alerts.KIND_REFUSAL: {REFUSAL: "1"},
}


@pytest.fixture
def seeded(db):
    """The rows the migrations filled; an earlier transactional test empties them."""
    importlib.import_module("apps.core.migrations.0002_protections_and_release1").seed(apps, None)
    importlib.import_module("apps.farmers.migrations.0006_notice_platform_wording").publish(apps, None)


@pytest.fixture
def site(seeded, world):
    """A made-up helper and open order, on real time as the servers are."""
    clock.reset()
    factories.register_farmer(world)
    factories.open_order(world)
    from apps.orders.models import GroupOrder

    with policy.system_scope("planner test: finding the made-up order"):
        order_id = GroupOrder.objects.order_by("created_at").values_list("id", flat=True).first()
    return helper_phone(world), f"/orders/{order_id}/"


opt_in = pytest.mark.skipif(not RUN, reason="opt-in: set NAKURU_PLANNER_ALERT_RUNS=1 (local gunicorn runs)")


@opt_in
@pytest.mark.parametrize("kind", list(TRIGGERS))
def test_ac5_server_run_a_silent_server_costs_at_most_one_wait_per_process(tmp_path, site, kind):
    phone, order_path = site
    with SilentServer() as silent, AlertServer(tmp_path / "ac5", silent.port, **TRIGGERS[kind]) as server:
        report = read_back(server)
        with Pages(server, phone, order_path) as pages:
            began = time.monotonic()
            results = twenty(server, over=118)
            lasted = time.monotonic() - began
        wait_for(lambda: silent.open == 0, 30)
        connected, most_open = silent.connections, silent.most_open
        asked, slowest_page = pages.check()
        nothing_left(server)
    times = sorted(took for took, _, _ in results)
    waited = [took for took in times if took >= 9]
    others = times[:len(times) - len(waited)]
    print(f"\nAC5 {kind}: {report}; {len(results)} submits over {lasted:.0f}s from 2 processes; "
          f"connections {connected} (most open at once {most_open}); submits that waited on mail "
          f"{len(waited)} ({', '.join(f'{t:.1f}s' for t in waited)}); slowest other submit "
          f"{max(others):.2f}s; {asked} sign-in and group-buying requests, slowest {slowest_page:.2f}s")
    assert 1 <= connected <= 2 and len(waited) <= connected
    assert max(others) < 10 and max(times) < 20 and lasted >= 118
    if kind == claude_alerts.KIND_REFUSAL:
        assert most_open == 1


@opt_in
@pytest.mark.parametrize("kind", list(TRIGGERS))
def test_ac6_server_run_with_4_requests_held_the_site_still_answers(tmp_path, site, kind):
    phone, order_path = site
    refusal = kind == claude_alerts.KIND_REFUSAL
    extra = {**TRIGGERS[kind], "NAKURU_PLANNER_STANDIN_DELAY": "60"}
    held = []
    with SilentServer() as silent, AlertServer(tmp_path / "ac6", silent.port, **extra) as server:
        report = read_back(server)
        with Pages(server, phone, order_path) as pages:
            # with the door trusted, a forwarded address keeps the 4 held
            # requests from meeting the "address missing" alert themselves
            holders = [in_thread(lambda n=n: press(
                server, held, f"192.0.2.{n + 20}" if kind == address_limit.MISSING_KIND else None))
                for n in range(4)]
            wait_for(lambda: limits.in_use() == 4, 40)
            results = []
            if not refusal:
                results = twenty(server, over=24)
                assert limits.in_use() == 4, "all 20 came while the 4 were held"
            for thread in holders:
                thread.join(120)
        wait_for(lambda: silent.open == 0, 30)
        connected, most_open = silent.connections, silent.most_open
        asked, slowest_page = pages.check()
        nothing_left(server)
    assert len(held) == 4
    waited = sorted(took for took, _, _ in results if took >= 9)
    held_times = sorted(took for took, _, _ in held)
    print(f"\nAC6 {kind}: {report}; 4 held requests ended after "
          f"{', '.join(f'{t:.1f}s' for t in held_times)}; {len(results)} further submits; connections "
          f"{connected} (most open at once {most_open}); further submits that waited on mail "
          f"{len(waited)}; slowest other further submit "
          f"{max([t for t, _, _ in results if t < 9], default=0):.2f}s; {asked} sign-in and "
          f"group-buying requests, slowest {slowest_page:.2f}s")
    assert 1 <= connected <= 2 and len(waited) <= connected
    assert all(busy(text) for _, text, _ in results), "every further submit gets the busy message"
    if refusal:
        assert most_open == 1
        assert all(busy(text) for _, text, _ in held)
        assert sum(took >= 68 for took in held_times) <= connected and held_times[-1] < 90
        assert all(took >= 59 for took in held_times)
