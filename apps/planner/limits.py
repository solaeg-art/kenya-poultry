"""At most four calls at once across the whole site, the outcome counts and
the plan-time histogram (ADR-006, TASK-007).

The limit is held in the platform database as PostgreSQL session-level
advisory locks: four numbered slots, each taken with a non-waiting try
and held on the calling thread's own connection until the call ends. The
locks are shared by every web worker and thread, and the database frees a
slot by itself when its connection ends, so a worker that dies, or any
exit of the call, never leaves a slot taken. No plan, token, input or
address is part of a slot.

The counts (requested, withheld, not made, turned away by concurrency) are
one row a day and the plan-time histogram is one row per whole second,
both in the platform database and holding nothing about any farmer or
plan.
"""
from django.db import connections
from django.db.models import F

from apps.core import clock
from apps.planner.models import OutcomeCount, PlanTimeBucket

MAX_CALLS = 4
# The first number of every slot's two-number advisory lock key.
LOCK_SPACE = 1886217582

REQUESTED = "requested"
WITHHELD = "withheld"
NOT_MADE = "not_made"
TURNED_AWAY = "turned_away"
KINDS = (REQUESTED, WITHHELD, NOT_MADE, TURNED_AWAY)

# Whole seconds above this share the last bucket.
LAST_BUCKET_SECOND = 600


def try_acquire():
    """Take a free slot without waiting; returns its number, or None when
    all four are taken."""
    with connections["default"].cursor() as cursor:
        for slot in range(MAX_CALLS):
            cursor.execute("SELECT pg_try_advisory_lock(%s, %s)", [LOCK_SPACE, slot])
            if cursor.fetchone()[0]:
                return slot
    return None


def release(slot):
    """Free a slot taken by this thread."""
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT pg_advisory_unlock(%s, %s)", [LOCK_SPACE, slot])


def in_use():
    """How many slots are taken right now, by anyone."""
    with connections["default"].cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' "
            "AND classid = %s AND granted", [LOCK_SPACE])
        return cursor.fetchone()[0]


def count(kind):
    """Add one to today's count of one outcome; exactly one increment."""
    if kind not in KINDS:
        raise ValueError(kind)
    day = clock.today_eat()
    OutcomeCount.objects.get_or_create(day=day)
    OutcomeCount.objects.filter(day=day).update(**{kind: F(kind) + 1})


def record_time(seconds):
    """Add one plan to the plan-time histogram: one bucket per whole
    second, no plan id."""
    second = min(int(seconds), LAST_BUCKET_SECOND)
    PlanTimeBucket.objects.get_or_create(second=second)
    PlanTimeBucket.objects.filter(second=second).update(count=F("count") + 1)


def totals():
    """The counts over every day, by kind."""
    result = dict.fromkeys(KINDS, 0)
    for row in OutcomeCount.objects.all():
        for kind in KINDS:
            result[kind] += getattr(row, kind)
    return result


def histogram():
    """{second: plans} for every recorded second."""
    return {row.second: row.count for row in PlanTimeBucket.objects.all()}
