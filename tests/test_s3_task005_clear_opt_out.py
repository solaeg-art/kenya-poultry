"""SLICE-003 TASK-005: komy clears an opt-out mark when the farmer asks
(Q-094). Made-up data; times are East Africa Time."""
import datetime as dt

import pytest

from apps.core import clock, policy
from apps.core.models import AccessLog, EventLog
from apps.farmers import membership, registration
from apps.farmers.models import CallTask, Farmer, MembershipPeriod, OptOut, Phone
from apps.sms import inbound
from tests import factories
from tests.test_task007_rights import komy_client
from tests.tips import at, make_tips, received_titles, run_and_send, tips_on

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

TUE = dt.date(2027, 1, 12)


@pytest.fixture(autouse=True)
def notice_with_tips(komy):
    registration.publish_notice_version(komy, version="v1.1", mentions_tips=True)


def opted_out(world):
    farmer = factories.register_farmer(world)
    assert inbound.handle(f"STOP-{farmer.id}", farmer.test_phone, "STOP") == "opted_out"
    return farmer


def marks(farmer):
    with policy.system_scope("test"):
        return list(OptOut.objects.filter(phone__farmer=farmer).order_by("at", "id"))


def opt_out_task(farmer):
    with policy.system_scope("test"):
        return CallTask.objects.filter(farmer=farmer, reason=CallTask.REASON_OPT_OUT).latest("created_at")


# ------------------------------------------------------------------- AC1


def test_ac1_komy_clears_by_call_and_in_person_logs_each_and_both_get_the_next_tip(world):
    make_tips(world.komy, 1)
    by_call, in_person = opted_out(world), opted_out(world)
    tips_on(world.komy)
    clock.set(at(dt.date(2027, 1, 11), 15, 0))
    membership.clear_opt_out(world.komy, by_call.id, membership.ROUTE_KOMY_CALL, opt_out_task(by_call).id)
    membership.clear_opt_out(world.komy, in_person.id, membership.ROUTE_IN_PERSON)
    for farmer, route in ((by_call, "komy_call"), (in_person, "in_person")):
        [mark] = marks(farmer)
        assert mark.cleared_at == clock.now() and mark.cleared_route == route
        event = EventLog.objects.get(action="optout.cleared", record_id=str(mark.id))
        assert event.actor_id == world.komy.account_id and event.detail["route"] == route
        assert event.at == clock.now()
    assert marks(by_call)[0].cleared_call_task_id == opt_out_task(by_call).id
    run_and_send(at(TUE, 10, 0))
    assert received_titles(by_call) == ["Tip 1"] and received_titles(in_person) == ["Tip 1"]


def test_komy_farmer_page_clears_a_mark(world, client):
    farmer = opted_out(world)
    k = komy_client(client, world)
    page = k.get(f"/komy/farmers/{farmer.id}/").content.decode()
    assert "Clear opt-out mark" in page and "Opt-out marks" in page
    k.post(f"/komy/farmers/{farmer.id}/", {"action": "clear_opt_out", "route": "in_person", "call_task": ""})
    assert marks(farmer)[0].cleared_at is not None
    assert "Clear opt-out mark" not in k.get(f"/komy/farmers/{farmer.id}/").content.decode()


# ------------------------------------------------------------------- AC2


def test_ac2_route_required_other_roles_refused_and_no_sms_clears_a_mark(world):
    farmer = opted_out(world)
    with pytest.raises(membership.ClearRefused, match="how the farmer asked"):
        membership.clear_opt_out(world.komy, farmer.id, "")
    with pytest.raises(membership.ClearRefused, match="opt-out call task"):
        membership.clear_opt_out(world.komy, farmer.id, membership.ROUTE_KOMY_CALL, None)
    before = AccessLog.objects.filter(outcome="refused", action="optout.clear").count()
    for actor in (world.helper_actor(), world.supplier_actor(), world.pickup_actor()):
        with pytest.raises(policy.Refused):
            membership.clear_opt_out(actor, farmer.id, membership.ROUTE_IN_PERSON)
    assert AccessLog.objects.filter(outcome="refused", action="optout.clear").count() == before + 3
    for k, text in enumerate(("TIPS ON", "HELP", "123456 ACCEPT")):
        inbound.handle(f"R{k}", farmer.test_phone, text)
    assert [m.cleared_at for m in marks(farmer)] == [None]


# ------------------------------------------------------------------- AC3


def test_ac3_clearing_changes_nothing_but_the_mark_and_a_later_stop_sets_a_new_one(world):
    farmer = opted_out(world)
    inbound.handle("O1", farmer.test_phone, "TIPS OFF")

    def snapshot():
        with policy.system_scope("test"):
            return (Farmer.objects.filter(id=farmer.id).values().get(),
                    list(MembershipPeriod.objects.filter(farmer=farmer).values()),
                    Phone.objects.filter(farmer=farmer).values().get(),
                    CallTask.objects.filter(farmer=farmer).count())

    before = snapshot()
    membership.clear_opt_out(world.komy, farmer.id, membership.ROUTE_IN_PERSON)
    assert snapshot() == before
    with policy.system_scope("test"):
        assert Farmer.objects.get(id=farmer.id).tips_on is False
    [old] = marks(farmer)
    assert old.cleared_at is not None
    clock.advance(hours=1)
    inbound.handle("S2", farmer.test_phone, "STOP")
    old_again, new = marks(farmer)
    assert old_again.id == old.id and old_again.cleared_at == old.cleared_at
    assert new.cleared_at is None
    with policy.system_scope("test"):
        assert CallTask.objects.filter(farmer=farmer, reason=CallTask.REASON_OPT_OUT).count() == 2
