"""komy's three alerts about Claude (TASK-058, FR-012, ADR-006, RISK-205).

(c) at once on the first HTTP error answer of each lasting form; (a) and (b)
once an East Africa Time day has ended, when more than 1 in 4 of its
requested plans were withheld, or were not made. A message holds only the
form's status, type and code, or a day and its counts: nothing about any
farmer, plan or answer. Nothing here raises: an alert that cannot be raised
is logged, and never changes what a farmer reads or stops the hourly job.
"""
import datetime as dt
import logging

from django.db import connection, transaction

from apps.core import alerts, clock
from apps.planner import alert_hold, client
from apps.planner.models import OutcomeCount

log = logging.getLogger(__name__)

KIND_REFUSAL = "planner_claude_refusal"
KIND_WITHHELD = "planner_withheld_share"
KIND_NOT_MADE = "planner_not_made_share"
# A form already alerted is not alerted again inside this window.
REFUSAL_WINDOW_HOURS = 24
# A day is judged only during the day after it, so any window of a day or
# more gives at most one alert per kind per day.
SHARE_WINDOW_HOURS = 48

# The short forms that do not depend on `retry-after`: (status, type).
SHORT_FORMS = frozenset({
    (500, "api_error"), (504, "timeout_error"),
    (529, "overloaded_error"), (503, "overloaded_error"),
})


def is_short(form):
    """A short failure passes by itself; every other HTTP error answer is
    lasting, listed or not. No message text is read."""
    if form.status == 429 and form.retry_after:
        return True
    return (form.status, form.type) in SHORT_FORMS


def _send(kind, message, key, hours, *, in_request=False):
    """alerts.send, whole or not at all: if the email or SMS cannot be
    queued, no alert record is left to hold back the next try. Of two calls
    for the same alert at once, one sends and the other does nothing. Inside
    a farmer's request it also goes through the process's hold."""
    def attempt():
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0))",
                               [f"{kind} {key}"])
                if not cursor.fetchone()[0]:
                    return
            alerts.send(kind, message, dedupe_key=key, dedupe_hours=hours)

    try:
        if in_request:
            alert_hold.send(kind, attempt)
        else:
            attempt()
    except Exception as error:  # noqa: BLE001 - an alert never breaks a page or the job
        # the class only: an exception's own text could hold anything
        log.error("the %s alert could not be raised: %s", kind, type(error).__name__)


def refusal(form):
    """Alert (c): called for every failed request with its Form, or None
    when there was no HTTP error answer (that counts as not made only)."""
    if form is None or is_short(form):
        return
    retry_after = "present" if form.retry_after else "absent"
    # the key tells raw forms apart, the message shows only plain identifiers
    digest = form.digest or client.raw_digest(form.type, form.code)
    _send(KIND_REFUSAL,
          f"Claude gave a lasting refusal: HTTP {form.status}, type {form.type or 'none'}, "
          f"code {form.code or 'none'}, retry-after {retry_after}.",
          f"{form.status} {digest} {retry_after}", REFUSAL_WINDOW_HOURS, in_request=True)


def judge_ended_day():
    """Alerts (a) and (b) for the East Africa Time day before today."""
    day = clock.today_eat() - dt.timedelta(days=1)
    row = OutcomeCount.objects.filter(day=day).first()
    if row is None:
        return
    for kind, number, words in ((KIND_WITHHELD, row.withheld, "withheld"),
                                (KIND_NOT_MADE, row.not_made, "not made")):
        # strictly more than 1 in 4; a day with nothing requested has no share
        if row.requested and number * 4 > row.requested:
            _send(kind, f"On {day.isoformat()}, {number} of {row.requested} requested plans "
                        f"were {words}: more than 1 in 4.",
                  day.isoformat(), SHARE_WINDOW_HOURS)
