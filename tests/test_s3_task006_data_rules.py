"""SLICE-003 TASK-006: deletion, retention and access rules cover tips data
(Q-094, 05 Retention table). Made-up data only."""
import datetime as dt

import pytest

from apps.academy.models import TipSend
from apps.core import clock, policy
from apps.farmers import membership
from apps.farmers.models import Farmer, OptOut, Phone
from apps.privacy import pilot, retention, rights
from apps.privacy.models import DataSubjectRequest, DeidentifiedRecord
from apps.sms import catalogue, inbound, segments
from apps.sms.models import OutboxMessage, SmsMessage
from tests import factories
from tests.test_task007_rights import every_text_value
from tests.tips import at, make_tips, run_and_send, tips_on

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

TUE = dt.date(2027, 1, 12)
WEEK = dt.timedelta(days=7)


def verified_request(world, farmer, request_type):
    """As tests/test_task007_rights.py does, reading the check code from the
    SMS in either language."""
    import re

    from apps.sms import standin as sms

    req = rights.log_request(world.komy, farmer_id=farmer.id, request_type=request_type, channel="call")
    factories.deliver_outbox()
    code = re.search(r"(?<!\d)(\d{6})(?!\d)", sms.messages_to(farmer.test_phone)[-1].body).group(1)
    rights.verify(world.komy, req.id, code)
    return req


def delete(world, farmer):
    from apps.privacy import deletion

    req = verified_request(world, farmer, "deletion")
    rights.schedule_deletion(world.komy, req.id)
    factories.deliver_outbox()
    assert deletion.run_scheduled() == 1
    return req


def phone_of(farmer):
    with policy.system_scope("test"):
        return Phone.objects.get(farmer=farmer).number


def tips_world(world):
    """Two earlier-version farmers, each with: 3 tips, the information SMS
    and its marker, the preference, and an opt-out mark komy cleared."""
    make_tips(world.komy, 3)
    people = [factories.register_farmer(world, language=lang) for lang in ("en", "sw")]
    for f in people:
        inbound.handle(f"S-{f.id}", f.test_phone, "STOP")
        membership.clear_opt_out(world.komy, f.id, membership.ROUTE_IN_PERSON)
    tips_on(world.komy)
    for k in range(3):
        run_and_send(at(TUE + k * WEEK, 10, 0))
    with policy.system_scope("test"):
        for f in people:
            assert TipSend.objects.filter(farmer=f, kind="tip", status="handed").count() == 3
            assert TipSend.objects.filter(farmer=f, kind="info", status="handed").count() == 1
            assert Farmer.objects.get(id=f.id).tips_info_sent_at is not None
    return people


# ------------------------------------------------------------------- AC1


def test_ac1_deletion_removes_preference_marker_and_mark_and_keeps_each_sms_de_identified(world):
    a, b = tips_world(world)
    with policy.system_scope("test"):
        out_ids = list(SmsMessage.objects.filter(farmer=a, template_id__in=["learning.tip", "learning.info"])
                       .values_list("id", flat=True))
        assert len(out_ids) == 4
    delete(world, a)
    with policy.system_scope("test"):
        assert not Farmer.objects.filter(id=a.id).exists()  # preference and marker went with the row
        assert not TipSend.objects.filter(farmer_id=a.id).exists()
        assert not OptOut.objects.filter(phone__farmer_id=a.id).exists()
        assert not SmsMessage.objects.filter(id__in=out_ids).exists()
        kept = SmsMessage.objects.filter(deidentified=True, template_id__in=["learning.tip", "learning.info"])
        assert kept.count() == 4
        for msg in kept:
            assert msg.farmer_id is None and msg.aggregator_id == "" and msg.body == ""
            assert msg.direction == "out" and msg.status == "sent"
            assert msg.at == clock.start_of_day_eat(clock.quarter_start(msg.at))
        # b keeps everything
        assert Farmer.objects.get(id=b.id).tips_info_sent_at is not None
        assert TipSend.objects.filter(farmer=b).count() == 4
    for record in DeidentifiedRecord.objects.all():
        assert "tips" not in str(record.fields).lower()


# ------------------------------------------------------------------- AC2


def test_ac2_no_kept_record_identifies_the_deleted_farmers_and_report_figures_hold(world):
    a, b = tips_world(world)
    identifiers = []
    for f in (a, b):
        identifiers += [str(f.id), f.name, phone_of(f)]
    day = TUE + 3 * WEEK
    before = pilot.report(day)
    for f in (a, b):
        delete(world, f)
    for table, column, value in every_text_value():
        for ident in identifiers:
            assert ident not in value, (table, column)
    with policy.system_scope("test"):
        for msg in SmsMessage.objects.filter(template_id__in=["learning.tip", "learning.info"]):
            assert msg.at == clock.start_of_day_eat(clock.quarter_start(msg.at))
        assert not Farmer.objects.filter(tips_on=False).exists()
    assert pilot.report(day) == before


# ------------------------------------------------------------------- AC3


def test_ac3_retain_until_at_write_bodies_cleared_at_the_window_and_the_purge_covers_tip_sends(world):
    make_tips(world.komy, 1)
    farmer = factories.register_farmer(world)
    tips_on(world.komy)
    run_and_send(at(TUE, 10, 0))
    with policy.system_scope("test"):
        sends = list(TipSend.objects.filter(farmer=farmer))
        assert sends and all(s.retain_until for s in sends)
        tip_msg = SmsMessage.objects.get(farmer=farmer, template_id="learning.tip")
        assert tip_msg.body and tip_msg.retain_until
    assert TipSend in retention.retained_models()

    sent_at = tip_msg.at
    clock.set(sent_at + dt.timedelta(days=retention.BODY_DAYS) - dt.timedelta(days=1))
    retention.reduce_bodies()
    with policy.system_scope("test"):
        assert SmsMessage.objects.get(id=tip_msg.id).body  # one day short of the window: kept
    clock.set(sent_at + dt.timedelta(days=retention.BODY_DAYS) + dt.timedelta(days=1))
    retention.reduce_bodies()
    with policy.system_scope("test"):
        assert SmsMessage.objects.get(id=tip_msg.id).body == ""

    with policy.system_scope("test"):
        keep = sends[0]
        TipSend.objects.filter(id=keep.id).update(retain_until=clock.today_eat() + dt.timedelta(days=1))
    retention.purge_past_retention(clock.today_eat())
    with policy.system_scope("test"):
        assert TipSend.objects.filter(id=keep.id).exists()  # one day short: kept
    retention.purge_past_retention(clock.today_eat() + dt.timedelta(days=2))
    with policy.system_scope("test"):
        assert not TipSend.objects.filter(id=keep.id).exists()


# ------------------------------------------------------------------- AC4


def test_ac4_access_answer_states_tips_off_in_the_farmers_language_within_3_segments(world):
    for lang, words in (("en", "tips off"), ("sw", "vidokezo zimezimwa")):
        farmer = factories.register_farmer(world, language=lang)
        inbound.handle(f"O-{farmer.id}", farmer.test_phone, catalogue.KEYWORDS["TIPS_OFF"][lang])
        req = verified_request(world, farmer, "access")
        received = req.received_at
        rights.answer_access(world.komy, req.id)
        with policy.system_scope("test"):
            [msg] = OutboxMessage.objects.filter(farmer_id=farmer.id, template_id="rights.access_summary")
            done = DataSubjectRequest.objects.get(id=req.id).done_at
        assert msg.language == lang and words in msg.body
        assert segments.count(msg.body) <= 3
        assert done - received <= dt.timedelta(days=14)
