"""Pilot measures per farmer and the any-date report (FR-014, Q-042,
Q-051, Q-065, report definition v1.0).

A farmer has a group order when one of their lines was live at the close of
an order that went ahead. Figures for any date D are the identified records
plus the daily pilot totals written when farmers were de-identified.
"""
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal

from apps.core import clock, policy
from apps.orders.models import GroupOrder, OrderLine
from apps.privacy.models import DailyPilotTotals

COHORT_CUTOFF = dt.date(2027, 5, 31)
MEASUREMENT_DATE = dt.date(2027, 9, 30)


@dataclass
class FarmerMeasures:
    first_order_date: dt.date | None = None
    reorder_date: dt.date | None = None
    value_by_date: dict = field(default_factory=dict)

    @property
    def in_cohort(self):
        return self.first_order_date is not None and self.first_order_date <= COHORT_CUTOFF


def _close_date(order):
    return order.close_at.astimezone(clock.EAT).date()


def went_ahead_lines(lines):
    """Lines live at the close of an order that went ahead and was not
    cancelled afterwards."""
    out = []
    for line in lines:
        order = line.order
        if order.state not in (GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED):
            continue
        if line.status == OrderLine.DROPPED:
            continue
        if line.joined_at < order.close_at and (line.left_at is None or line.left_at >= order.close_at):
            out.append(line)
    return out


def measures_for_lines(lines):
    m = FarmerMeasures()
    ahead = sorted(went_ahead_lines(lines), key=lambda x: (x.order.close_at, str(x.id)))
    if not ahead:
        return m
    m.first_order_date = _close_date(ahead[0].order)
    first_by_input = {}
    for line in ahead:
        d = _close_date(line.order)
        m.value_by_date[d] = m.value_by_date.get(d, Decimal(0)) + line.order.locked_price * line.quantity
        key = line.order.product.input_type
        if key in first_by_input and d > first_by_input[key] and d <= MEASUREMENT_DATE:
            if m.reorder_date is None or d < m.reorder_date:
                m.reorder_date = d
        first_by_input.setdefault(key, d)
    return m


def farmer_lines(farmer_id):
    with policy.system_scope("pilot.measures"):
        return list(OrderLine.objects.filter(farmer_id=farmer_id).select_related("order", "order__product"))


def add_to_totals(measures):
    """Write one farmer's contribution to the daily totals (Q-065)."""
    from apps.core.retention import three_years_from

    def bump(d, **inc):
        row, _ = DailyPilotTotals.objects.select_for_update().get_or_create(
            date=d, defaults={"retain_until": three_years_from(d)})
        for name, value in inc.items():
            setattr(row, name, getattr(row, name) + value)
        row.save()

    if measures.first_order_date:
        bump(measures.first_order_date, first_orders=1)
        if measures.in_cohort:
            bump(measures.first_order_date, cohort_first_orders=1)
            if measures.reorder_date:
                bump(measures.reorder_date, cohort_reorders=1)
    for d, value in measures.value_by_date.items():
        bump(d, input_value=value)


def report(on_date):
    """The FR-014 figures for date D."""
    from apps.farmers.models import Farmer

    farmers_with_order = 0
    cohort = 0
    cohort_reorders = 0
    value = Decimal(0)
    with policy.system_scope("pilot.report"):
        for farmer_id in Farmer.objects.values_list("id", flat=True):
            m = measures_for_lines(farmer_lines(farmer_id))
            if m.first_order_date and m.first_order_date <= on_date:
                farmers_with_order += 1
                if m.in_cohort:
                    cohort += 1
                    if m.reorder_date and m.reorder_date <= on_date:
                        cohort_reorders += 1
            value += sum((v for d, v in m.value_by_date.items() if d <= on_date), Decimal(0))
    for row in DailyPilotTotals.objects.filter(date__lte=on_date):
        farmers_with_order += row.first_orders
        cohort += row.cohort_first_orders if row.date <= COHORT_CUTOFF else 0
        cohort_reorders += row.cohort_reorders
        value += row.input_value
    flags = [
        {"order": str(o.id), "outcome": o.guardrail_outcome or "open"}
        for o in GroupOrder.objects.filter(guardrail_flagged=True, held_at__date__lte=on_date).order_by("held_at")
    ]
    above = GroupOrder.objects.filter(
        state__in=[GroupOrder.GOING_AHEAD, GroupOrder.DELIVERED], snapshot_guardrail_ok=False,
        close_at__date__lte=on_date).count()
    return {
        "date": on_date.isoformat(),
        "farmers_with_group_order": farmers_with_order,
        "cohort_farmers": cohort,
        "cohort_reorders": cohort_reorders,
        "reorder_share": (cohort_reorders / cohort) if cohort else None,
        "total_input_value": value,
        "guardrail_flags": flags,
        "orders_ahead_above_reference": above,
    }
