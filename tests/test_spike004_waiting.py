"""T-013 spike tests: the waiting address behaves locally as TASK-002 AC3
requires - busy beyond 4, secret required, unknown-address answer, and no
change when the switch is absent - and the hold slots survive a killed
holder (a dead process's slot is reclaimed) and a failing release (the
answer still goes out). All data is synthetic; the stand-in holds are
shortened by monkeypatching so the tests stay quick, and the shared slot
state lives in a per-test directory. The tests call the wrapped WSGI
application directly (as gunicorn's worker would), not through Django's test
client, because the waiting address sits in front of Django."""
import io
import os
import secrets
import subprocess
import threading
import time

import pytest
from django.core.wsgi import get_wsgi_application

from spike004 import waiting

# A synthetic test secret (generated here, never a real one).
SECRET = secrets.token_hex(16)
HOLD = 0.5  # shortened stand-in hold for the tests


@pytest.fixture
def state(tmp_path, monkeypatch):
    """A private directory for the shared hold count."""
    monkeypatch.setattr(waiting, "_STATE_DIR", str(tmp_path / "state"))
    return tmp_path / "state"


@pytest.fixture
def hold_fast(monkeypatch):
    monkeypatch.setattr(waiting, "HOLD_SECONDS", HOLD)


@pytest.fixture
def switch_on(monkeypatch):
    """The switch is on: the secret is in the process environment."""
    monkeypatch.setenv(waiting.SECRET_VAR, SECRET)


@pytest.fixture
def django_app():
    return get_wsgi_application()


def call(app, path, key=None):
    """One WSGI request to the wrapped application; returns (status, body)."""
    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "SERVER_NAME": "testserver",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(b""),
        "wsgi.errors": io.StringIO(),
        "wsgi.multithread": True,
        "wsgi.multiprocess": True,
        "wsgi.run_once": False,
    }
    if key is not None:
        environ[waiting.SECRET_HEADER] = key
    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status

    body = b"".join(app(environ, start_response))
    return captured["status"], body


def hold_in_threads(app, n=4):
    """Send n secret-carrying requests to the waiting address, each in its
    own thread (as two web workers would hold them); returns the threads, the
    per-thread results and errors. Results are filled when the threads end."""
    results = [None] * n
    errors = []

    def holder(i):
        started = time.monotonic()
        try:
            status, body = call(app, waiting.WAIT_PATH, key=SECRET)
            results[i] = (status, body, time.monotonic() - started)
        except Exception as exc:  # noqa: BLE001 - recorded and asserted on
            errors.append(exc)

    threads = [threading.Thread(target=holder, args=(i,)) for i in range(n)]
    for thread in threads:
        thread.start()
    return threads, results, errors


def wait_until_held(n=4, timeout=10.0):
    """Wait until the shared count shows n held requests."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if waiting._count() == n:
            return
        time.sleep(0.01)
    raise AssertionError(f"the {n} requests were not held in time")


def join_holders(threads, results, errors):
    for thread in threads:
        thread.join(timeout=30)
    for thread in threads:
        assert not thread.is_alive(), "a held request did not finish"
    assert not errors, f"a held request raised: {errors!r}"


def dead_pid():
    """A pid that is certainly not running: a finished helper process's."""
    proc = subprocess.Popen(["true"])
    proc.wait()
    return proc.pid


def write_marker(slot, content):
    os.makedirs(waiting._STATE_DIR, exist_ok=True)
    waiting._write(waiting._slot_path(slot), content)


# --- busy beyond 4 ---------------------------------------------------------


def test_fifth_request_turned_away_at_once_while_four_are_held(
    state, hold_fast, switch_on, django_app
):
    app = waiting.wrap(django_app)
    threads, results, errors = hold_in_threads(app)
    try:
        wait_until_held()
        assert waiting._count() == 4
        started = time.monotonic()
        status, body = call(app, waiting.WAIT_PATH, key=SECRET)
        elapsed = time.monotonic() - started
        assert status == "503 Service Unavailable"
        assert b"SPIKE-004 BUSY" in body
        assert elapsed < 2.0, "the busy answer must come at once"
        assert waiting._count() == 4, "the fifth request took no hold slot"
    finally:
        join_holders(threads, results, errors)
    # Each of the 4 held requests waited out the stand-in and was answered,
    # and every slot was given back.
    for status, body, held_for in results:
        assert status == "200 OK"
        assert b"SPIKE-004 DONE" in body
        assert held_for >= HOLD, "the stand-in did not wait out the hold"
    assert waiting._count() == 0


# --- secret required -------------------------------------------------------


@pytest.mark.django_db
def test_without_the_secret_the_waiting_path_answers_as_an_unknown_address(
    state, switch_on, django_app
):
    app = waiting.wrap(django_app)
    waiting_status, waiting_body = call(app, waiting.WAIT_PATH)
    unknown_status, unknown_body = call(app, "/not-a-real-page/")
    assert waiting_status == unknown_status == "404 Not Found"
    assert waiting_body == unknown_body


@pytest.mark.django_db
def test_with_a_wrong_secret_the_waiting_path_answers_as_an_unknown_address(
    state, switch_on, django_app
):
    app = waiting.wrap(django_app)
    wrong_status, wrong_body = call(app, waiting.WAIT_PATH, key="not-the-secret")
    unknown_status, unknown_body = call(app, "/not-a-real-page/")
    assert wrong_status == unknown_status == "404 Not Found"
    assert wrong_body == unknown_body


# --- switch absent = no change ---------------------------------------------


@pytest.mark.django_db
def test_without_the_switch_nothing_is_wrapped_and_nothing_is_answered(
    state, django_app, monkeypatch
):
    monkeypatch.delenv(waiting.SECRET_VAR, raising=False)
    app = waiting.wrap(django_app)
    assert app is django_app, "without the secret the application is unchanged"
    # Even a secret-carrying request reaches the platform: the same answer an
    # unknown address gets.
    status, _ = call(app, waiting.WAIT_PATH, key=SECRET)
    unknown_status, _ = call(app, "/not-a-real-page/")
    assert status == unknown_status == "404 Not Found"


# --- a killed holder's slot is reclaimed (F-1) ------------------------------


def test_a_slot_held_by_a_dead_process_is_reclaimed(
    state, hold_fast, switch_on, django_app
):
    # All four slots carry markers of a process that is not running any more
    # (as after a killed worker): none of them counts as taken.
    dead = dead_pid()
    for slot in range(1, waiting.LIMIT + 1):
        write_marker(slot, f"{dead} 12345")
    app = waiting.wrap(django_app)
    threads, results, errors = hold_in_threads(app, n=1)
    try:
        # The request is not turned away: it takes a reclaimed slot and is
        # held, and only its own live marker counts as taken.
        wait_until_held(n=1)
        assert waiting._count() == 1
    finally:
        join_holders(threads, results, errors)
    status, body, held_for = results[0]
    assert status == "200 OK"
    assert b"SPIKE-004 DONE" in body
    assert held_for >= HOLD
    assert waiting._count() == 0


def test_a_marker_with_a_recycled_pid_is_reclaimed(state):
    # A marker naming a process that IS running but with a start time that is
    # not its own (the pid was recycled): it does not count as taken either.
    for slot in range(1, waiting.LIMIT + 1):
        write_marker(slot, f"{os.getpid()} 1")
    assert waiting._try_acquire() is not None, "a recycled pid must not keep a slot"


# --- a failing release still answers (F-2) ----------------------------------


def test_a_failing_release_still_answers_done(
    state, hold_fast, switch_on, django_app, monkeypatch
):
    def broken_release(slot):
        raise OSError("state directory gone")

    monkeypatch.setattr(waiting, "_release", broken_release)
    app = waiting.wrap(django_app)
    status, body = call(app, waiting.WAIT_PATH, key=SECRET)
    assert status == "200 OK"
    assert b"SPIKE-004 DONE" in body
