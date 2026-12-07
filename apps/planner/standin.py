"""The thinnest AI stand-in (Decisions log, owner answer to Q2).

TASK-007 builds the full stand-in; before it exists, this one only
records the requests it receives, answers with a made-up slot-only plan
text (ADR-004) and can be slowed, so the refusal and double-submit
criteria (AC3, AC6) can be checked. It never contacts a network and
holds no key (VER-205, CON-004): requests are kept in memory for tests
and staging drills only.
"""
import threading

from apps.core import clock
from apps.planner import wording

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


def text(lang):
    """The stand-in's slot-only plan text (ADR-004): a fixed made-up
    sectioned text whose every number is a named slot the platform fills
    from the rule outputs. The fixed page texts — the warning, the
    structure note, the county note and the messages — are never part of
    it; the full client and the check of this text are TASK-007."""
    return "\n".join((
        wording.text("standin_house", lang),
        wording.text("standin_feed_water", lang),
    ))


def record(inputs, lang):
    """One plan request: recorded at once (so a request under way is
    already counted), then held for the configured time. Returns the
    slot-only plan text of text(lang)."""
    with _LOCK:
        _requests.append({"lang": lang, "inputs": dict(inputs), "at": clock.now()})
        delay = _delay_seconds
    if delay:
        import time

        time.sleep(delay)
    return text(lang)


def requests():
    with _LOCK:
        return list(_requests)


def count():
    with _LOCK:
        return len(_requests)
