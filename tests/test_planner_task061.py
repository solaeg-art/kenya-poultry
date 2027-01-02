"""TASK-061 (I-002 SLICE-014, FR-012, ADR-025, VER-021): SLICE-013's small
leftovers.

AC1 alert (c) tells apart lasting forms that differ only in a type or code
that is not a plain identifier, and shows none of it; AC2 an alert that cannot
be raised logs one line with its kind and the exception's class; AC4 the
closed copy's run (`tests/test_planner_task059.py`) reads only the web
processes' log for tracebacks, leaves no process or port after an interrupt,
and keeps its own front door. Made-up data only; no network, no key.
"""
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import anthropic
import httpx2
import pytest
from django.core import mail

from apps.planner import claude_alerts, client, standin
from tests import test_planner_task059 as closed
from tests.test_planner_concurrency import ROOT
from tests.test_planner_task036 import busy
from tests.test_planner_task058 import (  # noqa: F401 - `world`, `queue` and `alert_world` are fixtures here too
    MADE_UP_KEY, MARKER, alert_world, alerts, answer_with, plan_request, queue, world,
)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

# not plain identifiers: spaces, punctuation, the made-up marker
ODD_ONE, ODD_TWO = f"first odd value, {MARKER}!", f"second odd value, {MARKER}!"


def message(status, type_, code):
    return f"Claude gave a lasting refusal: HTTP {status}, type {type_}, code {code}, retry-after absent."


def refused(path, form, monkeypatch, settings):
    """One submit answered with this form; the alerts it added."""
    before = {alert.pk for alert in alerts()}
    with monkeypatch.context() as patch:
        answer_with(path, form, patch, settings)
        assert busy(plan_request()[1])
    return [alert for alert in alerts() if alert.pk not in before]


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("path", ["standin", "real"])
@pytest.mark.parametrize("forms, shown_as", [
    (((418, ODD_ONE, None, False), (418, ODD_TWO, None, False)), ("unreadable", "none")),
    (((418, "made_up_error", ODD_ONE, False), (418, "made_up_error", ODD_TWO, False)),
     ("made_up_error", "unreadable")),
], ids=["type", "code"])
def test_ac1_two_forms_differing_only_in_an_unreadable_value_each_alert_once(
        path, forms, shown_as, monkeypatch, settings, caplog):
    caplog.set_level(logging.DEBUG, logger="apps.planner")
    for number, form in enumerate(forms, start=1):
        alert, = refused(path, form, monkeypatch, settings)          # at its first refusal
        assert alert.message == message(418, *shown_as)
        assert len(alerts()) == len(mail.outbox) == number
    for form in forms:
        assert not refused(path, form, monkeypatch, settings), "the same raw form again"
    assert not refused(path, (529, "overloaded_error", ODD_ONE, False), monkeypatch, settings), "short"
    assert not refused(path, (429, ODD_ONE, ODD_TWO, True), monkeypatch, settings), "short"
    kept = " ".join(f"{alert.message} {alert.dedupe_key}" for alert in alerts())
    assert MARKER not in kept + caplog.text + "".join(m.subject + m.body for m in mail.outbox)


def body_path(monkeypatch, settings, error):
    """The real path, its transport inside this process, answering 418 with this error object."""
    library = anthropic.Anthropic

    def handle(request):
        return httpx2.Response(418, content=json.dumps({"type": "error", "error": error}).encode())

    def inside(**kwargs):
        return library(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(handle)))

    monkeypatch.setattr(anthropic, "Anthropic", inside)
    monkeypatch.setattr(client, "LIVE", True)
    settings.PLANNER_AI_CREDENTIAL = MADE_UP_KEY
    settings.PLANNER_MODEL = "made-up-model-name"


# one value of each JSON kind, the falsy ones too, and the texts that look like "no value"
KINDS = [None, "none", "unreadable", "", 0, 1, 1.5, True, False, [], {}, [MARKER], ["x"], {"a": MARKER}]


@pytest.mark.parametrize("field", ["type", "code"])
def test_ac1_a_type_or_code_of_any_json_kind_keeps_its_own_form(field, monkeypatch, settings):
    for number, value in enumerate(KINDS, start=1):
        error = ({"type": value} if field == "type"
                 else {"type": "made_up_error", "details": {"error_code": value}})
        with monkeypatch.context() as patch:
            body_path(patch, settings, error)
            for _ in range(2):
                assert busy(plan_request()[1]), value
        assert len(alerts()) == number, value
    assert MARKER not in " ".join(f"{alert.message} {alert.dedupe_key}" for alert in alerts())


def test_ac1_equal_forms_give_the_same_key_and_it_fits_the_record():
    one = client._form(418, {"a": 1, "b": 2}, "x" * 500, False)
    assert one == client._form(418, {"b": 2, "a": 1}, "x" * 500, False)
    claude_alerts.refusal(one)
    claude_alerts.refusal(client._form(418, "made_up_error", None, False))
    claude_alerts.refusal(client.Form(418, "made_up_error", None, False))     # built from four values
    assert len(alerts()) == 2 and all(len(alert.dedupe_key) <= 120 for alert in alerts())


# ------------------------------------------------------------------ AC2

class MadeUpSendFailure(Exception):
    pass


def test_ac2_the_error_line_names_the_kind_and_the_class_only(monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise MadeUpSendFailure(f"a sentence holding {MARKER}")

    standin.answer(401, "authentication_error")
    with monkeypatch.context() as patch, caplog.at_level(logging.DEBUG):
        patch.setattr(claude_alerts.alerts, "send", fail)
        assert busy(plan_request()[1])
    line, = [record for record in caplog.records if "could not be raised" in record.getMessage()]
    assert line.getMessage() == ("the planner_claude_refusal alert could not be raised: "
                                 "MadeUpSendFailure")
    assert line.exc_info is None and line.exc_text is None and line.stack_info is None
    assert MARKER not in caplog.text and "Traceback" not in caplog.text
    assert not alerts(), "no record holds back the next try"
    closed.clock.set(closed.clock.now() + closed.dt.timedelta(minutes=16))
    plan_request()
    assert len(alerts()) == 1


# ------------------------------------------------------------------ AC4

def scripted_day(monkeypatch, tmp_path, komy, run):
    """The closed copy's test with `run` in place of its scripted day."""
    monkeypatch.setattr(closed, "_run", lambda copy, _komy: run(copy))
    closed.test_the_scripted_day_on_the_closed_copy(tmp_path, komy)


def write(log, text):
    with log.open("a") as out:
        out.write(text)


MADE_UP_TRACEBACK = "Traceback (most recent call last):\nValueError: made up\n"


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac4_an_exception_in_the_workers_log_does_not_fail_the_run(monkeypatch, tmp_path, komy):
    scripted_day(monkeypatch, tmp_path, komy, lambda copy: write(copy.worker_log, MADE_UP_TRACEBACK))


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
@pytest.mark.parametrize("line", [MADE_UP_TRACEBACK, "[CRITICAL] WORKER TIMEOUT (pid:1)\n"],
                         ids=["traceback", "worker-timeout"])
def test_ac4_a_web_processes_traceback_or_timeout_fails_the_run(line, monkeypatch, tmp_path, komy):
    with pytest.raises(AssertionError, match="made up|WORKER TIMEOUT"):
        scripted_day(monkeypatch, tmp_path, komy, lambda copy: write(copy.web_log, line))


def alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def port_is_free(port):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("0.0.0.0", port))           # fails while anything listens there
        except OSError:
            return False
    return True


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
@pytest.mark.parametrize("how", ["keyboard", "SIGTERM", "SIGHUP", "SIGALRM", "twice"])
def test_ac4_an_interrupted_run_leaves_no_process_and_frees_the_port(how, monkeypatch, tmp_path, komy):
    started = {}
    handlers = {number: signal.getsignal(number) for number in closed.INTERRUPTS}

    def interrupted(copy):
        started["pids"] = [copy.web.pid, copy.worker.pid, *copy.web_processes()]
        started["port"] = copy.port
        if how == "twice":                      # a second Ctrl-C while the copy is being stopped
            wait, calls = copy.web.wait, []

            def once(timeout=None):
                calls.append(timeout)
                if len(calls) == 1:
                    raise KeyboardInterrupt
                return wait(timeout=timeout)

            copy.web.wait = once
        with copy.only(copy.p1):                # one web process is paused at this moment
            if how in ("keyboard", "twice"):
                raise KeyboardInterrupt
            os.kill(os.getpid(), getattr(signal, how))
            time.sleep(10)
        raise AssertionError("not interrupted")

    with pytest.raises(KeyboardInterrupt):
        scripted_day(monkeypatch, tmp_path, komy, interrupted)
    assert len(started["pids"]) == 4
    closed._until(lambda: not any(alive(pid) for pid in started["pids"]), "the copy's processes to end", 10)
    # a killed process reads as ended while its other threads still close its sockets
    closed._until(lambda: port_is_free(started["port"]), "the copy's port to be free", 10)
    assert {number: signal.getsignal(number) for number in closed.INTERRUPTS} == handlers


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac4_the_callers_front_door_setting_does_not_reach_the_copy(monkeypatch, tmp_path):
    monkeypatch.setenv("NAKURU_PLANNER_FRONT_DOOR", "192.0.2.77")
    monkeypatch.setenv("PLANNER_FRONT_DOOR", "192.0.2.78")
    env = closed.Copy(tmp_path).env
    assert env["NAKURU_PLANNER_FRONT_DOOR"] == closed.FRONT_DOOR and "PLANNER_FRONT_DOOR" not in env
    # in a process of its own: importing the copy's settings moves its clock
    said = subprocess.run(
        [sys.executable, "-c", "from tests import planner_closed_copy_settings as s; print(s.PLANNER_FRONT_DOOR)"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=True).stdout
    assert said.strip() == "None"
