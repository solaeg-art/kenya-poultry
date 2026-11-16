"""SLICE-002 TASK-001: suppliers with take-back duties open day-old chick
group orders that close on both minimums. Synthetic data only."""
import datetime as dt

import pytest

from apps.core import clock, policy, switches
from apps.core.models import EventLog, Switch
from apps.orders import delivery, ordering
from apps.orders.models import GroupOrder, Product
from apps.parties import duties
from apps.parties import services as party_services
from apps.sms import catalogue, segments
from apps.sms.models import OutboxMessage
from tests import factories
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

BASE_DUTIES = {
    "supplier": ["Post your true single-buyer ex-depot price and keep your lock until delivery or cancellation."],
    "pickup": ["Receive deliveries for your groups and record each farmer's collection on delivery day."],
}
_versions = iter(range(2, 1000))


def publish(komy, role, with_chick_duty):
    items = list(BASE_DUTIES[role]) + ([duties.CHICK_DUTIES[role]] if with_chick_duty else [])
    return party_services.publish_terms(komy, role=role, version=f"v1.{next(_versions)}",
                                        text=f"Synthetic {role} terms", duties=items)


def accept(party, role):
    party_services.accept_terms(factories.actor_for(party, role))


def chick_world(world, *, supplier_duty=True, agrovet_duty=True):
    """Chick class on, chick terms published and accepted by both parties of
    group 1 (and the other parties of those roles, so they stay active)."""
    switches.set_switch(world.komy, "class:chicks", True)
    publish(world.komy, "supplier", supplier_duty)
    publish(world.komy, "pickup", agrovet_duty)
    for party in (world.supplier1, world.supplier2):
        accept(party, "supplier")
    for party in (world.agrovet1, world.agrovet2):
        accept(party, "pickup")
    return chick_product()


def chick_product():
    product, _ = Product.objects.get_or_create(
        name="Synthetic day-old broiler chicks", defaults={"input_type": "broiler chicks", "product_class": "chicks",
                                                          "unit": "chicks"})
    return product


def open_chick_order(world, product, *, minimum=25, locked="95.00", reference="100.00", supplier=None):
    supplier = supplier or world.supplier1
    factories.post_price(world, supplier=supplier, product=product, price=reference, delivery="500.00")
    return factories.open_order(world, supplier=supplier, product=product, locked=locked, minimum=minimum,
                                delivery_cost="500.00", post=False)


def farmers_in(world, n, language="en"):
    return [factories.register_farmer(world, language=language) for _ in range(n)]


def sent(farmer, template_id):
    with policy.system_scope("test"):
        return list(OutboxMessage.objects.filter(farmer_id=farmer.id, template_id=template_id))


# ------------------------------------------------------------------- AC1


def test_ac1_chick_class_off_then_switched_on_by_komy_event_logged_no_other_switch(world):
    product = chick_product()
    factories.post_price(world, product=product, price="100.00", delivery="500.00")
    draft = ordering.create_draft(world.supplier_actor(), group=world.group1, product=product, locked_price=95,
                                  delivery_cost=500, delivery_date=clock.today_eat() + dt.timedelta(days=10),
                                  minimum_quantity=25)
    assert not switches.class_on("chicks")
    with pytest.raises(ordering.OrderRefused, match="switched off"):
        ordering.open_order(world.supplier_actor(), draft.id)
    assert GroupOrder.objects.filter(product=product).exclude(state=GroupOrder.DRAFT).count() == 0

    with pytest.raises(switches.SwitchRefused):
        switches.set_switch(world.supplier_actor(), "class:chicks", True)
    before = {s.key: s.on for s in Switch.objects.all()}
    switches.set_switch(world.komy, "class:chicks", True)
    after = {s.key: s.on for s in Switch.objects.all()}
    assert {k for k in after if after[k] != before[k]} == {"class:chicks"}
    assert EventLog.objects.filter(action="switch.changed", record_id="class:chicks").exists()

    chick_world(world)
    ordering.open_order(world.supplier_actor(), draft.id)
    draft.refresh_from_db()
    assert draft.state == GroupOrder.OPEN and draft.unit == "chicks"


# ------------------------------------------------------------------- AC2


@pytest.mark.parametrize("supplier_duty,agrovet_duty", [(True, True), (True, False), (False, True), (False, False)])
def test_ac2_chick_order_opens_only_with_both_duties(world, supplier_duty, agrovet_duty):
    product = chick_world(world, supplier_duty=supplier_duty, agrovet_duty=agrovet_duty)
    factories.post_price(world, product=product, price="100.00", delivery="500.00")
    draft = ordering.create_draft(world.supplier_actor(), group=world.group1, product=product, locked_price=95,
                                  delivery_cost=500, delivery_date=clock.today_eat() + dt.timedelta(days=10),
                                  minimum_quantity=25)
    if supplier_duty and agrovet_duty:
        assert ordering.open_order(world.supplier_actor(), draft.id).state == GroupOrder.OPEN
        return
    with pytest.raises(ordering.OrderRefused) as refused:
        ordering.open_order(world.supplier_actor(), draft.id)
    reason = str(refused.value)
    assert ("take-back duty" in reason) == (not supplier_duty)
    assert ("holding duty" in reason) == (not agrovet_duty)
    draft.refresh_from_db()
    assert draft.state == GroupOrder.DRAFT


def test_ac2_agrovet_that_has_not_accepted_current_terms_is_missing_the_duty(world):
    product = chick_world(world)
    publish(world.komy, "pickup", True)  # a newer version, not yet accepted by agrovet1
    factories.post_price(world, product=product, price="100.00", delivery="500.00")
    draft = ordering.create_draft(world.supplier_actor(), group=world.group1, product=product, locked_price=95,
                                  delivery_cost=500, delivery_date=clock.today_eat() + dt.timedelta(days=10),
                                  minimum_quantity=25)
    with pytest.raises(ordering.OrderRefused, match="holding duty"):
        ordering.open_order(world.supplier_actor(), draft.id)


def test_ac2_feed_orders_need_no_chick_duty(world):
    assert factories.open_order(world).state == GroupOrder.OPEN


# ------------------------------------------------------------------- AC3


@pytest.mark.parametrize("farmers,chicks,goes_ahead", [
    (9, 24, False), (9, 25, False), (10, 24, False), (10, 25, True),
])
def test_ac3_chick_order_closes_on_both_minimums_and_tells_every_farmer(world, farmers, chicks, goes_ahead):
    product = chick_world(world)
    order = open_chick_order(world, product, minimum=25)
    people = farmers_in(world, farmers)
    quantities = [chicks // farmers] * farmers
    quantities[0] += chicks - sum(quantities)
    for farmer, q in zip(people, quantities):
        ordering.join(world.helper_actor(), order.id, farmer.id, q)
    clock.set(order.close_at)
    ordering.close_due()
    order.refresh_from_db()
    assert order.snapshot_total_quantity == chicks
    assert order.state == (GroupOrder.GOING_AHEAD if goes_ahead else GroupOrder.DID_NOT_GO_AHEAD)
    template = "order.went_ahead_chicks" if goes_ahead else "order.did_not_go_ahead"
    for farmer in people:
        assert len(sent(farmer, template)) == 1


# ------------------------------------------------------------------- AC4


def test_ac4_chick_sms_notice_and_screens_say_collect_on_delivery_day_in_the_farmers_language(world, client):
    product = chick_world(world)
    order = open_chick_order(world, product, minimum=2)
    english, swahili = farmers_in(world, 1, "en")[0], farmers_in(world, 1, "sw")[0]
    extra = farmers_in(world, 8)
    for farmer in [english, swahili, *extra]:
        ordering.join(world.helper_actor(), order.id, farmer.id, 1)
    screens = [(world.helper, "helper")]  # helpers see open orders only (Q-052)
    check_screens(client, order, screens)
    clock.set(order.close_at)
    ordering.close_due()
    clock.set(clock.start_of_day_eat(order.delivery_date - dt.timedelta(days=2)) + dt.timedelta(hours=9))
    delivery.send_delivery_notices()

    for farmer, lang, words in ((english, "en", "Collect the chicks"), (swahili, "sw", "Chukua vifaranga")):
        for template in ("order.joined_chicks", "order.went_ahead_chicks", "order.delivery_notice_chicks"):
            [msg] = sent(farmer, template)
            assert msg.language == lang
            assert words in msg.body and order.group.pickup_agrovet.organisation in msg.body
            assert catalogue.ROLE_LINE[lang] in msg.body
            assert segments.count(msg.body) <= 3

    for template in ("order.joined_chicks", "order.went_ahead_chicks", "order.delivery_notice_chicks"):
        t = catalogue.TEMPLATES[template]
        assert t["order"] and t["farmer"] and "{role_line}" in t["en"] and "{role_line}" in t["sw"]

    check_screens(client, order, [(world.supplier1, "supplier"), (world.agrovet1, "pickup")])


def check_screens(client, order, parties):
    for party, role in parties:
        c = signed_in_client(client.__class__(), party, role)
        response = c.get(f"/orders/{order.id}/")
        assert response.status_code == 200, role
        page = response.content.decode()
        assert catalogue.CHICK_COLLECTION_NOTE["en"] in page
        assert catalogue.CHICK_COLLECTION_NOTE["sw"] in page
        assert catalogue.ROLE_STATEMENT["en"][:60] in page


def test_ac4_feed_order_screens_have_no_chick_note(world, client):
    order = factories.open_order(world)
    c = signed_in_client(client, world.helper, "helper")
    assert catalogue.CHICK_COLLECTION_NOTE["en"] not in c.get(f"/orders/{order.id}/").content.decode()
