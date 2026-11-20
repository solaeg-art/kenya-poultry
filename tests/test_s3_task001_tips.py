"""SLICE-003 TASK-001: komy writes, approves and orders tips in English and
Swahili (Q-093, Q-098). Made-up data only."""
import pytest

from apps.academy import services as academy
from apps.academy.models import AcademyContent
from apps.core import policy
from apps.core.models import AccessLog, EventLog
from apps.sms import catalogue, segments
from tests.test_task001_access import signed_in_client
from tests.test_task007_rights import komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

EN_STOP, SW_STOP = catalogue.TIP_STOP_LINE["en"], catalogue.TIP_STOP_LINE["sw"]
VALID_EN = f"Give chicks clean water before feed on the first day. {EN_STOP}"
VALID_SW = f"Wape vifaranga maji safi kabla ya chakula siku ya kwanza. {SW_STOP}"


def tip(komy, title="Water first", en=VALID_EN, sw=VALID_SW):
    return academy.create_tip(komy, title=title, text_en=en, text_sw=sw)


def approved(komy, **kw):
    t = tip(komy, **kw)
    return academy.approve_tip(komy, t.id, rule_confirmed=True)


# ------------------------------------------------------------------- AC1


def test_ac1_approval_refused_for_each_broken_form_rule_and_given_to_a_valid_tip(komy):
    long_sw = SW_STOP
    while segments.count(long_sw) < 4:
        long_sw = "Safisha banda kila wiki na uweke matandiko makavu. " + long_sw
    assert segments.count(long_sw) == 4
    cases = [
        (tip(komy, title="No Swahili", sw=""), "The Swahili text is missing."),
        (tip(komy, title="English without stop line", en="Give chicks clean water first."),
         f"The English text must end with: {EN_STOP}"),
        (tip(komy, title="Swahili without stop line", sw="Wape vifaranga maji safi kwanza."),
         f"The Swahili text must end with: {SW_STOP}"),
        (tip(komy, title="Swahili too long", sw=long_sw), "The Swahili text needs 4 SMS segments; the limit is 3."),
    ]
    for t, reason in cases:
        with pytest.raises(academy.TipRefused) as refused:
            academy.approve_tip(komy, t.id, rule_confirmed=True)
        assert reason in str(refused.value)
        t.refresh_from_db()
        assert not t.approved
    good = academy.approve_tip(komy, tip(komy).id, rule_confirmed=True)
    assert good.approved and segments.count(good.text_en) <= 3 and segments.count(good.text_sw) <= 3


# ------------------------------------------------------------------- AC2


def test_ac2_approval_logged_and_any_text_edit_clears_it_until_re_approved(komy):
    t = approved(komy)
    event = EventLog.objects.get(action="tip.approved", record_id=str(t.id))
    assert event.actor_id == komy.account_id and event.at == t.approved_at
    assert t.approved_by_account_id == komy.account_id
    academy.set_order(komy, [t.id])
    t.refresh_from_db()
    assert academy.sendable(t)

    academy.edit_tip(komy, t.id, text_en=f"Give chicks clean, cool water before feed. {EN_STOP}")
    t.refresh_from_db()
    assert not t.approved and not academy.sendable(t)
    assert EventLog.objects.filter(action="tip.approval_cleared", record_id=str(t.id)).count() == 1
    academy.edit_tip(komy, t.id, title="Renamed")  # a title change alone keeps no approval to clear
    assert EventLog.objects.filter(action="tip.approval_cleared", record_id=str(t.id)).count() == 1
    academy.approve_tip(komy, t.id, rule_confirmed=True)
    t.refresh_from_db()
    assert academy.sendable(t)


# ------------------------------------------------------------------- AC3


def test_ac3_send_order_set_and_swapped_and_an_unapproved_tip_is_not_sendable(komy):
    a, b, c = (approved(komy, title=name) for name in ("A", "B", "C"))
    u = tip(komy, title="Unapproved")
    academy.set_order(komy, [a.id, b.id, c.id])
    assert [(t.title, t.position) for t, _ in academy.ordered_tips()] == [("A", 1), ("B", 2), ("C", 3)]
    academy.set_order(komy, [b.id, a.id, c.id])
    assert [t.title for t, _ in academy.ordered_tips()] == ["B", "A", "C"]
    academy.set_order(komy, [b.id, a.id, c.id, u.id])
    assert [(t.title, ok) for t, ok in academy.ordered_tips()] == [("B", True), ("A", True), ("C", True),
                                                                   ("Unapproved", False)]
    assert EventLog.objects.filter(action="tip.order_set").count() == 3
    with pytest.raises(academy.TipRefused):
        academy.set_order(komy, [a.id, a.id])


# ------------------------------------------------------------------- AC4


def test_ac4_other_roles_are_refused_every_tip_action_and_each_refusal_is_logged(world, client):
    t = tip(world.komy)
    before = AccessLog.objects.filter(outcome="refused").count()
    for actor in (world.helper_actor(), world.supplier_actor(), world.pickup_actor()):
        for attempt in (
            lambda: academy.create_tip(actor, title="x", text_en=VALID_EN, text_sw=VALID_SW),
            lambda: academy.edit_tip(actor, t.id, text_en="changed"),
            lambda: academy.approve_tip(actor, t.id, rule_confirmed=True),
            lambda: academy.set_order(actor, [t.id]),
        ):
            with pytest.raises(policy.Refused):
                attempt()
    assert AccessLog.objects.filter(outcome="refused").count() == before + 12
    assert AccessLog.objects.filter(outcome="refused", action__startswith="tip.").count() == 12
    t.refresh_from_db()
    assert t.text_en == VALID_EN and not t.approved and t.position is None
    assert AcademyContent.objects.count() == 1
    for party, role in ((world.helper, "helper"), (world.supplier1, "supplier"), (world.agrovet1, "pickup")):
        c = signed_in_client(client.__class__(), party, role)
        assert c.get("/komy/tips/").status_code in (302, 403)
        assert c.post(f"/komy/tips/{t.id}/", {"action": "approve", "rule": "yes"}).status_code in (302, 403)
    t.refresh_from_db()
    assert not t.approved


# ------------------------------------------------------------------- AC5


def test_ac5_approval_shows_the_content_rule_and_needs_komys_confirmation(world, client):
    assert academy.CONTENT_RULE == ("General husbandry only: no medicine, vaccine product, dose or diagnosis, and "
                                    "health problems are referred to a registered vet or para-professional.")
    t = tip(world.komy)
    with pytest.raises(academy.TipRefused, match="Confirm that the content rule"):
        academy.approve_tip(world.komy, t.id, rule_confirmed=False)
    k = komy_client(client, world)
    page = k.get(f"/komy/tips/{t.id}/").content.decode().replace("&#x27;", "'")
    assert academy.CONTENT_RULE in page and 'type="checkbox"' in page
    k.post(f"/komy/tips/{t.id}/", {"action": "approve"})
    t.refresh_from_db()
    assert not t.approved
    k.post(f"/komy/tips/{t.id}/", {"action": "approve", "rule": "yes"})
    t.refresh_from_db()
    assert t.approved


def test_komy_tips_page_creates_and_orders_tips(world, client):
    k = komy_client(client, world)
    assert "SMS learning tips" in k.get("/komy/").content.decode()
    k.post("/komy/tips/", {"title": "Dry litter", "text_en": f"Keep litter dry. {EN_STOP}",
                           "text_sw": f"Weka matandiko makavu. {SW_STOP}"})
    [t] = AcademyContent.objects.all()
    k.post(f"/komy/tips/{t.id}/", {"action": "approve", "rule": "yes"})
    k.post("/komy/tips/", {"action": "order", "order": str(t.id)[:8].upper()})
    t.refresh_from_db()
    assert t.approved and t.position == 1
    assert "sendable" in k.get("/komy/tips/").content.decode()
