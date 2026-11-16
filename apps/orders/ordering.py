"""Prices, opening with the guardrail, holds, cancellations, joining,
leaving and the day-7 close (TASK-003, TASK-004; 04 flows 2 to 5).

Every order state change runs in one transaction holding a row lock on the
order (04 Failure, retry, idempotency and consistency).
"""
import datetime as dt
from decimal import Decimal

from django.db import transaction

from apps.core import alerts, audit, clock, policy
from apps.core.retention import three_years_from
from apps.farmers.membership import new_ref
from apps.farmers.models import Farmer
from apps.orders import catalogue
from apps.orders.models import CLASS_CHICKS, Deposit, GroupOrder, OrderLine, PostedPrice, SupplierProblemTally
from apps.sms import outbox

CLOSE_AFTER = dt.timedelta(days=7)
MIN_FARMERS = 10
MIN_DAYS_CLOSE_TO_DELIVERY = 2
HELD_AUTO_CANCEL_DAYS = 7
REFUND_DAYS = 7
SUSPENSION_PROBLEMS = 3
SUSPENSION_MONTHS = 6


class OrderRefused(Exception):
    """A rule refused the action; the message is shown to the user."""


def _money(value):
    return f"{Decimal(value):,.2f}"


def _date(d):
    return d.strftime("%a %d %b")


# ---------------------------------------------------------------- prices


@transaction.atomic
def post_price(actor, *, product, ex_depot_price, delivery_cost):
    party = policy.require_active_party(actor, "price.post")
    if actor.role != policy.ROLE_SUPPLIER:
        policy.refuse(actor, "price.post", reason="supplier session only")
    if not catalogue.supplier_may_list(party, product):
        raise OrderRefused("Only a supplier recorded as a licensed agrovet can list non-prescription veterinary items.")
    price = PostedPrice.objects.create(
        supplier=party, product=product, ex_depot_price=Decimal(ex_depot_price), delivery_cost=Decimal(delivery_cost),
        posted_at=clock.now(), retain_until=three_years_from(),
    )
    audit.event(actor, "price.posted", record=price)
    return price


def posted_price(supplier, product):
    return PostedPrice.objects.filter(supplier=supplier, product=product).order_by("-posted_at").first()


# ------------------------------------------------------------- suspension


def problems_in_window(supplier, now=None):
    from apps.core.clock import add_months

    now = now or clock.now()
    return SupplierProblemTally.objects.filter(supplier=supplier, problem_at__gt=add_months(now, -SUSPENSION_MONTHS)).count()


def is_suspended(supplier, now=None):
    """Suspended after 3 recorded delivery problems within 6 months
    (FR-025, Q-036). The tally carries no farmer, so it survives deletion."""
    return problems_in_window(supplier, now) >= SUSPENSION_PROBLEMS


def add_problem_to_tally(supplier, at=None):
    return SupplierProblemTally.objects.create(supplier=supplier, problem_at=at or clock.now(), retain_until=three_years_from())


# -------------------------------------------------------- drafts and open


@transaction.atomic
def create_draft(actor, *, group, product, locked_price, delivery_cost, delivery_date, minimum_quantity):
    party = policy.require_active_party(actor, "order.draft")
    if actor.role != policy.ROLE_SUPPLIER:
        policy.refuse(actor, "order.draft", reason="supplier session only")
    order = GroupOrder.objects.create(
        supplier=party, group=group, product=product, unit=product.unit, locked_price=Decimal(locked_price),
        delivery_cost=Decimal(delivery_cost), delivery_date=delivery_date, minimum_quantity=minimum_quantity,
        created_at=clock.now(), retain_until=three_years_from(),
    )
    audit.event(actor, "order.drafted", record=order)
    return order


def _lock(order_id):
    return GroupOrder.objects.select_for_update().get(id=order_id)


def is_chick_order(order):
    return order.product.product_class == CLASS_CHICKS


def require_chick_duties(order):
    """A chick order opens only when the supplier's and the group's pickup
    agrovet's current accepted terms carry the Q-058 duties; each missing
    duty is named (SLICE-002 TASK-001 AC2)."""
    if not is_chick_order(order):
        return
    from apps.parties.duties import missing_chick_duties

    missing = missing_chick_duties(order.supplier, order.group.pickup_agrovet)
    if missing:
        raise OrderRefused("A chick order cannot open: " + "; ".join(missing) + ".")


@transaction.atomic
def open_order(actor, order_id):
    """Open a draft. The posted price is copied as the frozen reference; a
    lock above it is held and flagged and never opens (FR-004, Q-079 a)."""
    party = policy.require_active_party(actor, "order.open")
    order = _lock(order_id)
    if order.supplier_id != party.id:
        policy.refuse(actor, "order.open", record_type="orders.grouporder", record_id=order.id)
    if order.state not in (GroupOrder.DRAFT,):
        raise OrderRefused("Only a draft can be opened.")
    if not catalogue.class_open(order.product.product_class):
        raise OrderRefused("Group buying for this product class is switched off.")
    if not catalogue.supplier_may_list(party, order.product):
        raise OrderRefused("Only a licensed agrovet can sell non-prescription veterinary items.")
    require_chick_duties(order)
    if is_suspended(party):
        raise OrderRefused("This supplier is suspended after 3 recorded delivery problems in 6 months.")
    price = posted_price(party, order.product)
    if price is None:
        raise OrderRefused("Post your single-buyer price for this input before opening an order.")
    now = clock.now()
    close_at = now + CLOSE_AFTER
    if order.delivery_date is None:
        raise OrderRefused("Set a delivery date before opening.")
    earliest = close_at.astimezone(clock.EAT).date() + dt.timedelta(days=MIN_DAYS_CLOSE_TO_DELIVERY)
    if order.delivery_date < earliest:
        raise OrderRefused(
            f"The delivery date must be at least 2 full days after the closing date: {earliest:%d %b %Y} or later."
        )
    order.reference_price = price.ex_depot_price
    if order.locked_price > order.reference_price:
        order.state = GroupOrder.HELD
        order.held_at = now
        order.guardrail_flagged = True
        order.save()
        audit.event(actor, "order.held", record=order, reason="lock above reference")
        return order
    order.state = GroupOrder.OPEN
    order.opened_at = now
    order.close_at = close_at
    order.save()
    audit.event(actor, "order.opened", record=order)
    return order


@transaction.atomic
def relock(actor, order_id, new_locked_price):
    """A relock at or below the reference clears the hold and opens the
    order. Only a held order can be relocked: after opening, the lock never
    changes except by withdrawal (FR-003)."""
    party = policy.require_active_party(actor, "order.relock")
    order = _lock(order_id)
    if order.supplier_id != party.id:
        policy.refuse(actor, "order.relock", record_type="orders.grouporder", record_id=order.id)
    if order.state != GroupOrder.HELD:
        raise OrderRefused("Only a held order can be relocked.")
    new_price = Decimal(new_locked_price)
    order.locked_price = new_price
    if new_price > order.reference_price:
        order.save()
        audit.event(actor, "order.relock_still_above", record=order)
        return order
    now = clock.now()
    close_at = now + CLOSE_AFTER
    earliest = close_at.astimezone(clock.EAT).date() + dt.timedelta(days=MIN_DAYS_CLOSE_TO_DELIVERY)
    if order.delivery_date < earliest:
        raise OrderRefused(f"The delivery date must be {earliest:%d %b %Y} or later for an order opening today.")
    require_chick_duties(order)
    order.state = GroupOrder.OPEN
    order.opened_at = now
    order.close_at = close_at
    order.guardrail_outcome = "relocked"
    order.save()
    audit.event(actor, "order.relocked_opened", record=order)
    return order


def _cancel(order, *, reason, by, actor):
    """Cancellation path (flow 3a): order cancelled, every farmer in it told
    with the role line, each recorded deposit gets a refund due 7 days on."""
    now = clock.now()
    refund_due = now.astimezone(clock.EAT).date() + dt.timedelta(days=REFUND_DAYS)
    order.state = GroupOrder.CANCELLED
    order.cancelled_at = now
    order.cancel_reason = reason
    order.cancelled_by = by
    if order.guardrail_flagged and not order.guardrail_outcome:
        order.guardrail_outcome = "cancelled"
    order.save()
    with policy.system_scope("order.cancel"):
        live = list(order.lines.filter(status=OrderLine.JOINED).select_related("farmer"))
        Deposit.objects.filter(line__order=order, refund_due_on__isnull=True).update(refund_due_on=refund_due)
        for line in live:
            outbox.queue_to_farmer(line.farmer, "order.cancelled", {
                "ref": line.ref, "input": order.product.name, "refund_date": _date(refund_due)})
    audit.event(actor, "order.cancelled", record=order, reason=reason, by=by, farmers=len(live))
    return order


@transaction.atomic
def cancel_held(actor, order_id):
    """A held order may be cancelled by its supplier or komy at any time."""
    order = _lock(order_id)
    if actor.is_komy:
        by = "komy"
    else:
        party = policy.require_active_party(actor, "order.cancel_held")
        if order.supplier_id != party.id:
            policy.refuse(actor, "order.cancel_held", record_type="orders.grouporder", record_id=order.id)
        by = "supplier"
    if order.state != GroupOrder.HELD:
        raise OrderRefused("Only a held order can be cancelled this way.")
    return _cancel(order, reason="held_cancelled", by=by, actor=actor)


def auto_cancel_held(now=None):
    """Job: cancel held orders at the end of the 7th day after being held
    (Q-079 a). The 7th day ends at midnight East Africa Time."""
    now = now or clock.now()
    cancelled = 0
    for order_id in GroupOrder.objects.filter(state=GroupOrder.HELD).values_list("id", flat=True):
        with transaction.atomic():
            order = _lock(order_id)
            if order.state != GroupOrder.HELD:
                continue
            held_day = order.held_at.astimezone(clock.EAT).date()
            end_of_day7 = clock.start_of_day_eat(held_day + dt.timedelta(days=HELD_AUTO_CANCEL_DAYS + 1))
            if now >= end_of_day7:
                _cancel(order, reason="held_auto_cancelled", by="system", actor=None)
                cancelled += 1
    return cancelled


@transaction.atomic
def withdraw_lock(actor, order_id):
    """A supplier withdrawing its lock before delivery cancels the order in
    one transaction (FR-003, flow 3a)."""
    party = policy.require_active_party(actor, "order.withdraw")
    order = _lock(order_id)
    if order.supplier_id != party.id:
        policy.refuse(actor, "order.withdraw", record_type="orders.grouporder", record_id=order.id)
    if order.state not in (GroupOrder.OPEN, GroupOrder.GOING_AHEAD):
        raise OrderRefused("The lock can be withdrawn only on an open or going-ahead order before delivery.")
    return _cancel(order, reason="lock_withdrawn", by="supplier", actor=actor)


# ---------------------------------------------------------- join and leave


@transaction.atomic
def join(actor, order_id, farmer_id, quantity):
    """A helper joins a farmer who chose them, with a quantity (FR-002,
    FR-017). Totals change in the same transaction; the farmer gets the
    order SMS with the role line."""
    policy.require_act_for(actor, farmer_id, "order.join")
    order = _lock(order_id)
    if order.state != GroupOrder.OPEN or clock.now() >= order.close_at:
        raise OrderRefused("Order closed.")
    if not catalogue.class_open(order.product.product_class):
        raise OrderRefused("Group buying for this product class is switched off.")
    quantity = int(quantity)
    if quantity < 1:
        raise OrderRefused("Enter a quantity of at least 1.")
    with policy.system_scope("order.join"):
        farmer = Farmer.objects.select_related("group__pickup_agrovet").get(id=farmer_id)
        if not farmer.is_registered:
            raise OrderRefused("The farmer has not completed registration by their own SMS reply.")
        from apps.farmers.membership import has_left

        if has_left(farmer) or farmer.periods.filter(status="pending_acceptance").exists():
            raise OrderRefused("The farmer is not a current pilot member.")
        if farmer.group_id != order.group_id:
            raise OrderRefused("The farmer is not in this order's group.")
        if order.lines.filter(farmer=farmer, status=OrderLine.JOINED).exists():
            raise OrderRefused("The farmer is already in this order.")
        line = OrderLine.objects.create(
            order=order, farmer=farmer, quantity=quantity, acting_helper_id=actor.party_id, ref=new_ref(),
            joined_at=clock.now(), retain_until=three_years_from(),
        )
        outbox.queue_to_farmer(farmer, "order.joined_chicks" if is_chick_order(order) else "order.joined", {
            "ref": line.ref, "quantity": quantity, "unit": order.unit, "input": order.product.name,
            "price": _money(order.locked_price), "reference": _money(order.reference_price),
            "delivery_date": _date(order.delivery_date), "agrovet": order.group.pickup_agrovet.organisation,
            "close_date": _date(order.close_at.astimezone(clock.EAT)),
        })
    audit.event(actor, "order.joined", subject=farmer.id, record=line, order=str(order.id))
    return line


def _leave(order, line, actor, route):
    now = clock.now()
    line.status = OrderLine.LEFT
    line.left_at = now
    line.save(update_fields=["status", "left_at"])
    refund_due = now.astimezone(clock.EAT).date() + dt.timedelta(days=REFUND_DAYS)
    Deposit.objects.filter(line=line, refund_due_on__isnull=True).update(refund_due_on=refund_due)
    outbox.queue_to_farmer(line.farmer, "order.left", {"ref": line.ref, "input": order.product.name})
    audit.event(actor, "order.left", subject=line.farmer_id, record=line, route=route)


@transaction.atomic
def leave_by_helper(actor, line_id):
    line_obj = policy.line(actor, line_id, action="order.leave")
    policy.require_act_for(actor, line_obj.farmer_id, "order.leave")
    order = _lock(line_obj.order_id)
    with policy.system_scope("order.leave"):
        line_obj = OrderLine.objects.select_related("farmer").get(id=line_id)
        if order.state != GroupOrder.OPEN or clock.now() >= order.close_at or line_obj.status != OrderLine.JOINED:
            raise OrderRefused("Order closed: leaving is possible only until close.")
        _leave(order, line_obj, actor, "helper")
    return line_obj


def leave_by_sms(farmer, ref):
    """CANCEL ref from the farmer (inside the inbound transaction). Never
    sets a left date for the pilot (ADR-005)."""
    line = (
        OrderLine.objects.filter(farmer=farmer, ref=ref.upper(), status=OrderLine.JOINED)
        .select_related("order", "order__product").first()
    )
    if line is None:
        outbox.queue_to_farmer(farmer, "reply.clarify", {})
        return "cancel_ref_unknown"
    order = _lock(line.order_id)
    if order.state != GroupOrder.OPEN or clock.now() >= order.close_at:
        outbox.queue_to_farmer(farmer, "reply.expired", {})
        return "order_closed"
    line.farmer = farmer
    _leave(order, line, None, "sms")
    return "line_left"


def order_totals(order, at=None):
    """Farmer count and total quantity of lines live at `at` (default now)."""
    at = at or clock.now()
    with policy.system_scope("order.totals"):
        live = [
            line for line in order.lines.all()
            if line.joined_at <= at and (line.left_at is None or line.left_at > at)
            and line.status in (OrderLine.JOINED, OrderLine.LEFT, OrderLine.DROPPED)
        ]
    return len(live), sum(line.quantity for line in live), live


# ----------------------------------------------------------------- close


def close_due(now=None):
    """Job: close each open order at open time plus 7 days, using the state
    at the scheduled close even when the run is late (FR-020, flow 5)."""
    now = now or clock.now()
    results = []
    for order_id in GroupOrder.objects.filter(state=GroupOrder.OPEN, close_at__lte=now).values_list("id", flat=True):
        with transaction.atomic():
            order = _lock(order_id)
            if order.state != GroupOrder.OPEN or order.close_at > now:
                continue
            results.append(_close(order))
    return results


def _close(order):
    farmers_count, quantity, live = order_totals(order, at=order.close_at)
    ten = farmers_count >= MIN_FARMERS
    minimum = quantity >= order.minimum_quantity
    guardrail = order.locked_price <= order.reference_price
    goes_ahead = ten and minimum and guardrail
    order.closed_at = clock.now()
    order.snapshot_total_quantity = quantity
    order.snapshot_total_value = order.locked_price * quantity
    order.snapshot_guardrail_ok = guardrail
    order.snapshot_minimum_met = minimum
    order.snapshot_ten_farmers_met = ten
    order.state = GroupOrder.GOING_AHEAD if goes_ahead else GroupOrder.DID_NOT_GO_AHEAD
    order.save()
    template = "order.went_ahead" if goes_ahead else "order.did_not_go_ahead"
    if goes_ahead and is_chick_order(order):
        template = "order.went_ahead_chicks"
    with policy.system_scope("order.close"):
        for line in live:
            line = OrderLine.objects.select_related("farmer").get(id=line.id)
            if line.status != OrderLine.JOINED:
                continue
            outbox.queue_to_farmer(line.farmer, template, {
                "ref": line.ref, "input": order.product.name, "delivery_date": _date(order.delivery_date),
                "agrovet": order.group.pickup_agrovet.organisation,
            })
        if not goes_ahead:
            refund_due = clock.today_eat() + dt.timedelta(days=REFUND_DAYS)
            Deposit.objects.filter(line__order=order, refund_due_on__isnull=True).update(refund_due_on=refund_due)
    audit.event(None, "order.closed", record=order, went_ahead=goes_ahead, ten=ten, minimum=minimum, guardrail=guardrail)
    return order.id, goes_ahead


# ------------------------------------------------- dropouts after go-ahead


@transaction.atomic
def record_dropout(actor, line_id):
    """A farmer drops out after go-ahead: recorded as settling with the
    supplier. If the order then falls below 10 farmers or the supplier
    minimum, komy and the supplier are flagged and nothing else happens
    automatically (Q-072, Q-059)."""
    line_obj = policy.line(actor, line_id, action="order.dropout")
    if not actor.is_komy:
        policy.require_act_for(actor, line_obj.farmer_id, "order.dropout")
    order = _lock(line_obj.order_id)
    if order.state != GroupOrder.GOING_AHEAD:
        raise OrderRefused("Only a going-ahead order records dropouts.")
    with policy.system_scope("order.dropout"):
        line_obj = OrderLine.objects.get(id=line_id)
        line_obj.status = OrderLine.DROPPED
        line_obj.left_at = clock.now()
        line_obj.save(update_fields=["status", "left_at"])
        remaining = list(order.lines.filter(status=OrderLine.JOINED))
    audit.event(actor, "order.dropout", subject=line_obj.farmer_id, record=line_obj)
    count, quantity = len(remaining), sum(x.quantity for x in remaining)
    if (count < MIN_FARMERS or quantity < order.minimum_quantity) and order.below_minimum_flagged_at is None:
        order.below_minimum_flagged_at = clock.now()
        order.save(update_fields=["below_minimum_flagged_at"])
        outbox.queue_template(order.supplier.phone, "party.below_minimum", "en",
                              {"ref": str(order.id)[:8].upper(), "input": order.product.name}, party=order.supplier)
        alerts.send("order_below_minimum", f"Order {order.id} fell below its minimum after go-ahead; supplier decides.")
        audit.event(None, "order.below_minimum_flagged", record=order)
    return order


@transaction.atomic
def supplier_decides(actor, order_id, decision):
    party = policy.require_active_party(actor, "order.decide")
    order = _lock(order_id)
    if order.supplier_id != party.id:
        policy.refuse(actor, "order.decide", record_type="orders.grouporder", record_id=order.id)
    if order.below_minimum_flagged_at is None or order.supplier_decision:
        raise OrderRefused("There is no open below-minimum decision on this order.")
    order.supplier_decision = decision
    order.supplier_decision_at = clock.now()
    order.save(update_fields=["supplier_decision", "supplier_decision_at"])
    audit.event(actor, "order.supplier_decided", record=order, decision=decision)
    if decision == "cancel":
        return _cancel(order, reason="below_minimum_cancelled", by="supplier", actor=actor)
    if decision != "accept":
        raise OrderRefused("Decide accept or cancel.")
    return order
