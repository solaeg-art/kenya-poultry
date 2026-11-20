"""SLICE-003 TASK-003: the weekly tip run sends approved tips to eligible
farmers in their language (Q-092, Q-098, Q-099). Made-up data; times are
East Africa Time. The default clock starts on Monday 11 January 2027."""
import datetime as dt

import pytest

from apps.academy import run, services
from apps.academy.models import TipSend
from apps.core import clock, jobs, policy, switches
from apps.core.models import Alert, EventLog, JobRun, Switch
from apps.farmers.models import Farmer
from apps.sms import inbound, outbox
from apps.sms import standin as sms
from apps.sms.models import OutboxMessage
from tests import factories
from tests.tips import (
    TUESDAY,
    at,
    leave,
    make_tips,
    received_titles,
    run_and_send,
    sends,
    tip_messages,
    tips_on,
)

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

TUE = dt.date(2027, 1, 12)


@pytest.fixture(autouse=True)
def notice_with_tips(komy):
    """Farmers here register on the notice version with the tips sentence, so
    they need no information SMS; that SMS is tested in test_s3_task004."""
    from apps.farmers import registration

    registration.publish_notice_version(komy, version="v1.1", mentions_tips=True)


def farmers(world, n, language="en"):
    return [factories.register_farmer(world, language=language) for _ in range(n)]


# ------------------------------------------------------------------- AC1


def test_ac1_switch_off_queues_nothing_switch_on_sends_and_switch_off_withdraws(world):
    make_tips(world.komy, 2)
    people = farmers(world, 3)
    run.set_weekday(world.komy, TUESDAY)
    assert not switches.pillar_on("sms_tips")
    counts = run_and_send(at(TUE, 10, 5))
    assert counts["queued"] == 0 and all(sends(f) == [] for f in people)

    before = {s.key: s.on for s in Switch.objects.all()}
    switches.set_switch(world.komy, "pillar:sms_tips", True)
    after = {s.key: s.on for s in Switch.objects.all()}
    assert {k for k in after if after[k] != before[k]} == {"pillar:sms_tips"}
    assert EventLog.objects.filter(action="switch.changed", record_id="pillar:sms_tips").exists()
    assert run_and_send(at(TUE, 10, 10))["queued"] == 3
    assert all(received_titles(f) == ["Tip 1"] for f in people)

    next_tue = TUE + dt.timedelta(days=7)
    clock.set(at(next_tue, 10, 5))
    assert run.run_tips()["queued"] == 3  # stand-in not called yet: queued, not handed over
    clock.set(at(next_tue, 11, 0))
    switches.set_switch(world.komy, "pillar:sms_tips", False)
    for f in people:
        [_, second] = sends(f)
        assert (second.status, second.reason) == (TipSend.WITHDRAWN, "switched_off")
        assert tip_messages(f)[-1].status == OutboxMessage.WITHDRAWN
    outbox.send_due()
    assert all(received_titles(f) == ["Tip 1"] for f in people)


# ------------------------------------------------------------------- AC2


def test_ac2_only_eligible_farmers_get_the_same_tip_in_their_language_and_skips_are_counted(world):
    make_tips(world.komy, 2)
    tips_on(world.komy)
    en, sw = factories.register_farmer(world, language="en"), factories.register_farmer(world, language="sw")
    off, stop, provider, left, deleted = farmers(world, 5)
    inbound.handle("O1", off.test_phone, "TIPS OFF")
    inbound.handle("S1", stop.test_phone, "STOP")
    inbound.handle_opt_out(provider.test_phone)
    leave(left)
    pending = factories.register_farmer(world, complete=False)
    with policy.system_scope("test"):
        Farmer.objects.filter(id=deleted.id).update(contact_deleted_at=clock.now())
    counts = run_and_send(at(TUE, 10, 0))
    assert counts["queued"] == 2
    assert counts["skipped"] == {run.SKIP_TIPS_OFF: 1, run.SKIP_OPT_OUT: 2, run.SKIP_NOT_MEMBER: 3}
    [m_en], [m_sw] = tip_messages(en), tip_messages(sw)
    tip = services.ordered_tips()[0][0]
    assert (m_en.language, m_en.body) == ("en", tip.text_en)
    assert (m_sw.language, m_sw.body) == ("sw", tip.text_sw)
    for f in (off, stop, provider, left, pending, deleted):
        assert tip_messages(f) == []


def test_task002_ac3_tips_on_after_stop_still_gets_no_tip(world):
    make_tips(world.komy, 1)
    tips_on(world.komy)
    farmer = factories.register_farmer(world)
    inbound.handle("S1", farmer.test_phone, "STOP")
    inbound.handle("S2", farmer.test_phone, "TIPS ON")
    assert run_and_send(at(TUE, 10, 0))["skipped"] == {run.SKIP_OPT_OUT: 1}
    assert tip_messages(farmer) == []


# ------------------------------------------------------------------- AC3


def test_ac3_nothing_before_10_and_a_day_of_failures_waits_for_next_week(world):
    make_tips(world.komy, 2)
    tips_on(world.komy)
    people = farmers(world, 3)
    clock.set(at(TUE, 9, 0))
    sms.STATE.fail_all = True
    assert run_and_send(at(TUE, 9, 59))["queued"] == 0
    assert run_and_send(at(TUE, 10, 0))["queued"] == 3
    for minutes in (5, 15, 30):  # the three outbox retries
        clock.set(at(TUE, 10, minutes))
        outbox.send_due()
    for f in people:
        [s] = sends(f)
        assert (s.status, s.reason) == (TipSend.FAILED, "retries_exhausted")  # Q-099
    assert Alert.objects.filter(kind="sms_failed").count() >= 3
    for hour in (12, 15, 17):
        assert run_and_send(at(TUE, hour, 0))["queued"] == 0  # not queued again that day
    clock.set(at(TUE, 18, 5))
    sms.STATE.fail_all = False
    run.run_tips()
    outbox.send_due()
    assert all(received_titles(f) == [] for f in people)
    assert run_and_send(at(TUE + dt.timedelta(days=7), 10, 0))["queued"] == 3
    assert all(received_titles(f) == ["Tip 1"] for f in people)


def test_ac3_queued_tips_left_after_the_18_00_minute_are_withdrawn_and_18_00_exactly_is_on_time(world):
    make_tips(world.komy, 1)
    tips_on(world.komy)
    on_time, retrying = farmers(world, 2)
    clock.set(at(TUE, 17, 50))
    outbox.send_due()  # registration SMS out of the way
    run.run_tips()
    sms.STATE.fail_next = 1  # the first hand-over attempt fails; the retry is at 17:55
    clock.set(at(TUE, 17, 50))
    outbox.send_due()
    statuses = sorted(s.status for s in sends(on_time) + sends(retrying))
    assert statuses == [TipSend.HANDED, TipSend.QUEUED]
    failed_farmer = on_time if sends(on_time)[0].status == TipSend.QUEUED else retrying
    sms.STATE.fail_all = True
    clock.set(at(TUE, 17, 55))
    outbox.send_due()  # second attempt fails, next attempt 18:05
    sms.STATE.fail_all = False
    clock.set(at(TUE, 18, 5))
    outbox.send_due()
    [s] = sends(failed_farmer)
    assert (s.status, s.reason) == (TipSend.WITHDRAWN, "outside_window")
    assert tip_messages(failed_farmer)[-1].status == OutboxMessage.WITHDRAWN

    # a hand-over at any second of the 18:00 minute counts as sent
    late = factories.register_farmer(world)
    clock.set(at(TUE, 17, 59))
    run.run_tips()
    clock.set(at(TUE, 18, 0, 50))
    outbox.send_due()
    assert received_titles(late) == ["Tip 1"]


# ------------------------------------------------------------------- AC4


def test_ac4_four_tips_in_a_month_of_five_tuesdays_and_no_second_tip_in_a_week(world):
    clock.set(clock.eat(2027, 3, 1, 9, 0))
    make_tips(world.komy, 6)
    tips_on(world.komy)
    a, b = farmers(world, 2)
    tuesdays = [dt.date(2027, 3, d) for d in (2, 9, 16, 23, 30)]
    for k, tue in enumerate(tuesdays):
        run_and_send(at(tue, 10, 0))
        run_and_send(at(tue, 10, 5))  # the job twice in the slot
        if k == 0:  # a worker restart mid-run: queued rows survive and are not queued twice
            assert run_and_send(at(tue, 11, 0))["queued"] == 0
        if k == 1:  # weekday changed to Thursday after Tuesday's send: nothing more that week
            run.set_weekday(world.komy, 3)
            run_and_send(at(tue + dt.timedelta(days=2), 10, 0))
            run.set_weekday(world.komy, TUESDAY)
    for f in (a, b):
        assert received_titles(f) == ["Tip 1", "Tip 2", "Tip 3", "Tip 4"]
        days = [s.handed_at.astimezone(clock.EAT).date() for s in sends(f, status=TipSend.HANDED)]
        assert days == tuesdays[:4]
    counts = run_and_send(at(dt.date(2027, 4, 6), 10, 0))
    assert counts["queued"] == 2 and all(received_titles(f)[-1] == "Tip 5" for f in (a, b))
    run_and_send(at(dt.date(2027, 4, 13), 10, 0))
    assert run_and_send(at(dt.date(2027, 4, 20), 10, 0))["skipped"] == {run.SKIP_NO_TIP: 2}
    assert all(received_titles(f) == [f"Tip {i}" for i in range(1, 7)] for f in (a, b))


def test_ac4_q098_order_late_joiner_re_approved_and_failed_tips(world):
    tips = make_tips(world.komy, 6)
    tips_on(world.komy)
    a, b = farmers(world, 2)
    run_and_send(at(TUE, 10, 0))  # tip 1
    week = dt.timedelta(days=7)
    run_and_send(at(TUE + week, 10, 0))  # tip 2
    # tip 2 is edited and re-approved after a and b received it
    services.edit_tip(world.komy, tips[1].id, text_en=f"Tip 2 in English, revised. {tips[1].text_en.split('. ')[-1]}")
    services.approve_tip(world.komy, tips[1].id, rule_confirmed=True)
    # tip 3: the stand-in reports b's copy failed
    run_and_send(at(TUE + 2 * week, 10, 0))
    [b_tip3] = [m for m in tip_messages(b) if "Tip 3" in m.body]
    outbox.record_delivery_report(b_tip3.aggregator_id, "failed")
    late = factories.register_farmer(world)
    run_and_send(at(TUE + 3 * week, 10, 0))
    run_and_send(at(TUE + 4 * week, 10, 0))
    assert received_titles(a) == ["Tip 1", "Tip 2", "Tip 3", "Tip 4", "Tip 5"]
    assert received_titles(b) == ["Tip 1", "Tip 2", "Tip 3", "Tip 4"]  # tip 3 again, counted received only then
    assert [s.tip.title for s in sends(b)][2:4] == ["Tip 3", "Tip 3"]
    assert received_titles(late) == ["Tip 1", "Tip 2"]
    assert "revised" in [m for m in tip_messages(late) if "Tip 2" in m.body][0].body
    assert sum("Tip 2" in m.body for m in tip_messages(a)) == 1


# ------------------------------------------------------------------- AC5


def test_ac5_opt_out_or_tips_off_after_queuing_withdraws_the_tip(world):
    make_tips(world.komy, 1)
    tips_on(world.komy)
    stop, off = farmers(world, 2)
    clock.set(at(TUE, 10, 0))
    assert run.run_tips()["queued"] == 2  # stand-in paused: nothing sent yet
    inbound.handle("S1", stop.test_phone, "STOP")
    inbound.handle("O1", off.test_phone, "TIPS OFF")
    clock.set(at(TUE, 10, 1))
    outbox.send_due()
    for f, reason in ((stop, run.SKIP_OPT_OUT), (off, run.SKIP_TIPS_OFF)):
        [s] = sends(f)
        assert (s.status, s.reason) == (TipSend.WITHDRAWN, reason)
        assert tip_messages(f)[0].status == OutboxMessage.WITHDRAWN
    for f in (stop, off):
        assert not any("Tip 1" in m.body for m in sms.messages_to(f.test_phone))


# ------------------------------------------------------------------- AC6


def test_ac6_job_catches_up_after_a_stop_never_hands_over_after_18_and_heartbeat_alerts(world):
    make_tips(world.komy, 2)
    tips_on(world.komy)
    people = farmers(world, 2)
    clock.set(at(TUE, 9, 30))
    jobs.run_due(only=["tip_run", "sms_send"])
    clock.set(at(TUE, 12, 0))  # worker stopped 09:30 to 12:00
    jobs.run_due(only=["tip_run"])
    jobs.run_due(only=["sms_send"])
    assert all(received_titles(f) == ["Tip 1"] for f in people)
    assert JobRun.objects.filter(job="tip_run", ok=True).count() == 2
    late = factories.register_farmer(world)
    clock.set(at(TUE, 18, 5))
    jobs.run_due(only=["tip_run"])
    jobs.run_due(only=["sms_send"])
    assert received_titles(late) == [] and sends(late) == []
    last = JobRun.objects.filter(job="tip_run").latest("started_at").started_at
    limit = last + dt.timedelta(seconds=run_interval() + jobs.HEARTBEAT_GRACE)
    clock.set(limit - dt.timedelta(minutes=1))
    jobs.run_now("heartbeats")
    assert not [a for a in Alert.objects.filter(kind="job_heartbeat_missed") if "tip_run" in a.message]
    clock.set(limit + dt.timedelta(minutes=15))
    jobs.run_now("heartbeats")
    assert [a for a in Alert.objects.filter(kind="job_heartbeat_missed") if "tip_run" in a.message]


def run_interval():
    return jobs.JOBS["tip_run"][0]


def test_ac6_forced_tip_failures_follow_the_retry_failure_alert_and_outage_path(world):
    make_tips(world.komy, 1)
    tips_on(world.komy)
    farmers(world, 3)
    sms.STATE.fail_all = True
    clock.set(at(TUE, 10, 0))
    run.run_tips()
    for minutes in (0, 5, 15, 30):
        clock.set(at(TUE, 10, minutes))
        outbox.send_due()
    outbox.check_health()
    assert Alert.objects.filter(kind="sms_failed").count() >= 3  # one per tip, plus any other SMS still queued
    assert Alert.objects.filter(kind="sms_outage").exists()
    with policy.system_scope("test"):
        assert OutboxMessage.objects.filter(template_id=run.TIP_TEMPLATE, status=OutboxMessage.FAILED,
                                            attempts=4).count() == 3


# ------------------------------------------------------------------- AC7


def test_ac7_every_tip_in_the_farmers_language_and_a_corrected_language_applies_next_time(world):
    make_tips(world.komy, 2)
    tips_on(world.komy)
    english, swahili = farmers(world, 10, "en"), farmers(world, 10, "sw")
    run_and_send(at(TUE, 10, 0))
    tip = services.ordered_tips()[0][0]
    for f in english:
        [m] = tip_messages(f)
        assert m.language == "en" and m.body == tip.text_en
    for f in swahili:
        [m] = tip_messages(f)
        assert m.language == "sw" and m.body == tip.text_sw
    corrected = swahili[0]
    with policy.system_scope("test"):
        Farmer.objects.filter(id=corrected.id).update(language="en")
    run_and_send(at(TUE + dt.timedelta(days=7), 10, 0))
    m = tip_messages(corrected)[-1]
    assert m.language == "en" and m.body == services.ordered_tips()[1][0].text_en


def test_run_counts_hold_no_numbers_or_bodies(world):
    make_tips(world.komy, 1)
    tips_on(world.komy)
    people = farmers(world, 2)
    counts = run_and_send(at(TUE, 10, 0))
    text = str(counts)
    for f in people:
        assert f.test_phone not in text
    assert "keep water clean" not in text
