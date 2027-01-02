"""komy's planner page (TASK-009, TASK-022, TASK-027): daily and monthly
counts and nothing about any plan.

It reads only counters in the platform database: `OutcomeCount` (asked for,
withheld, not made, turned away because four were already running; one row a
day), `InvalidInputCount` (refused as not fitting; one row a day) and
`TableErrorCount` (a table gap, or cases out of order at run time; one row a
day). Submits turned away by the day's overall limit (`DailyLimitCount`,
TASK-056) are shown as text lines, as are komy's own wrong-plan and harm
reports, the harm pause and the submits it turned away (TASK-062); two
actions record a report. While a pause is in force a third records a finding,
and the findings and the finding step's state are shown (TASK-064): table
versions only, no plan. komy resumes there too (TASK-065): a refusal names
table and version, never a plan. The days are East Africa Time days, as the counters keep them, so a
month is the calendar month in East Africa Time. The page shows no plan, id,
token, answer, text, link or list of plans, and no plan-time histogram. The
counts of the retired limits list check are no longer shown (their models go
in TASK-023). It sits behind the existing komy check (sign-in, then the
authenticator step) and stays available when the planner switch is off
(ADR-014).
"""
from decimal import ROUND_DOWN, Decimal

from apps.core import clock
from apps.planner import (
    address_limit, claude_money, findings, harm, launch_checks, limits, picture_money, picture_status, pictures,
    resume, wording,
)
from apps.planner.models import (
    ClaudeDay, ClaudeEvent, HarmPause, InvalidInputCount, OutcomeCount, RemakeCount, ReportCount, Step2Count,
    TableErrorCount,
)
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


def _closed_lines():
    """One line for each production check that keeps the planner closed
    (TASK-070): the refusal's name and the setting's name, never a value."""
    return [f"Planner closed: {refusal}. Setting: {setting}."
            for refusal, setting in launch_checks.refusals()]


def _daily_limit_lines():
    """Submits turned away by the overall limit of new plans a day, per month
    and per day in East Africa Time (TASK-056, FR-018). Text only, so the two
    tables keep their columns: counts, no plan, answer or address."""
    days = limits.daily_limit_turn_aways()
    if not days:
        return ["No new plan has been turned away by the daily limit across Kenya."]
    months = {}
    for day, number in days.items():
        month = day.strftime("%Y-%m")
        months[month] = months.get(month, 0) + number
    lines = ["Turned away by the daily limit across Kenya (East Africa Time).", "Each month:"]
    lines += [f"  {month}: {months[month]}" for month in sorted(months, reverse=True)]
    lines.append("Each day:")
    lines += [f"  {day.isoformat()}: {days[day]}" for day in sorted(days, reverse=True)]
    return ["\n".join(lines)]


def _address_limit_lines():
    """Submits turned away by the limit of new plans a day from one internet
    address, per month and per day in East Africa Time (TASK-057). Text only:
    counts, no address."""
    days = address_limit.turn_aways()
    if not days:
        return ["No new plan has been turned away by the daily limit for one internet address."]
    months = {}
    for day, number in days.items():
        month = day.strftime("%Y-%m")
        months[month] = months.get(month, 0) + number
    lines = ["Turned away by the daily limit for one internet address (East Africa Time).", "Each month:"]
    lines += [f"  {month}: {months[month]}" for month in sorted(months, reverse=True)]
    lines.append("Each day:")
    lines += [f"  {day.isoformat()}: {days[day]}" for day in sorted(days, reverse=True)]
    return ["\n".join(lines)]


def _report_lines():
    """The harm pause now and the wrong-plan and harm reports of each month
    (TASK-062, FR-013, FR-014). Text only: counts and the pause's start."""
    pause = HarmPause.objects.first()
    if pause is None:
        lines = ["No harm pause is open."]
    else:
        lines = [f"Harm pause: {pause.state} since {_when(pause.opened_at)}. "
                 "No new plan, step 2 or picture starts; every link still opens."]
    rows = ReportCount.objects.order_by("-month")
    if not rows:
        lines.append("No wrong-plan or harm report has been recorded.")
    else:
        number = lambda n, what: f"{n} {what} report{'' if n == 1 else 's'}"  # noqa: E731
        lines.append("\n".join(
            ["Wrong-plan and harm reports, by month (East Africa Time). Counts only."]
            + [f"  {row.month:%Y-%m}: {number(row.wrong_plan, 'wrong-plan')}, {number(row.harm, 'harm')}"
               for row in rows]))
    return lines


def _harm_turn_away_lines():
    """Submits turned away by the harm pause, per month and per day."""
    days = harm.turn_aways()
    if not days:
        return ["No new plan has been turned away by the harm pause."]
    months = {}
    for day, number in days.items():
        month = day.strftime("%Y-%m")
        months[month] = months.get(month, 0) + number
    lines = ["Turned away by the harm pause (East Africa Time).", "Each month:"]
    lines += [f"  {month}: {months[month]}" for month in sorted(months, reverse=True)]
    lines.append("Each day:")
    lines += [f"  {day.isoformat()}: {days[day]}" for day in sorted(days, reverse=True)]
    return ["\n".join(lines)]


def _report_forms():
    """komy's two report actions, told apart by the hidden `report` field."""
    return [bo.form("", button, [bo.field("report", "", kind="hidden", value=kind)])
            for kind, button in ((harm.WRONG_PLAN, "Record a wrong-plan report"),
                                 (harm.HARM, "Record a harm report (pauses new plans)"))]


def _grouped(fingerprint):
    """A fingerprint in groups of 8, so no long code is shown or posted."""
    return " ".join(fingerprint[i:i + 8] for i in range(0, len(fingerprint), 8))


def _version_text(table, version, fingerprint):
    return f"table {table}, version {version}, fingerprint {_grouped(fingerprint)}"


def _finding_lines():
    """komy's findings, newest first, and whether the finding step has finished
    for the latest one (TASK-064). Table versions only."""
    found = findings.history()
    if not found:
        return []
    lines = ["Findings (East Africa Time). Table versions only."]
    for at, versions in found:
        if not versions:
            lines.append(f"  {_when(at)}: no table value found wrong.")
            continue
        lines.append(f"  {_when(at)}: found wrong:")
        lines += [f"    {_version_text(*version)}" for version in versions]
    state = ("finished for the latest finding." if findings.finished()
             else "not finished yet for the latest finding. It is tried again every hour.")
    return ["\n".join(lines), f"Finding step: {state}"]


NOTHING_WRONG = "nothing_wrong"
FOUND = "found:"


def _finding_forms():
    """The finding action, shown only while a harm pause is in force: one box
    for each table version loaded or recorded on plans."""
    if not harm.paused():
        return []
    boxes = [bo.field(f"{FOUND}{table}|{version}|{_grouped(fingerprint)}",
                      "Found wrong: " + _version_text(table, version, fingerprint), kind="checkbox")
             for table, version, fingerprint in findings.known_versions()]
    return [bo.form("", "Record a finding (the pause stays open)", [
        bo.field("finding", "", kind="hidden", value="yes"),
        bo.field(NOTHING_WRONG, "No table value was found wrong", kind="checkbox"),
    ] + boxes)]


def _record_finding(posted):
    """Record what the finding form holds: either "nothing wrong" or the ticked
    versions, never both and never neither."""
    versions = []
    for name in posted:
        if name.startswith(FOUND):
            parts = name[len(FOUND):].split("|")
            if len(parts) != 3:
                raise ValueError("Unknown table version. Nothing is recorded.")
            versions.append((parts[0], parts[1], parts[2].replace(" ", "")))
    if (NOTHING_WRONG in posted) == bool(versions):
        raise ValueError("Tick either \"No table value was found wrong\" or at least one table version. "
                         "Nothing is recorded.")
    findings.record(versions)


def _refusal_text(reason, table, version, fingerprint):
    if reason == resume.UNREADABLE:
        return f"Table file that cannot be read: table {table}, version {version or 'not known'}."
    if reason == resume.NOT_REPLACED:
        return (f"Found wrong and still loaded with no newer approved version: "
                f"{_version_text(table, version, fingerprint)}.")
    if reason == resume.NOT_RECHECKED:
        return (f"Checked by a checker, and the newer version has no re-check yet: "
                f"{_version_text(table, version, fingerprint)}.")
    return "The finding step has not finished for the latest finding."


def _resume_lines():
    """Why a resume would be refused now (TASK-065), after each table file that
    cannot be read. Table versions only."""
    if not harm.paused():
        return []
    files, unreadable = findings.readable_files()
    lines = [_refusal_text(resume.UNREADABLE, name, version, None) for name, version in unreadable]
    reasons = resume.refusal(files)
    if reasons:
        lines.append("\n".join(["A resume is refused now:"] + [f"  {_refusal_text(*reason)}" for reason in reasons]))
    return lines


RESUME = "start"
FINISH = "finish"


def _resume_forms():
    """"Resume" while the pause is open, "Finish resume" while it is resuming."""
    pause = HarmPause.objects.first()
    if pause is None:
        return []
    button, value = (("Resume (end the harm pause)", RESUME) if pause.state == HarmPause.OPEN
                     else ("Finish resume", FINISH))
    return [bo.form("", button, [bo.field("resume", "", kind="hidden", value=value)])]


def _resume(value):
    """One press of "Resume" or "Finish resume"."""
    if value not in (RESUME, FINISH):
        raise ValueError("Unknown action. Nothing is changed.")
    try:
        outcome = resume.press() if value == RESUME else resume.finish()
    except resume.Refused as refused:
        raise ValueError(" ".join(["Resume refused."]
                                  + [_refusal_text(*reason) for reason in refused.reasons]
                                  + ["Nothing is changed."])) from None
    if outcome is None:
        raise ValueError("No resume is under way. Nothing is changed.")
    if outcome != resume.ENDED:
        raise ValueError("The resume is not finished, so the harm pause stays on. Press \"Finish resume\"; "
                         "it is also tried every hour.")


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
        if info["withdrawn"]:
            lines.append(f"Held until resume (Confirm withdrawn by a finding): {len(info['withdrawn'])}, "
                         f"{_kes(convert(sum(info['withdrawn'], 0)))}.")
        if info["held"]:
            lines.append(f"Held until resume (a result kept back by a harm pause): {len(info['held'])}, "
                         f"{_kes(convert(sum(info['held'], 0)))}.")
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


def _pot_lines():
    """The picture pot on komy's page (TASK-049, ADR-019 (8)): the budget,
    recorded cost, open set-asides by their three kinds, the next release,
    late confirmations by outcome, the days either pot paused new plans and
    the budget passes, with the low-room, pause-day and rate warnings. Text
    only: no reference or plan."""
    now = clock.now()
    claude = claude_money.report(now)
    info = picture_money.report(now, claude["window_first_day"])
    days = claude_money.WINDOW_DAYS
    total = lambda amounts: _kes(sum(amounts, Decimal(0)))  # noqa: E731
    lines = [f"Picture budget this month: {_kes(info['budget_kes'])}. "
             f"Picture cost recorded: {_kes(info['recorded_kes'])}. "
             f"Picture set-asides open: {_kes(info['open_kes'])}. Free picture room: {_kes(info['free_kes'])}.",
             f"Picture hold {_kes(picture_money.hold_kes())} a picture; "
             f"{_kes(picture_money.limit_kes())} set aside for each new plan.",
             f"Picture set-asides awaiting a Confirm: {len(info['unconfirmed'])}, "
             f"{total(kes for _, kes in info['unconfirmed'])}."]
    lines += [f"  {_kes(kes)}, release time {_when(at)}" for at, kes in info["unconfirmed"]]
    lines += [f"Picture set-asides confirmed, step 2 not yet shown: {len(info['kept'])}, {total(info['kept'])}.",
              f"Picture set-asides of confirmed plans with pictures missing: {len(info['missing'])}, "
              f"{total(info['missing'])}.",
              *([f"Picture set-asides of withdrawn Confirms, held until resume: {len(info['withdrawn'])}, "
                 f"{total(info['withdrawn'])}."] if info["withdrawn"] else []),
              *([f"Picture set-asides held until resume: {len(info['held_results'])}, "
                 f"{total(info['held_results'])}."] if info["held_results"] else []),
              "Picture pot next release time: "
              + (_when(info["next_release"]) if info["next_release"] else "none waiting") + ".",
              f"Late picture confirmations this month: {info['late_pictures']} given pictures, "
              f"{info['late_no_room']} with no room, {claude['late_turned_away']} turned away for Claude."]
    paused = {day.day for day in ClaudeDay.objects.filter(day__gte=claude["window_first_day"])
              if day.paused_by_set_asides or day.paused_by_cost} | info["paused_days"]
    lines.append(f"Days in the last {days} on which either pot paused new plans: {len(paused)}.")
    if info["held_kes"]:
        lines.append(f"Picture holds for pictures being made now: {_kes(info['held_kes'])}.")
    lines += pictures.count_lines(now)
    lines += [f"Picture budget passed by {_kes(kes)} on {_when(at)}." for at, kes in info["passes"]]
    if info["free_kes"] < picture_money.LOW_ROOM_KES:
        lines.append(f"Picture pot warning: free room is under {_kes(picture_money.LOW_ROOM_KES)}.")
    if len(paused) >= claude_money.PAUSE_WARNING_DAYS:
        lines.append(f"Picture pot warning: either pot paused new plans on {len(paused)} "
                     f"of the last {days} days.")
    if picture_money.hold_below_cost(claude["rate"]):
        lines.append(f"Picture hold warning: at the rate now the hold of {_kes(picture_money.hold_kes())} "
                     f"is below its dollar figure of USD {picture_money.hold_usd()}. "
                     "Please confirm the hold and the per-plan limit again.")
    return ["\n".join(lines)]


def _remake_lines(now):
    """komy's page (TASK-066, FR-012): the remake attempts of each month and of
    each day of this month. Counts only."""
    months, days = {}, {}
    this_month = now.astimezone(clock.EAT).date().replace(day=1)
    for day, number in findings.rows_if_table(RemakeCount.objects.values_list("day", "count")):
        label = day.strftime("%Y-%m")
        months[label] = months.get(label, 0) + number
        if day >= this_month:
            days[day.isoformat()] = number
    lines = ([f"Plan remakes in {label}: {months[label]} requested." for label in sorted(months, reverse=True)]
             + [f"Plan remakes on {label}: {days[label]} requested." for label in sorted(days, reverse=True)])
    return ["\n".join(lines)] if lines else []


def _rate_label():
    """The rate field's label, with the rate above which the picture hold is
    below its dollar figure, so komy reads it before saving."""
    above = picture_money.rate_above_which_hold_is_low().quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    return (f"KES for one US dollar (above {claude_money._num(above)}, the picture hold of "
            f"{_kes(picture_money.hold_kes())} is below its dollar figure)")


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
    if request.method == "POST" and "report" in request.POST:
        # TASK-062: a report, under the same three checks as the rate action.
        return bo._post(
            request, lambda: harm.record(request.POST["report"]), "The report is recorded.", "komy-planner")
    if request.method == "POST" and "finding" in request.POST:
        # TASK-064: a finding, under the same three checks.
        return bo._post(
            request, lambda: _record_finding(request.POST), "The finding is recorded.", "komy-planner")
    if request.method == "POST" and "resume" in request.POST:
        # TASK-065: the resume, under the same three checks.
        return bo._post(
            request, lambda: _resume(request.POST["resume"]),
            "The harm pause has ended. New plans can start.", "komy-planner")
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
    return bo.page(request, wording.text("komy_title", "en"), text=_closed_lines() + _report_lines() + _remake_lines(clock.now()) + _finding_lines() + _resume_lines() + _rate_lines() + _money_lines() + _pot_lines() + _picture_lines() + _daily_limit_lines() + _address_limit_lines() + _harm_turn_away_lines(), tables=[
        bo.table("Each month (East Africa Time)", ["Month"] + HEADERS, month_rows),
        bo.table("Each day (East Africa Time)", ["Day"] + HEADERS, day_rows),
    ], forms=[
        # An empty action posts back to this page; the page's own address is
        # not repeated here.
        bo.form("", "Set the exchange rate", [bo.field("rate", _rate_label(), kind="text")]),
    ] + _report_forms() + _finding_forms() + _resume_forms())
