"""At most 5 new step 1 starts a day from one internet address (TASK-057,
FR-018, ADR-013, DEC-015).

The count is held in this web process's memory only, one number per address
for the current East Africa Time day, of the starts that are running or have
shown step 1. It is emptied when the day changes and no address or per-address
number is ever written to a table, a file or a log. Each web process counts
apart and a restart empties the count; that is accepted (no stricter bound).

The address is the connection's own. Only a connection from the trusted front
door is believed about `X-Forwarded-For`, and then only its rightmost entry,
which is the one the front door itself wrote. The front door is named by
NAKURU_PLANNER_FRONT_DOOR (or PLANNER_FRONT_DOOR in the settings): a
private-network name or an address. It is looked up with a short wait and
the answer is kept for a few seconds, so a recreated front door is recognised
again within that time. A configured name that cannot be looked up is logged
and alerted, and the header is ignored. Unset trusts no connection.

Submits turned away by this limit are counted per day in the platform
database (`AddressTurnAwayCount`): a day and a number, no address.
"""
import ipaddress
import logging
import os
import socket
import threading
import time

from django.conf import settings
from django.db.models import F

from apps.core import alerts, clock
from apps.planner import alert_hold
from apps.planner.models import AddressTurnAwayCount

log = logging.getLogger(__name__)

PER_ADDRESS = 5
MISSING_KIND = "front-door address missing"
MISSING_TEXT = ("The front door sent a planner submit with no forwarded address, so the daily "
                "limit per address counts such submits together. Check the front door.")
MISSING_LINE = "planner: front-door address missing; the submit is counted under the connection's own address"
UNKNOWN_KIND = "front-door not found"
UNKNOWN_TEXT = ("The planner cannot look up the front door it is set to trust, so forwarded addresses are "
                "ignored and submits through it are counted together. Check the front door setting.")
UNKNOWN_LINE = "planner: the front door cannot be looked up; forwarded addresses are ignored"
ALERT_HOURS = 24
# How long one lookup of the front door may take, and how long its answer is kept.
LOOKUP_SECONDS = 1.0
CACHE_SECONDS = 5.0

_lock = threading.Lock()
_day = None
_starts = {}
# (name, the monotonic time it stops being used, addresses) of the last lookup.
_found = None


def _plain(text):
    """One spelling for one address; None when the text is not an address."""
    try:
        address = ipaddress.ip_address(text.strip())
    except ValueError:
        return None
    return str(getattr(address, "ipv4_mapped", None) or address)


def _report(line, kind, text):
    """One fixed log line and one alert a day, neither holding any address."""
    log.warning(line)
    try:
        alert_hold.send(kind, lambda: alerts.send(kind, text, dedupe_key="planner", dedupe_hours=ALERT_HOURS))
    except Exception:  # noqa: BLE001 - an alert that cannot be sent never stops a farmer's plan
        log.error("planner: the %s alert could not be sent", kind)


def _look_up(name):
    """The addresses of one name; empty when the lookup fails or takes longer
    than LOOKUP_SECONDS (the lookup itself has no time limit, so it runs on
    its own thread and is left behind)."""
    found = []

    def ask():
        try:
            found.append(socket.getaddrinfo(name, None, type=socket.SOCK_STREAM))
        except (OSError, UnicodeError):
            pass

    thread = threading.Thread(target=ask, daemon=True)
    thread.start()
    thread.join(LOOKUP_SECONDS)
    return frozenset(_plain(entry[4][0]) for entries in found[:1] for entry in entries) - {None}


def front_door_name():
    """The configured name of the trusted front door; empty when missing. The
    production check reads it here too (TASK-070)."""
    name = str(getattr(settings, "PLANNER_FRONT_DOOR", None) or "").strip()
    return name or os.environ.get("NAKURU_PLANNER_FRONT_DOOR", "").strip()


def _front_door():
    """The addresses of the trusted front door; empty when none is configured
    or its name cannot be looked up."""
    global _found
    name = front_door_name()
    if not name:
        return frozenset()
    kept = _found
    if kept and kept[0] == name and time.monotonic() < kept[1]:
        return kept[2]
    addresses = _look_up(name)
    _found = (name, time.monotonic() + CACHE_SECONDS, addresses)
    if not addresses:
        _report(UNKNOWN_LINE, UNKNOWN_KIND, UNKNOWN_TEXT)
    return addresses


def client_address(request):
    """The address this submit counts under (see the module's words)."""
    remote = request.META.get("REMOTE_ADDR", "")
    own = _plain(remote) or remote
    if own not in _front_door():
        return own
    forwarded = _plain(request.META.get("HTTP_X_FORWARDED_FOR", "").rsplit(",", 1)[-1])
    if forwarded is None:
        _report(MISSING_LINE, MISSING_KIND, MISSING_TEXT)
        return own
    return forwarded


def _today():
    """Today's counts; call only while holding the lock."""
    global _day
    today = clock.today_eat()
    if today != _day:
        _day = today
        _starts.clear()
    return _starts


def reset():
    """Empty the counts and the alert holds, and forget the last lookup (the
    tests)."""
    global _found
    _found = None
    alert_hold.reset()
    with _lock:
        _starts.clear()


class Start:
    """One submit's place in its address's count: taken before the request to
    the AI, and given back at the end unless step 1 was shown."""

    def __init__(self, address):
        self._address = address
        self._taken = None

    def full(self):
        with _lock:
            return _today().get(self._address, 0) >= PER_ADDRESS

    def take(self):
        """Count this start as running; False, with nothing counted, when
        the address already has its 5."""
        with _lock:
            starts = _today()
            if starts.get(self._address, 0) >= PER_ADDRESS:
                return False
            starts[self._address] = starts.get(self._address, 0) + 1
            self._taken = _day
            return True

    def shown(self):
        """Step 1 was shown: the start stays counted."""
        self._taken = None

    def end(self):
        """Give back a start that did not show step 1. A start taken on an
        earlier day has nothing left to give back."""
        with _lock:
            if self._taken is None:
                return
            starts = _today()
            if self._taken == _day and self._address in starts:
                starts[self._address] -= 1
                if not starts[self._address]:
                    del starts[self._address]
            self._taken = None


def count_turn_away():
    """Add one to today's count of submits turned away by this limit."""
    day = clock.today_eat()
    AddressTurnAwayCount.objects.get_or_create(day=day)
    AddressTurnAwayCount.objects.filter(day=day).update(turned_away=F("turned_away") + 1)


def turn_aways():
    """{day: submits turned away by this limit}."""
    return dict(AddressTurnAwayCount.objects.filter(turned_away__gt=0).values_list("day", "turned_away"))
