"""komy's wrong-plan and harm reports and the harm pause (TASK-062, FR-013,
FR-014, ADR-012, ADR-013).

Reports are monthly counts and the pause is one row, both in the platform
database: nothing here names a plan, a farmer or an address. A harm report
opens the pause; while it is open (or resuming) no new plan, step 2 or picture
starts. A report is written under the money month-row lock, which every locked
admission also takes before it reads the pause, so a report and an admission
never pass each other. Nothing here ends a pause (apps/planner/resume.py does).
"""
from django.db import ProgrammingError, transaction
from django.db.models import F

from apps.core import clock
from apps.planner.models import HarmPause, HarmTurnAwayCount, ReportCount

WRONG_PLAN = "wrong_plan"
HARM = "harm"
# PostgreSQL's "undefined table".
_NO_TABLE = "42P01"


def paused():
    """Is a harm pause in force (open or resuming)?

    A platform database still at an older migration has no pause table, so no
    report was ever recorded there and nothing is paused (the planner is read
    at older migrations by TASK-023's upgrade run). Only that one error is
    read so; any other failure is raised, never read as "not paused"."""
    try:
        with transaction.atomic(using="default"):     # a failed read leaves the caller's transaction usable
            return HarmPause.objects.filter(state__in=(HarmPause.OPEN, HarmPause.RESUMING)).exists()
    except ProgrammingError as error:
        if getattr(error.__cause__, "sqlstate", None) != _NO_TABLE:
            raise
        return False


def record(kind):
    """Count one report in the month it is recorded in (East Africa Time). A
    harm report also opens the pause; one already in force keeps its start. A
    pause that reads "resuming" reads "open" again, so that resume does not end
    it (TASK-065)."""
    # claude_money reads `paused`, so it is imported here, not at the top
    from apps.planner import claude_money

    if kind not in (WRONG_PLAN, HARM):
        raise ValueError("Unknown report.")
    with transaction.atomic(using="default"):
        claude_money._lock_month(clock.now())     # makes the month row if there is none
        now = clock.now()                         # the report's time: once it holds the lock
        month = now.astimezone(clock.EAT).date().replace(day=1)
        ReportCount.objects.get_or_create(month=month)
        ReportCount.objects.filter(month=month).update(**{kind: F(kind) + 1})
        if kind == HARM:
            HarmPause.objects.get_or_create(id=1, defaults={"state": HarmPause.OPEN, "opened_at": now})
            HarmPause.objects.filter(id=1, state=HarmPause.RESUMING).update(state=HarmPause.OPEN)


def count_turn_away():
    """Add one to today's count of submits turned away by the harm pause."""
    day = clock.today_eat()
    HarmTurnAwayCount.objects.get_or_create(day=day)
    HarmTurnAwayCount.objects.filter(day=day).update(turned_away=F("turned_away") + 1)


def turn_aways():
    """{day: submits turned away by the harm pause}."""
    return dict(HarmTurnAwayCount.objects.filter(turned_away__gt=0).values_list("day", "turned_away"))
