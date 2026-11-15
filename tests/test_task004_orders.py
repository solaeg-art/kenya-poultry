"""TASK-004: a helper joins farmers to a group order, farmers can leave until
close, and the order goes ahead only with both minimums. Synthetic data."""
import datetime as dt

import pytest
from django.db import DatabaseError, transaction

from apps.core import clock, policy
from apps.core.models import Alert
from apps.farmers.membership import has_left
from apps.farmers.models import Farmer
from apps.orders import delivery, ordering
from apps.orders.models import Deposit, GroupOrder, OrderLine
from apps.sms import catalogue, inbound
from apps.sms.models import OutboxMessage
from tests import factories
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def farmers_in(world, n, language="en", group=None):
    return [factories.register_farmer(world, group=group or world.group1, language=language) for _ in range(n)]


def sent(farmer, template_id):
    with policy.system_scope("test"):
        return list(OutboxMessage.objects.filter(farmer_id=farmer.id, template_id=template_id))


# ------------------------------------------------------------------- AC1


def test_ac1_join_updates_totals_and_shows_the_fields(world, client):
    order = factories.open_order(world, minimum=40)
    farmers = farmers_in(world, 3)
    for i, f in enumerate(farmers):
        ordering.join(world.helper_actor(), order.id, f.id, 5 + i)
        count, quantity, _ = ordering.order_totals(order)
        assert (count, quantity) == (i + 1, sum(5 + j for j in range(i + 1)))
    c = signed_in_client(client, world.helper, "helper")
    page = c.get(f"/orders/{order.id}/").content.decode()
    for text in (world.supplier1.organisation, world.feed.name, "3450.00", "3600.00", "1000.00",
                 "Delivery-cost share", order.close_at.astimezone(clock.EAT).strftime("%a %d %b %Y"),
                 world.agrovet1.organisation, "10 farmers and 40", catalogue.ROLE_STATEMENT["en"][:40]):
        assert text in page, text
    shares = delivery.cost_shares(order)
    assert sum(shares.values()) == order.delivery_cost


def test_ac1_join_after_close_refused_including_at_the_database(world):
    order = factories.open_order(world)
    farmer = farmers_in(world, 1)[0]
    clock.set(order.close_at)
    with pytest.raises(ordering.OrderRefused, match="Order closed"):
        ordering.join(world.helper_actor(), order.id, farmer.id, 1)
    # A concurrent join that passed the service check at the last moment is
    # still stopped by the database check at close.
    with pytest.raises(DatabaseError, match="order closed"), transaction.atomic(), policy.system_scope("test"):
        OrderLine.objects.create(order=order, farmer=farmer, quantity=1, ref="ZZZZ", joined_at=order.close_at,
                                 retain_until=dt.date(2030, 1, 1))


def test_ac1_twelve_farmers_two_helpers_and_a_concurrent_join_at_close(world):
    helper2 = factories.make_party(world.komy, "helper", ["helper"])
    order = factories.open_order(world)
    farmers = farmers_in(world, 6) + [factories.register_farmer(world, helper=helper2) for _ in range(6)]
    for f in farmers[:6]:
        ordering.join(world.helper_actor(), order.id, f.id, 2)
    for f in farmers[6:11]:
        ordering.join(world.helper_actor(helper2), order.id, f.id, 2)
    clock.set(order.close_at + dt.timedelta(seconds=1))
    with pytest.raises(ordering.OrderRefused):
        ordering.join(world.helper_actor(helper2), order.id, farmers[11].id, 2)
    ordering.close_due()
    order.refresh_from_db()
    assert order.snapshot_total_quantity == 22 and order.state == GroupOrder.GOING_AHEAD


# ------------------------------------------------------------------- AC2


@pytest.mark.parametrize("language", ["en", "sw"])
def test_ac2_order_sms_in_language_with_fields_and_role_line(world, language):
    order = factories.open_order(world)
    farmer = farmers_in(world, 1, language=language)[0]
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 7)
    msgs = sent(farmer, "order.joined")
    assert len(msgs) == 1
    body = msgs[0].body
    for text in ("7", world.feed.name, "3,450.00", "3,600.00", order.delivery_date.strftime("%a %d %b"),
                 world.agrovet1.organisation, line.ref, catalogue.ROLE_LINE[language]):
        assert text in body, text


def test_ac2_cancel_ref_leaves_the_order_not_the_pilot(world):
    order = factories.open_order(world)
    farmer = farmers_in(world, 1)[0]
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 7)
    assert inbound.handle("C1", farmer.test_phone, f"CANCEL {line.ref}") == "line_left"
    with policy.system_scope("test"):
        line.refresh_from_db()
        assert line.status == OrderLine.LEFT
        assert not has_left(Farmer.objects.get(id=farmer.id))
    assert len(sent(farmer, "order.left")) == 1


def test_ac2_cancellation_tells_each_remaining_farmer(world):
    order = factories.open_order(world)
    farmers = farmers_in(world, 3)
    lines = [ordering.join(world.helper_actor(), order.id, f.id, 2) for f in farmers]
    ordering.leave_by_helper(world.helper_actor(), lines[0].id)
    ordering.withdraw_lock(world.supplier_actor(), order.id)
    assert len(sent(farmers[0], "order.cancelled")) == 0
    assert all(len(sent(f, "order.cancelled")) == 1 for f in farmers[1:])


# ------------------------------------------------------------------- AC3


@pytest.mark.parametrize("n_farmers,quantity_each,minimum,goes", [
    (9, 10, 90, False),      # 9 farmers, quantity at the minimum
    (9, 5, 90, False),       # 9 farmers, below the minimum
    (10, 8, 90, False),      # 10 farmers, below the minimum
    (10, 9, 90, True),       # 10 farmers, at the minimum
])
def test_ac3_close_needs_ten_farmers_and_the_supplier_minimum(world, n_farmers, quantity_each, minimum, goes):
    order = factories.open_order(world, minimum=minimum)
    farmers = farmers_in(world, n_farmers)
    for f in farmers:
        ordering.join(world.helper_actor(), order.id, f.id, quantity_each)
    clock.set(order.close_at)
    ordering.close_due()
    order.refresh_from_db()
    assert order.state == (GroupOrder.GOING_AHEAD if goes else GroupOrder.DID_NOT_GO_AHEAD)
    template = "order.went_ahead" if goes else "order.did_not_go_ahead"
    assert all(len(sent(f, template)) == 1 for f in farmers)
    assert order.snapshot_total_quantity == n_farmers * quantity_each
    assert order.snapshot_total_value == order.locked_price * n_farmers * quantity_each
    assert order.snapshot_guardrail_ok is True
    assert order.snapshot_minimum_met == (n_farmers * quantity_each >= minimum)
    snapshot_fields = [f.name for f in GroupOrder._meta.get_fields() if f.name.startswith("snapshot_")]
    assert not any("count" in name for name in snapshot_fields)


def test_ac3_late_close_after_worker_downtime_uses_the_scheduled_close(world):
    order = factories.open_order(world, minimum=10)
    farmers = farmers_in(world, 11)
    lines = [ordering.join(world.helper_actor(), order.id, f.id, 1) for f in farmers[:10]]
    clock.set(order.close_at + dt.timedelta(hours=3))           # worker stopped over close time
    with pytest.raises(ordering.OrderRefused):                  # joins after close refused while it was down
        ordering.join(world.helper_actor(), order.id, farmers[10].id, 1)
    with pytest.raises(ordering.OrderRefused):                  # and leaving too
        ordering.leave_by_helper(world.helper_actor(), lines[0].id)
    ordering.close_due()
    order.refresh_from_db()
    assert order.state == GroupOrder.GOING_AHEAD and order.snapshot_total_quantity == 10


# ------------------------------------------------------------------- AC4


def _going_ahead(world, deposits=0):
    order = factories.open_order(world, minimum=50)
    farmers = farmers_in(world, 10)
    lines = [ordering.join(world.helper_actor(), order.id, f.id, 5) for f in farmers]
    for line in lines[:deposits]:
        delivery.record_deposit(world.supplier_actor(), line.id, "300")
    clock.set(order.close_at)
    ordering.close_due()
    order.refresh_from_db()
    assert order.state == GroupOrder.GOING_AHEAD
    return order, farmers, lines


def test_ac4_dropout_flags_and_supplier_accepts(world):
    order, farmers, lines = _going_ahead(world)
    ordering.record_dropout(world.helper_actor(), lines[0].id)
    order.refresh_from_db()
    assert order.below_minimum_flagged_at is not None and order.state == GroupOrder.GOING_AHEAD
    assert Alert.objects.filter(kind="order_below_minimum").count() == 1
    with policy.system_scope("test"):
        assert OutboxMessage.objects.filter(party=world.supplier1, template_id="party.below_minimum").count() == 1
    ordering.supplier_decides(world.supplier_actor(), order.id, "accept")
    order.refresh_from_db()
    assert order.state == GroupOrder.GOING_AHEAD and order.supplier_decision == "accept"


def test_ac4_supplier_cancels_and_the_cancellation_path_runs(world):
    order, farmers, lines = _going_ahead(world, deposits=3)
    ordering.record_dropout(world.helper_actor(), lines[5].id)
    decision_day = clock.today_eat()
    ordering.supplier_decides(world.supplier_actor(), order.id, "cancel")
    order.refresh_from_db()
    assert order.state == GroupOrder.CANCELLED and order.cancel_reason == "below_minimum_cancelled"
    with policy.system_scope("test"):
        dues = set(Deposit.objects.filter(line__order=order).values_list("refund_due_on", flat=True))
    assert dues == {decision_day + dt.timedelta(days=7)}
    assert all(len(sent(f, "order.cancelled")) == 1 for i, f in enumerate(farmers) if i != 5)
    deposits = list(policy.deposits(world.supplier_actor()).filter(line__order=order))
    delivery.confirm_refund(world.supplier_actor(), deposits[0].id)
    clock.set(clock.start_of_day_eat(decision_day + dt.timedelta(days=7)) + dt.timedelta(hours=1))
    assert delivery.refund_day7() == 2                          # the two unconfirmed refunds
    assert delivery.refund_day7() == 0
    assert ordering.problems_in_window(world.supplier1) == 2


# ------------------------------------------------------------------- AC5


def test_ac5_role_statement_on_every_order_screen(world, client):
    order = factories.open_order(world)
    farmer = farmers_in(world, 1)[0]
    ordering.join(world.helper_actor(), order.id, farmer.id, 2)
    statement = catalogue.ROLE_STATEMENT["en"]
    for party, role, paths in (
        (world.helper, "helper", ["/orders/", f"/orders/{order.id}/", f"/farmers/{farmer.id}/"]),
        (world.supplier1, "supplier", ["/orders/", f"/orders/{order.id}/"]),
        (world.agrovet1, "pickup", ["/orders/", f"/orders/{order.id}/"]),
    ):
        from django.test import Client

        c = signed_in_client(Client(), party, role)
        for path in paths:
            body = c.get(path).content.decode()
            assert statement in body, (role, path)


def test_ac5_every_order_template_has_the_role_line_in_both_languages():
    for template_id, t in catalogue.TEMPLATES.items():
        if t["order"]:
            assert "{role_line}" in t["en"] and "{role_line}" in t["sw"], template_id
