"""The thinnest AI stand-in (Decisions log, owner answer to Q2).

TASK-007 builds the full stand-in; before it exists, this one only
records the requests it receives, answers with a fixed acknowledgement
and can be slowed, so the refusal and double-submit criteria (AC3, AC6)
can be checked. It never contacts a network and holds no key (VER-205,
CON-004): requests are kept in memory for tests and staging drills only.
"""
import threading

from apps.core import clock

_LOCK = threading.Lock()
_requests = []
_delay_seconds = 0.0


def reset():
    global _delay_seconds
    with _LOCK:
        _requests.clear()
        _delay_seconds = 0.0


def slow(seconds):
    """Make every later request take this long, for the simultaneous
    double-submit test (AC6)."""
    global _delay_seconds
    with _LOCK:
        _delay_seconds = float(seconds)


def record(inputs, lang):
    """One plan request: recorded at once (so a request under way is
    already counted), then held for the configured time."""
    with _LOCK:
        _requests.append({"lang": lang, "inputs": dict(inputs), "at": clock.now()})
        delay = _delay_seconds
    if delay:
        import time

        time.sleep(delay)
    return {"state": "recorded"}


def requests():
    with _LOCK:
        return list(_requests)


def count():
    with _LOCK:
        return len(_requests)
