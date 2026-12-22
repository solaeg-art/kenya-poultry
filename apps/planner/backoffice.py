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
from apps.planner import claude_money, picture_status, wording
from apps.planner.models import ClaudeEvent, InvalidInputCount, OutcomeCount, Step2Count, TableErrorCount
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


def _kes(value):
    return f"KES {claude_money._num(value)}"


def _when(moment):
    return f"{moment.astimezone(clock.EAT):%Y-%m-%d %H:%M}"


def _money_lines():
    """The Claude pot's money sections as plain text (TASK-039, FR-008): the
    month's recorded cost, open holds and set-asides at the current rate,
    the next release, late confirmations, the pause days with their warning,
    the over-cap warning and the 7-day release figures. Text only: no table,
    link, reference or plan."""
    info = claude_money.report()
    rate = info["rate"]
    days = claude_money.WINDOW_DAYS
    sections = [f"Claude cost recorded this month: {_kes(info['recorded_kes'])}."]
    if rate is None:
        sections.append("Open holds and set-asides cannot be shown in KES until a rate is set.")
    else:
        convert = lambda usd: claude_money._kes(usd, rate)  # noqa: E731
        lines = [f"Open holds and set-asides at the rate now: {_kes(convert(info['open_usd']))}.",
                 f"Held for requests in progress: {len(info['holds'])}, "
                 f"{_kes(convert(sum(info['holds'], 0)))}.",
                 f"Not yet confirmed (released at their release time): {len(info['unconfirmed'])}, "
                 f"{_kes(convert(sum((usd for _, usd in info['unconfirmed']), 0)))}."]
        lines += [f"  {_kes(convert(usd))}, releases {_when(at)}" for at, usd in info["unconfirmed"]]
        lines.append(f"Kept (a Confirm was let through): {len(info['kept'])}, "
                     f"{_kes(convert(sum(info['kept'], 0)))}.")
        sections.append("\n".join(lines))
    sections.append("Next release: " + (_when(info["next_release"]) if info["next_release"] else "nothing waiting") + ".")
    sections.append(f"Late confirmations this month: {info['late_passed']} passed, "
                    f"{info['late_turned_away']} turned away.")
    pause = (f"Days in the last {days} on which a check found new plans paused: {info['paused_days']} "
             f"({info['paused_by_set_asides']} by set-asides, {info['paused_by_cost']} by recorded cost).")
    if info["paused_days"] >= claude_money.PAUSE_WARNING_DAYS:
        pause += (f"\nWarning: new plans were paused on {info['paused_days']} of the last {days} days. "
                  "A script may be filling the pot.")
    sections.append(pause)
    if info["over_cap"]:
        sections.append("Warning: at the rate now, the recorded cost plus the open amounts are over the cap, "
                        "so no new plan starts until releases or the next month make room.")
    released = info["released"]
    latest = info["latest_late_seconds"]
    sections.append(
        f"Set-aside releases in the last {days} days: {released[ClaudeEvent.BY_LOCKED_STEP]} by the locked step, "
        f"{released[ClaudeEvent.BY_JOB]} by the hourly job, {released[ClaudeEvent.BY_DELETE]} by a delete, "
        f"{released[ClaudeEvent.BY_SHOWN]} once step 2 was shown, {released[ClaudeEvent.KEPT]} kept. "
        + ("No release came after its time." if latest is None
           else f"Latest release came {latest} seconds after its time."))
    return sections


def _picture_lines():
    """The picture company's record on komy's page (TASK-048, ADR-021 (8)):
    the record's own fingerprint, the launch time held (earliest in any
    place; empty until SLICE-015 writes it), the first real sending time held
    and the gate's answer. Whole seconds UTC. Text only: no farmer data."""
    shown = lambda moment: picture_status.format_time(moment) if moment else "not set"  # noqa: E731
    return ["Picture company: gate says " + picture_status.gate() + ".\n"
            f"Record fingerprint: {picture_status.fingerprint_groups()}.\n"
            f"Launch time held: {shown(picture_status.launch_time())}.\n"
            f"First real sending time held: {shown(picture_status.first_sending_time())}."]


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
    return bo.page(request, wording.text("komy_title", "en"), text=_rate_lines() + _money_lines() + _picture_lines(), tables=[
        bo.table("Each month (East Africa Time)", ["Month"] + HEADERS, month_rows),
        bo.table("Each day (East Africa Time)", ["Day"] + HEADERS, day_rows),
    ], forms=[
        # An empty action posts back to this page; the page's own address is
        # not repeated here.
        bo.form("", "Set the exchange rate", [bo.field("rate", "KES for one US dollar", kind="text")]),
    ])
