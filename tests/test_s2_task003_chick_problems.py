"""SLICE-002 TASK-003: farmers record dead or sick chicks, suppliers are
suspended on time, and komy sees chick events weekly (Q-081, Q-086 (c),
Q-088 (6) and (7)). Synthetic data; times are East Africa Time."""
import datetime as dt

import pytest
from django.core import mail

from apps.core import clock, policy
from apps.orders import delivery, evening, ordering
from apps.orders.models import DeliveryProblem, SupplierProblemTally
from tests import factories
from tests.chicks import at, chick_world, delivered_chick_order, delivered_chick_orders, entries
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

DEAD, SICK = DeliveryProblem.TYPE_DEAD_CHICKS, DeliveryProblem.TYPE_SICK_CHICKS


def report_at(world, order, lines, hour, minute, collected_indexes):
    clock.set(at(order, hour, minute))
    return evening.submit_report(world.pickup_actor(), order.id, entries(lines, collected_indexes))


def tally(supplier):
    return SupplierProblemTally.objects.filter(supplier=supplier).count()


def record(world, line, when, problem_type=DEAD, quantity=2):
    clock.set(when)
    return delivery.record_problem(world.helper_actor(), line.id, problem_type, quantity)


# ------------------------------------------------------------------- AC1


def test_ac1_helper_records_dead_chicks_seen_by_its_supplier_and_komy_who_contacts_once(world, client):
    from tests.test_task007_rights import komy_client

    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(10))
    clock.set(at(order, 20, 0))
    h = signed_in_client(client, world.helper, "helper")
    page = h.get(f"/farmers/{lines[0].farmer_id}/").content.decode()
    assert 'value="dead_chicks"' in page and 'value="sick_chicks"' in page
    h.post(f"/lines/{lines[0].id}/problem/", {"problem_type": DEAD, "quantity": "6"})
    with policy.system_scope("test"):
        [problem] = DeliveryProblem.objects.filter(order=order)
    assert (problem.problem_type, problem.quantity, problem.late) == (DEAD, 6, False)

    s1 = signed_in_client(client.__class__(), world.supplier1, "supplier")
    page = s1.get("/problems/").content.decode()
    assert "Dead chicks" in page and "quantity 6" in page
    s2 = signed_in_client(client.__class__(), world.supplier2, "supplier")
    assert "dead chicks" not in s2.get("/problems/").content.decode().lower()
    k = komy_client(client.__class__(), world)
    assert "dead_chicks" in k.get("/komy/problems/").content.decode()
    k.post("/komy/problems/", {"problem": str(problem.id)})
    with policy.system_scope("test"):
        problem.refresh_from_db()
    assert problem.komy_contact_at is not None
    with pytest.raises(ordering.OrderRefused, match="already recorded"):
        delivery.record_komy_contact(world.komy, problem.id)


def test_ac1_number_affected_is_required(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(10))
    with pytest.raises(ordering.OrderRefused, match="number of chicks"):
        record(world, lines[0], at(order, 20, 0), quantity=None)


# ------------------------------------------------------------------- AC2


def test_ac2_window_from_the_collected_mark_with_48_00_inside_and_48_01_late(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    report_at(world, order, lines, 17, 0, collected_indexes=range(8))
    clock.set(at(order, 19, 30))
    delivery.mark_collection(world.pickup_actor(), lines[9].id, True)  # collected after the report
    supplier = world.supplier1
    start = tally(supplier)
    base = at(order, 17, 0)
    assert not record(world, lines[0], base + dt.timedelta(hours=47)).late
    assert not record(world, lines[1], base + dt.timedelta(hours=48), SICK).late
    assert not record(world, lines[1], base + dt.timedelta(hours=48, seconds=59)).late
    late = record(world, lines[2], base + dt.timedelta(hours=48, minutes=1))
    assert late.late and late.quantity == 2
    assert tally(supplier) == start + 3

    later = at(order, 19, 30)  # the window starts at 19:30, not at the report
    assert not record(world, lines[9], later + dt.timedelta(hours=48)).late
    assert record(world, lines[9], later + dt.timedelta(hours=48, minutes=1)).late
    assert tally(supplier) == start + 4

    clock.set(base + dt.timedelta(hours=20))
    with pytest.raises(ordering.OrderRefused, match="not collected"):
        delivery.record_problem(world.helper_actor(), lines[8].id, DEAD, 1)


def test_ac2_unmarked_line_of_a_never_reported_order_and_taken_back_and_feed_lines(world):
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    for name in ("18:00", "19:00", "21:00"):
        clock.set(evening.cutoff_end(order, name))
        evening.run_checks()
    start = tally(world.supplier1)
    nine = at(order, 21, 0)
    assert not record(world, lines[0], nine + dt.timedelta(hours=30)).late
    assert tally(world.supplier1) == start + 1
    clock.set(at(order, 21, 10))
    evening.confirm_take_back(world.supplier_actor(), lines[1].id)
    with pytest.raises(ordering.OrderRefused, match="took these chicks back"):
        record(world, lines[1], nine + dt.timedelta(hours=30))
    clock.set(at(order, 20, 0))  # before 21:00 an unmarked line cannot carry one
    with pytest.raises(ordering.OrderRefused, match="marked collected"):
        delivery.record_problem(world.helper_actor(), lines[2].id, DEAD, 1)

    feed = factories.open_order(world)
    farmer = factories.register_farmer(world)
    feed_line = ordering.join(world.helper_actor(), feed.id, farmer.id, 1)
    for problem_type in (DEAD, SICK):
        with pytest.raises(ordering.OrderRefused, match="chick orders"):
            delivery.record_problem(world.helper_actor(), feed_line.id, problem_type, 1)
    assert tally(world.supplier1) == start + 1


def test_ac2_non_prescription_line_cannot_carry_chick_problems(world):
    licensed = factories.make_party(world.komy, "agrovet", ["supplier"], licensed=True)
    factories.post_price(world, supplier=licensed, product=world.vet_item, price="250")
    order = factories.open_order(world, supplier=licensed, product=world.vet_item, locked="240", post=False)
    farmer = factories.register_farmer(world)
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 1)
    with pytest.raises(ordering.OrderRefused, match="chick orders"):
        delivery.record_problem(world.helper_actor(), line.id, SICK, 1)


# ------------------------------------------------------------------- AC3


def test_ac3_three_on_time_problems_suspend_two_plus_one_late_do_not(world):
    chick_world(world)
    (o1, l1), (o2, l2) = delivered_chick_orders(world, [
        dict(lines=10, group=world.group1, supplier=world.supplier1),
        dict(lines=10, group=world.group2, supplier=world.supplier2),
    ])
    report_at(world, o1, l1, 17, 0, collected_indexes=range(10))
    clock.set(at(o2, 17, 0))
    evening.submit_report(world.pickup_actor(world.agrovet2), o2.id, entries(l2, range(10)))
    soon = at(o1, 20, 0)
    record(world, l1[0], soon, DEAD)
    record(world, l1[1], soon, SICK)
    clock.set(soon)
    delivery.record_problem(world.helper_actor(), l1[2].id, DeliveryProblem.TYPE_LATE)  # another type counts too
    record(world, l2[0], soon, DEAD)
    record(world, l2[1], soon, SICK)
    assert record(world, l2[2], at(o2, 17, 0) + dt.timedelta(hours=49), DEAD).late
    assert ordering.is_suspended(world.supplier1) and not ordering.is_suspended(world.supplier2)

    product = o1.product
    for supplier, refused in ((world.supplier1, True), (world.supplier2, False)):
        factories.post_price(world, supplier=supplier, product=product, price="100.00", delivery="500.00")
        draft = ordering.create_draft(world.supplier_actor(supplier), group=world.group1, product=product,
                                      locked_price=95, delivery_cost=500,
                                      delivery_date=clock.today_eat() + dt.timedelta(days=10), minimum_quantity=25)
        if refused:
            with pytest.raises(ordering.OrderRefused, match="suspended"):
                ordering.open_order(world.supplier_actor(supplier), draft.id)
        else:
            assert ordering.open_order(world.supplier_actor(supplier), draft.id).state == "open"


# ------------------------------------------------------------------- AC4


def test_ac4_weekly_digest_lists_every_chick_event_of_the_week(world):
    chick_world(world)
    (uncollected, ul), (missing, ml), (late_report, ll) = delivered_chick_orders(world, [dict(lines=10)] * 3)
    report_at(world, uncollected, ul, 17, 0, collected_indexes=range(8))
    report_at(world, late_report, ll, 19, 0, collected_indexes=range(10))
    for name in ("18:00", "19:00", "21:00"):
        clock.set(evening.cutoff_end(uncollected, name))
        evening.run_checks()
    clock.set(at(uncollected, 21, 30))
    evening.confirm_take_back(world.supplier_actor(), ul[8].id)  # late; ul[9] never confirmed
    base = at(uncollected, 17, 0)
    record(world, ul[0], base + dt.timedelta(hours=10), DEAD, 4)
    record(world, ul[1], base + dt.timedelta(hours=11), SICK, 3)
    record(world, ul[2], base + dt.timedelta(hours=49), DEAD, 5)
    record(world, ul[3], base + dt.timedelta(hours=50), SICK, 1)

    delivery_date = uncollected.delivery_date
    week_start = delivery_date - dt.timedelta(days=delivery_date.weekday())
    assert (base + dt.timedelta(hours=50)).astimezone(clock.EAT).date() < week_start + dt.timedelta(days=7)
    digest = delivery.weekly_digest(week_start)

    u, m, lr = str(uncollected.id), str(missing.id), str(late_report.id)
    assert {"order": u, "lines": 2} in digest["chick_uncollected_lines"]
    assert {"order": m, "lines": 10} in digest["chick_uncollected_lines"]
    assert digest["chick_reports_missing"] == [m]
    assert digest["chick_reports_late"] == [lr]
    assert {"order": u, "line": ul[8].ref} in digest["chick_take_back_late"]
    assert {"order": u, "line": ul[9].ref} in digest["chick_take_back_missing"]
    assert len([r for r in digest["chick_take_back_missing"] if r["order"] == m]) == 10
    on_time = sorted((r["type"], r["chicks"]) for r in digest["chick_problems_on_time"])
    late = sorted((r["type"], r["chicks"]) for r in digest["chick_problems_late"])
    assert on_time == [(DEAD, 4), (SICK, 3)] and late == [(DEAD, 5), (SICK, 1)]

    mail.outbox.clear()
    clock.set(clock.start_of_day_eat(week_start + dt.timedelta(days=7)) + dt.timedelta(hours=8))
    delivery.send_weekly_digest(week_start)
    [email] = [e for e in mail.outbox if "weekly digest" in e.subject]
    for key in ("chick uncollected lines", "chick reports missing", "chick reports late", "chick take back missing",
                "chick take back late", "chick problems on time", "chick problems late"):
        assert key in email.body
    for line in ul:
        assert line.farmer.name not in email.body
