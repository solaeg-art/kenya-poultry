"""The chick delivery evening (SLICE-002 TASK-002; Q-058, Q-063; 04 flow 6).

On a chick order's delivery date, East Africa Time:
- the pickup agrovet submits a complete end-of-day report by 18:00;
- a report made by 18:00 with lines not collected records the
  uncollected-chick alert, sends komy and the supplier one SMS each and
  creates one komy call task per uncollected line, due 19:00;
- komy records each call's outcome by 19:00;
- the supplier confirms take-back line by line by 21:00.

Check timing, as the packet states it once: each cut-off minute (18:00,
19:00, 21:00) is inclusive, so an action at any second of that minute is on
time. Each check runs once its minute has ended, judges the state as it
stood at the end of that minute (from the mark history and the recorded
times), whenever it actually runs, and alerts komy by SMS and email.

Reading farmer-linked lines happens only after the policy checks, inside
policy.system_scope (ADR-004).
"""
import datetime as dt

from django.conf import settings
from django.db import IntegrityError, transaction

from apps.core import alerts, audit, clock, policy
from apps.core.retention import three_years_from
from apps.farmers.models import CallTask
from apps.orders.models import (
    CLASS_CHICKS,
    CollectionMark,
    EndOfDayReport,
    EveningCheck,
    GroupOrder,
    OrderLine,
    UncollectedChickAlert,
)
from apps.orders.ordering import OrderRefused
from apps.sms import outbox

MINUTE = dt.timedelta(minutes=1)
REPORT = "18:00"
CALLS = "19:00"
TAKE_BACK = "21:00"
CUTOFFS = {REPORT: dt.timedelta(hours=18), CALLS: dt.timedelta(hours=19), TAKE_BACK: dt.timedelta(hours=21)}
CATCH_UP_DAYS = 3  # a stopped worker still runs checks of the last 3 delivery dates

COLLECTED = "collected"
NOT_COLLECTED = "not_collected"


# ------------------------------------------------------------------ timing


def is_chick_order(order):
    return order.product.product_class == CLASS_CHICKS


def cutoff_at(order, name):
    return clock.start_of_day_eat(order.delivery_date) + CUTOFFS[name]


def cutoff_end(order, name):
    """The instant the cut-off minute ends; anything before it is on time."""
    return cutoff_at(order, name) + MINUTE


def on_time(at, order, name):
    return at < cutoff_end(order, name)


# ------------------------------------------------------------------- lines


def live_lines(order):
    with policy.system_scope("chicks.evening"):
        return list(order.lines.filter(status=OrderLine.JOINED).select_related("farmer").order_by("joined_at"))


def marks_at(order, instant):
    """{line_id: True / False / None} as the marks stood just before
    `instant` (None: unmarked)."""
    with policy.system_scope("chicks.evening"):
        state = {line.id: None for line in live_lines(order)}
        for mark in CollectionMark.objects.filter(line__order=order, at__lt=instant).order_by("at", "id"):
            if mark.line_id in state:
                state[mark.line_id] = mark.collected
    return state


def set_mark(line, collected, *, source, actor_role, at=None):
    """Set or change a chick line's collection mark and keep its history."""
    at = at or clock.now()
    with policy.system_scope("chicks.mark"):
        OrderLine.objects.filter(id=line.id).update(collection=COLLECTED if collected else NOT_COLLECTED,
                                                    collection_marked_at=at)
        CollectionMark.objects.create(line=line, collected=collected, at=at, source=source, actor_role=actor_role,
                                      retain_until=three_years_from())
    line.collection = COLLECTED if collected else NOT_COLLECTED
    line.collection_marked_at = at


# Q-091 (readiness-009 F-033, answered Option B): after 18:00, in a chick
# order with no complete report made by 18:00, the pickup agrovet cannot
# change or set its own marks directly. It acts only by submitting a late
# report, which sets still-unmarked lines only and never changes a line
# already marked (Q-089 (4)), or by telling komy, who records the change on
# the agrovet's word (Q-088 (3)). Each change is event-logged.
AGROVET_AFTER_18_NO_REPORT = (
    "After 18:00 with no end-of-day report made by 18:00, submit the end-of-day report (it sets unmarked lines "
    "only) or ask the platform to record this mark on your word."
)


def _refuse_mark(actor, line, message, action="chicks.mark"):
    """A mark change the rules refuse: logged as a refused attempt."""
    audit.access(actor, action, "refused", subject=str(line.farmer_id), record_type="orders.orderline",
                 record_id=str(line.id))
    raise OrderRefused(message)


def _mark_allowed(actor, line, collected, now, *, by_komy):
    """Q-086 (a), Q-088 (3) and (7), Q-089 (6). True when the mark is set or
    changed, False when it already holds; raises when refused."""
    order = line.order
    if not on_time(now, order, TAKE_BACK):
        _refuse_mark(actor, line, "No collection mark changes after 21:00 on the delivery date.")
    if line.collection == COLLECTED:
        if not collected:
            _refuse_mark(actor, line, "A line marked collected is never changed back to not collected.")
        return False
    if collected and line.take_back_confirmed_at:
        _refuse_mark(actor, line, "The supplier has confirmed take-back of this line: it can no longer be "
                                  "marked collected.")
    if line.collection == NOT_COLLECTED and not collected:
        return False
    if by_komy or on_time(now, order, REPORT):
        return True
    if report_on_time(order, cutoff_end(order, REPORT)):
        # After an on-time report the agrovet may change not collected to
        # collected until 21:00 (Q-086 (a)); a complete report leaves no
        # line unmarked.
        if line.collection == NOT_COLLECTED and collected:
            return True
        _refuse_mark(actor, line, "After the end-of-day report only not collected can change to collected.")
    _refuse_mark(actor, line, AGROVET_AFTER_18_NO_REPORT)  # Q-091
    return False


def record_agrovet_mark(actor, line, collected):
    """A mark the pickup agrovet sets on a chick line, before or without
    submitting: a real collection mark that the checks read (readiness-009
    F-033). Called by delivery.mark_collection after its policy checks."""
    now = clock.now()
    if _mark_allowed(actor, line, collected, now, by_komy=False):
        set_mark(line, collected, source=CollectionMark.SOURCE_AGROVET, actor_role=actor.role, at=now)
        on_marked(line, collected, at=now)


@transaction.atomic
def komy_mark(actor, line_id, collected):
    """komy sets or changes a chick line's mark on the agrovet's word, until
    21:00 on the delivery date, before or after any report (Q-088 (3)). The
    mark records komy, the role, the time and the source."""
    policy.require_komy(actor, "chicks.komy_mark")
    line = policy.line(actor, line_id, action="chicks.komy_mark")
    order = line.order
    if not is_chick_order(order) or order.state not in (GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED):
        raise OrderRefused("Marks on the agrovet's word are for went-ahead chick orders only.")
    if line.status != OrderLine.JOINED:
        raise OrderRefused("This line is not part of the order.")
    now = clock.now()
    if now.astimezone(clock.EAT).date() < order.delivery_date:
        raise OrderRefused("Collection is marked on the delivery date.")
    if _mark_allowed(actor, line, collected, now, by_komy=True):
        set_mark(line, collected, source=CollectionMark.SOURCE_KOMY, actor_role=actor.role, at=now)
        on_marked(line, collected, at=now)
        audit.event(actor, "chicks.komy_mark_on_agrovet_word", subject=line.farmer_id, record=line,
                    collected=collected)
    return line


def on_marked(line, collected, *, at):
    """A line marked collected closes its open call task with the outcome
    "collected, no call needed" (Q-089 (3))."""
    if not collected:
        return
    with policy.system_scope("chicks.call_tasks"):
        CallTask.objects.filter(line=line, reason=CallTask.REASON_UNCOLLECTED_CHICKS, outcome="").update(
            outcome=CallTask.OUTCOME_NO_CALL_NEEDED, outcome_at=at)


# ------------------------------------------------------------------ report


def _entry(value):
    if value in (True, "yes", "collected"):
        return True
    if value in (False, "no", "not_collected"):
        return False
    return None


@transaction.atomic
def submit_report(actor, order_id, entries):
    """The pickup agrovet's end-of-day report: `entries` maps line id to
    collected (True) or not collected (False). The report is complete only
    when no line is left unmarked."""
    policy.require_active_party(actor, "chicks.report")
    if actor.role != policy.ROLE_PICKUP:
        policy.refuse(actor, "chicks.report", record_type="orders.grouporder", record_id=order_id)
    policy.order(actor, order_id, action="chicks.report")
    order = GroupOrder.objects.select_for_update().select_related("product", "supplier", "group__pickup_agrovet").get(
        id=order_id)
    if not is_chick_order(order):
        raise OrderRefused("Only chick orders have an end-of-day report.")
    if order.state != GroupOrder.DELIVERED:
        raise OrderRefused("Mark the delivery as received first.")
    now = clock.now()
    if now.astimezone(clock.EAT).date() < order.delivery_date:
        raise OrderRefused("The end-of-day report is made on the delivery date.")
    if EndOfDayReport.objects.filter(order=order).exists():
        raise OrderRefused("The end-of-day report for this order is already submitted.")
    late = not on_time(now, order, REPORT)
    after_take_back = not on_time(now, order, TAKE_BACK)
    entries = {str(k): _entry(v) for k, v in (entries or {}).items()}

    lines = live_lines(order)
    pending = []
    for line in lines:
        value = entries.get(str(line.id))
        if line.collection == "" and value is None:
            raise OrderRefused("Mark every farmer collected or not collected before submitting the report.")
        if value is None:
            continue
        if after_take_back or (late and line.collection):
            # After 21:00 a report changes no mark (Q-088 (4)); a late report
            # sets only lines still unmarked (Q-089 (4)).
            if line.collection != (COLLECTED if value else NOT_COLLECTED):
                audit.event(actor, "chicks.report_entry_without_effect", subject=line.farmer_id, record=line,
                            entry="collected" if value else "not_collected")
            continue
        if line.collection == COLLECTED and value is False:
            raise OrderRefused("A line marked collected cannot be changed back to not collected.")
        if value is True and line.take_back_confirmed_at:
            raise OrderRefused("The supplier has confirmed take-back of a line: it can no longer be marked "
                               "collected (Q-089 (6)).")
        if line.collection != (COLLECTED if value else NOT_COLLECTED):
            pending.append((line, value))
    for line, value in pending:
        set_mark(line, value, source=CollectionMark.SOURCE_REPORT, actor_role=actor.role, at=now)
        after_report_mark(line, value, at=now)

    report = EndOfDayReport.objects.create(order=order, agrovet_id=actor.party_id, submitted_at=now, late=late,
                                           retain_until=three_years_from())
    audit.event(actor, "chicks.report_submitted", record=report, order=str(order.id), late=late)
    if not late:
        uncollected = [line for line in lines if line.collection == NOT_COLLECTED]
        if uncollected:
            _uncollected_alert(order, uncollected, at=now)
    return report


def after_report_mark(line, collected, *, at):
    on_marked(line, collected, at=at)


def _uncollected_alert(order, lines, *, at):
    """Alert record, one SMS each to komy and the supplier, and one komy call
    task per uncollected line due 19:00 (TASK-002 AC1, Q-089 (1))."""
    chicks = sum(line.quantity for line in lines)
    UncollectedChickAlert.objects.create(order=order, path=UncollectedChickAlert.PATH_REPORT, report_at=at,
                                         uncollected_lines=len(lines), uncollected_chicks=chicks, created_at=at,
                                         retain_until=three_years_from())
    context = {"order_ref": order.ref, "agrovet": order.group.pickup_agrovet.organisation, "lines": len(lines),
               "chicks": chicks}
    outbox.queue_template(settings.KOMY_ALERT_PHONE, "party.chicks_uncollected", "en", context)
    outbox.queue_template(order.supplier.phone, "party.chicks_uncollected", "en", context, party=order.supplier)
    create_call_tasks(order, lines, created_at=at)


def create_call_tasks(order, lines, *, created_at):
    with policy.system_scope("chicks.call_tasks"):
        for line in lines:
            CallTask.objects.create(farmer=line.farmer, line=line, reason=CallTask.REASON_UNCOLLECTED_CHICKS,
                                    created_at=created_at, due_at=cutoff_at(order, CALLS),
                                    retain_until=three_years_from())


# -------------------------------------------------------------- komy calls


@transaction.atomic
def record_call_outcome(actor, task_id, outcome, *, called_at=None, note=""):
    """komy records the call time and outcome on one call task; an outcome
    after 19:00 is recorded and marked late."""
    task = policy.komy_records(actor, CallTask, "calltask.outcome", id=task_id).select_related(
        "line__order__product").first()
    if task is None:
        raise OrderRefused("No such call task.")
    if task.outcome:
        raise OrderRefused("This call task already has an outcome.")
    if outcome not in dict(CallTask.CHICK_OUTCOMES):
        raise OrderRefused("Choose an outcome.")
    now = clock.now()
    task.outcome = outcome
    task.outcome_at = now
    task.called_at = called_at or now
    task.note = note or ""
    if task.reason == CallTask.REASON_UNCOLLECTED_CHICKS and task.line_id:
        task.outcome_late = not on_time(now, task.line.order, CALLS)
    with policy.system_scope("chicks.call_tasks"):
        task.save()
    audit.event(actor, "calltask.outcome", subject=task.farmer_id or "", record=task, outcome=outcome,
                late=task.outcome_late)
    return task


# --------------------------------------------------------------- take-back


@transaction.atomic
def confirm_take_back(actor, line_id):
    """The supplier confirms take-back of one line: only the confirmation and
    its time are stored (Q-082). A line marked not collected may be confirmed
    at any time, late after 21:00; an unmarked line only after 21:00, late
    (Q-089 (5))."""
    policy.require_active_party(actor, "chicks.take_back")
    if actor.role != policy.ROLE_SUPPLIER:
        policy.refuse(actor, "chicks.take_back", record_type="orders.orderline", record_id=line_id)
    line = policy.line(actor, line_id, action="chicks.take_back")
    order = line.order
    if not is_chick_order(order) or order.state not in (GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED):
        raise OrderRefused("Take-back is confirmed only on lines of went-ahead chick orders.")
    if line.status != OrderLine.JOINED:
        raise OrderRefused("This line is not part of the order.")
    if line.take_back_confirmed_at:
        raise OrderRefused("Take-back of this line is already confirmed.")
    now = clock.now()
    late = not on_time(now, order, TAKE_BACK)
    if line.collection == COLLECTED:
        _refuse_mark(actor, line, "This line is marked collected: there is nothing to take back.",
                     action="chicks.take_back")
    if line.collection == "" and not late:
        _refuse_mark(actor, line, "An unmarked line can be confirmed only after 21:00 on the delivery date.",
                     action="chicks.take_back")
    if now.astimezone(clock.EAT).date() < order.delivery_date:
        raise OrderRefused("Take-back is confirmed on or after the delivery date.")
    with policy.system_scope("chicks.take_back"):
        OrderLine.objects.filter(id=line.id).update(take_back_confirmed_at=now, take_back_late=late)
    audit.event(actor, "chicks.take_back_confirmed", subject=line.farmer_id, record=line, late=late)
    return late


# ------------------------------------------------------------------- checks


def run_checks(now=None):
    """Job: run every evening check whose cut-off minute has ended and that
    has not run yet, for chick orders delivered in the last few days."""
    now = now or clock.now()
    today = now.astimezone(clock.EAT).date()
    ran = {REPORT: 0, CALLS: 0, TAKE_BACK: 0}
    orders = GroupOrder.objects.filter(
        product__product_class=CLASS_CHICKS, state__in=[GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED],
        delivery_date__gte=today - dt.timedelta(days=CATCH_UP_DAYS), delivery_date__lte=today,
    ).select_related("product", "supplier", "group__pickup_agrovet").order_by("delivery_date")
    for order in orders:
        for name in (REPORT, CALLS, TAKE_BACK):
            end = cutoff_end(order, name)
            if now < end:
                continue
            try:
                with transaction.atomic():
                    check = EveningCheck.objects.create(order=order, cutoff=name, ran_at=now,
                                                        retain_until=three_years_from())
                    check.alerted_lines = CHECKS[name](order, end)
                    check.save(update_fields=["alerted_lines"])
                    ran[name] += 1
            except IntegrityError:
                continue
    return ran


def report_on_time(order, end):
    return EndOfDayReport.objects.filter(order=order, submitted_at__lt=end).exists()


def check_report(order, end):
    """18:00: no complete report by the end of 18:00 alerts komy."""
    if report_on_time(order, end):
        return 0
    lines = live_lines(order)
    alerts.send("chick_report_missing",
                f"Chick order {order.ref}: no complete end-of-day report from the pickup agrovet by 18:00 "
                f"({len(lines)} lines).")
    missing_report_path(order, end, lines)
    return len(lines)


def missing_report_path(order, end, lines):
    """Q-088 (2) with Q-090: the supplier gets one SMS naming the order and
    agrovet, and komy gets a call task due 19:00 for every line not marked
    collected at the end of 18:00. The tasks count as created then (Q-089
    (2)); a line marked collected since closes its task at once (Q-089 (3))."""
    state = marks_at(order, end)
    targets = [line for line in lines if state.get(line.id) is not True]
    UncollectedChickAlert.objects.create(order=order, path=UncollectedChickAlert.PATH_MISSING_REPORT,
                                         uncollected_lines=len(targets),
                                         uncollected_chicks=sum(line.quantity for line in targets),
                                         created_at=cutoff_at(order, REPORT), retain_until=three_years_from())
    outbox.queue_template(order.supplier.phone, "party.chicks_report_missing", "en",
                          {"order_ref": order.ref, "agrovet": order.group.pickup_agrovet.organisation},
                          party=order.supplier)
    create_call_tasks(order, targets, created_at=cutoff_at(order, REPORT))
    for line in targets:
        if line.collection == COLLECTED:
            on_marked(line, True, at=max(line.collection_marked_at, cutoff_at(order, REPORT)))


def open_call_tasks(order, end):
    with policy.system_scope("chicks.check"):
        tasks = CallTask.objects.filter(line__order=order, reason=CallTask.REASON_UNCOLLECTED_CHICKS,
                                        created_at__lt=end).select_related("line")
        return [t for t in tasks if t.outcome_at is None or t.outcome_at >= end]


def check_calls(order, end):
    """19:00: call tasks still open when 19:00 ends alert komy."""
    tasks = sorted(open_call_tasks(order, end), key=lambda t: t.line.ref if t.line else "")
    if tasks:
        refs = ", ".join(t.line.ref if t.line else "-" for t in tasks)
        alerts.send("chick_calls_overdue",
                    f"Chick order {order.ref}: {len(tasks)} call task(s) still open after 19:00 (lines {refs}).")
    return len(tasks)


def counts_as_not_collected(value):
    """A line marked not collected, or still unmarked at 21:00 (Q-088 (1))."""
    return value is not True


def take_back_due(order, end):
    state = marks_at(order, end)
    lines = [line for line in live_lines(order) if counts_as_not_collected(state.get(line.id))]
    return [line for line in lines if line.take_back_confirmed_at is None or line.take_back_confirmed_at >= end]


def check_take_back(order, end):
    """21:00: lines that count as not collected and whose take-back is not
    confirmed when 21:00 ends alert komy."""
    lines = sorted(take_back_due(order, end), key=lambda line: line.ref)
    if lines:
        refs = ", ".join(line.ref for line in lines)
        alerts.send("chick_take_back_unconfirmed",
                    f"Chick order {order.ref}: take-back not confirmed by 21:00 for {len(lines)} line(s) ({refs}).")
    return len(lines)


CHECKS = {REPORT: check_report, CALLS: check_calls, TAKE_BACK: check_take_back}


# -------------------------------------------------------------- final state

STATE_TAKEN_BACK = "taken_back"
STATE_UNCONFIRMED = "not_collected_take_back_unconfirmed"


def final_state(line, now=None):
    """Q-086 (d) with Q-088 (5) and Q-089 (6): collected; taken back once the
    supplier confirms; after 21:00 otherwise not collected, take-back
    unconfirmed. Before 21:00 the current mark ("" when unmarked)."""
    now = now or clock.now()
    if line.collection == COLLECTED:
        return COLLECTED
    if line.take_back_confirmed_at:
        return STATE_TAKEN_BACK
    if not on_time(now, line.order, TAKE_BACK):
        return STATE_UNCONFIRMED
    return line.collection


MARK_SOURCES = {
    CollectionMark.SOURCE_AGROVET: "agrovet",
    CollectionMark.SOURCE_REPORT: "report",
    CollectionMark.SOURCE_KOMY: "komy on the agrovet's word",
}


def komy_lines(actor, order):
    """Rows for komy's delivery-evening page (komy only, as controller)."""
    policy.require_komy(actor, "chicks.evening_view")
    rows = []
    with policy.system_scope("chicks.evening_view"):
        lines = (order.lines.filter(status=OrderLine.JOINED).select_related("farmer")
                 .prefetch_related("marks", "call_tasks").order_by("joined_at"))
        for line in lines:
            mark = max(line.marks.all(), key=lambda m: (m.at, m.id), default=None)
            tasks = [t for t in line.call_tasks.all() if t.reason == CallTask.REASON_UNCOLLECTED_CHICKS]
            rows.append({
                "id": str(line.id), "ref": line.ref, "name": line.farmer.name, "quantity": line.quantity,
                "collection": line.collection, "mark_source": MARK_SOURCES.get(mark.source, mark.source) if mark else "",
                "mark_at": mark.at if mark else None,
                "task": (tasks[0].outcome or "no_outcome_yet") if tasks else "",
                "task_late": bool(tasks and tasks[0].outcome_late),
                "take_back_at": line.take_back_confirmed_at, "take_back_late": line.take_back_late,
                "state": final_state(line),
            })
    return rows


# ------------------------------------------------- dead or sick chicks

CHICK_REPORT_WINDOW = dt.timedelta(hours=48)


def chick_report_window_start(line, now=None):
    """When the 48-hour window for a dead or sick chick report starts, or
    raise when the line cannot carry one (Q-081, Q-086 (c), Q-088 (6)):
    - a line marked collected: from the time it was marked collected,
      including a mark made after 18:00;
    - a line still unmarked at 21:00 because no complete report came: from
      21:00 on the delivery date, unless its take-back is confirmed;
    - a line marked not collected, or taken back: never."""
    now = now or clock.now()
    order = line.order
    if not is_chick_order(order):
        raise OrderRefused("Dead or sick chicks can be recorded only on lines of chick orders.")
    if order.state not in (GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED) or line.status != OrderLine.JOINED:
        raise OrderRefused("Dead or sick chicks can be recorded only on lines of delivered chick orders.")
    if line.take_back_confirmed_at:
        raise OrderRefused("The supplier took these chicks back: no dead or sick chick report on this line.")
    if line.collection == COLLECTED:
        return line.collection_marked_at
    if line.collection == NOT_COLLECTED:
        raise OrderRefused("This line was not collected: no dead or sick chick report on it.")
    if not on_time(now, order, TAKE_BACK):
        return cutoff_at(order, TAKE_BACK)
    raise OrderRefused("Record dead or sick chicks once the line is marked collected.")


def chick_problem_is_late(line, quantity, now=None):
    """True when a dead or sick chick report falls after its window. The
    48:00 minute is inside the window (Q-088 (7))."""
    if not quantity or int(quantity) < 1:
        raise OrderRefused("Enter the number of chicks affected.")
    now = now or clock.now()
    start = chick_report_window_start(line, now)
    return now >= start + CHICK_REPORT_WINDOW + MINUTE
