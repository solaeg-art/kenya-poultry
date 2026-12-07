"""TASK-007 AC6 and AC7, and the fast tests of the limit, the freeing of
slots and the counts.

The fast tests run in the build. The two timed runs (AC6: a real
two-worker server, a stand-in delayed 60 seconds, a stand-in that never
answers, about 160 seconds; AC7: 40 plans delayed 10 to 55 seconds, about
6 minutes) run only when asked:

    NAKURU_PLANNER_TIMED_RUNS=1 NAKURU_ENV_FILE=... python -m pytest \\
        tests/test_planner_concurrency.py -k timed -s --create-db

Optional values for a short rehearsal of the same code:
NAKURU_PLANNER_TIMED_DELAY (AC6's delay, default 60),
NAKURU_PLANNER_TIMED_PLANS (AC7's plan count, default 40),
NAKURU_PLANNER_TIMED_PORT (a fixed server port; by default a free one
is found and replaces only the port of the compose command's bind).
"""
import http.client
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import pytest
from django.db import connections
from django.test import Client

from apps.core import policy
from apps.planner import limits, standin, wording
from apps.planner.models import OutcomeCount, Plan, PlanTimeBucket
from tests.planner_plan_fixtures import case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)

ROOT = Path(__file__).resolve().parent.parent
TIMED = os.environ.get("NAKURU_PLANNER_TIMED_RUNS") == "1"
VALUES = case_by_name("fr002_example")


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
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
    PlanTimeBucket.objects.all().delete()


def _token():
    page = Client().get("/planner/en/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", html))


def _busy(html):
    return wording.text("message_busy", "en") in _plain(html)


def _rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


class Holders:
    """Four (or n) threads that each take a slot and hold it until told."""

    def __init__(self, n):
        self.release = threading.Event()
        self.taken = []
        self.ready = threading.Barrier(n + 1)
        self.threads = [threading.Thread(target=self._run) for _ in range(n)]

    def _run(self):
        try:
            slot = limits.try_acquire()
            self.taken.append(slot)
            self.ready.wait(timeout=30)
            self.release.wait(timeout=60)
            if slot is not None:
                limits.release(slot)
        finally:
            connections.close_all()

    def __enter__(self):
        for thread in self.threads:
            thread.start()
        self.ready.wait(timeout=30)
        return self

    def __exit__(self, *exc):
        self.release.set()
        for thread in self.threads:
            thread.join(timeout=30)


# ------------------------------------------------------- the limit (fast)

def test_at_most_four_slots_across_threads_and_the_fifth_is_refused():
    with Holders(4) as holders:
        assert sorted(holders.taken) == [0, 1, 2, 3]
        assert limits.in_use() == 4
        assert limits.try_acquire() is None
    assert limits.in_use() == 0
    slot = limits.try_acquire()
    assert slot == 0
    limits.release(slot)


def test_a_fifth_submit_gets_the_busy_message_at_once_with_no_row_and_no_request():
    with Holders(4):
        started = time.monotonic()
        response = Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
        took = time.monotonic() - started
    assert _busy(response.content.decode())
    assert took < 2
    assert _rows() == 0 and standin.count() == 0
    assert limits.totals() == {"requested": 0, "withheld": 0, "not_made": 0, "turned_away": 1}


def test_a_slot_is_freed_when_the_holder_dies_without_releasing():
    def die():
        assert limits.try_acquire() is not None
        connections.close_all()  # the worker's connection ends

    thread = threading.Thread(target=die)
    thread.start()
    thread.join(timeout=30)
    assert limits.in_use() == 0


@pytest.mark.parametrize("how", ["good", "bad_text", "error", "refuse", "silent", "raises"])
def test_every_way_a_call_ends_frees_its_slot_and_counts_once(settings, how):
    settings.PLANNER_BUDGET_SECONDS = 0.4
    if how == "bad_text":
        standin.script("[house]\nThe house holds 999 birds.\n[feed_water]\nFeed.")
    elif how == "raises":
        def broken(request):
            raise RuntimeError("broken")
        standin.script(broken)
    elif how != "good":
        standin.behave(how)
    Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
    assert limits.in_use() == 0
    expected = {
        "good": {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0},
        "bad_text": {"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0},
    }.get(how, {"requested": 1, "withheld": 0, "not_made": 1, "turned_away": 0})
    assert limits.totals() == expected
    assert _rows() == (1 if how == "good" else 0)


def test_a_stand_in_that_never_answers_ends_at_the_budget(settings):
    settings.PLANNER_BUDGET_SECONDS = 1.0
    standin.behave("silent")
    started = time.monotonic()
    response = Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
    took = time.monotonic() - started
    assert _busy(response.content.decode())
    assert 0.9 <= took < 5
    assert standin.count() == 1  # no retry
    assert limits.totals()["not_made"] == 1


def test_six_simultaneous_submits_run_four_and_turn_two_away():
    standin.slow(1.5)
    tokens = [_token() for _ in range(6)]
    barrier = threading.Barrier(6)
    results = [None] * 6

    def go(index):
        try:
            barrier.wait(timeout=30)
            results[index] = Client().post(
                "/planner/en/submit/", {**VALUES, "form_token": tokens[index]}).content.decode()
        finally:
            connections.close_all()

    threads = [threading.Thread(target=go, args=(i,)) for i in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    busy = [_busy(html) for html in results]
    assert busy.count(True) == 2 and busy.count(False) == 4, busy
    assert standin.count() == 4
    assert _rows() == 4
    assert limits.totals() == {"requested": 4, "withheld": 0, "not_made": 0, "turned_away": 2}
    assert limits.in_use() == 0


def test_a_repeat_of_an_existing_token_with_all_slots_full_is_not_turned_away():
    token = _token()
    Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    with Holders(4):
        response = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
        assert "Farm planner" in response.content.decode()
    assert limits.totals()["turned_away"] == 0
    assert standin.count() == 1


def test_a_repeated_same_token_submit_makes_no_request_of_its_own():
    token = _token()
    Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert standin.count() == 1
    assert limits.totals()["requested"] == 1
    assert limits.in_use() == 0


# ----------------------------------------------- counts and the histogram

def test_the_histogram_records_each_shown_plan_by_whole_second_with_no_plan_id():
    standin.slow(1.2)
    Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
    standin.slow(0.0)
    Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
    histogram = limits.histogram()
    assert sum(histogram.values()) == 2
    assert histogram.get(1) == 1 and histogram.get(0) == 1, histogram
    assert {field.name for field in PlanTimeBucket._meta.fields} == {"second", "count"}
    assert {field.name for field in OutcomeCount._meta.fields} == {
        "day", "requested", "withheld", "not_made", "turned_away"}


def test_a_plan_that_is_not_made_is_not_in_the_histogram():
    standin.behave("error")
    Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
    assert limits.histogram() == {}


def test_the_invalid_input_count_is_not_changed_by_the_new_counts():
    from apps.planner.models import InvalidInputCount

    Client().post("/planner/en/submit/", {**VALUES, "form_token": _token()})
    assert InvalidInputCount.objects.count() == 0


# ------------------------------------------------------ the timed runs

def _compose_command(port):
    text = (ROOT / "deploy/server/compose.yaml").read_text(encoding="utf-8")
    found = re.search(r'^\s+command: (\["gunicorn".*\])\s*$', text, re.M)
    command = json.loads(found.group(1))
    command[0] = str(Path(sys.executable).parent / "gunicorn")
    if port:
        command[command.index("--bind") + 1] = f"0.0.0.0:{port}"
    return command


def _free_port():
    """A port nothing listens on, so the run needs no setting and never
    meets another server on the compose file's 8000."""
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Server:
    """The unchanged compose web command (two workers) started locally,
    with ADR-006's values (threads 8, worker timeout 120) and the
    stand-in's settings in its environment (gunicorn switches to its
    threaded worker by itself when threads is above 1),
    on the test databases of this run."""

    def __init__(self, **extra):
        self.port = int(os.environ.get("NAKURU_PLANNER_TIMED_PORT") or _free_port())
        self.env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "config.settings.test",
            "NAKURU_DB_NAME": "test_nakuru",
            "NAKURU_DB_PLANNER_NAME": "test_nakuru_planner",
            "NAKURU_PLANNER_PUBLIC": "on",
            "GUNICORN_CMD_ARGS": "--threads 8 --timeout 120",
            **extra,
        }

    def __enter__(self):
        self.process = subprocess.Popen(
            _compose_command(self.port),
            cwd=ROOT, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if self.get("/planner/en/")[0] == 200:
                    return self
            except OSError:
                pass
            time.sleep(0.5)
        self.__exit__()
        raise AssertionError(f"the server did not start: {self.errors[-1500:]}")

    def __exit__(self, *exc):
        self.process.terminate()
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.errors = self.process.stderr.read().decode(errors="replace")
        self.process.stderr.close()

    def _request(self, method, path, body=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=130)
        try:
            headers = {"Host": "localhost", "Connection": "close"}
            if body is not None:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return response.status, response.read().decode()
        finally:
            connection.close()

    def get(self, path):
        return self._request("GET", path)

    def submit(self):
        token = re.search(r'name="form_token" value="([0-9a-f]{64})"',
                          self.get("/planner/en/")[1]).group(1)
        return self._request(
            "POST", "/planner/en/submit/",
            urllib.parse.urlencode({**VALUES, "form_token": token}))


def _timed(function):
    return pytest.mark.skipif(
        not TIMED, reason="a long timed run: set NAKURU_PLANNER_TIMED_RUNS=1")(function)


@_timed
def test_timed_ac6_four_hold_the_fifth_is_turned_away_and_silence_ends_at_the_budget():
    delay = os.environ.get("NAKURU_PLANNER_TIMED_DELAY", "60")
    report = {}
    with Server(NAKURU_PLANNER_STANDIN_DELAY=delay) as server:
        holders = [threading.Thread(target=lambda: report.setdefault(
            id(threading.current_thread()), server.submit())) for _ in range(4)]
        for thread in holders:
            thread.start()
        deadline = time.monotonic() + 20
        while limits.in_use() < 4 and time.monotonic() < deadline:
            time.sleep(0.2)
        assert limits.in_use() == 4, "exactly 4 running"
        turned = []
        for _ in range(8):  # fresh connections: both workers are reached
            started = time.monotonic()
            status, html = server.submit()
            took = time.monotonic() - started
            turned.append(took)
            assert status == 200 and _busy(html)
            assert took < 2, took
        assert limits.in_use() == 4
        assert limits.totals()["turned_away"] == 8
        print(f"\nAC6: 4 running; 8 fifth submits turned away in {max(turned):.2f}s at most")
        for thread in holders:
            thread.join(timeout=float(delay) + 40)
        assert all(_plain(html).count(wording.text("plan_title", "en")) for _, html in
                   report.values()), "the four held plans were shown"
        assert limits.in_use() == 0
    assert "Traceback" not in server.errors and "WORKER TIMEOUT" not in server.errors

    OutcomeCount.objects.all().delete()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    with Server(NAKURU_PLANNER_STANDIN_MODE="silent") as server:
        started = time.monotonic()
        status, html = server.submit()
        took = time.monotonic() - started
    print(f"AC6: a stand-in that never answers ended in the busy message after {took:.1f}s")
    assert status == 200 and _busy(html)
    assert took <= 95, took
    assert limits.totals()["not_made"] == 1 and _rows() == 0


@_timed
def test_timed_ac7_plans_delayed_10_to_55_seconds_are_timed_and_recorded(monkeypatch):
    plans_wanted = int(os.environ.get("NAKURU_PLANNER_TIMED_PLANS", "40"))
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_DELAY", "10-55")
    monkeypatch.setenv("NAKURU_PLANNER_STANDIN_SEED", "20261207")
    queue = list(range(plans_wanted))
    lock = threading.Lock()
    times = []

    def worker():
        try:
            while True:
                with lock:
                    if not queue:
                        return
                    queue.pop()
                token = _token()
                started = time.monotonic()
                html = Client().post(
                    "/planner/en/submit/", {**VALUES, "form_token": token}).content.decode()
                took = time.monotonic() - started
                assert wording.text("plan_title", "en") in _plain(html)
                with lock:
                    times.append(took)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker) for _ in range(limits.MAX_CALLS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=plans_wanted * 60)
    assert len(times) == plans_wanted
    delays = standin.delays()
    assert len(delays) == plans_wanted and all(10 <= d <= 55 for d in delays)
    histogram = limits.histogram()
    assert sum(histogram.values()) == plans_wanted
    ordered = sorted(times)
    p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
    print(f"\nAC7: {plans_wanted} plans; delays {min(delays):.1f}-{max(delays):.1f}s; "
          f"p95 {p95:.1f}s against NFR-002's 60s ({'within' if p95 <= 60 else 'ABOVE'}); "
          f"histogram {dict(sorted(histogram.items()))}")
