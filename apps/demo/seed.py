"""Synthetic demo world for the local demo (config.settings.demo).

Every person, organisation and number here is invented (ADR-003). Numbers
use the +2547991xxxxx range, chosen for the demo. Everything is created
through the same service functions the pages use, with the clock moved back
for the order that has already been delivered.

Result:
- komy, with an authenticator device (code shown on /demo/phones/);
- one helper, two pickup agrovets, a feed supplier and a licensed agrovet
  supplier, all checked and with current terms accepted;
- 12 farmers in group 1 who completed registration by their own SMS reply,
  and one more still waiting for their reply;
- a feed order from two weeks ago that went ahead and was delivered, with
  most lines collected and one short-delivery problem;
- an open order for a non-prescription item with four farmers in it.
"""
import datetime as dt
import re
from decimal import Decimal

from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.core import clock
from apps.core.policy import Actor
from apps.farmers import registration
from apps.orders import delivery, ordering
from apps.orders.models import Product
from apps.parties import services as party_services
from apps.parties.models import Account
from apps.sms import inbound, outbox
from apps.sms import standin

FARMER_NAMES = [
    "Akinyi", "Baraka", "Chebet", "Daudi", "Esther", "Faith", "Gitau", "Halima", "Imani", "Jabali",
    "Kamau", "Lilian", "Mwangi",
]


def number(i):
    return f"+2547991{i:05d}"


KOMY_PHONE = number(0)


class AlreadySeeded(Exception):
    pass


def _actor(party, role):
    account = Account.objects.get(party=party)
    return Actor(account_id=str(account.id), role=role, party_id=str(party.id))


def _party(komy, kind, organisation, contact, phone, roles, licensed=False):
    party = party_services.create_party(komy, kind=kind, organisation=organisation, contact_name=contact,
                                        phone=phone, roles=roles)
    party_services.record_check(komy, party, business_registration_ref=f"BR-DEMO-{phone[-3:]}",
                                licensed_agrovet_ref=f"LIC-DEMO-{phone[-3:]}" if licensed else None)
    for role in roles:
        party_services.accept_terms(_actor(party, role))
    party.refresh_from_db()
    return party


def _reply_with_code(phone, keyword, on_reply=None):
    """The farmer's own reply: read the code the phone received, answer it."""
    outbox.send_due()
    for msg in reversed(standin.messages_to(phone)):
        found = re.search(r"(?<![0-9])([0-9]{6})(?![0-9])", msg.body)
        if found:
            text = f"{found.group(1)} {keyword}"
            inbound.handle(f"DEMO-SEED-{phone}-{clock.now().timestamp()}", phone, text)
            if on_reply:
                on_reply(phone, text)
            return
    raise RuntimeError(f"no code reached {phone}")


def populate(on_reply=None):
    """Create the demo world. `on_reply(number, text)` records each simulated
    phone reply (the demo page shows them). Returns {number: label}."""
    if Account.objects.filter(is_komy=True).exists():
        raise AlreadySeeded("the demo database already has data; run seed_demo --reset")
    labels = {}
    frozen_before = clock._frozen  # restored afterwards (tests freeze the clock)
    today = clock.today_eat()
    start = clock.eat(*(today - dt.timedelta(days=14)).timetuple()[:3], 9, 0)
    clock.set(start)
    try:
        komy_account = Account.objects.create_account(KOMY_PHONE, is_komy=True)
        TOTPDevice.objects.create(user=komy_account, name="komy authenticator (demo)", confirmed=True)
        komy = Actor(account_id=str(komy_account.id), role="komy")
        labels[KOMY_PHONE] = "komy (back office)"

        agrovet1 = _party(komy, "agrovet", "Demo Agrovet Bahati", "Demo Contact Wairimu", number(1), ["pickup"],
                          licensed=True)
        agrovet2 = _party(komy, "agrovet", "Demo Agrovet Njoro", "Demo Contact Otieno", number(2), ["pickup"],
                          licensed=True)
        feed_supplier = _party(komy, "supplier", "Demo Feeds Ltd", "Demo Contact Kiprop", number(3), ["supplier"])
        vet_supplier = _party(komy, "agrovet", "Demo Vet Supplies", "Demo Contact Achieng", number(4), ["supplier"],
                              licensed=True)
        helper = _party(komy, "helper", "Demo Helper", "Demo Helper Njeri", number(5), ["helper"])
        labels.update({
            number(1): "Pickup agrovet: Demo Agrovet Bahati", number(2): "Pickup agrovet: Demo Agrovet Njoro",
            number(3): "Supplier: Demo Feeds Ltd", number(4): "Supplier: Demo Vet Supplies (licensed agrovet)",
            number(5): "Helper: Demo Helper Njeri",
        })
        group1 = party_services.create_group(komy, name="Demo Group Bahati", area="Bahati", pickup_agrovet=agrovet1)
        party_services.create_group(komy, name="Demo Group Njoro", area="Njoro", pickup_agrovet=agrovet2)

        feed = Product.objects.create(name="Layers mash 70 kg (demo)", input_type="layers mash",
                                      product_class="feed", unit="bags")
        vitamins = Product.objects.create(name="Poultry vitamin powder 100 g (demo)", input_type="vitamin powder",
                                          product_class="non_prescription", unit="sachets")
        feed_actor = _actor(feed_supplier, "supplier")
        vet_actor = _actor(vet_supplier, "supplier")
        helper_actor = _actor(helper, "helper")
        pickup_actor = _actor(agrovet1, "pickup")
        ordering.post_price(feed_actor, product=feed, ex_depot_price="3600.00", delivery_cost="1500.00")

        # Twelve farmers register through the helper and accept by SMS.
        farmers = []
        for i, name in enumerate(FARMER_NAMES[:12]):
            phone = number(10 + i)
            language = "sw" if i % 4 == 3 else "en"
            segment = "broiler" if i % 3 == 2 else "layer"
            outcome = registration.register(
                helper_actor, name=f"Demo Farmer {name}", county="Nakuru", segment=segment,
                flock_size=300 if segment == "broiler" else 150 + 25 * i, language=language, phone=phone,
                location="Bahati", group=group1,
            )
            _reply_with_code(phone, "KUBALI" if language == "sw" else "ACCEPT", on_reply)
            farmers.append((outcome.farmer_id, phone))
            labels[phone] = f"Farmer: Demo Farmer {name}" + (" (Swahili)" if language == "sw" else "")
            clock.advance(minutes=20)

        # A feed order two weeks ago: 11 farmers, went ahead, delivered.
        clock.set(start + dt.timedelta(hours=3))
        draft = ordering.create_draft(feed_actor, group=group1, product=feed, locked_price=Decimal("3400.00"),
                                      delivery_cost=Decimal("1500.00"), delivery_date=today - dt.timedelta(days=4),
                                      minimum_quantity=15)
        past = ordering.open_order(feed_actor, draft.id)
        lines = []
        for k, (farmer_id, _phone) in enumerate(farmers[:11]):
            lines.append(ordering.join(helper_actor, past.id, farmer_id, 1 + k % 3))
            clock.advance(minutes=30)
        clock.set(past.close_at)
        ordering.close_due()
        outbox.send_due()
        clock.set(clock.eat(*(today - dt.timedelta(days=6)).timetuple()[:3], 8, 0))
        delivery.send_delivery_notices()
        outbox.send_due()
        clock.set(clock.eat(*(today - dt.timedelta(days=4)).timetuple()[:3], 10, 0))
        delivery.mark_delivered(pickup_actor, past.id)
        for k, line in enumerate(lines):
            if k < 9:
                delivery.mark_collection(pickup_actor, line.id, True)
        clock.advance(hours=8)
        delivery.mark_collection(pickup_actor, lines[9].id, False)
        delivery.record_problem(helper_actor, lines[10].id, "short", quantity=1)
    finally:
        clock.set(frozen_before)

    # Today: an open order for vitamin powder with four farmers so far.
    ordering.post_price(vet_actor, product=vitamins, ex_depot_price="450.00", delivery_cost="300.00")
    draft = ordering.create_draft(vet_actor, group=group1, product=vitamins, locked_price=Decimal("420.00"),
                                  delivery_cost=Decimal("300.00"), delivery_date=today + dt.timedelta(days=10),
                                  minimum_quantity=20)
    current = ordering.open_order(vet_actor, draft.id)
    for k, (farmer_id, _phone) in enumerate(farmers[:4]):
        ordering.join(helper_actor, current.id, farmer_id, 3 + k)

    # One more farmer registered today, still waiting for their own reply.
    phone = number(22)
    registration.register(helper_actor, name=f"Demo Farmer {FARMER_NAMES[12]}", county="Nakuru", segment="layer",
                          flock_size=120, language="en", phone=phone, location="Bahati", group=group1)
    labels[phone] = f"Farmer: Demo Farmer {FARMER_NAMES[12]} (not yet replied)"
    outbox.send_due()
    return labels
