"""TASK-001: groups, checked parties who accept terms, and work only within
their scope. Synthetic data only."""
import datetime as dt
import re

import pytest
from django.core import mail
from django.db import IntegrityError, transaction

from apps.core import clock, policy
from apps.core.models import AccessLog, Alert, EventLog
from apps.core.policy import Refused
from apps.farmers import groups as farmer_groups
from apps.orders import ordering
from apps.orders.models import GroupOrder
from apps.parties import services as party_services
from apps.parties.models import Account
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def signed_in_client(client, party, role, settings=None):
    """Sign in a party through the real phone-code flow."""
    from apps.sms import standin

    account = Account.objects.get(party=party)
    client.post("/signin/", {"phone": account.phone})
    factories.deliver_outbox()
    code = __import__("re").search(r"(\d{6})", standin.last_to(account.phone).body).group(1)
    response = client.post("/signin/code/", {"code": code, "role": role})
    assert response.status_code == 302, response.content
    return client


# ------------------------------------------------------------------- AC1


def test_ac1_group_with_one_pickup_and_one_group_rule(world):
    f1 = factories.register_farmer(world, group=None)
    farmer_groups.assign(world.komy, f1.id, world.group1)
    with pytest.raises(farmer_groups.GroupRefused):
        farmer_groups.assign(world.komy, f1.id, world.group2)
    f1.refresh_from_db()
    assert f1.group_id == world.group1.id
    assert world.group1.pickup_agrovet_id == world.agrovet1.id


def test_ac1_helper_sees_only_the_farmers_groups_open_orders(world):
    f1 = factories.register_farmer(world, group=world.group1)
    factories.register_farmer(world, group=world.group2)
    g1_order = factories.open_order(world, group=world.group1)
    factories.open_order(world, group=world.group2, supplier=world.supplier2)
    visible = list(policy.orders(world.helper_actor(), for_farmer_id=f1.id))
    assert [o.id for o in visible] == [g1_order.id]


def test_ac1_order_needs_exactly_one_group(world):
    factories.post_price(world)
    with pytest.raises(IntegrityError), transaction.atomic():
        GroupOrder.objects.create(supplier=world.supplier1, group=None, product=world.feed, unit="bags",
                                  locked_price=1, delivery_cost=1, minimum_quantity=1, retain_until=dt.date(2030, 1, 1))


# ------------------------------------------------------------------- AC2


@pytest.fixture
def scope_world(world):
    """Two groups, farmers who chose and did not choose the helper, orders
    of two suppliers, and an agrovet holding helper and pickup roles."""
    chosen = factories.register_farmer(world, group=world.group1)
    other_helper = factories.make_party(world.komy, "helper", ["helper"])
    not_chosen = factories.register_farmer(world, group=world.group2, helper=other_helper)
    dual = factories.make_party(world.komy, "agrovet", ["helper", "pickup"], licensed=True)
    dual_group = party_services.create_group(world.komy, name="Synthetic Group 3", area="Area C", pickup_agrovet=dual)
    dual_farmer = factories.register_farmer(world, group=dual_group, helper=dual)
    o1 = factories.open_order(world, group=world.group1, supplier=world.supplier1)
    o2 = factories.open_order(world, group=world.group2, supplier=world.supplier2)
    o3 = factories.open_order(world, group=dual_group, supplier=world.supplier1)
    l1 = ordering.join(world.helper_actor(), o1.id, chosen.id, 5)
    l2 = ordering.join(world.helper_actor(other_helper), o2.id, not_chosen.id, 7)
    l3 = ordering.join(factories.actor_for(dual, "helper"), o3.id, dual_farmer.id, 3)
    return dict(world=world, chosen=chosen, not_chosen=not_chosen, dual=dual, dual_farmer=dual_farmer,
                o1=o1, o2=o2, o3=o3, l1=l1, l2=l2, l3=l3, other_helper=other_helper)


def _shows_number(html, value):
    """True if `value` appears in the page as a number of its own.

    A match inside a longer run of letters and digits (a UUID in a link or
    form action, a CSRF token) is not the value shown, so it is skipped:
    "orders/d4e200d8-.../" does not show 200; ">200<", "200 birds" or
    "value=\"200\"" do."""
    return re.search(rf"(?<![0-9A-Za-z]){re.escape(str(value))}(?![0-9A-Za-z])", html) is not None


def _refusals():
    return AccessLog.objects.filter(outcome="refused").count()


def test_ac2_helper_scope(scope_world, client):
    s = scope_world
    c = signed_in_client(client, s["world"].helper, "helper")
    page = c.get(f"/farmers/{s['chosen'].id}/")
    assert page.status_code == 200
    body = page.content.decode()
    assert s["chosen"].name in body and "flock_size" not in body and not _shows_number(body, s["chosen"].flock_size)
    before = _refusals()
    assert c.get(f"/farmers/{s['not_chosen'].id}/").status_code == 403      # id changed in the link
    assert c.get(f"/orders/{s['o2'].id}/").status_code == 403
    assert c.post(f"/lines/{s['l2'].id}/leave/").status_code == 403          # change refused
    assert c.post(f"/orders/{s['o1'].id}/join/", {"farmer": s["not_chosen"].id, "quantity": 2}).status_code == 403
    assert _refusals() == before + 4


def test_ac2_supplier_scope(scope_world, client):
    s = scope_world
    c = signed_in_client(client, s["world"].supplier1, "supplier")
    page = c.get(f"/orders/{s['o1'].id}/").content.decode()
    assert s["chosen"].name in page and not _shows_number(page, s["chosen"].flock_size)
    assert s["not_chosen"].name not in page
    before = _refusals()
    assert c.get(f"/orders/{s['o2'].id}/").status_code == 403     # another supplier's order
    assert c.get(f"/farmers/{s['not_chosen'].id}/").status_code == 403
    assert c.post(f"/lines/{s['l2'].id}/deposit/", {"amount": "100"}).status_code == 403
    assert _refusals() == before + 3
    card = policy.farmer_card(s["world"].supplier_actor(), s["chosen"].id)
    assert set(card) == {"id", "name", "phone"}


def test_ac2_pickup_agrovet_scope(scope_world, client):
    s = scope_world
    c = signed_in_client(client, s["world"].agrovet1, "pickup")
    assert c.get(f"/orders/{s['o1'].id}/").status_code == 200
    before = _refusals()
    assert c.get(f"/orders/{s['o2'].id}/").status_code == 403
    assert c.get(f"/farmers/{s['not_chosen'].id}/").status_code == 403
    assert c.post(f"/lines/{s['l2'].id}/collection/", {"collected": "yes"}).status_code == 403
    assert _refusals() == before + 3
    assert set(policy.farmer_card(s["world"].pickup_actor(), s["chosen"].id)) == {"id", "name", "phone"}


def test_ac2_agrovet_with_helper_and_pickup_roles_gets_no_combined_view(scope_world, client):
    s = scope_world
    helper_session = signed_in_client(client, s["dual"], "helper")
    # As helper: sees the farmer who chose it, cannot use pickup actions.
    assert helper_session.get(f"/farmers/{s['dual_farmer'].id}/").status_code == 200
    assert helper_session.post(f"/orders/{s['o3'].id}/delivered/").status_code == 403
    # As pickup (new session): sees its pickup orders but cannot act for farmers.
    from django.test import Client

    pickup_session = signed_in_client(Client(), s["dual"], "pickup")
    assert pickup_session.get(f"/orders/{s['o3'].id}/").status_code == 200
    assert pickup_session.post(f"/orders/{s['o3'].id}/join/", {"farmer": s["dual_farmer"].id, "quantity": 1}).status_code == 403
    card = policy.farmer_card(factories.actor_for(s["dual"], "pickup"), s["dual_farmer"].id)
    assert "flock_size" not in card and "group" not in card


def test_ac2_zero_flock_size_fields_for_party_roles(scope_world):
    s = scope_world
    for party, role in [(s["world"].helper, "helper"), (s["world"].supplier1, "supplier"), (s["world"].agrovet1, "pickup"),
                        (s["dual"], "helper"), (s["dual"], "pickup")]:
        actor = factories.actor_for(party, role)
        for card in policy.farmer_cards(actor):
            assert "flock_size" not in card and "segment" not in card


def test_ac2_refusals_written_to_access_log_with_actor_id_only(scope_world):
    s = scope_world
    actor = s["world"].helper_actor()
    with pytest.raises(Refused):
        policy.farmer_card(actor, s["not_chosen"].id)
    entry = AccessLog.objects.filter(outcome="refused").latest("at")
    assert entry.actor_id == actor.account_id and entry.record_id == str(s["not_chosen"].id)


# ------------------------------------------------------------------- AC3


def test_ac3_burst_alert_on_sixth_refusal_within_minutes(scope_world):
    s = scope_world
    actor = s["world"].helper_actor()
    start = clock.now()
    for i in range(6):
        clock.set(start + dt.timedelta(minutes=2 * i))  # 6 refusals in 10 minutes
        with pytest.raises(Refused):
            policy.farmer_card(actor, s["not_chosen"].id)
        if i < 5:
            assert not Alert.objects.filter(kind="refused_access_burst").exists()
    alert = Alert.objects.get(kind="refused_access_burst")
    assert (alert.at - clock.now()).total_seconds() <= 300
    assert any("refused_access_burst" in m.subject for m in mail.outbox)
    assert actor.account_id in alert.message and s["not_chosen"].name not in alert.message


def test_ac3_daily_list_for_data_owner(scope_world):
    from apps.core import jobs

    s = scope_world
    with pytest.raises(Refused):
        policy.farmer_card(s["world"].helper_actor(), s["not_chosen"].id)
    result = jobs.refusals_daily()
    assert result["refusals"] >= 1
    daily = [m for m in mail.outbox if "refused-attempt list" in m.subject][-1]
    assert s["world"].helper_actor().account_id in daily.body


# ------------------------------------------------------------------- AC5


def test_ac5_party_session_idle_and_absolute_limits(world, client):
    c = signed_in_client(client, world.helper, "helper")
    assert c.get("/farmers/").status_code == 200
    clock.advance(hours=11, minutes=59)
    assert c.get("/farmers/").status_code == 200                     # active, not idle
    clock.advance(hours=12, minutes=1)
    assert c.get("/farmers/").status_code == 302                     # 12 h idle: signed out

    c = signed_in_client(client, world.helper, "helper")
    for _ in range(28):                                              # keep active every 12 h - 1 min
        clock.advance(hours=11, minutes=59)
        if c.get("/farmers/").status_code != 200:
            break
    # 28 x 11:59 = 13 days 23:32; one more step crosses 14 days absolute.
    clock.advance(minutes=29)
    assert c.get("/farmers/").status_code == 302


def test_ac5_revocation_ends_every_session_at_once(world, client):
    from django.test import Client

    c1 = signed_in_client(client, world.helper, "helper")
    c2 = signed_in_client(Client(), world.helper, "helper")
    clock.advance(seconds=1)
    party_services.revoke_sessions(world.komy, world.helper)
    assert c1.get("/farmers/").status_code == 302
    assert c2.get("/farmers/").status_code == 302


def test_ac5_back_office_needs_second_factor_and_ends_at_12_hours(komy, client):
    from django_otp.oath import totp
    from django_otp.plugins.otp_totp.models import TOTPDevice

    account = Account.objects.get(id=komy.account_id)
    device = TOTPDevice.objects.create(user=account, name="komy phone", confirmed=True)
    from apps.sms import standin

    client.post("/signin/", {"phone": account.phone})
    factories.deliver_outbox()
    code = __import__("re").search(r"(\d{6})", standin.last_to(account.phone).body).group(1)
    client.post("/signin/code/", {"code": code, "role": "komy"})
    assert client.get("/komy/").status_code == 302                    # no second factor yet
    assert client.get("/komy/").url == "/komy/otp/"
    client.post("/komy/otp/", {"token": "000000"})
    assert client.get("/komy/").status_code == 302
    device.refresh_from_db()
    device.throttle_reset()  # the wrong code above started the device's throttle
    token = totp(device.bin_key, step=device.step, t0=device.t0, digits=device.digits, drift=device.drift)
    client.post("/komy/otp/", {"token": f"{token:06d}"})
    assert client.get("/komy/").status_code == 200
    clock.advance(hours=11, minutes=59)
    assert client.get("/komy/").status_code == 200
    clock.advance(minutes=1)
    assert client.get("/komy/").status_code == 302


# ------------------------------------------------------------------- AC6


def test_ac6_no_action_before_accepted_terms(world):
    supplier = factories.make_party(world.komy, "supplier", ["supplier"], accept=False)
    helper = factories.make_party(world.komy, "helper", ["helper"], accept=False)
    agrovet = factories.make_party(world.komy, "agrovet", ["pickup"], accept=False)
    s_actor = factories.actor_for(supplier, "supplier")
    with pytest.raises(Refused):
        ordering.post_price(s_actor, product=world.feed, ex_depot_price="10", delivery_cost="1")
    with pytest.raises(Refused):
        ordering.create_draft(s_actor, group=world.group1, product=world.feed, locked_price=1, delivery_cost=1,
                              delivery_date=clock.today_eat(), minimum_quantity=1)
    farmer = factories.register_farmer(world)
    from apps.farmers.models import HelperChoice

    with policy.system_scope("test"):
        HelperChoice.objects.create(farmer=farmer, helper=helper, retain_until=dt.date(2030, 1, 1))
    order = factories.open_order(world)
    with pytest.raises(Refused):
        ordering.join(factories.actor_for(helper, "helper"), order.id, farmer.id, 1)
    from apps.orders import delivery

    with pytest.raises(Refused):
        delivery.mark_delivered(factories.actor_for(agrovet, "pickup"), order.id)


def test_ac6_acceptance_record_and_new_version_needs_new_acceptance(world):
    helper = world.helper
    acc = helper.acceptances.get()
    assert acc.terms_version.version == "v1.0" and acc.duties and acc.accepted_at
    farmer = factories.register_farmer(world, complete=True)
    order = factories.open_order(world)
    party_services.publish_terms(world.komy, role="helper", version="v2.0", text="Synthetic terms v2",
                                 duties=["Duty A", "Duty B (reporting within 24 hours)"])
    with pytest.raises(Refused):
        ordering.join(world.helper_actor(), order.id, farmer.id, 1)
    party_services.accept_terms(world.helper_actor())
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 1)
    assert line.id
    versions = sorted(a.terms_version.version for a in helper.acceptances.all())
    assert versions == ["v1.0", "v2.0"]
    assert EventLog.objects.filter(action="terms.accepted").count() >= 2
