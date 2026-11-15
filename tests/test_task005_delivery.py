"""TASK-005: delivery to the pickup agrovet, collection, problems, refunds
and komy's weekly digest. Synthetic data only."""
import datetime as dt
from decimal import Decimal

import pytest
from django.core import mail

from apps.core import clock, policy
from apps.core.models import WeeklyDigest
from apps.core.policy import Refused
from apps.orders import delivery, ordering
from apps.orders.models import DeliveryProblem, Deposit, GroupOrder
from apps.sms import catalogue
from apps.sms.models import OutboxMessage
from tests import factories
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def going_ahead(world, quantities, delivery_cost="1000.00", minimum=10, group=None, pickup=None):
    order = factories.open_order(world, minimum=minimum, delivery_cost=delivery_cost, group=group)
    farmers = [factories.register_farmer(world, group=order.group) for _ in quantities]
    lines = [ordering.join(world.helper_actor(), order.id, f.id, q) for f, q in zip(farmers, quantities)]
    clock.set(order.close_at)
    ordering.close_due()
    order.refresh_from_db()
    return order, farmers, lines


# ------------------------------------------------------------------- AC1


def test_ac1_delivery_date_required_and_two_full_days_after_close(world, client):
    factories.post_price(world)
    s = world.supplier_actor()
    close_day = (clock.now() + ordering.CLOSE_AFTER).astimezone(clock.EAT).date()
    no_date = ordering.create_draft(s, group=world.group1, product=world.feed, locked_price=3400, delivery_cost=1000,
                                    delivery_date=None, minimum_quantity=10)
    with pytest.raises(ordering.OrderRefused, match="delivery date"):
        ordering.open_order(s, no_date.id)
    one_day = ordering.create_draft(s, group=world.group1, product=world.feed, locked_price=3400, delivery_cost=1000,
                                    delivery_date=close_day + dt.timedelta(days=1), minimum_quantity=10)
    with pytest.raises(ordering.OrderRefused, match="at least 2 full days after the closing date"):
        ordering.open_order(s, one_day.id)
    two_days = ordering.create_draft(s, group=world.group1, product=world.feed, locked_price=3400, delivery_cost=1000,
                                     delivery_date=close_day + dt.timedelta(days=2), minimum_quantity=10)
    assert ordering.open_order(s, two_days.id).state == GroupOrder.OPEN
    # The supplier sees the reason on the screen.
    c = signed_in_client(client, world.supplier1, "supplier")
    response = c.post("/orders/new/", {"group": world.group1.id, "product": world.feed.id, "locked_price": "3400",
                                       "delivery_cost": "1000", "minimum_quantity": "10",
                                       "delivery_date": (close_day + dt.timedelta(days=1)).isoformat()}, follow=True)
    assert "at least 2 full days after the closing date" in response.content.decode()


def test_ac1_shares_by_quantity_and_one_notice_per_farmer(world):
    quantities = [1, 2, 3, 4, 5, 6, 7, 8, 9, 13]
    order, farmers, lines = going_ahead(world, quantities, delivery_cost="1000.00")
    shares = delivery.cost_shares(order)
    assert abs(sum(shares.values()) - Decimal("1000.00")) <= Decimal("1.00")
    for line in lines:
        expected = Decimal("1000.00") * line.quantity / sum(quantities)
        assert abs(shares[line.id] - expected) < Decimal("0.02")
    clock.set(clock.start_of_day_eat(order.delivery_date - dt.timedelta(days=3)) + dt.timedelta(hours=8))
    assert delivery.send_delivery_notices() == 0                # 3 days before: not yet
    clock.set(clock.start_of_day_eat(order.delivery_date - dt.timedelta(days=2)) + dt.timedelta(hours=8))
    assert delivery.send_delivery_notices() == 10
    assert delivery.send_delivery_notices() == 0                # the job runs twice: still one each
    for farmer, line in zip(farmers, lines):
        with policy.system_scope("test"):
            notices = list(OutboxMessage.objects.filter(farmer_id=farmer.id, template_id="order.delivery_notice"))
        assert len(notices) == 1
        assert f"{shares[line.id]:,.2f}" in notices[0].body and catalogue.ROLE_LINE["en"] in notices[0].body


# ------------------------------------------------------------------- AC2


def test_ac2_refunds_tracked_to_day_7(world):
    order = factories.open_order(world)
    farmers = [factories.register_farmer(world) for _ in range(3)]
    lines = [ordering.join(world.helper_actor(), order.id, f.id, 2) for f in farmers]
    deposits = [delivery.record_deposit(world.supplier_actor(), line.id, "400") for line in lines]
    leave_day = clock.today_eat()
    ordering.leave_by_helper(world.helper_actor(), lines[2].id)    # the leaver before close
    with policy.system_scope("test"):
        assert Deposit.objects.get(id=deposits[2].id).refund_due_on == leave_day + dt.timedelta(days=7)
    clock.advance(days=1)
    cancel_day = clock.today_eat()
    ordering.withdraw_lock(world.supplier_actor(), order.id)
    with policy.system_scope("test"):
        assert Deposit.objects.get(id=deposits[0].id).refund_due_on == cancel_day + dt.timedelta(days=7)
    clock.advance(days=5)
    delivery.confirm_refund(world.supplier_actor(), deposits[0].id)        # confirmed on day 5
    with policy.system_scope("test"):
        assert Deposit.objects.get(id=deposits[0].id).refund_confirmed_at is not None
    clock.set(clock.start_of_day_eat(cancel_day + dt.timedelta(days=7)) + dt.timedelta(hours=1))
    created = delivery.refund_day7()
    assert created == 2                                          # unconfirmed at day 7, and the leaver's
    assert delivery.refund_day7() == 0
    with policy.system_scope("test"):
        assert DeliveryProblem.objects.filter(problem_type="refund_overdue").count() == 2
    assert ordering.problems_in_window(world.supplier1) == 2


# ------------------------------------------------------------------- AC3


def test_ac3_agrovet_marks_collection_on_its_own_orders_only(world):
    order, farmers, lines = going_ahead(world, [1] * 10)
    delivery.mark_delivered(world.pickup_actor(), order.id)
    for i, line in enumerate(lines):
        delivery.mark_collection(world.pickup_actor(), line.id, collected=i % 3 != 0)
    rows = policy.line_rows(world.pickup_actor(), order)
    assert sum(r["collection"] == "collected" for r in rows) == 6
    assert sum(r["collection"] == "not_collected" for r in rows) == 4
    with pytest.raises(Refused):
        delivery.mark_collection(world.pickup_actor(world.agrovet2), lines[0].id, collected=True)
    with pytest.raises(Refused):
        policy.order(world.pickup_actor(world.agrovet2), order.id)


# ------------------------------------------------------------------- AC4


def test_ac4_problem_visible_to_its_supplier_and_komy_only(world, client):
    order, farmers, lines = going_ahead(world, [1] * 10)
    delivery.mark_delivered(world.pickup_actor(), order.id)
    c = signed_in_client(client, world.helper, "helper")
    c.post(f"/lines/{lines[0].id}/problem/", {"problem_type": "short", "quantity": "1"})
    problem = policy.problems(world.komy).get()
    assert problem.problem_type == "short" and problem.order_id == order.id
    assert policy.problems(world.supplier_actor()).count() == 1
    assert policy.problems(world.supplier_actor(world.supplier2)).count() == 0
    from django.test import Client

    other = signed_in_client(Client(), world.supplier2, "supplier")
    assert "short" not in other.get("/problems/").content.decode()
    mine = signed_in_client(Client(), world.supplier1, "supplier")
    assert "short" in mine.get("/problems/").content.decode()
    delivery.record_komy_contact(world.komy, problem.id)
    with pytest.raises(ordering.OrderRefused):
        delivery.record_komy_contact(world.komy, problem.id)       # one contact per problem
    problem = policy.problems(world.komy).get()
    assert problem.komy_contact_at == clock.now()


# ------------------------------------------------------------------- AC5


def test_ac5_no_record_holds_funds(world):
    from apps.core import buildchecks

    assert buildchecks.money_path_violations() == []
    for field in Deposit._meta.get_fields():
        assert field.name in {"id", "line", "amount_stated", "stated_at", "refund_due_on", "refund_confirmed_at",
                              "overdue_problem_created", "retain_until"}
    import importlib.util

    for module in ("stripe", "mpesa", "daraja", "africastalking", "twilio"):
        assert importlib.util.find_spec(module) is None


# ------------------------------------------------------------------- AC6


def test_ac6_weekly_digest_lists_every_fixture_event(world):
    s = world.supplier_actor()
    factories.post_price(world, price="3600.00")
    # Opened in the week before, so they close inside the fixture week.
    small = factories.open_order(world, post=False, minimum=5)
    f2 = factories.register_farmer(world)
    ordering.join(world.helper_actor(), small.id, f2.id, 2)
    delivered, farmers, lines = going_ahead(world, [1] * 10)      # closes Monday of the fixture week
    monday = clock.today_eat() - dt.timedelta(days=clock.today_eat().weekday())
    assert small.close_at.astimezone(clock.EAT).date() >= monday
    # Inside the fixture week: a cancellation, a guardrail flag cancelled by
    # komy, a relocked flag, an order that did not go ahead, a problem.
    clock.advance(hours=1)
    cancelled = factories.open_order(world, post=False)
    f1 = factories.register_farmer(world)
    ordering.join(world.helper_actor(), cancelled.id, f1.id, 1)
    ordering.withdraw_lock(s, cancelled.id)
    flagged = ordering.create_draft(s, group=world.group1, product=world.feed, locked_price=3700, delivery_cost=100,
                                    delivery_date=clock.today_eat() + dt.timedelta(days=10), minimum_quantity=1)
    flagged = ordering.open_order(s, flagged.id)
    ordering.cancel_held(world.komy, flagged.id)
    relock = ordering.create_draft(s, group=world.group1, product=world.feed, locked_price=3700, delivery_cost=100,
                                   delivery_date=clock.today_eat() + dt.timedelta(days=12), minimum_quantity=1)
    ordering.open_order(s, relock.id)
    ordering.relock(s, relock.id, "3500")
    ordering.close_due()
    small.refresh_from_db()
    assert small.state == GroupOrder.DID_NOT_GO_AHEAD
    delivery.mark_delivered(world.pickup_actor(), delivered.id)
    delivery.record_problem(world.helper_actor(), lines[0].id, "late")

    digest = delivery.weekly_digest(monday)
    assert {c["order"] for c in digest["cancellations"]} >= {str(cancelled.id), str(flagged.id)}
    assert str(small.id) in digest["did_not_go_ahead"]
    flags = {f["order"]: f["outcome"] for f in digest["guardrail_flags"]}
    assert flags[str(flagged.id)] == "cancelled" and flags[str(relock.id)] == "relocked"
    assert any(p["type"] == "late" and p["order"] == str(delivered.id) for p in digest["supplier_problems"])
    assert digest["active_farmers"] == 12                       # 10 delivered, 1 small, 1 cancelled
    record = delivery.send_weekly_digest(monday)
    assert WeeklyDigest.objects.filter(week_start=monday).count() == 1
    assert any("weekly digest" in m.subject for m in mail.outbox)
    assert f1.name not in str(record.content) and f1.test_phone not in str(record.content)
