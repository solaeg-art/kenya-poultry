"""SLICE-002 TASK-002: the pickup agrovet reports collection by 18:00, komy
calls by 19:00, and the supplier confirms take-back by 21:00. Synthetic data;
all times are East Africa Time on the delivery date."""
import datetime as dt
import re

import pytest
from django.core import mail

from apps.core import clock, jobs, policy
from apps.core.models import AccessLog, Alert, JobRun
from apps.farmers.models import CallTask
from apps.orders import delivery, evening
from apps.orders.models import (
    CollectionMark,
    EndOfDayReport,
    EveningCheck,
    OrderLine,
    UncollectedChickAlert,
)
from apps.sms import outbox
from apps.sms import standin as sms
from apps.sms.models import OutboxMessage
from tests import factories
from tests.chicks import (
    at,
    call_tasks,
    chick_world,
    delivered_chick_order,
    entries,
    komy_sms,
    refresh,
    sms as sms_to,
)
from tests.chicks import delivered_chick_orders
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def phone_of(farmer):
    from apps.farmers.models import Phone

    with policy.system_scope("test"):
        return Phone.objects.get(farmer=farmer).number


def alerts_of(kind):
    return list(Alert.objects.filter(kind=kind).order_by("at"))


def emails_of(kind):
    return [m for m in mail.outbox if kind in m.subject]


def report_at(world, order, lines, hour, minute, collected_indexes):
    clock.set(at(order, hour, minute))
    return evening.submit_report(world.pickup_actor(), order.id, entries(lines, collected_indexes))


def checks_at(order, hour, minute, second=0):
    clock.set(at(order, hour, minute, second))
    return evening.run_checks()


# ------------------------------------------------------------------- AC1


def test_ac1_report_with_two_uncollected_lines_sends_one_sms_each_and_two_call_tasks(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10, quantity=3)
    report = report_at(world, order, lines, 17, 0, collected_indexes=range(8))
    assert not report.late and report.submitted_at == at(order, 17, 0)

    [alert] = UncollectedChickAlert.objects.filter(order=order)
    assert alert.report_at == at(order, 17, 0)
    assert (alert.uncollected_lines, alert.uncollected_chicks) == (2, 6)

    komy, supplier = komy_sms("party.chicks_uncollected"), sms_to(world.supplier1.phone, "party.chicks_uncollected")
    assert len(komy) == 1 and len(supplier) == 1
    for msg in komy + supplier:
        assert order.ref in msg.body and world.agrovet1.organisation in msg.body
        assert "2 line(s)" in msg.body and "6 chicks" in msg.body
        for line in lines:  # no farm or farmer data (TB5)
            assert line.farmer.name not in msg.body and phone_of(line.farmer) not in msg.body
        assert not re.search(r"flock|birds kept", msg.body, re.I)

    tasks = call_tasks(order)
    assert len(tasks) == 2
    assert {t.line_id for t in tasks} == {lines[8].id, lines[9].id}
    for task in tasks:
        assert task.reason == CallTask.REASON_UNCOLLECTED_CHICKS
        assert task.due_at == at(order, 19, 0) and task.outcome == ""


def test_ac1_report_must_be_complete(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 17, 0))
    partial = {str(lines[0].id): True, str(lines[1].id): False}
    with pytest.raises(evening.OrderRefused, match="Mark every farmer"):
        evening.submit_report(world.pickup_actor(), order.id, partial)
    assert not EndOfDayReport.objects.filter(order=order).exists()
    assert refresh(lines[0]).collection == ""


def test_ac1_agrovet_marks_before_submitting_are_real_marks(world):
    """readiness-009 F-033: marks saved before 18:00 without submitting are
    collection marks the report completes and the checks read."""
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 15, 0))
    delivery.mark_collection(world.pickup_actor(), lines[0].id, True)
    delivery.mark_collection(world.pickup_actor(), lines[1].id, False)
    state = evening.marks_at(order, at(order, 18, 1))
    assert (state[lines[0].id], state[lines[1].id], state[lines[2].id]) == (True, False, None)
    with policy.system_scope("test"):
        assert CollectionMark.objects.filter(line__order=order, source="agrovet").count() == 2
    clock.set(at(order, 17, 0))
    evening.submit_report(world.pickup_actor(), order.id, {str(line.id): True for line in lines[2:]})
    tasks = call_tasks(order)
    assert [t.line_id for t in tasks] == [lines[1].id]


# ------------------------------------------------------------------- AC2


def test_ac2_missing_report_alerts_all_collected_sends_nothing_and_19_00_report_is_late(world):
    chick_world(world)
    (missing, _), (all_collected, ac_lines), (late, late_lines) = delivered_chick_orders(
        world, [dict(lines=10), dict(lines=10), dict(lines=10)])
    report_at(world, all_collected, ac_lines, 17, 0, collected_indexes=range(10))
    assert not UncollectedChickAlert.objects.filter(order=all_collected).exists()
    assert sms_to(world.supplier1.phone, "party.chicks_uncollected") == []
    assert komy_sms("party.chicks_uncollected") == [] and call_tasks(all_collected) == []

    checks_at(missing, 18, 0, 59)  # still inside the 18:00 minute: no check yet
    assert alerts_of("chick_report_missing") == []
    mail.outbox.clear()
    checks_at(missing, 18, 1)  # the minute has ended
    alerted = [a for a in alerts_of("chick_report_missing") if missing.ref in a.message]
    assert len(alerted) == 1 and alerted[0].at <= at(missing, 18, 6)
    assert any(missing.ref in m.body for m in emails_of("chick_report_missing"))
    assert any(missing.ref in m.body for m in komy_sms("ops.alert"))
    assert not any(all_collected.ref in a.message for a in alerts_of("chick_report_missing"))

    report = report_at(world, late, late_lines, 19, 0, collected_indexes=range(7))
    assert report.late
    assert [refresh(line).collection for line in late_lines] == ["collected"] * 7 + ["not_collected"] * 3
    assert not UncollectedChickAlert.objects.filter(order=late, path="report").exists()


def test_ac2_report_at_18_00_exactly_is_on_time(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report = report_at(world, order, lines, 18, 0, collected_indexes=range(9))
    assert not report.late and len(call_tasks(order)) == 1
    checks_at(order, 18, 1)
    assert alerts_of("chick_report_missing") == []


# ------------------------------------------------------------------- AC3


def test_ac3_open_call_task_at_19_00_alerts_for_that_task_alone_and_late_outcome_is_marked(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(8))
    first, second = sorted(call_tasks(order), key=lambda t: t.line.joined_at)
    clock.set(at(order, 18, 30))
    evening.record_call_outcome(world.komy, first.id, CallTask.OUTCOME_REACHED)
    checks_at(order, 18, 1)
    mail.outbox.clear()
    checks_at(order, 19, 1)
    [alert] = alerts_of("chick_calls_overdue")
    assert "1 call task" in alert.message and second.line.ref in alert.message and first.line.ref not in alert.message
    assert alert.at <= at(order, 19, 6)
    assert len(emails_of("chick_calls_overdue")) == 1
    clock.set(at(order, 19, 20))
    evening.record_call_outcome(world.komy, second.id, CallTask.OUTCOME_NOT_REACHED)
    with policy.system_scope("test"):
        first.refresh_from_db()
        second.refresh_from_db()
    assert not first.outcome_late and first.outcome_at == at(order, 18, 30)
    assert second.outcome_late and second.outcome == CallTask.OUTCOME_NOT_REACHED


def test_ac3_call_outcome_at_19_00_exactly_is_on_time(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(9))
    [task] = call_tasks(order)
    clock.set(at(order, 19, 0, 30))
    evening.record_call_outcome(world.komy, task.id, CallTask.OUTCOME_REACHED)
    checks_at(order, 19, 1)
    assert alerts_of("chick_calls_overdue") == []
    with policy.system_scope("test"):
        task.refresh_from_db()
    assert not task.outcome_late


# ------------------------------------------------------------------- AC4


def test_ac4_take_back_line_by_line_with_no_cost_field_and_21_00_alert_for_the_other_line(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(8))
    clock.set(at(order, 20, 30))
    assert evening.confirm_take_back(world.supplier_actor(), lines[8].id) is False
    line8 = refresh(lines[8])
    assert line8.take_back_confirmed_at == at(order, 20, 30) and not line8.take_back_late
    for hour, minute in ((18, 1), (19, 1)):
        checks_at(order, hour, minute)
    mail.outbox.clear()
    checks_at(order, 21, 1)
    [alert] = alerts_of("chick_take_back_unconfirmed")
    assert lines[9].ref in alert.message and lines[8].ref not in alert.message and "1 line(s)" in alert.message
    assert len(emails_of("chick_take_back_unconfirmed")) == 1
    clock.set(at(order, 21, 15))
    assert evening.confirm_take_back(world.supplier_actor(), lines[9].id) is True
    assert refresh(lines[9]).take_back_late
    with pytest.raises(evening.OrderRefused, match="already confirmed"):
        evening.confirm_take_back(world.supplier_actor(), lines[9].id)


def test_ac4_schema_has_no_cost_or_amount_field_on_the_new_records():
    from apps.farmers.models import CallTask as Task
    from apps.orders.models import EveningCheck as Check

    pattern = re.compile(r"cost|amount|price|fee|kes|pay|refund|charge", re.I)
    new_fields = {"take_back_confirmed_at", "take_back_late"}
    names = [f.name for f in OrderLine._meta.get_fields() if f.name in new_fields]
    for model in (CollectionMark, EndOfDayReport, UncollectedChickAlert, Check):
        names += [f.name for f in model._meta.get_fields()]
    names += [f.name for f in Task._meta.get_fields() if f.name in {"line", "outcome_at", "outcome_late", "called_at"}]
    assert names and [n for n in names if pattern.search(n)] == []


def test_ac4_take_back_at_21_00_exactly_is_on_time(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(9))
    clock.set(at(order, 21, 0, 45))
    assert evening.confirm_take_back(world.supplier_actor(), lines[9].id) is False
    checks_at(order, 21, 1)
    assert alerts_of("chick_take_back_unconfirmed") == []


# ------------------------------------------------------------------- AC5


def test_ac5_job_records_runs_and_catches_up_after_the_worker_was_stopped_over_18_00(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 17, 50))
    jobs.run_due(only=["chick_evening"])
    # worker stopped from 17:50 to 18:30; the agrovet reports late at 18:10
    report_at(world, order, lines, 18, 10, collected_indexes=range(10))
    clock.set(at(order, 18, 30))
    jobs.run_due(only=["chick_evening"])
    assert JobRun.objects.filter(job="chick_evening", ok=True).count() == 2
    # judged as at the end of 18:00: no complete report then
    assert len([a for a in alerts_of("chick_report_missing") if order.ref in a.message]) == 1
    assert EveningCheck.objects.filter(order=order, cutoff="18:00").count() == 1
    clock.set(at(order, 18, 31))
    jobs.run_due(only=["chick_evening"])
    assert len(alerts_of("chick_report_missing")) == 1  # never twice


def test_ac5_heartbeat_alerts_after_interval_plus_2_hours(world):
    clock.set(clock.eat(2027, 1, 21, 9, 0))
    jobs.run_due(only=["chick_evening"])
    last = JobRun.objects.filter(job="chick_evening").latest("started_at").started_at
    limit = last + dt.timedelta(minutes=1, seconds=jobs.HEARTBEAT_GRACE)
    clock.set(limit - dt.timedelta(minutes=1))
    jobs.run_now("heartbeats")
    assert not [a for a in alerts_of("job_heartbeat_missed") if "chick_evening" in a.message]
    clock.set(limit + dt.timedelta(minutes=15))
    jobs.run_now("heartbeats")
    assert [a for a in alerts_of("job_heartbeat_missed") if "chick_evening" in a.message]


def test_ac5_failed_alert_sms_follows_retry_failure_alert_and_outage_path(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    outbox.send_due()
    sms.STATE.fail_all = True
    report_at(world, order, lines, 17, 0, collected_indexes=range(8))
    for minutes in (0, 5, 10, 15):
        clock.advance(minutes=minutes)
        outbox.send_due()
    outbox.check_health()
    with policy.system_scope("test"):
        failed = OutboxMessage.objects.filter(template_id="party.chicks_uncollected", status=OutboxMessage.FAILED)
        assert failed.count() == 2
        assert all(m.attempts == 4 for m in failed)
    assert len(alerts_of("sms_failed")) >= 2
    assert alerts_of("sms_outage")


# ------------------------------------------------------------------- AC6


def test_ac6_scopes_for_agrovets_suppliers_and_helpers(world, client):
    chick_world(world)
    (mine, my_lines), (other, other_lines) = delivered_chick_orders(world, [
        dict(lines=10, group=world.group1, supplier=world.supplier1),
        dict(lines=10, group=world.group2, supplier=world.supplier2),
    ])
    agrovet2, supplier2 = world.pickup_actor(world.agrovet2), world.supplier_actor(world.supplier2)
    clock.set(at(mine, 17, 0))
    with pytest.raises(policy.Refused):
        evening.submit_report(agrovet2, mine.id, entries(my_lines, range(8)))
    with pytest.raises(policy.Refused):
        evening.submit_report(world.helper_actor(), mine.id, entries(my_lines, range(8)))
    with pytest.raises(policy.Refused):
        evening.submit_report(world.supplier_actor(), mine.id, entries(my_lines, range(8)))
    evening.submit_report(world.pickup_actor(), mine.id, entries(my_lines, range(8)))
    clock.set(at(mine, 20, 0))
    with pytest.raises(policy.Refused):
        evening.confirm_take_back(supplier2, my_lines[8].id)
    with pytest.raises(policy.Refused):
        evening.confirm_take_back(world.pickup_actor(), my_lines[8].id)
    with pytest.raises(policy.Refused):
        evening.confirm_take_back(world.helper_actor(), my_lines[8].id)
    task = call_tasks(mine)[0]
    for actor in (world.helper_actor(), world.supplier_actor(), world.pickup_actor()):
        with pytest.raises(policy.Refused):
            evening.record_call_outcome(actor, task.id, CallTask.OUTCOME_REACHED)
    assert AccessLog.objects.filter(outcome="refused", action__startswith="chicks.").count() >= 6
    assert AccessLog.objects.filter(outcome="refused", action="calltask.outcome").count() == 3

    # the agrovet sees its own order and not the other's; a helper sees no
    # alert or call task
    c = signed_in_client(client, world.agrovet1, "pickup")
    assert c.get(f"/orders/{mine.id}/").status_code == 200
    assert c.get(f"/orders/{other.id}/").status_code == 403
    assert c.get("/komy/call-tasks/").status_code == 403
    h = signed_in_client(client.__class__(), world.helper, "helper")
    for url in ("/komy/call-tasks/", f"/orders/{mine.id}/"):
        page = h.get(url)
        assert page.status_code in (403, 404) or "Call task" not in page.content.decode()
    s2 = signed_in_client(client.__class__(), world.supplier2, "supplier")
    assert s2.get(f"/orders/{mine.id}/").status_code == 403
    response = s2.post(f"/lines/{my_lines[8].id}/take-back/")
    assert response.status_code == 403
    assert refresh(my_lines[8]).take_back_confirmed_at is None


def test_ac6_screens_report_and_take_back_through_the_app(world, client):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 17, 0))
    c = signed_in_client(client, world.agrovet1, "pickup")
    page = c.get(f"/orders/{order.id}/").content.decode()
    assert "Submit end-of-day report" in page
    data = {f"line-{line.id}": ("yes" if i < 8 else "no") for i, line in enumerate(lines)}
    c.post(f"/orders/{order.id}/end-of-day/", data)
    assert EndOfDayReport.objects.filter(order=order, late=False).exists()
    assert "End-of-day report submitted" in c.get(f"/orders/{order.id}/").content.decode()
    s = signed_in_client(client.__class__(), world.supplier1, "supplier")
    page = s.get(f"/orders/{order.id}/").content.decode()
    assert page.count("Confirm take-back") == 2
    clock.set(at(order, 20, 0))
    s.post(f"/lines/{lines[9].id}/take-back/")
    assert refresh(lines[9]).take_back_confirmed_at == at(order, 20, 0)
