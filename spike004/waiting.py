"""The temporary, test-only waiting address (T-013, packet Q-089 A).

One URL path answers in front of the platform WSGI application:

- only requests carrying the secret (header ``X-Spike004-Key``, compared
  constant-time against the secret the switch carries) are answered; every
  other request - including this path without or with a wrong secret - is
  passed to the platform unchanged, so it gets exactly the answer an unknown
  address gets;
- a secret-carrying request is held for ``HOLD_SECONDS`` on a stand-in
  (``time.sleep``: no outbound connection, nothing stored, no personal
  data), while at most ``LIMIT`` requests across both web workers are held
  at once; the slots are shared between the worker processes through one
  marker file per slot under /tmp, each naming the process that holds it
  (pid and start time), so a slot counts as taken only while that exact
  process is still running and a killed worker's slots are reclaimed by the
  next request instead of staying taken; the database is not used (no
  table, no migration);
- beyond the limit the request is turned away at once with the busy answer.

``limit.count`` in the same directory is a read-out of the slot state for
the guide (how many slots are taken), rewritten under the lock whenever the
slots change; the markers are the authoritative state.

The busy and done bodies carry the fixed texts F-007 fixes. The address is
switched on only by the spike start configuration (spike004/gunicorn_spike.py,
selected from the environment); without the switch this module never loads
and the copy behaves exactly as main at Base-sha. Removed at put-back.
"""
import fcntl
import hmac
import logging
import os
import time

WAIT_PATH = "/spike004-wait/"
SECRET_HEADER = "HTTP_X_SPIKE004_KEY"  # WSGI name of the X-Spike004-Key header
SECRET_VAR = "SPIKE004_SECRET"  # carried by the switch (--env SPIKE004_SECRET=...)
HOLD_SECONDS = 60.0  # the stand-in waits 60 seconds (VER-202)
LIMIT = 4  # at most 4 waiting requests across both web workers (ADR-006)
BUSY = "SPIKE-004 BUSY"  # fixed busy text (F-007)
DONE = "SPIKE-004 DONE"  # fixed done text (F-007)

# Where the shared hold state lives: one marker file per slot (slot.1 ...
# slot.4) plus the guide's read-out (limit.count), under /tmp inside the web
# container, shared by both worker processes. A marker holds nothing but its
# holder's pid and start time. Tests point this at their own directory by
# monkeypatching the name.
_STATE_DIR = "/tmp/spike004-state"
_LOCK_FILE = "limit.lock"
_COUNT_FILE = "limit.count"


def _paths():
    return os.path.join(_STATE_DIR, _LOCK_FILE), os.path.join(_STATE_DIR, _COUNT_FILE)


def _slot_path(slot):
    return os.path.join(_STATE_DIR, f"slot.{slot}")


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def _write(path, content):
    with open(path, "w") as f:
        f.write(content)


def _proc_start_time(pid):
    """The process's start time (/proc/<pid>/stat field 22), 0 if unknown."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            return int(f.read().rsplit(")", 1)[1].split()[19])
    except (OSError, ValueError, IndexError):
        return 0


def _marker():
    """This process's marker content: its pid and start time, so a recycled
    pid cannot keep a dead holder's slot."""
    return f"{os.getpid()} {_proc_start_time(os.getpid())}"


def _marker_alive(content):
    """A marker counts as taken only while the exact process it names is
    still running (start time checked too, so a recycled pid does not keep
    a dead holder's slot)."""
    try:
        pid_text, start_text = content.split()
        pid, start = int(pid_text), int(start_text)
    except ValueError:
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # the process exists
    now = _proc_start_time(pid)
    return start == 0 or now == start or now == 0


def _alive_slots():
    """The slots whose markers name a running process."""
    alive = []
    for slot in range(1, LIMIT + 1):
        content = _read(_slot_path(slot))
        if content and _marker_alive(content):
            alive.append(slot)
    return alive


def _count():
    """How many slots are taken right now (locked read; used by tests)."""
    os.makedirs(_STATE_DIR, exist_ok=True)
    lock_path, _ = _paths()
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return len(_alive_slots())


def _refresh_count(count_path):
    """Rewrite the guide's read-out (F-8): how many slots are taken."""
    _write(count_path, str(len(_alive_slots())))


def _try_acquire():
    """Take one of the LIMIT hold slots, shared across the web worker
    processes; returns the slot number, or None when all slots are taken by
    running processes. A slot whose holder has died is reclaimed here (F-1);
    the flock keeps this race-free across processes."""
    os.makedirs(_STATE_DIR, exist_ok=True)
    lock_path, count_path = _paths()
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        marker = _marker()
        taken = None
        for slot in range(1, LIMIT + 1):
            content = _read(_slot_path(slot))
            if content and _marker_alive(content):
                continue
            _write(_slot_path(slot), marker)
            taken = slot
            break
        _refresh_count(count_path)
        return taken


def _release(slot):
    """Give back the hold slot this request took. Only the holder's own
    marker is removed, so a slot another process has taken in the meantime
    (possible only after this process was thought dead) is left alone."""
    lock_path, count_path = _paths()
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = _slot_path(slot)
        if _read(path) == _marker():
            os.unlink(path)
        _refresh_count(count_path)


def wrap(app):
    """Put the waiting address in front of the platform WSGI application.

    Without the secret in the process environment (the switch carries it) the
    application is returned unchanged: nothing is intercepted and the copy
    behaves exactly as main at Base-sha.
    """
    secret = os.environ.get(SECRET_VAR, "")
    if not secret:
        return app
    return WaitingAddress(app, secret)


class WaitingAddress:
    """WSGI wrapper: only the waiting path with the secret is answered."""

    def __init__(self, app, secret):
        self.app = app
        self._secret = secret.encode("utf-8")

    def __call__(self, environ, start_response):
        if environ.get("PATH_INFO", "") != WAIT_PATH:
            return self.app(environ, start_response)
        provided = environ.get(SECRET_HEADER, "").encode("utf-8")
        if not provided or not hmac.compare_digest(provided, self._secret):
            # Not carrying the secret: the same answer as an unknown address,
            # produced by the platform itself.
            return self.app(environ, start_response)
        return self._hold(start_response)

    def _hold(self, start_response):
        slot = _try_acquire()
        if slot is None:
            return _answer(start_response, "503 Service Unavailable", BUSY)
        try:
            time.sleep(HOLD_SECONDS)
        finally:
            # A failing release must never swallow the answer or raise a
            # traceback (F-2): the slot is lost either way, the answer still
            # goes out. One warning line, no traceback, so the log reading
            # (AC4) can tell it apart from a server error.
            try:
                _release(slot)
            except Exception:  # noqa: BLE001 - contained on purpose
                logging.getLogger(__name__).warning(
                    "SPIKE-004: could not release hold slot %s", slot
                )
        return _answer(start_response, "200 OK", DONE)


def _answer(start_response, status, text):
    body = (text + "\n").encode("ascii")
    start_response(
        status,
        [
            ("Content-Type", "text/plain; charset=utf-8"),
            ("Content-Length", str(len(body))),
        ],
    )
    return [body]
