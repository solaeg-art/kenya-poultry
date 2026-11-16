"""Synthetic chick-order fixtures shared by the SLICE-002 tests."""
import datetime as dt

from django.conf import settings

from apps.core import clock, policy
from apps.farmers.models import CallTask
from apps.orders import delivery, ordering
from apps.sms.models import OutboxMessage
from tests import factories
from tests.test_s2_task001_chicks import chick_world, open_chick_order


def delivered_chick_order(world, *, lines=10, quantity=3, group=None, supplier=None, agrovet=None, product=None,
                          marked_delivered=True):
    """A chick order with `lines` farmers that went ahead; the clock is left
    at 09:00 on its delivery date, and the agrovet has marked it delivered.
    Call chick_world first (once per test)."""
    [result] = delivered_chick_orders(world, [dict(lines=lines, quantity=quantity, group=group, supplier=supplier,
                                                   product=product, marked_delivered=marked_delivered)])
    return result


def delivered_chick_orders(world, specs):
    """Several chick orders opened together, so they share a delivery date."""
    made = []
    start = clock.now()
    for spec in specs:
        clock.set(start)
        product = spec.get("product") or _product()
        group = spec.get("group") or world.group1
        supplier = spec.get("supplier") or world.supplier1
        lines, quantity = spec.get("lines", 10), spec.get("quantity", 3)
        factories.post_price(world, supplier=supplier, product=product, price="100.00", delivery="500.00")
        order = ordering.create_draft(world.supplier_actor(supplier), group=group, product=product, locked_price=95,
                                      delivery_cost=500, delivery_date=clock.today_eat() + dt.timedelta(days=10),
                                      minimum_quantity=lines * quantity)
        order = ordering.open_order(world.supplier_actor(supplier), order.id)
        farmers = [factories.register_farmer(world, group=group) for _ in range(lines)]
        for farmer in farmers:
            ordering.join(world.helper_actor(), order.id, farmer.id, quantity)
        made.append((order, group, spec.get("marked_delivered", True)))
    clock.set(max(o.close_at for o, _, _ in made))
    ordering.close_due()
    results = []
    for order, group, marked in made:
        clock.set(at(order, 9, 0))
        if marked:
            delivery.mark_delivered(world.pickup_actor(group.pickup_agrovet), order.id)
        order.refresh_from_db()
        results.append((order, order_lines(order)))
    return results


def _product():
    from tests.test_s2_task001_chicks import chick_product

    return chick_product()


def order_lines(order):
    with policy.system_scope("test"):
        return list(order.lines.filter(status="joined").select_related("farmer").order_by("joined_at"))


def at(order, hour, minute=0, second=0):
    return clock.start_of_day_eat(order.delivery_date) + dt.timedelta(hours=hour, minutes=minute, seconds=second)


def entries(lines, collected_indexes):
    return {str(line.id): (i in collected_indexes) for i, line in enumerate(lines)}


def refresh(line):
    with policy.system_scope("test"):
        line.refresh_from_db()
    return line


def call_tasks(order):
    with policy.system_scope("test"):
        return list(CallTask.objects.filter(line__order=order).select_related("line").order_by("created_at"))


def sms(number, template_id):
    with policy.system_scope("test"):
        return list(OutboxMessage.objects.filter(to_number=number, template_id=template_id))


def komy_sms(template_id):
    return sms(settings.KOMY_ALERT_PHONE, template_id)


__all__ = ["chick_world", "open_chick_order", "delivered_chick_order", "at", "entries", "refresh", "call_tasks",
           "sms", "komy_sms", "order_lines"]
