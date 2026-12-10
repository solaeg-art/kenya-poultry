"""komy's planner page (TASK-009): daily and monthly counts and nothing
about any plan.

It reads only counters and one status record in the platform database
(`LimitsCount` and the limits list check's `LimitsCheckStatus`, TASK-015, as
well as the counters below):
`OutcomeCount` (asked for, withheld, not made, turned away because four
were already running; one row a day) and `InvalidInputCount` (refused as
not fitting; one row a day). The days are East Africa Time days, as the
counters keep them, so a month is the calendar month in East Africa Time.
The page shows no plan, id, token, answer, text, link or list of plans,
and no plan-time histogram. It sits behind the existing komy check
(sign-in, then the authenticator step) and stays available when the
planner switch is off (ADR-014).
"""
from apps.planner import limitsgate, wording
from apps.planner.models import InvalidInputCount, LimitsCount, OutcomeCount
from apps.web import backoffice as bo
from apps.web.decorators import komy_required

HEADERS = ["Asked for", "Withheld", "Not made", "Turned away (four already running)",
           "Refused as not fitting", "Turned away (limits list check failed)",
           "Validator and engine disagree"]
FIELDS = ("requested", "withheld", "not_made", "turned_away", "invalid",
          "limits_check_failed", "disagree")


def daily():
    """{day: {field: count}} over both counters."""
    days = {}
    for row in OutcomeCount.objects.all():
        entry = days.setdefault(row.day, dict.fromkeys(FIELDS, 0))
        for name in FIELDS[:4]:
            entry[name] += getattr(row, name)
    for row in InvalidInputCount.objects.all():
        days.setdefault(row.day, dict.fromkeys(FIELDS, 0))["invalid"] += row.count
    for row in LimitsCount.objects.all():
        entry = days.setdefault(row.day, dict.fromkeys(FIELDS, 0))
        entry["limits_check_failed"] += row.limits_check_failed
        entry["disagree"] += row.disagree
    return days


def monthly(days):
    months = {}
    for day, entry in days.items():
        total = months.setdefault(day.strftime("%Y-%m"), dict.fromkeys(FIELDS, 0))
        for name in FIELDS:
            total[name] += entry[name]
    return months


@komy_required
def counts(request):
    days = daily()
    months = monthly(days)
    month_rows = [[month] + [months[month][f] for f in FIELDS] for month in sorted(months, reverse=True)]
    day_rows = [[day.isoformat()] + [days[day][f] for f in FIELDS] for day in sorted(days, reverse=True)]
    return bo.page(request, wording.text("komy_title", "en"), text=[limitsgate.status_text()], tables=[
        bo.table("Each month (East Africa Time)", ["Month"] + HEADERS, month_rows),
        bo.table("Each day (East Africa Time)", ["Day"] + HEADERS, day_rows),
    ])
