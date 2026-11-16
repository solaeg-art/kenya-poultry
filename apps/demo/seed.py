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



def populate_chicks():
    """Add day-old chick orders to the demo world (SLICE-002), after
    populate(). Returns extra {number: label}.

    - komy switches the chick class on; new supplier and pickup terms carry
      the chick take-back and holding duties, and every party accepts them;
    - Demo Hatchery Ltd posts a chick price;
    - a chick order delivered yesterday, its evening played out: the
      agrovet's 17:00 report left 2 farmers' chicks uncollected, komy called
      one by 18:30 and not the other, the supplier took back one line, so the
      19:00 and 21:00 alerts fired, and a farmer reported 6 dead chicks;
    - a chick order delivered this morning: 6 of 10 farmers collected so
      far, and the end-of-day report is still to be submitted by 18:00.
    """
    from django.conf import settings

    from apps.core import policy, switches
    from apps.farmers.models import CallTask, Farmer
    from apps.orders import evening
    from apps.parties.duties import CHICK_DUTIES
    from apps.parties.models import Group, Party, TermsVersion

    labels = {number(6): "Supplier: Demo Hatchery Ltd (day-old chicks)",
              settings.KOMY_ALERT_PHONE: "komy alerts (SMS; email goes to the demo mail folder)"}
    frozen_before = clock._frozen
    real_now = clock.now()
    today = clock.today_eat()
    komy = Actor(account_id=str(Account.objects.get(is_komy=True).id), role="komy")

    def at(order, hour, minute=0):
        return clock.start_of_day_eat(order.delivery_date) + dt.timedelta(hours=hour, minutes=minute)

    try:
        clock.set(clock.eat(*(today - dt.timedelta(days=12)).timetuple()[:3], 8, 0))
        switches.set_switch(komy, "class:chicks", True)
        for role, duty in CHICK_DUTIES.items():
            current = TermsVersion.objects.get(role=role, current=True)
            party_services.publish_terms(komy, role=role, version="v1.1", duties=[*current.duties, duty],
                                         text=f"{current.text} Version 1.1 adds the day-old chick duty.")
        for party in Party.objects.filter(kind__in=["supplier", "agrovet"]):
            for assignment in party.roles.filter(role__in=["supplier", "pickup"]):
                party_services.accept_terms(_actor(party, assignment.role))
        hatchery = _party(komy, "supplier", "Demo Hatchery Ltd", "Demo Contact Wanjiku", number(6), ["supplier"])
        group1 = Group.objects.get(name="Demo Group Bahati")
        chicks = Product.objects.create(name="Day-old broiler chicks (demo)", input_type="broiler chicks",
                                        product_class="chicks", unit="chicks")
        hatch = _actor(hatchery, "supplier")
        pickup = _actor(group1.pickup_agrovet, "pickup")
        helper = _actor(Party.objects.get(kind="helper"), "helper")
        ordering.post_price(hatch, product=chicks, ex_depot_price="110.00", delivery_cost="1200.00")
        with policy.system_scope("demo.seed"):
            farmers = [f.id for f in Farmer.objects.order_by("created_at") if f.is_registered][:10]

        def chick_order(delivery_date):
            clock.set(clock.start_of_day_eat(delivery_date - dt.timedelta(days=10)) + dt.timedelta(hours=9))
            draft = ordering.create_draft(hatch, group=group1, product=chicks, locked_price=Decimal("100.00"),
                                          delivery_cost=Decimal("1200.00"), delivery_date=delivery_date,
                                          minimum_quantity=400)
            order = ordering.open_order(hatch, draft.id)
            joined = []
            for farmer_id in farmers:
                joined.append(ordering.join(helper, order.id, farmer_id, 50))
                clock.advance(minutes=15)
            clock.set(order.close_at)
            ordering.close_due()
            outbox.send_due()
            clock.set(clock.start_of_day_eat(delivery_date - dt.timedelta(days=2)) + dt.timedelta(hours=8))
            delivery.send_delivery_notices()
            outbox.send_due()
            return order, joined

        # Yesterday's chick order, its evening played out.
        past, lines = chick_order(today - dt.timedelta(days=1))
        clock.set(at(past, 7, 30))
        delivery.mark_delivered(pickup, past.id)
        for k, line in enumerate(lines[:6]):
            clock.set(at(past, 9 + k))
            delivery.mark_collection(pickup, line.id, True)
        clock.set(at(past, 17, 0))
        evening.submit_report(pickup, past.id, {str(line.id): k < 8 for k, line in enumerate(lines)})
        outbox.send_due()
        with policy.system_scope("demo.seed"):
            tasks = {t.line_id: t for t in CallTask.objects.filter(line__order=past)}
        clock.set(at(past, 18, 30))
        evening.record_call_outcome(komy, tasks[lines[8].id].id, CallTask.OUTCOME_REACHED,
                                    note="Synthetic note: farmer asked the supplier to keep the chicks.")
        for hour in (18, 19):
            clock.set(at(past, hour, 1))
            evening.run_checks()
        clock.set(at(past, 20, 0))
        delivery.record_problem(helper, lines[0].id, "dead_chicks", quantity=6)
        clock.set(at(past, 20, 30))
        evening.confirm_take_back(hatch, lines[8].id)
        clock.set(at(past, 21, 1))
        evening.run_checks()
        outbox.send_due()

        # Today's chick order: delivered this morning, report still due.
        current, lines = chick_order(today)
        clock.set(min(at(current, 7, 30), real_now))
        delivery.mark_delivered(pickup, current.id)
        for line in lines[:6]:
            delivery.mark_collection(pickup, line.id, True)
        outbox.send_due()
    finally:
        clock.set(frozen_before)
    return labels
