"""The planner's alerts sent inside a farmer's request (ADR-025, TASK-071).

Each one is sent whole or not at all: a send that fails or is cut off leaves
no alert record to hold back the next try. In each web process only one
alert of a kind is sent at a time, and a kind whose send failed is held back
for 15 minutes; meanwhile the other requests skip it at once, so a mail
server that has stopped answering does not make every farmer wait.

The hold lives in this process's memory only, as a kind and a time: a new
process starts with none. Alerts sent by jobs do not come through here.
"""
import datetime as dt
import logging
import threading

from django.db import transaction

from apps.core import clock

log = logging.getLogger(__name__)

HOLD = dt.timedelta(minutes=15)

_lock = threading.Lock()
_running = set()    # kinds being sent now
_held = {}          # kind: the time its send failed


def send(kind, call):
    """Run `call`, which sends one alert of this kind, unless one is being
    sent or the kind is held. What `call` raises is raised here, after its
    writes are undone and the hold has started."""
    with _lock:
        since = _held.get(kind)
        # a held time later than now (the clock stepped back) holds nothing
        running = kind in _running
        skip = running or (since is not None and dt.timedelta(0) <= clock.now() - since < HOLD)
        if not skip:
            _running.add(kind)
            _held.pop(kind, None)
    if skip:
        log.warning("planner: the %s alert is %s", kind, "already being sent" if running else "held")
        return
    sent = False
    try:
        with transaction.atomic():
            call()
        sent = True
    finally:
        with _lock:
            _running.discard(kind)
            if not sent:
                _held[kind] = clock.now()


def reset():
    """Forget every hold (the tests). A send that is running stays marked; it
    unmarks itself when it ends."""
    with _lock:
        _held.clear()
