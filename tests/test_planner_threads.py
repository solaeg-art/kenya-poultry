"""TASK-009 (T-020) AC6: the web process runs with the thread and timeout
values taken from its environment, and a long mixed run shows the old
pages and the planner living together.

The compose file's web command is not changed and not read for a value:
it keeps its own "--workers 2", and a local copy gets ADR-006's other two
values only through GUNICORN_CMD_ARGS in its environment (as T-018's and
T-019's server runs do). The fast parts below run in the ordinary build.
The long mixed run is opt-in, because CI cannot run it:

    NAKURU_PLANNER_MIXED_RUN=1 NAKURU_ENV_FILE=... python -m pytest \\
        tests/test_planner_threads.py -k mixed -s --create-db

Floors (the criterion's): at least 2,000 requests, at least 16 client
threads, at least 2 minutes. Optional values may only raise them:
NAKURU_PLANNER_MIXED_REQUESTS, NAKURU_PLANNER_MIXED_CLIENTS,
NAKURU_PLANNER_MIXED_SECONDS. The planner's stand-in is slowed by the
harness's own delay setting (NAKURU_PLANNER_STANDIN_DELAY, 2 seconds
here), so planner submits hold their slots while other requests run; no
more than four are held at once and the rest get the busy message, which
is a normal answer. The harness classes `Server` (T-018) and
`LoggedServer` (T-019) come in by import and are not edited; the port
always comes from `_free_port()`. A made-up helper signs in through the
real phone step and code step; the code is read from the test database's
outbox by the test's own process, which sends the queued message to its
own SMS stand-in, so no existing file changes. No key, no outbound
connection. Made-up data only (CON-004).
"""
import http.client
import os
import random
import re
import subprocess
import threading
import time
import urllib.parse
from collections import Counter

import pytest
from django.db import connections

from apps.core import clock
from apps.parties.models import Account
from apps.planner import limits, wording
from apps.sms import standin as sms_standin
from tests import factories
from tests.planner_plan_fixtures import case_by_name
from tests.test_planner_concurrency import ROOT, Server, _compose_command
from tests.test_planner_logs import LoggedServer

RUN = os.environ.get("NAKURU_PLANNER_MIXED_RUN") == "1"
VALUES = case_by_name("fr002_example")

MIN_REQUESTS, MIN_CLIENTS, MIN_SECONDS = 2000, 16, 120
REQUESTS = max(MIN_REQUESTS, int(os.environ.get("NAKURU_PLANNER_MIXED_REQUESTS") or 0))
CLIENTS = max(MIN_CLIENTS, int(os.environ.get("NAKURU_PLANNER_MIXED_CLIENTS") or 0))
SECONDS = max(MIN_SECONDS + 5, int(os.environ.get("NAKURU_PLANNER_MIXED_SECONDS") or 0))
ENV_VALUES = "--threads 8 --timeout 120"


# ------------------------------------------------------ fast, server-free

def test_the_compose_command_is_unchanged_and_carries_neither_thread_nor_timeout_value():
    command = _compose_command(8000)
    assert command[1:] == ["config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2"]
    text = (ROOT / "deploy/server/compose.yaml").read_text(encoding="utf-8")
    assert "--threads" not in text and "--timeout" not in text and "GUNICORN_CMD_ARGS" not in text


def test_the_two_harnesses_give_the_values_only_through_the_environment(tmp_path):
    assert Server().env["GUNICORN_CMD_ARGS"] == ENV_VALUES
    assert LoggedServer(tmp_path / "x").env["GUNICORN_CMD_ARGS"] == ENV_VALUES


def test_the_process_reads_workers_threads_and_timeout_as_chosen_within_adr_006():
    """Gunicorn's own report of the setting values it will run with."""
    command = _compose_command(8000) + ["--print-config"]
    env = {**os.environ, "GUNICORN_CMD_ARGS": ENV_VALUES}
    proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr[-1500:]
    values = dict(re.findall(r"^(workers|threads|timeout)\s+=\s+(\d+)\s*$", proc.stdout, re.M))
    assert values == {"workers": "2", "threads": "8", "timeout": "120"}


def test_the_floors_of_the_mixed_run_are_the_criterions():
    assert (MIN_REQUESTS, MIN_CLIENTS, MIN_SECONDS) == (2000, 16, 120)
    assert REQUESTS >= 2000 and CLIENTS >= 16 and SECONDS > 120


# ----------------------------------------------------------- the mixed run

class Browser:
    """One client's cookies and plain HTTP requests to the local server."""

    def __init__(self, server):
        self.server, self.cookies = server, {}

    def request(self, method, path, fields=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=130)
        try:
            headers = {"Host": "localhost", "Connection": "close"}
            if self.cookies:
                headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
            body = None
            if fields is not None:
                body = urllib.parse.urlencode(fields)
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            text = response.read().decode(errors="replace")
            for name, value in response.getheaders():
                if name.lower() == "set-cookie":
                    pair, *attributes = [part.strip() for part in value.split(";")]
                    key, _, content = pair.partition("=")
                    if content == "" or "max-age=0" in [a.lower() for a in attributes]:
                        self.cookies.pop(key, None)
                    else:
                        self.cookies[key] = content
            return response.status, text
        finally:
            connection.close()


CSRF = re.compile(r'name="csrfmiddlewaretoken" value="([^"]+)"')
FORM_TOKEN = re.compile(r'name="form_token" value="([0-9a-f]{64})"')
SIGNIN_LOCK = threading.Lock()


def helper_phone(world):
    return Account.objects.get(party=world.helper).phone


def sign_in(browser, phone, record):
    """The phone step and the code step of a made-up helper, each recorded
    with its status. The code is read from the outbox by this process."""
    with SIGNIN_LOCK:  # one helper account: a newer code replaces the older
        status, page = browser.request("GET", "/signin/")
        record("signin_form", status)
        status, _ = browser.request("POST", "/signin/", {"phone": phone, "csrfmiddlewaretoken": CSRF.search(page).group(1)})
        record("signin_phone", status)
        factories.deliver_outbox()
        code = re.search(r"(\d{6})", sms_standin.last_to(phone).body).group(1)
        status, page = browser.request("GET", "/signin/code/")
        status, _ = browser.request("POST", "/signin/code/", {
            "code": code, "role": "helper", "csrfmiddlewaretoken": CSRF.search(page).group(1)})
        record("signin_code", status)


def planner_submit(browser):
    status, page = browser.request("GET", "/planner/en/")
    assert status == 200
    token = FORM_TOKEN.search(page).group(1)
    return browser.request("POST", "/planner/en/submit/", {**VALUES, "form_token": token})


def one_request(kind, browser, phone, order_path, record, outcomes):
    if kind == "front":
        record("front", browser.request("GET", "/")[0])
    elif kind == "learn":
        record("learn_root", browser.request("GET", "/learn/sw/")[0])
        record("learn_privacy", browser.request("GET", "/learn/sw/privacy/")[0])
    elif kind == "planner":
        status, page = planner_submit(browser)
        plain = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", page))
        outcomes["plan" if wording.text("plan_title", "en") in plain
                 else "busy" if wording.text("message_busy", "en") in plain else "other"] += 1
        record("planner", status)
    elif kind == "signin":
        sign_in(browser, phone, record)
    elif kind == "orders":
        record("order_list", browser.request("GET", "/orders/")[0])
        record("order_page", browser.request("GET", order_path)[0])


KINDS = ["front"] * 3 + ["learn"] * 3 + ["planner"] * 3 + ["orders"] * 2 + ["signin"]
NON_PLANNER = ("front", "learn_root", "learn_privacy", "signin_form", "signin_phone", "signin_code",
               "order_list", "order_page")


def server_process_report(server):
    """Inspection of the running process: its command, the values in its
    environment, its two workers and the worker type it logged."""
    pid = server.process.pid
    with open(f"/proc/{pid}/cmdline", "rb") as handle:
        command = handle.read().decode().split("\0")[:-1]
    with open(f"/proc/{pid}/environ", "rb") as handle:
        environ = dict(item.split("=", 1) for item in handle.read().decode().split("\0") if "=" in item)
    children = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
    log = server.captured()
    return {
        "command": command[1:] if command[0].endswith("python") else command,
        "GUNICORN_CMD_ARGS": environ.get("GUNICORN_CMD_ARGS"),
        "workers_running": len(children),
        "worker_type": (re.search(r"Using worker: (\w+)", log) or [None, None])[1],
        "booted": len(re.findall(r"Booting worker", log)),
    }


@pytest.mark.skipif(not RUN, reason="opt-in: set NAKURU_PLANNER_MIXED_RUN=1 (a local gunicorn run, over 2 minutes)")
@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True, serialized_rollback=True)
def test_mixed_run_old_pages_and_planner_together_without_errors(tmp_path, monkeypatch, world):
    clock.reset()  # the server runs on real time; so does this run
    factories.register_farmer(world)  # a made-up farmer in the helper's group
    factories.open_order(world)
    from apps.orders.models import GroupOrder
    from apps.core import policy

    with policy.system_scope("planner test: finding the made-up order"):
        order_id = GroupOrder.objects.order_by("created_at").values_list("id", flat=True).first()
    order_path = f"/orders/{order_id}/"
    phone = helper_phone(world)
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", "2")

    with LoggedServer(tmp_path / "mixed") as server:
        report = server_process_report(server)
        print("EVIDENCE process:", report)
        assert report["worker_type"] == "gthread"
        assert report["workers_running"] == 2 and report["booted"] == 2
        assert report["GUNICORN_CMD_ARGS"] == ENV_VALUES
        assert "--workers" in report["command"] and report["command"][report["command"].index("--workers") + 1] == "2"

        # one at a time, before the load: the status each request returns
        baseline, once = {}, Browser(server)

        def note(kind, status):
            baseline[kind] = status

        for kind in ("front", "learn", "signin", "orders"):
            if kind == "orders":
                browser = once  # signed in by the step before
                one_request(kind, browser, phone, order_path, note, Counter())
            else:
                one_request(kind, once, phone, order_path, note, Counter())
        print("EVIDENCE one at a time:", baseline)
        assert set(baseline) >= set(NON_PLANNER)

        # the load
        mismatches, errors = [], []
        statuses = Counter()
        outcomes = Counter()
        lock = threading.Lock()
        total = [0]
        started = time.monotonic()

        def finished():
            return total[0] >= REQUESTS and time.monotonic() - started >= SECONDS

        def worker(index):
            rng = random.Random(1000 + index)
            browser = Browser(server)
            try:
                sign_in(browser, phone, lambda *a: None)  # this client's own helper session
                while True:
                    with lock:
                        if finished():
                            return
                    kind = rng.choice(KINDS)

                    def record(name, status):
                        with lock:
                            total[0] += 1
                            statuses[(name, status)] += 1
                            if name in baseline and status != baseline[name]:
                                mismatches.append((name, status, baseline[name]))
                            if name == "planner" and status != 200:
                                mismatches.append((name, status, 200))

                    try:
                        one_request(kind, browser, phone, order_path, record, outcomes)
                    except (OSError, http.client.HTTPException, AssertionError, AttributeError) as exc:
                        with lock:
                            errors.append((kind, repr(exc)[:200]))
            finally:
                connections.close_all()

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(CLIENTS)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        took = time.monotonic() - started
        during = server.captured()
        booted_after = len(re.findall(r"Booting worker", during))
        slots_after = limits.in_use()

    log = server.captured()
    searched = {term: len(re.findall(term, log, re.I)) for term in
                ("Traceback", r"\bERROR\b", r"\bCRITICAL\b", "WORKER TIMEOUT", "SIGKILL", "Server error")}
    print(f"EVIDENCE load: {total[0]} requests, {CLIENTS} clients, {took:.0f}s")
    print("EVIDENCE statuses:", sorted(statuses.items()))
    print("EVIDENCE planner answers (plan page or busy message):", dict(outcomes))
    print("EVIDENCE status differences from one-at-a-time:", len(mismatches), mismatches[:5])
    print("EVIDENCE client errors:", len(errors), errors[:5])
    print("EVIDENCE log search:", searched, "Booting worker lines:", booted_after, "slots in use after:", slots_after)
    assert total[0] >= MIN_REQUESTS and took >= MIN_SECONDS and CLIENTS >= MIN_CLIENTS
    assert mismatches == [] and errors == []
    assert not any(searched.values()), searched
    assert booted_after == 2, "a worker restarted"
    assert slots_after == 0
