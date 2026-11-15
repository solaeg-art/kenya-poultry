"""Synthetic fixture builders. Every name, organisation and number here is
invented for tests (ADR-003: synthetic data only outside production)."""
import datetime as dt
import itertools
from dataclasses import dataclass, field
from decimal import Decimal

from apps.core import clock, policy
from apps.core.policy import Actor
from apps.farmers import registration
from apps.orders.models import Product
from apps.parties import services as party_services
from apps.parties.models import Account
from apps.sms import inbound
from apps.sms import standin as sms_standin

_seq = itertools.count(1)


def number():
    from tests.conftest import synthetic_number

    return synthetic_number()


def actor_for(party, role):
    account = Account.objects.get(party=party)
    return Actor(account_id=str(account.id), role=role, party_id=str(party.id))


def make_party(komy, kind, roles, *, accept=True, licensed=False, lead_farmer=False):
    n = next(_seq)
    party = party_services.create_party(
        komy, kind=kind, organisation=f"Synthetic {kind.title()} {n}", contact_name=f"Contact {n}",
        phone=number(), roles=roles, is_lead_farmer=lead_farmer,
    )
    party_services.record_check(komy, party, business_registration_ref=f"BR-TEST-{n}",
                                licensed_agrovet_ref=f"LIC-TEST-{n}" if licensed else None)
    if accept:
        for role in roles:
            party_services.accept_terms(actor_for(party, role))
    party.refresh_from_db()
    return party


@dataclass
class World:
    komy: Actor
    agrovet1: object
    agrovet2: object
    group1: object
    group2: object
    supplier1: object
    supplier2: object
    helper: object
    feed: object
    vet_item: object
    farmers: list = field(default_factory=list)

    def helper_actor(self, party=None):
        return actor_for(party or self.helper, "helper")

    def supplier_actor(self, party=None):
        return actor_for(party or self.supplier1, "supplier")

    def pickup_actor(self, party=None):
        return actor_for(party or self.agrovet1, "pickup")


def build_world(komy):
    agrovet1 = make_party(komy, "agrovet", ["pickup"], licensed=True)
    agrovet2 = make_party(komy, "agrovet", ["pickup"], licensed=True)
    group1 = party_services.create_group(komy, name="Synthetic Group 1", area="Area A", pickup_agrovet=agrovet1)
    group2 = party_services.create_group(komy, name="Synthetic Group 2", area="Area B", pickup_agrovet=agrovet2)
    supplier1 = make_party(komy, "supplier", ["supplier"])
    supplier2 = make_party(komy, "supplier", ["supplier"])
    helper = make_party(komy, "helper", ["helper"])
    feed = Product.objects.create(name="Synthetic layers mash", input_type="layers mash", product_class="feed", unit="bags")
    vet_item = Product.objects.create(name="Synthetic vitamin powder (oral)", input_type="vitamin powder",
                                      product_class="non_prescription", unit="sachets")
    return World(komy, agrovet1, agrovet2, group1, group2, supplier1, supplier2, helper, feed, vet_item)


def register_farmer(world, *, group=None, helper=None, segment="layer", flock=200, language="en", phone=None,
                    complete=True, name=None):
    """Register through the helper and, if complete, accept by the farmer's
    own SMS reply (code read from the stand-in's sent messages)."""
    helper_actor = world.helper_actor(helper)
    phone = phone or number()
    outcome = registration.register(
        helper_actor, name=name or f"Synthetic Farmer {next(_seq)}", county="Nakuru", segment=segment,
        flock_size=flock, language=language, phone=phone, group=group or world.group1,
    )
    with policy.system_scope("test"):
        from apps.farmers.models import Farmer

        farmer = Farmer.objects.get(id=outcome.farmer_id)
    if complete:
        accept(farmer, phone)
        farmer.refresh_from_db()
    farmer.test_phone = phone
    return farmer


def deliver_outbox():
    """Run the worker's send step: the stand-in 'network' receives bodies."""
    from apps.sms import outbox

    return outbox.send_due()


def code_sent_to(phone):
    """The code in the latest code-carrying SMS the stand-in received."""
    import re

    deliver_outbox()
    for msg in reversed(sms_standin.messages_to(phone)):
        found = re.search(r"(?<![0-9])([0-9]{6})(?![0-9])", msg.body)
        if found:
            return found.group(1)
    return None


def accept(farmer, phone, message_id=None):
    code = code_sent_to(phone)
    return inbound.handle(message_id or f"MSG-{next(_seq)}", phone, f"{code} ACCEPT")


def sms_to(phone):
    """Bodies the outbox queued for a number (sent or not)."""
    from apps.sms.models import OutboxMessage

    with policy.system_scope("test"):
        return [m.body for m in OutboxMessage.objects.filter(to_number=phone).order_by("created_at")]


def templates_to(phone):
    from apps.sms.models import OutboxMessage

    with policy.system_scope("test"):
        return [m.template_id for m in OutboxMessage.objects.filter(to_number=phone).order_by("created_at")]


def post_price(world, supplier=None, product=None, price="3600.00", delivery="1000.00"):
    from apps.orders import ordering

    return ordering.post_price(world.supplier_actor(supplier), product=product or world.feed,
                               ex_depot_price=price, delivery_cost=delivery)


def open_order(world, *, supplier=None, group=None, product=None, locked="3450.00", minimum=10, delivery_days=10,
               delivery_cost="1000.00", post=True):
    from apps.orders import ordering

    supplier = supplier or world.supplier1
    if post:
        post_price(world, supplier, product)
    order = ordering.create_draft(
        world.supplier_actor(supplier), group=group or world.group1, product=product or world.feed,
        locked_price=Decimal(locked), delivery_cost=Decimal(delivery_cost),
        delivery_date=clock.today_eat() + dt.timedelta(days=delivery_days), minimum_quantity=minimum,
    )
    return ordering.open_order(world.supplier_actor(supplier), order.id)

