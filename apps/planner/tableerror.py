"""A table problem found while a plan is made (TASK-022, ADR-017 (10)).

Two kinds, one count and one alert each time:

- a gap: a value a plan needs is missing from a table; the farmer reads the
  neutral "not planned" message and no plan row is made;
- order: the good, typical and bad cases fall out of order at run time; the
  farmer reads step 1 with the no-figure line in place of the payback line.

The count is one row a day in the platform database, apart from the four
outcome kinds. The alert goes through the existing alert function and holds
a kind and counts only: never anything the farmer typed (ADR-003, CON-002).
A failing count write or alert is logged and never changes what the farmer reads.
"""
import logging

from django.db.models import F

from apps.core import alerts, clock
from apps.planner import alert_hold
from apps.planner.models import TableErrorCount

GAP = "gap"
ORDER = "order"
KINDS = (GAP, ORDER)
_MESSAGE = {
    GAP: "Planner table error: a value a plan needs is missing from a table; "
         "the plan was not made. Table errors today: {today}.",
    ORDER: "Planner table error: the three cases fell out of order; the plan "
           "was shown with the no-figure line. Table errors today: {today}.",
}


def count_one():
    """Add one to today's table-error count; returns today's number."""
    day = clock.today_eat()
    TableErrorCount.objects.get_or_create(day=day, defaults={"count": 0})
    TableErrorCount.objects.filter(day=day).update(count=F("count") + 1)
    return TableErrorCount.objects.get(day=day).count


def record(kind):
    """One table-error count and one alert to komy. A failing alert never
    changes what the farmer reads."""
    if kind not in KINDS:
        raise ValueError(kind)
    log = logging.getLogger("apps.planner")
    try:
        today = count_one()
    except Exception:  # noqa: BLE001 - the answer to the farmer does not depend on the counter
        log.error("planner table error count could not be written")
        today = "unknown"
    try:
        message = _MESSAGE[kind].format(today=today)
        alert_hold.send("planner_table_error", lambda: alerts.send("planner_table_error", message))
    except Exception:  # noqa: BLE001 - the answer to the farmer does not depend on the alert
        log.error("planner table error alert could not be sent")
