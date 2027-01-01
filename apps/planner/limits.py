"""At most four calls at once across the whole site, the outcome counts and
the plan-time histogram (ADR-006, TASK-007), and the day's overall limit of new
plans (ADR-013, TASK-056).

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

The day's overall limit (TASK-056) has its own row a day, `DailyLimitCount`:
`starts` is the number of new step 1 starts the locked money step has let
through to Claude on one East Africa Time day. Only that step raises it
(`claude_money.admit`, under its month-row lock), so it never passes the
limit across processes; the submit also reads it early, without a lock, to
turn a submit away, and counts that submit in `turned_away`. The "requested"
outcome count is apart: it counts Confirm attempts too.
"""
from django.db import connections, transaction
from django.db.models import F

from apps.core import clock
from apps.planner.models import DailyLimitCount, OutcomeCount, PlanTimeBucket

MAX_CALLS = 4
# New step 1 starts that may reach Claude in one East Africa Time day (FR-018).
DAILY_STARTS = 60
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


def day_full(day=None):
    """Whether the day's (today's) overall limit of new starts is reached."""
    return DailyLimitCount.objects.filter(
        day=day or clock.today_eat(), starts__gte=DAILY_STARTS).exists()


def _raise_daily_limit(day, field):
    DailyLimitCount.objects.get_or_create(day=day)
    DailyLimitCount.objects.filter(day=day).update(**{field: F(field) + 1})


def count_start(day):
    """Add one new start to the day's overall count. Only the locked money
    step calls this, in its own transaction."""
    _raise_daily_limit(day, "starts")


def count_daily_limit():
    """Add one to today's count of submits turned away by the day's overall
    limit."""
    _raise_daily_limit(clock.today_eat(), "turned_away")


def fill_today(day):
    """The restore runbook's step (4) (TASK-067): set today's (East Africa
    Time) count of new starts to the overall limit. Any other day is refused
    with nothing changed. Only `starts` of that one row is written; the row is
    made when the day has none. Returns (count before, count after)."""
    if day != clock.today_eat():
        raise ValueError("Only today (East Africa Time) can be set. Nothing is changed.")
    with transaction.atomic(using="default"):
        row, _ = DailyLimitCount.objects.select_for_update().get_or_create(day=day)
        before = row.starts
        row.starts = DAILY_STARTS
        row.save(update_fields=["starts"])
    return before, row.starts


def daily_limit_turn_aways():
    """{day: submits turned away by the day's overall limit}, for the days
    that had any."""
    return dict(DailyLimitCount.objects.filter(turned_away__gt=0).values_list("day", "turned_away"))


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
