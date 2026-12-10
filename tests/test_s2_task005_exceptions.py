"""SLICE-002 TASK-005: late collection, missing or late reports, and komy's
marks on the delivery evening (Q-086, Q-088, Q-089, Q-090). Synthetic data;
all times are East Africa Time on the delivery date."""
import pytest

from apps.core import clock, policy
from apps.core.models import AccessLog, Alert, EventLog
from apps.farmers.models import CallTask
from apps.orders import delivery, evening, ordering
from apps.orders.models import CollectionMark, Deposit, EndOfDayReport
from tests.chicks import (
    at,
    call_tasks,
    chick_world,
    delivered_chick_order,
    delivered_chick_orders,
    entries,
    komy_sms,
    refresh,
)
from tests.chicks import sms as sms_to

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

NO_CALL = CallTask.OUTCOME_NO_CALL_NEEDED


def alerts_for(order, kind):
    return [a for a in Alert.objects.filter(kind=kind).order_by("at") if order.ref in a.message]


def alerted_refs(order, kind):
    [alert] = alerts_for(order, kind)
    return set(alert.message.split("(")[-1].rstrip(").").replace("lines ", "").split(", "))


def report_at(world, order, lines, hour, minute, collected_indexes, agrovet=None):
    clock.set(at(order, hour, minute))
    return evening.submit_report(world.pickup_actor(agrovet), order.id, entries(lines, collected_indexes))


def checks_at(order, hour, minute, second=0):
    clock.set(at(order, hour, minute, second))
    return evening.run_checks()


def agrovet_mark(world, order, line, hour, minute, collected, second=0):
    clock.set(at(order, hour, minute, second))
    delivery.mark_collection(world.pickup_actor(), line.id, collected)


def komy_mark(world, order, line, hour, minute, collected, second=0):
    clock.set(at(order, hour, minute, second))
    evening.komy_mark(world.komy, line.id, collected)


def task_of(line):
    [task] = [t for t in call_tasks(line.order) if t.line_id == line.id]
    return task


def state(line, hour=21, minute=5, order=None):
    return evening.final_state(refresh(line), at(order or line.order, hour, minute))


def supplier_sms(world):
    return (sms_to(world.supplier1.phone, "party.chicks_report_missing")
            + sms_to(world.supplier1.phone, "party.chicks_uncollected"))


# ------------------------------------------------------------------- AC1


def test_ac1_late_collection_after_the_report_until_21_00(world):
    chick_world(world)
    (order, lines), (copy, copy_lines) = delivered_chick_orders(world, [dict(lines=10), dict(lines=10)])
    for o, ls in ((order, lines), (copy, copy_lines)):
        report_at(world, o, ls, 17, 0, collected_indexes=range(8))
    agrovet_mark(world, order, lines[8], 19, 30, True)
    komy_mark(world, order, lines[9], 21, 0, True)  # exactly 21:00: on time (Q-088 (7))
    agrovet_mark(world, copy, copy_lines[8], 19, 30, True)

    with policy.system_scope("test"):
        mark_a = CollectionMark.objects.filter(line=lines[8]).latest("id")
        mark_b = CollectionMark.objects.filter(line=lines[9]).latest("id")
    assert (mark_a.source, mark_a.actor_role, mark_a.at) == ("agrovet", "pickup", at(order, 19, 30))
    assert (mark_b.source, mark_b.actor_role, mark_b.at) == ("komy_on_agrovet_word", "komy", at(order, 21, 0))
    assert EventLog.objects.filter(action="line.collection_marked", record_id=str(lines[8].id)).exists()
    assert EventLog.objects.filter(action="chicks.komy_mark_on_agrovet_word", record_id=str(lines[9].id)).exists()

    for hour, minute in ((18, 1), (19, 1), (21, 1)):
        checks_at(order, hour, minute)
    assert alerts_for(order, "chick_take_back_unconfirmed") == []
    assert alerted_refs(copy, "chick_take_back_unconfirmed") == {copy_lines[9].ref}
    assert state(copy_lines[9]) == "not_collected_take_back_unconfirmed"
    assert state(lines[8]) == state(lines[9]) == "collected"
    clock.set(at(copy, 21, 10))
    evening.confirm_take_back(world.supplier_actor(), copy_lines[9].id)
    assert state(copy_lines[9], 21, 20) == "taken_back"
    with policy.system_scope("test"):
        assert not Deposit.objects.filter(line__order__in=[order, copy], refund_due_on__isnull=False).exists()


# ------------------------------------------------------------------- AC2


def test_ac2_no_report_path_komy_marks_take_back_set_and_a_report_after_21_00(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    checks_at(order, 18, 1)
    assert len(alerts_for(order, "chick_report_missing")) == 1
    assert len(sms_to(world.supplier1.phone, "party.chicks_report_missing")) == 1
    tasks = call_tasks(order)
    assert len(tasks) == 10 and {t.due_at for t in tasks} == {at(order, 19, 0)}

    komy_mark(world, order, lines[0], 18, 30, True)
    komy_mark(world, order, lines[1], 18, 30, False)
    assert task_of(lines[0]).outcome == NO_CALL
    checks_at(order, 19, 1)
    assert alerted_refs(order, "chick_calls_overdue") == {line.ref for line in lines[1:]}
    komy_mark(world, order, lines[2], 20, 0, True)
    assert task_of(lines[2]).outcome == NO_CALL
    clock.set(at(order, 20, 30))
    assert evening.confirm_take_back(world.supplier_actor(), lines[1].id) is False
    checks_at(order, 21, 1)
    assert alerted_refs(order, "chick_take_back_unconfirmed") == {line.ref for line in lines[3:]}
    assert {line.ref for line in evening.take_back_due(order, at(order, 21, 1))} == {line.ref for line in lines[3:]}

    states = [state(line) for line in lines]
    assert states[:3] == ["collected", "taken_back", "collected"]
    assert states[3:] == ["not_collected_take_back_unconfirmed"] * 7

    report = report_at(world, order, lines, 21, 1, collected_indexes=range(10))
    assert report.late
    assert [state(line) for line in lines] == states
    assert len(supplier_sms(world)) == 1


# ------------------------------------------------------------------- AC3


def three_line_order(world):
    """A chick order left with 3 lines after 7 dropouts the supplier accepted."""
    order, lines = delivered_chick_order(world, lines=10, marked_delivered=False)
    for line in lines[3:]:
        ordering.record_dropout(world.komy, line.id)
    ordering.supplier_decides(world.supplier_actor(), order.id, "accept")
    delivery.mark_delivered(world.pickup_actor(), order.id)
    order.refresh_from_db()
    return order, lines[:3]


def test_ac3_q090_tasks_for_every_line_not_marked_collected(world):
    chick_world(world)
    order, (a, b, c) = three_line_order(world)
    komy_mark(world, order, a, 17, 30, False)
    komy_mark(world, order, c, 17, 40, True)
    checks_at(order, 18, 1)
    assert len(sms_to(world.supplier1.phone, "party.chicks_report_missing")) == 1
    assert {t.line_id for t in call_tasks(order)} == {a.id, b.id}
    clock.set(at(order, 18, 50))
    evening.record_call_outcome(world.komy, task_of(b).id, CallTask.OUTCOME_REACHED)
    checks_at(order, 19, 1)
    assert alerted_refs(order, "chick_calls_overdue") == {a.ref}
    checks_at(order, 21, 1)
    assert alerted_refs(order, "chick_take_back_unconfirmed") == {a.ref, b.ref}
    assert [state(x) for x in (a, b, c)] == ["not_collected_take_back_unconfirmed"] * 2 + ["collected"]


# ------------------------------------------------------------------- AC4


def test_ac4_komy_marks_before_any_report_and_other_roles_are_refused(world):
    chick_world(world)
    (order, lines), (other, other_lines) = delivered_chick_orders(world, [
        dict(lines=10, group=world.group1), dict(lines=10, group=world.group2)])
    komy_mark(world, order, lines[0], 17, 30, True)
    with policy.system_scope("test"):
        mark = CollectionMark.objects.get(line=lines[0])
    assert (mark.source, mark.actor_role, mark.at) == ("komy_on_agrovet_word", "komy", at(order, 17, 30))
    assert not EndOfDayReport.objects.filter(order=order).exists()

    clock.set(at(order, 17, 35))
    before = AccessLog.objects.filter(outcome="refused").count()
    for actor in (world.helper_actor(), world.supplier_actor(), world.pickup_actor(world.agrovet2)):
        with pytest.raises(policy.Refused):
            delivery.mark_collection(actor, lines[1].id, True)
        with pytest.raises(policy.Refused):
            evening.komy_mark(actor, lines[1].id, True)
    assert AccessLog.objects.filter(outcome="refused").count() >= before + 6
    assert refresh(lines[1]).collection == ""

    # collected back to not collected: refused for anyone, and logged
    for fn in (lambda: delivery.mark_collection(world.pickup_actor(), lines[0].id, False),
               lambda: evening.komy_mark(world.komy, lines[0].id, False)):
        with pytest.raises(ordering.OrderRefused, match="never changed back"):
            fn()
    assert AccessLog.objects.filter(outcome="refused", action="chicks.mark", record_id=str(lines[0].id)).count() == 2
    assert refresh(lines[0]).collection == "collected"


# ------------------------------------------------------------------- AC5


def test_ac5_cut_off_minutes_are_inclusive(world):
    chick_world(world)
    (r1800, l1), (r1801, l2), (calls, l3), (take, l4) = delivered_chick_orders(world, [dict(lines=10)] * 4)
    report_at(world, r1800, l1, 18, 0, collected_indexes=range(10))
    assert not EndOfDayReport.objects.get(order=r1800).late
    report_at(world, r1801, l2, 18, 1, collected_indexes=range(10))
    assert EndOfDayReport.objects.get(order=r1801).late
    for o, ls in ((calls, l3), (take, l4)):
        report_at(world, o, ls, 17, 0, collected_indexes=range(8))
    checks_at(r1800, 18, 1)
    assert alerts_for(r1800, "chick_report_missing") == []
    assert len(alerts_for(r1801, "chick_report_missing")) == 1

    t8, t9 = task_of(l3[8]), task_of(l3[9])
    clock.set(at(calls, 19, 0))
    evening.record_call_outcome(world.komy, t8.id, CallTask.OUTCOME_REACHED)
    clock.set(at(calls, 19, 1))
    evening.record_call_outcome(world.komy, t9.id, CallTask.OUTCOME_REACHED)
    assert (task_of(l3[8]).outcome_late, task_of(l3[9]).outcome_late) == (False, True)

    clock.set(at(take, 21, 0))
    assert evening.confirm_take_back(world.supplier_actor(), l4[8].id) is False
    clock.set(at(take, 21, 1))
    assert evening.confirm_take_back(world.supplier_actor(), l4[9].id) is True


def test_ac5_gap_between_cut_off_and_check_run(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    # (a) the agrovet reports at 18:02, before the held 18:00 check runs
    report = report_at(world, order, lines, 18, 2, collected_indexes=range(7))
    assert report.late
    assert supplier_sms(world) == [] and komy_sms("party.chicks_uncollected") == [] and call_tasks(order) == []
    checks_at(order, 18, 4)
    assert len(alerts_for(order, "chick_report_missing")) == 1
    assert len(supplier_sms(world)) == 1 and komy_sms("party.chicks_uncollected") == []
    tasks = {t.line_id: t for t in call_tasks(order)}
    assert len(tasks) == 10
    assert all(tasks[line.id].outcome == NO_CALL for line in lines[:7])
    assert all(tasks[line.id].outcome == "" for line in lines[7:])
    # (b) komy's outcome at 19:02 is after the cut-off
    clock.set(at(order, 19, 2))
    evening.record_call_outcome(world.komy, tasks[lines[7].id].id, CallTask.OUTCOME_REACHED)
    checks_at(order, 19, 4)
    assert alerted_refs(order, "chick_calls_overdue") == {line.ref for line in lines[7:]}
    # (c) take-back of line 9 at 20:50, of line 10 at 21:02
    clock.set(at(order, 20, 50))
    evening.confirm_take_back(world.supplier_actor(), lines[8].id)
    clock.set(at(order, 21, 2))
    evening.confirm_take_back(world.supplier_actor(), lines[9].id)
    checks_at(order, 21, 4)
    assert alerted_refs(order, "chick_take_back_unconfirmed") == {lines[7].ref, lines[9].ref}


# ------------------------------------------------------------------- AC6


def test_ac6_taken_back_line_cannot_be_marked_collected_and_unmarked_lines_only_after_21_00(world):
    chick_world(world)
    (order, lines), (unreported, u_lines) = delivered_chick_orders(world, [dict(lines=10), dict(lines=10)])
    x = lines[9]
    report_at(world, order, lines, 17, 0, collected_indexes=range(9))
    clock.set(at(order, 20, 0))
    assert evening.confirm_take_back(world.supplier_actor(), x.id) is False
    with pytest.raises(ordering.OrderRefused, match="can no longer be marked collected"):
        agrovet_mark(world, order, x, 20, 30, True)
    with pytest.raises(ordering.OrderRefused, match="can no longer be marked collected"):
        komy_mark(world, order, x, 20, 40, True)
    assert AccessLog.objects.filter(outcome="refused", action="chicks.mark", record_id=str(x.id)).count() == 2
    assert state(x) == "taken_back"
    checks_at(order, 21, 1)
    assert alerts_for(order, "chick_take_back_unconfirmed") == []

    clock.set(at(unreported, 20, 50))
    with pytest.raises(ordering.OrderRefused, match="only after 21:00"):
        evening.confirm_take_back(world.supplier_actor(), u_lines[0].id)
    assert AccessLog.objects.filter(outcome="refused", action="chicks.take_back",
                                    record_id=str(u_lines[0].id)).count() == 1
    clock.set(at(unreported, 21, 10))
    assert evening.confirm_take_back(world.supplier_actor(), u_lines[0].id) is True
    assert refresh(u_lines[0]).take_back_late


# ------------------------------------------------------------------- AC7


def test_ac7_report_after_the_missing_report_path_sets_only_unmarked_lines(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    checks_at(order, 18, 1)
    assert len(supplier_sms(world)) == 1 and len(call_tasks(order)) == 10
    komy_mark(world, order, lines[0], 18, 20, True)
    report = report_at(world, order, lines, 18, 40, collected_indexes={1})
    assert report.late
    assert refresh(lines[0]).collection == "collected"
    assert EventLog.objects.filter(action="chicks.report_entry_without_effect", record_id=str(lines[0].id)).exists()
    assert task_of(lines[1]).outcome == NO_CALL and refresh(lines[1]).collection == "collected"
    assert [refresh(line).collection for line in lines[2:]] == ["not_collected"] * 8
    assert len(supplier_sms(world)) == 1 and komy_sms("party.chicks_uncollected") == []
    assert len(call_tasks(order)) == 10
    checks_at(order, 19, 1)
    assert alerted_refs(order, "chick_calls_overdue") == {line.ref for line in lines[2:]}


# ----------------------------- readiness-009 F-033, answered as Q-091 (Option B)


def test_f033_agrovet_marks_before_18_count_at_the_18_00_check(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    agrovet_mark(world, order, lines[0], 15, 0, True)
    agrovet_mark(world, order, lines[1], 15, 5, False)
    checks_at(order, 18, 1)
    tasks = {t.line_id for t in call_tasks(order)}
    assert lines[0].id not in tasks and lines[1].id in tasks and len(tasks) == 9
    checks_at(order, 19, 1)
    assert lines[0].ref not in alerted_refs(order, "chick_calls_overdue")
    checks_at(order, 21, 1)
    refs = alerted_refs(order, "chick_take_back_unconfirmed")
    assert lines[0].ref not in refs and lines[1].ref in refs and len(refs) == 9


def test_q091_agrovet_direct_mark_change_refused_after_18_without_on_time_report(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    agrovet_mark(world, order, lines[0], 15, 0, False)
    for line, collected in ((lines[0], True), (lines[1], True), (lines[2], False)):
        with pytest.raises(ordering.OrderRefused, match="ask the platform"):
            agrovet_mark(world, order, line, 18, 30, collected)
    assert AccessLog.objects.filter(outcome="refused", action="chicks.mark").count() == 3
    komy_mark(world, order, lines[0], 18, 35, True)  # komy on the agrovet's word instead
    assert refresh(lines[0]).collection == "collected"


def test_after_an_on_time_report_the_agrovet_may_change_not_collected_to_collected(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(9))
    agrovet_mark(world, order, lines[9], 20, 0, True)
    assert refresh(lines[9]).collection == "collected" and task_of(lines[9]).outcome == NO_CALL
    with pytest.raises(ordering.OrderRefused, match="No collection mark changes after 21:00"):
        komy_mark(world, order, lines[9], 21, 1, True)


def test_komy_evening_page_marks_on_the_agrovets_word_and_shows_final_states(world, client):
    from tests.test_task007_rights import komy_client

    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 18, 30))
    c = komy_client(client, world)
    assert f"/komy/orders/{order.id}/evening/" in c.get("/komy/orders/").content.decode()
    page = c.get(f"/komy/orders/{order.id}/evening/").content.decode()
    assert "Mark on the agrovet" in page and lines[0].ref in page
    c.post(f"/komy/orders/{order.id}/evening/", {"line": str(lines[0].id), "mark": "collected"})
    with policy.system_scope("test"):
        mark = CollectionMark.objects.get(line=lines[0])
    assert (mark.source, mark.actor_role) == ("komy_on_agrovet_word", "komy")
    checks_at(order, 18, 1)
    checks_at(order, 21, 1)
    clock.set(at(order, 21, 5))
    page = komy_client(client.__class__(), world).get(f"/komy/orders/{order.id}/evening/").content.decode()
    assert "Not collected, take-back unconfirmed" in page or "not_collected_take_back_unconfirmed" in page


def test_q091_late_report_sets_only_unmarked_lines_and_cannot_flip_a_not_collected_mark(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    agrovet_mark(world, order, lines[0], 15, 0, False)  # the agrovet's own mark before 18:00
    agrovet_mark(world, order, lines[1], 15, 5, True)
    report = report_at(world, order, lines, 18, 30, collected_indexes={0, 2, 3})
    assert report.late
    assert refresh(lines[0]).collection == "not_collected"  # not flipped by the late report
    assert refresh(lines[1]).collection == "collected"
    assert [refresh(line).collection for line in lines[2:4]] == ["collected"] * 2
    assert [refresh(line).collection for line in lines[4:]] == ["not_collected"] * 6
    assert EventLog.objects.filter(action="chicks.report_entry_without_effect",
                                   record_id=str(lines[0].id)).count() == 1
    with policy.system_scope("test"):
        sources = list(CollectionMark.objects.filter(line=lines[0]).values_list("source", flat=True))
    assert sources == ["agrovet"]


def test_q091_komy_on_word_change_after_18_is_event_logged(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    agrovet_mark(world, order, lines[0], 15, 0, False)
    with pytest.raises(ordering.OrderRefused, match="ask the platform"):
        agrovet_mark(world, order, lines[0], 18, 30, True)
    komy_mark(world, order, lines[0], 18, 35, True)
    assert refresh(lines[0]).collection == "collected"
    [event] = EventLog.objects.filter(action="chicks.komy_mark_on_agrovet_word", record_id=str(lines[0].id))
    assert event.detail.get("collected") is True
    with policy.system_scope("test"):
        mark = CollectionMark.objects.filter(line=lines[0]).latest("id")
    assert (mark.source, mark.actor_role, mark.at) == ("komy_on_agrovet_word", "komy", at(order, 18, 35))
