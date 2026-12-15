"""komy's planner page (TASK-009, TASK-022, TASK-027): daily and monthly
counts and nothing about any plan.

It reads only counters in the platform database: `OutcomeCount` (asked for,
withheld, not made, turned away because four were already running; one row a
day), `InvalidInputCount` (refused as not fitting; one row a day) and
`TableErrorCount` (a table gap, or cases out of order at run time; one row a
day). The days are East Africa Time days, as the counters keep them, so a
month is the calendar month in East Africa Time. The page shows no plan, id,
token, answer, text, link or list of plans, and no plan-time histogram. The
counts of the retired limits list check are no longer shown (their models go
in TASK-023). It sits behind the existing komy check (sign-in, then the
authenticator step) and stays available when the planner switch is off
(ADR-014).
"""
from apps.core import clock
from apps.planner import claude_money, wording
from apps.planner.models import InvalidInputCount, OutcomeCount, Step2Count, TableErrorCount
from apps.web import backoffice as bo
from apps.web.decorators import komy_required

HEADERS = ["Asked for", "Withheld", "Not made", "Turned away (four already running)",
           "Refused as not fitting", "Table errors", "Step 2 plans made"]
FIELDS = ("requested", "withheld", "not_made", "turned_away", "invalid", "table_errors", "step2")


def daily():
    """{day: {field: count}} over the counters."""
    days = {}
    for row in OutcomeCount.objects.all():
        entry = days.setdefault(row.day, dict.fromkeys(FIELDS, 0))
        for name in FIELDS[:4]:
            entry[name] += getattr(row, name)
    for row in InvalidInputCount.objects.all():
        days.setdefault(row.day, dict.fromkeys(FIELDS, 0))["invalid"] += row.count
    for row in TableErrorCount.objects.all():
        days.setdefault(row.day, dict.fromkeys(FIELDS, 0))["table_errors"] += row.count
    for row in Step2Count.objects.all():
        days.setdefault(row.day, dict.fromkeys(FIELDS, 0))["step2"] += row.count
    return days


def monthly(days):
    months = {}
    for day, entry in days.items():
        total = months.setdefault(day.strftime("%Y-%m"), dict.fromkeys(FIELDS, 0))
        for name in FIELDS:
            total[name] += entry[name]
    return months


def _rate_lines():
    """The exchange rate now and its history, as plain lines (TASK-036)."""
    rows = claude_money.history()
    if not rows:
        return ["No exchange rate is set yet, so no new plan starts. Set it below."]
    when, rate = rows[0]
    lines = [f"Exchange rate now: {rate:f} KES for one US dollar (set {when.astimezone(clock.EAT):%Y-%m-%d %H:%M})."]
    if len(rows) > 1:
        lines.append("Earlier rates: " + "; ".join(
            f"{value:f} on {at.astimezone(clock.EAT):%Y-%m-%d %H:%M}" for at, value in rows[1:]))
    return lines


@komy_required
def counts(request):
    if request.method == "POST":
        # The rate action rides on this page (TASK-036): the platform's form
        # protection, the komy role and the second factor all apply.
        return bo._post(
            request, lambda: claude_money.set_rate(request.POST.get("rate", ""), request.actor),
            "The exchange rate is saved; every open amount is re-valued at it.", "komy-planner")
    days = daily()
    months = monthly(days)
    month_rows = [[month] + [months[month][f] for f in FIELDS] for month in sorted(months, reverse=True)]
    day_rows = [[day.isoformat()] + [days[day][f] for f in FIELDS] for day in sorted(days, reverse=True)]
    return bo.page(request, wording.text("komy_title", "en"), text=_rate_lines(), tables=[
        bo.table("Each month (East Africa Time)", ["Month"] + HEADERS, month_rows),
        bo.table("Each day (East Africa Time)", ["Day"] + HEADERS, day_rows),
    ], forms=[
        # An empty action posts back to this page; the page's own address is
        # not repeated here.
        bo.form("", "Set the exchange rate", [bo.field("rate", "KES for one US dollar", kind="text")]),
    ])
