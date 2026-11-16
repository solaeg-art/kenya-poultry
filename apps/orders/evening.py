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


def record_agrovet_mark(actor, line, collected):
    """A mark the pickup agrovet sets on a chick line before or without
    submitting: a real collection mark that the checks read (readiness-009
    F-033). Called by delivery.mark_collection after its policy checks."""
    set_mark(line, collected, source=CollectionMark.SOURCE_AGROVET, actor_role=actor.role)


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
    """Hook for TASK-005 rules on a mark set by a report (none in TASK-002)."""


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
        raise OrderRefused("This line is marked collected: there is nothing to take back.")
    if line.collection == "" and not late:
        raise OrderRefused("An unmarked line can be confirmed only after 21:00 on the delivery date.")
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
    """Hook for the TASK-005 missing-report path (none in TASK-002)."""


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
    """TASK-002: a line marked not collected (TASK-005 adds unmarked lines)."""
    return value is False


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
