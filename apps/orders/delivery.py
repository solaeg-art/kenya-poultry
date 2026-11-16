"""Delivery notices, cost shares, collection, problems, deposits, refunds
and the weekly digest (TASK-005, 04 flows 3a and 6).

komy never touches money: deposits, refunds and balances are supplier
statements only (CON-003, Q-049). The farmer pays the balance to the
supplier on collection, which is not recorded as a payment through komy.
"""
import datetime as dt
from decimal import ROUND_DOWN, Decimal

from django.db import IntegrityError, transaction

from apps.core import audit, clock, policy
from apps.core.models import WeeklyDigest
from apps.core.retention import three_years_from
from apps.farmers.models import Farmer
from apps.orders import ordering
from apps.orders.models import DeliveryNoticeSent, DeliveryProblem, Deposit, GroupOrder, OrderLine
from apps.sms import outbox

NOTICE_DAYS_BEFORE = 2


def cost_shares(order, lines=None):
    """Each farmer's share of the delivery cost, by quantity. Shares are
    rounded down to the cent and the leftover cents go to the largest lines,
    so they always sum to the delivery cost exactly (tolerance KES 1)."""
    with policy.system_scope("delivery.shares"):
        lines = lines if lines is not None else list(order.lines.filter(status=OrderLine.JOINED))
    total_qty = sum(line.quantity for line in lines)
    if not total_qty:
        return {}
    cost = Decimal(order.delivery_cost)
    cent = Decimal("0.01")
    shares = {line.id: (cost * line.quantity / total_qty).quantize(cent, rounding=ROUND_DOWN) for line in lines}
    leftover = int((cost - sum(shares.values())) / cent)
    for line in sorted(lines, key=lambda x: (-x.quantity, str(x.id)))[:leftover]:
        shares[line.id] += cent
    return shares


def send_delivery_notices(now=None):
    """Job: notice to every farmer 2 days before delivery, once per farmer
    per order even when the job runs twice (unique key)."""
    now = now or clock.now()
    today = now.astimezone(clock.EAT).date()
    target = today + dt.timedelta(days=NOTICE_DAYS_BEFORE)
    sent = 0
    for order in GroupOrder.objects.filter(state=GroupOrder.GOING_AHEAD, delivery_date__lte=target,
                                           delivery_date__gte=today).select_related("product", "group__pickup_agrovet"):
        with policy.system_scope("job.delivery_notices"):
            lines = list(order.lines.filter(status=OrderLine.JOINED).select_related("farmer"))
            shares = cost_shares(order, lines)
            notice_template = ("order.delivery_notice_chicks" if order.product.product_class == "chicks"
                               else "order.delivery_notice")
            for line in lines:
                try:
                    with transaction.atomic():
                        DeliveryNoticeSent.objects.create(order=order, farmer_id=line.farmer_id)
                        outbox.queue_to_farmer(line.farmer, notice_template, {
                            "ref": line.ref, "input": order.product.name,
                            "agrovet": order.group.pickup_agrovet.organisation,
                            "delivery_date": order.delivery_date.strftime("%a %d %b"),
                            "share": f"{shares[line.id]:,.2f}",
                        })
                        sent += 1
                except IntegrityError:
                    continue
    return sent


# -------------------------------------------------------------- collection


@transaction.atomic
def mark_delivered(actor, order_id):
    party = policy.require_active_party(actor, "order.delivered")
    order = GroupOrder.objects.select_for_update().get(id=order_id)
    if actor.role != policy.ROLE_PICKUP or order.group.pickup_agrovet_id != party.id:
        policy.refuse(actor, "order.delivered", record_type="orders.grouporder", record_id=order.id)
    if order.state != GroupOrder.GOING_AHEAD:
        raise ordering.OrderRefused("Only a going-ahead order can be marked delivered.")
    order.state = GroupOrder.DELIVERED
    order.delivered_at = clock.now()
    order.save(update_fields=["state", "delivered_at"])
    audit.event(actor, "order.delivered", record=order)
    return order


@transaction.atomic
def mark_collection(actor, line_id, collected):
    """The pickup agrovet marks each farmer's line collected or not, on its
    own orders only (TASK-005 AC3)."""
    policy.require_active_party(actor, "line.collection")
    if actor.role != policy.ROLE_PICKUP:
        policy.refuse(actor, "line.collection", record_type="orders.orderline", record_id=line_id)
    line = policy.line(actor, line_id, action="line.collection")
    if line.order.state != GroupOrder.DELIVERED:
        raise ordering.OrderRefused("Mark the delivery as received first.")
    if line.order.product.product_class == "chicks":
        from apps.orders import evening

        evening.record_agrovet_mark(actor, line, collected)
    else:
        with policy.system_scope("line.collection"):
            OrderLine.objects.filter(id=line.id).update(
                collection="collected" if collected else "not_collected", collection_marked_at=clock.now())
    audit.event(actor, "line.collection_marked", subject=line.farmer_id, record=line, collected=collected)


# ---------------------------------------------------------------- problems


@transaction.atomic
def record_problem(actor, line_id, problem_type, quantity=None):
    """A helper (or komy) records a problem for a farmer; it counts toward
    the supplier's suspension tally (FR-025)."""
    line = policy.line(actor, line_id, action="problem.record")
    if not actor.is_komy:
        policy.require_act_for(actor, line.farmer_id, "problem.record")
    late = False
    if problem_type in DeliveryProblem.CHICK_TYPES:
        from apps.orders import evening

        late = evening.chick_problem_is_late(line, quantity)
    elif problem_type not in (DeliveryProblem.TYPE_LATE, DeliveryProblem.TYPE_SHORT, DeliveryProblem.TYPE_WRONG):
        raise ordering.OrderRefused("Choose late, short or wrong item.")
    with policy.system_scope("problem.record"):
        problem = DeliveryProblem.objects.create(
            order=line.order, farmer_id=line.farmer_id, problem_type=problem_type, quantity=quantity,
            recorded_at=clock.now(), recorded_by_actor=actor.account_id, late=late, retain_until=three_years_from(),
        )
    if not late:  # a late chick report is recorded but not counted (Q-081)
        ordering.add_problem_to_tally(line.order.supplier, problem.recorded_at)
    audit.event(actor, "problem.recorded", subject=line.farmer_id, record=problem, type=problem_type, late=late)
    return problem


@transaction.atomic
def record_komy_contact(actor, problem_id):
    """komy records one supplier contact per problem, on the farmer's
    behalf, with its time (Q-029)."""
    policy.require_komy(actor, "problem.contact")
    problem = policy.problems(actor).select_for_update().get(id=problem_id)
    if problem.komy_contact_at is not None:
        raise ordering.OrderRefused("komy has already recorded the one supplier contact for this problem.")
    with policy.system_scope("problem.contact"):
        DeliveryProblem.objects.filter(id=problem.id).update(komy_contact_at=clock.now())
    audit.event(actor, "problem.komy_contact", record=problem)


# ------------------------------------------------------- deposits, refunds


@transaction.atomic
def record_deposit(actor, line_id, amount):
    """The supplier states that the farmer paid it a deposit directly."""
    party = policy.require_active_party(actor, "deposit.record")
    line = policy.line(actor, line_id, action="deposit.record")
    if actor.role != policy.ROLE_SUPPLIER or line.order.supplier_id != party.id:
        policy.refuse(actor, "deposit.record", record_type="orders.orderline", record_id=line_id)
    with policy.system_scope("deposit.record"):
        deposit = Deposit.objects.create(line=line, amount_stated=Decimal(amount), stated_at=clock.now(),
                                         retain_until=three_years_from())
    audit.event(actor, "deposit.stated", subject=line.farmer_id, record=deposit)
    return deposit


@transaction.atomic
def confirm_refund(actor, deposit_id):
    party = policy.require_active_party(actor, "refund.confirm")
    deposit = policy.deposits(actor).filter(id=deposit_id).first()
    if deposit is None or deposit.line.order.supplier_id != party.id:
        policy.refuse(actor, "refund.confirm", record_type="orders.deposit", record_id=deposit_id)
    with policy.system_scope("refund.confirm"):
        Deposit.objects.filter(id=deposit.id).update(refund_confirmed_at=clock.now())
    audit.event(actor, "refund.confirmed", record=deposit)


def refund_day7(now=None):
    """Job: a refund still unconfirmed when its due date has passed creates
    exactly one supplier problem that counts in the suspension tally."""
    now = now or clock.now()
    today = now.astimezone(clock.EAT).date()
    created = 0
    with policy.system_scope("job.refund_day7"):
        for deposit in Deposit.objects.filter(refund_due_on__lte=today, refund_confirmed_at__isnull=True,
                                              overdue_problem_created=False).select_related("line__order__supplier"):
            with transaction.atomic():
                locked = Deposit.objects.select_for_update().get(id=deposit.id)
                if locked.overdue_problem_created or locked.refund_confirmed_at:
                    continue
                DeliveryProblem.objects.create(
                    order=deposit.line.order, farmer_id=deposit.line.farmer_id,
                    problem_type=DeliveryProblem.TYPE_REFUND_OVERDUE, recorded_at=now, retain_until=three_years_from(now),
                )
                ordering.add_problem_to_tally(deposit.line.order.supplier, now)
                locked.overdue_problem_created = True
                locked.save(update_fields=["overdue_problem_created"])
                created += 1
    if created:
        audit.event(None, "job.refund_day7", count=created)
    return created


# ------------------------------------------------------------------ digest


def weekly_digest(week_start):
    """komy's weekly digest (VER-026): cancellations, orders that did not go
    ahead, guardrail flags with how each ended, supplier problems and active
    farmers for the week. Order ids and counts only, no personal data."""
    start = clock.start_of_day_eat(week_start)
    end = start + dt.timedelta(days=7)
    in_week = {"cancelled_at__gte": start, "cancelled_at__lt": end}
    cancellations = [
        {"order": str(o.id), "reason": o.cancel_reason, "by": o.cancelled_by}
        for o in GroupOrder.objects.filter(state=GroupOrder.CANCELLED, **in_week).order_by("cancelled_at")
    ]
    not_ahead = [str(o.id) for o in GroupOrder.objects.filter(state=GroupOrder.DID_NOT_GO_AHEAD, closed_at__gte=start, closed_at__lt=end)]
    flags = [
        {"order": str(o.id), "outcome": o.guardrail_outcome or ("held" if o.state == GroupOrder.HELD else o.state)}
        for o in GroupOrder.objects.filter(guardrail_flagged=True, held_at__lt=end).exclude(cancelled_at__lt=start)
        .exclude(opened_at__lt=start, guardrail_outcome="relocked")
    ]
    below_min = [str(o.id) for o in GroupOrder.objects.filter(below_minimum_flagged_at__gte=start, below_minimum_flagged_at__lt=end)]
    with policy.system_scope("digest"):
        problems = [
            {"order": str(p.order_id), "type": p.problem_type, "supplier": str(p.order.supplier_id)}
            for p in DeliveryProblem.objects.filter(recorded_at__gte=start, recorded_at__lt=end).select_related("order")
        ]
        # Active farmers: those with a line in an order that was open, or
        # closed, at some point during the week.
        active = (
            Farmer.objects.filter(order_lines__order__opened_at__lt=end, order_lines__order__close_at__gte=start)
            .distinct().count()
        )
    chicks = chick_digest(start, end)
    return {
        **chicks,
        "week_start": week_start.isoformat(),
        "cancellations": cancellations,
        "did_not_go_ahead": not_ahead,
        "guardrail_flags": flags,
        "below_minimum_flags": below_min,
        "supplier_problems": problems,
        "active_farmers": active,
    }


def send_weekly_digest(week_start):
    content = weekly_digest(week_start)
    digest, created = WeeklyDigest.objects.get_or_create(week_start=week_start, defaults={"content": content})
    if created:
        from django.conf import settings
        from django.core.mail import send_mail

        lines = [f"Weekly digest for the week starting {week_start:%d %b %Y}"]
        for key in ("cancellations", "did_not_go_ahead", "guardrail_flags", "below_minimum_flags", "supplier_problems",
                    *CHICK_DIGEST_KEYS):
            lines.append(f"{key.replace('_', ' ')}: {len(content[key])}")
            lines.extend(f"  {item}" for item in content[key])
        lines.append(f"active farmers: {content['active_farmers']}")
        send_mail("[platform] weekly digest", "\n".join(lines), settings.DEFAULT_FROM_EMAIL, [settings.KOMY_ALERT_EMAIL])
    return digest



CHICK_DIGEST_KEYS = (
    "chick_uncollected_lines", "chick_reports_missing", "chick_reports_late", "chick_take_back_missing",
    "chick_take_back_late", "chick_problems_on_time", "chick_problems_late",
)


def chick_digest(start, end):
    """Weekly digest rows for chick orders (SLICE-002 TASK-003 AC4): order
    ids, line references and counts only, no personal data."""
    from apps.orders import evening
    from apps.orders.models import CLASS_CHICKS, EndOfDayReport

    rows = {key: [] for key in CHICK_DIGEST_KEYS}
    orders = GroupOrder.objects.filter(
        product__product_class=CLASS_CHICKS, state__in=[GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED],
        delivery_date__gte=start.astimezone(clock.EAT).date(), delivery_date__lt=end.astimezone(clock.EAT).date(),
    ).select_related("product").order_by("delivery_date")
    for order in orders:
        report = EndOfDayReport.objects.filter(order=order).first()
        if report is None:
            rows["chick_reports_missing"].append(str(order.id))
        elif report.late:
            rows["chick_reports_late"].append(str(order.id))
        due = {line.id for line in evening.take_back_due(order, evening.cutoff_end(order, evening.TAKE_BACK))}
        with policy.system_scope("digest"):
            lines = list(order.lines.filter(status=OrderLine.JOINED))
        uncollected = [line for line in lines if line.id in due]
        if uncollected:
            rows["chick_uncollected_lines"].append({"order": str(order.id), "lines": len(uncollected)})
        for line in uncollected:
            if line.take_back_confirmed_at is None:
                rows["chick_take_back_missing"].append({"order": str(order.id), "line": line.ref})
            elif line.take_back_late:
                rows["chick_take_back_late"].append({"order": str(order.id), "line": line.ref})
    with policy.system_scope("digest"):
        for p in DeliveryProblem.objects.filter(problem_type__in=DeliveryProblem.CHICK_TYPES, recorded_at__gte=start,
                                                recorded_at__lt=end).order_by("recorded_at"):
            key = "chick_problems_late" if p.late else "chick_problems_on_time"
            rows[key].append({"order": str(p.order_id), "type": p.problem_type, "chicks": p.quantity})
    return rows
