"""SLICE-003 TASK-004: farmers are told about tips by a new notice version
and one information SMS (Q-095, Q-098, Q-099). Made-up data; times are East
Africa Time."""
import datetime as dt

import pytest

from apps.academy import run
from apps.academy.models import TipSend
from apps.core import buildchecks, clock, policy, switches
from apps.farmers import registration
from apps.farmers.models import Farmer, NoticeAcceptance
from apps.orders import ordering
from apps.sms import catalogue, inbound, outbox, segments
from apps.sms import standin as sms
from apps.sms.models import OutboxMessage
from tests import factories
from tests.tips import at, make_tips, received_titles, run_and_send, sends, tip_messages, tips_on

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

TUE = dt.date(2027, 1, 12)
WEEK = dt.timedelta(days=7)


def publish(komy):
    return registration.publish_notice_version(komy, version="v1.1", mentions_tips=True)


def templates(farmer):
    with policy.system_scope("test"):
        return list(OutboxMessage.objects.filter(farmer_id=farmer.id).order_by("created_at"))


def info_sends(farmer, status=None):
    return sends(farmer, kind=TipSend.KIND_INFO, status=status)


def marker(farmer):
    with policy.system_scope("test"):
        return Farmer.objects.get(id=farmer.id).tips_info_sent_at


# ------------------------------------------------------------------- AC1


def test_ac1_new_registrations_get_the_tips_sentence_and_accept_the_new_version(world):
    publish(world.komy)
    for lang, words in (("en", "4 free learning tips"), ("sw", "vidokezo 4 vya mafunzo")):
        farmer = factories.register_farmer(world, language=lang)
        msgs = templates(farmer)
        ids = [m.template_id for m in msgs]
        assert ids.index("reg.notice") < ids.index("reg.notice_tips")
        [tips_msg] = [m for m in msgs if m.template_id == "reg.notice_tips"]
        assert tips_msg.language == lang and words in tips_msg.body
        assert catalogue.KEYWORDS["TIPS_OFF"][lang] in tips_msg.body
        for m in msgs:
            if m.template_id.startswith("reg.notice"):
                assert segments.count(m.body) <= 3
        with policy.system_scope("test"):
            assert NoticeAcceptance.objects.get(farmer=farmer).notice_version.version == "v1.1"


# ------------------------------------------------------------------- AC2


def test_ac2_earlier_version_farmers_are_not_asked_again_and_keep_every_action(world):
    farmer = factories.register_farmer(world)
    order = factories.open_order(world)
    publish(world.komy)
    before = [m.template_id for m in templates(farmer)]
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 2)
    assert inbound.handle("H1", farmer.test_phone, "HELP") == "help_sent"
    assert inbound.handle("C1", farmer.test_phone, f"CANCEL {line.ref}") == "line_left"
    assert inbound.handle("Q1", farmer.test_phone, "QUIT") == "quit_confirmation_sent"
    after = [m.template_id for m in templates(farmer)][len(before):]
    assert "reg.notice" not in after and "reg.notice_tips" not in after and "reg.code" not in after
    with policy.system_scope("test"):
        assert [a.notice_version.version for a in NoticeAcceptance.objects.filter(farmer=farmer)] == ["v2.0"]


# ------------------------------------------------------------------- AC3


def test_ac3_one_information_sms_before_the_first_tip_for_eligible_earlier_version_farmers(world):
    make_tips(world.komy, 2)
    old_a, old_b, old_off, old_out = (factories.register_farmer(world) for _ in range(4))
    publish(world.komy)
    new = factories.register_farmer(world)
    tips_on(world.komy)
    inbound.handle("O1", old_off.test_phone, "TIPS OFF")
    inbound.handle("S1", old_out.test_phone, "STOP")
    assert run_and_send(at(TUE, 9, 59))["queued"] == 0
    assert all(info_sends(f) == [] for f in (old_a, old_b))
    counts = run_and_send(at(TUE, 10, 0))
    assert counts["info_queued"] == 2 and counts["queued"] == 3
    for f in (old_a, old_b):
        [info] = info_sends(f, TipSend.HANDED)
        [tip] = sends(f, status=TipSend.HANDED)
        assert at(TUE, 10, 0) <= info.handed_at <= tip.handed_at < at(TUE, 18, 1)
        [m] = tip_messages(f, run.INFO_TEMPLATE)
        ids = [x.id for x in templates(f)]
        assert ids.index(m.id) < ids.index(tip_messages(f)[0].id)
        assert marker(f) is not None
    assert info_sends(new) == [] and received_titles(new) == ["Tip 1"]
    for f in (old_off, old_out):
        assert info_sends(f) == [] and sends(f) == []
    run_and_send(at(TUE, 10, 5))  # a restart in the same slot
    run_and_send(at(TUE + WEEK, 10, 0))  # the second slot
    for f in (old_a, old_b):
        assert len(tip_messages(f, run.INFO_TEMPLATE)) == 1 and received_titles(f) == ["Tip 1", "Tip 2"]


# ------------------------------------------------------------------- AC4


def test_ac4_texts_in_both_languages_within_3_segments_and_the_check_needs_swahili():
    for template_id in ("learning.info", "reg.notice_tips"):
        for lang in ("en", "sw"):
            body = catalogue.render(template_id, lang, {})
            assert "4" in body and catalogue.KEYWORDS["TIPS_OFF"][lang] in body
            assert segments.count(body) <= 3
    assert buildchecks.every_template_language_violations() == []
    assert buildchecks.catalogue_completeness_violations() == []
    probe = {**catalogue.TEMPLATES, "learning.probe": {"farmer": True, "order": False, "en": "Probe", "sw": ""}}
    assert buildchecks.catalogue_completeness_violations(templates=probe) == ["learning.probe lacks its sw version"]


# ------------------------------------------------------------------- AC5


def test_ac5_switch_off_withdraws_the_information_sms_and_it_goes_first_once_tips_are_back_on(world):
    make_tips(world.komy, 1)
    a, b = factories.register_farmer(world), factories.register_farmer(world)
    tips_on(world.komy)
    clock.set(at(TUE, 10, 0))
    run.run_tips()  # stand-in paused: queued, nothing handed over
    clock.set(at(TUE, 10, 30))
    switches.set_switch(world.komy, "pillar:sms_tips", False)
    outbox.send_due()
    for f in (a, b):
        assert [s.status for s in info_sends(f)] == [TipSend.WITHDRAWN]
        assert [s.status for s in sends(f)] == [TipSend.WITHDRAWN]
        assert marker(f) is None
    switches.set_switch(world.komy, "pillar:sms_tips", True)
    run_and_send(at(TUE + WEEK, 10, 0))
    for f in (a, b):
        [info] = info_sends(f, TipSend.HANDED)
        [tip] = sends(f, status=TipSend.HANDED)
        assert info.handed_at <= tip.handed_at
        assert len([m for m in tip_messages(f, run.INFO_TEMPLATE) if m.status == OutboxMessage.SENT]) == 1


def test_ac5_a_day_of_failures_holds_both_and_they_go_out_information_first_next_week(world):
    make_tips(world.komy, 1)
    a, b = factories.register_farmer(world), factories.register_farmer(world)
    tips_on(world.komy)
    clock.set(at(TUE, 9, 59))
    outbox.send_due()
    sms.STATE.fail_all = True
    run_and_send(at(TUE, 10, 0))
    for minutes in (1, 5, 15, 30, 45):
        clock.set(at(TUE, 10, minutes))
        outbox.send_due()
    for f in (a, b):
        assert [(s.status, s.reason) for s in info_sends(f)] == [(TipSend.FAILED, "retries_exhausted")]  # Q-099
        assert [(s.status, s.reason) for s in sends(f)] == [(TipSend.WITHDRAWN, "information_sms_not_sent")]
    assert run_and_send(at(TUE, 15, 0))["info_queued"] == 0  # not queued again that day
    clock.set(at(TUE, 18, 5))
    sms.STATE.fail_all = False
    run.run_tips()
    outbox.send_due()
    assert all(received_titles(f) == [] and marker(f) is None for f in (a, b))
    run_and_send(at(TUE + WEEK, 10, 0))
    for f in (a, b):
        [info] = info_sends(f, TipSend.HANDED)
        [tip] = sends(f, status=TipSend.HANDED)
        assert info.handed_at <= tip.handed_at and received_titles(f) == ["Tip 1"]


# --------------------------------------------------------------- Q-099


def test_q099_information_sms_reported_failed_does_not_count_and_tips_wait_for_it(world):
    make_tips(world.komy, 3)
    farmer = factories.register_farmer(world)
    tips_on(world.komy)
    run_and_send(at(TUE, 10, 0))
    [info_msg] = tip_messages(farmer, run.INFO_TEMPLATE)
    outbox.record_delivery_report(info_msg.aggregator_id, "failed")
    assert marker(farmer) is None
    assert [s.status for s in info_sends(farmer)] == [TipSend.REPORT_FAILED]
    clock.set(at(TUE + WEEK, 10, 0))
    sms.STATE.fail_all = True
    run.run_tips()
    for minutes in (0, 5, 15, 30):
        clock.set(at(TUE + WEEK, 10, minutes))
        outbox.send_due()
    sms.STATE.fail_all = False
    assert received_titles(farmer) == ["Tip 1"]  # tip 2 waited for the information SMS
    run_and_send(at(TUE + 2 * WEEK, 10, 0))
    assert received_titles(farmer) == ["Tip 1", "Tip 2"]
    sent_infos = [s for s in info_sends(farmer) if s.status == TipSend.HANDED]
    assert len(sent_infos) == 1 and marker(farmer) is not None


def test_task003_ac5_information_sms_obeys_the_opt_out_check_at_hand_over(world):
    make_tips(world.komy, 1)
    farmer = factories.register_farmer(world)
    tips_on(world.komy)
    clock.set(at(TUE, 10, 0))
    run.run_tips()
    inbound.handle("S1", farmer.test_phone, "STOP")
    clock.set(at(TUE, 10, 1))
    outbox.send_due()
    assert [(s.status, s.reason) for s in info_sends(farmer)] == [(TipSend.WITHDRAWN, run.SKIP_OPT_OUT)]
    assert [s.status for s in sends(farmer)] == [TipSend.WITHDRAWN]
