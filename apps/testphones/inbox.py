"""Test-phone inbox for hosted staging (config.settings.hosted_staging).

On a host the web process and the worker run apart, so the stand-in's
in-memory list of sent messages cannot reach the test-phones page. This
keeps a copy of each message to or from a test phone in a shared cache
table instead. Made-up numbers and people only (ADR-003). Entries go after
24 hours; sign-in codes in them expire after 15 minutes anyway.
"""
import datetime as dt

from django.core.cache import caches

from apps.core import clock

ALIAS = "testphones"
KEY = "inbox"
FAILURES_KEY = "unlock-failures"
KEEP = dt.timedelta(hours=24)
LIMIT = 500


def _cache():
    return caches[ALIAS]


def _fresh(items, keep=KEEP):
    cutoff = (clock.now() - keep).timestamp()
    return [r for r in items if r.get("ts", 0) >= cutoff]


def add(number, body, direction):
    """direction "in": the platform sent it to the phone; "out": the phone replied."""
    now = clock.now()
    items = _fresh(_cache().get(KEY) or [])
    items.append({"to": number, "body": body, "direction": direction, "ts": now.timestamp(),
                  "at": now.astimezone(clock.EAT).strftime("%Y-%m-%d %H:%M EAT")})
    _cache().set(KEY, items[-LIMIT:], timeout=int(KEEP.total_seconds()))


def messages():
    """Every kept message, oldest first."""
    return _fresh(_cache().get(KEY) or [])


def note_failed_unlock():
    hour = dt.timedelta(hours=1)
    items = _fresh(_cache().get(FAILURES_KEY) or [], hour)
    items.append({"ts": clock.now().timestamp()})
    _cache().set(FAILURES_KEY, items, timeout=int(hour.total_seconds()))


def failed_unlocks_last_hour():
    return len(_fresh(_cache().get(FAILURES_KEY) or [], dt.timedelta(hours=1)))
