"""TASK-003: a supplier posts its single-buyer price and opens a guarded
order for feed or a non-prescription item. Synthetic data only."""
import datetime as dt
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core import clock, policy, switches
from apps.core.models import EventLog
from apps.orders import delivery, ordering
from apps.orders.models import Deposit, GroupOrder, OrderLine, Product, SupplierProblemTally
from apps.sms import catalogue
from apps.sms.models import OutboxMessage
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def draft(world, locked, supplier=None, group=None, product=None, delivery_days=10):
    return ordering.create_draft(
        world.supplier_actor(supplier), group=group or world.group1, product=product or world.feed,
        locked_price=Decimal(locked), delivery_cost=Decimal("1000.00"),
        delivery_date=clock.today_eat() + dt.timedelta(days=delivery_days), minimum_quantity=10)


def join_farmers(world, order, n, quantity=5):
    farmers = [factories.register_farmer(world, group=order.group) for _ in range(n)]
    lines = [ordering.join(world.helper_actor(), order.id, f.id, quantity) for f in farmers]
    return farmers, lines


# ------------------------------------------------------------------- AC1


def test_ac1_reference_copied_and_frozen_at_open(world):
    order = draft(world, "3400.00", supplier=world.supplier2)
    with pytest.raises(ordering.OrderRefused, match="Post your single-buyer price"):
        ordering.open_order(world.supplier_actor(world.supplier2), order.id)

    factories.post_price(world, price="3600.00", delivery="1500.00")
    order = draft(world, "3400.00")
    order = ordering.open_order(world.supplier_actor(), order.id)
    assert order.state == GroupOrder.OPEN
    assert order.reference_price == Decimal("3600.00")
    assert order.delivery_cost == Decimal("1000.00")       # the order's delivery cost, kept apart from the price
    factories.post_price(world, price="3999.99", delivery="1500.00")
    order.refresh_from_db()
    assert order.reference_price == Decimal("3600.00")


# ------------------------------------------------------------------- AC2


def test_ac2_guardrail_holds_relocks_and_cancels(world):
    factories.post_price(world, price="3600.00")
    s = world.supplier_actor()
    below = ordering.open_order(s, draft(world, "3500.00").id)
    equal = ordering.open_order(s, draft(world, "3600.00").id)
    assert below.state == equal.state == GroupOrder.OPEN

    relocked = ordering.open_order(s, draft(world, "3700.00").id)
    by_supplier = ordering.open_order(s, draft(world, "3650.00").id)
    by_komy = ordering.open_order(s, draft(world, "3800.00").id)
    left = ordering.open_order(s, draft(world, "3601.00").id)
    for order in (relocked, by_supplier, by_komy, left):
        assert order.state == GroupOrder.HELD and order.guardrail_flagged

    farmer = factories.register_farmer(world)
    with pytest.raises(ordering.OrderRefused):                 # no farmer can join a held order
        ordering.join(world.helper_actor(), relocked.id, farmer.id, 1)

    assert ordering.relock(s, relocked.id, "3590.00").state == GroupOrder.OPEN
    relocked.refresh_from_db()
    assert relocked.guardrail_outcome == "relocked"
    assert ordering.cancel_held(s, by_supplier.id).cancelled_by == "supplier"
    assert ordering.cancel_held(world.komy, by_komy.id).cancelled_by == "komy"

    held_day = left.held_at.astimezone(clock.EAT).date()
    clock.set(clock.start_of_day_eat(held_day + dt.timedelta(days=8)) - dt.timedelta(minutes=1))
    assert ordering.auto_cancel_held() == 0                     # the 7th day has not ended
    clock.advance(minutes=6)                                    # one job run after day 7 ends
    assert ordering.auto_cancel_held() == 1
    left.refresh_from_db()
    assert left.state == GroupOrder.CANCELLED and left.cancel_reason == "held_auto_cancelled"

    for order in (by_supplier, by_komy, left):
        assert EventLog.objects.filter(action="order.cancelled", record_id=str(order.id)).exists()
    digest = delivery.weekly_digest(clock.today_eat() - dt.timedelta(days=clock.today_eat().weekday()))
    week_start = clock.today_eat() - dt.timedelta(days=clock.today_eat().weekday() + 7)
    digest_prev = delivery.weekly_digest(week_start)
    cancelled = {c["order"] for c in digest["cancellations"] + digest_prev["cancellations"]}
    assert {str(by_supplier.id), str(by_komy.id), str(left.id)} <= cancelled
    flags = {f["order"]: f["outcome"] for f in digest["guardrail_flags"] + digest_prev["guardrail_flags"]}
    assert flags.get(str(by_komy.id)) == "cancelled" and flags.get(str(left.id)) == "cancelled"


def test_ac2_held_order_never_opens_after_its_reference_moves(world):
    factories.post_price(world, price="3600.00")
    held = ordering.open_order(world.supplier_actor(), draft(world, "3700.00").id)
    factories.post_price(world, price="3800.00")                # a higher posted price later
    held.refresh_from_db()
    assert held.state == GroupOrder.HELD and held.reference_price == Decimal("3600.00")
    with pytest.raises(ordering.OrderRefused):
        ordering.open_order(world.supplier_actor(), held.id)


# ------------------------------------------------------------------- AC3


def test_ac3_lock_withdrawal_cancels_in_one_transaction(world):
    order = factories.open_order(world)
    farmers, lines = join_farmers(world, order, 10)
    for line in lines[:3]:
        delivery.record_deposit(world.supplier_actor(), line.id, "500")
    withdrawal_day = clock.today_eat()
    ordering.withdraw_lock(world.supplier_actor(), order.id)
    order.refresh_from_db()
    assert order.state == GroupOrder.CANCELLED and order.cancel_reason == "lock_withdrawn"
    with policy.system_scope("test"):
        msgs = list(OutboxMessage.objects.filter(template_id="order.cancelled", farmer_id__in=[f.id for f in farmers]))
        due_dates = set(Deposit.objects.filter(line__order=order).values_list("refund_due_on", flat=True))
    assert len(msgs) == 10 and all(catalogue.ROLE_LINE["en"] in m.body for m in msgs)
    assert due_dates == {withdrawal_day + dt.timedelta(days=7)}
    digest = delivery.weekly_digest(withdrawal_day - dt.timedelta(days=withdrawal_day.weekday()))
    assert {"order": str(order.id), "reason": "lock_withdrawn", "by": "supplier"} in digest["cancellations"]


def test_ac3_withdrawal_is_atomic(world, monkeypatch):
    order = factories.open_order(world)
    join_farmers(world, order, 2)
    from apps.sms import outbox

    def boom(*a, **k):
        raise RuntimeError("failure mid-cancellation")

    monkeypatch.setattr(outbox, "queue_to_farmer", boom)
    with pytest.raises(RuntimeError):
        ordering.withdraw_lock(world.supplier_actor(), order.id)
    order.refresh_from_db()
    assert order.state == GroupOrder.OPEN                       # nothing half-done


# ------------------------------------------------------------------- AC4


@pytest.mark.parametrize("name", ["Synthetic oxytetracycline 20%", "Enrofloxacin oral", "Antibiotic premix",
                                  "Prescription-only tonic"])
def test_ac4_prescription_only_products_cannot_be_created(name):
    with pytest.raises(ValidationError):
        Product.objects.create(name=name, input_type="medicine", product_class="non_prescription", unit="bottles")
    with pytest.raises(ValidationError):
        Product(name="Synthetic thing", input_type="x", product_class="prescription_only", unit="x").save()


def test_ac4_chick_and_vaccine_classes_off_and_locked(world):
    chicks = Product.objects.create(name="Synthetic day-old layer chicks", input_type="chicks", product_class="chicks", unit="birds")
    vaccine = Product.objects.create(name="Synthetic Newcastle vaccine pack", input_type="vaccine", product_class="vaccines", unit="packs")
    licensed = factories.make_party(world.komy, "agrovet", ["supplier"], licensed=True)
    for product, supplier in ((chicks, world.supplier1), (vaccine, licensed)):
        factories.post_price(world, supplier=supplier, product=product, price="100")
        order = ordering.create_draft(factories.actor_for(supplier, "supplier"), group=world.group1, product=product,
                                      locked_price=90, delivery_cost=10,
                                      delivery_date=clock.today_eat() + dt.timedelta(days=10), minimum_quantity=1)
        with pytest.raises(ordering.OrderRefused, match="switched off"):
            ordering.open_order(factories.actor_for(supplier, "supplier"), order.id)
    with pytest.raises(switches.SwitchRefused):
        switches.set_switch(world.komy, "class:vaccines", True)


def test_ac4_non_prescription_item_only_from_a_licensed_agrovet(world):
    with pytest.raises(ordering.OrderRefused, match="licensed agrovet"):
        factories.post_price(world, supplier=world.supplier1, product=world.vet_item, price="250")
    licensed = factories.make_party(world.komy, "agrovet", ["supplier"], licensed=True)
    factories.post_price(world, supplier=licensed, product=world.vet_item, price="250")
    order = factories.open_order(world, supplier=licensed, product=world.vet_item, locked="240", post=False)
    assert order.state == GroupOrder.OPEN


def test_ac4_switched_off_pillars_unreachable(world, client):
    for key in ("pillar:market_access", "pillar:consultants", "pillar:community", "pillar:financing", "pillar:sms_tips"):
        assert not switches.is_on(key)
    assert switches.is_on("pillar:group_buying") and switches.class_on("feed") and switches.class_on("non_prescription")
    from tests.test_task001_access import signed_in_client

    c = signed_in_client(client, world.helper, "helper")
    for path in ("/market/", "/listings/", "/academy/", "/community/", "/financing/", "/lender/", "/tips/"):
        assert c.get(path).status_code == 404
    for template_id in catalogue.TEMPLATES:
        assert not template_id.startswith(("tips.", "market.", "academy.", "community.", "financing.", "consent."))
    from apps.sms import grammar

    for text in ("TIPS OFF", "TIPS ON", "POST hello", "YES AB12", "WITHDRAW", "RESUME AB12"):
        assert grammar.parse(text).action == grammar.CLARIFY


# ------------------------------------------------------------------- AC5


def test_ac5_supplier_suspension_at_three_problems_in_six_months(world):
    now = clock.now()
    s3 = factories.make_party(world.komy, "supplier", ["supplier"])
    s2 = factories.make_party(world.komy, "supplier", ["supplier"])
    spread = factories.make_party(world.komy, "supplier", ["supplier"])
    for days_ago in (10, 40, 100):
        ordering.add_problem_to_tally(s3, now - dt.timedelta(days=days_ago))
    for days_ago in (10, 40):
        ordering.add_problem_to_tally(s2, now - dt.timedelta(days=days_ago))
    for days_ago in (10, 100, 200):                              # 200 days is more than 6 months ago
        ordering.add_problem_to_tally(spread, now - dt.timedelta(days=days_ago))
    with pytest.raises(ordering.OrderRefused, match="suspended"):
        factories.open_order(world, supplier=s3)
    assert factories.open_order(world, supplier=s2).state == GroupOrder.OPEN
    assert factories.open_order(world, supplier=spread).state == GroupOrder.OPEN


def test_ac5_tally_survives_the_farmers_deletion(world):
    order = factories.open_order(world)
    farmers, lines = join_farmers(world, order, 1)
    with policy.system_scope("test"):
        GroupOrder.objects.filter(id=order.id).update(state=GroupOrder.DELIVERED)
    delivery.record_problem(world.helper_actor(), lines[0].id, "short", 2)
    before = SupplierProblemTally.objects.filter(supplier=world.supplier1).count()
    with policy.system_scope("test"):
        farmers[0].delete()
        assert not OrderLine.objects.filter(id=lines[0].id).exists()
    assert SupplierProblemTally.objects.filter(supplier=world.supplier1).count() == before == 1


# ------------------------------------------------------------------- AC6


def test_ac6_no_fee_on_any_supplier_or_order_screen(world, client):
    from apps.core.buildchecks import FEE_RE
    from tests.test_task001_access import signed_in_client

    order = factories.open_order(world)
    join_farmers(world, order, 1)
    c = signed_in_client(client, world.supplier1, "supplier")
    for path in ("/", "/prices/", "/orders/", "/orders/new/", f"/orders/{order.id}/", "/problems/"):
        page = c.get(path)
        assert page.status_code == 200, path
        assert not FEE_RE.search(page.content.decode()), path
    for t in catalogue.TEMPLATES.values():
        assert not FEE_RE.search(t["en"] + t["sw"])
