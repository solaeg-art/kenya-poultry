"""SLICE-002 TASK-004: new chick records follow the existing deletion,
retention and language rules (05 Retention table, ADR-007, NFR-006).
Synthetic data only."""
import datetime as dt
import re

import pytest

from apps.core import buildchecks, clock, policy
from apps.core.models import Alert, WeeklyDigest
from apps.farmers.models import CallTask, Phone
from apps.orders import delivery, evening
from apps.orders.models import (
    CollectionMark,
    DeliveryProblem,
    EndOfDayReport,
    EveningCheck,
    UncollectedChickAlert,
)
from apps.privacy import pilot, retention
from apps.privacy.models import DeidentifiedRecord
from apps.sms import catalogue, segments
from apps.sms.models import OutboxMessage, SmsMessage
from tests.chicks import at, call_tasks, chick_world, delivered_chick_order, entries
from tests.test_task001_access import signed_in_client
from tests.test_task007_rights import delete, every_text_value

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

NEW_TEMPLATES = ("order.joined_chicks", "order.went_ahead_chicks", "order.delivery_notice_chicks",
                 "party.chicks_uncollected", "party.chicks_report_missing")


def evening_with_every_record_kind(world):
    """A 10-line chick order. Farmers A (line 8) and B (line 9) are left
    uncollected by the 17:00 report, get call outcomes, are then collected,
    and each reports dead chicks. The checks run and a digest is kept."""
    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 17, 0))
    evening.submit_report(world.pickup_actor(), order.id, entries(lines, range(8)))
    tasks = {t.line_id: t for t in call_tasks(order)}
    for name in ("18:00", "19:00"):  # the 19:00 alert names both open lines
        clock.set(evening.cutoff_end(order, name))
        evening.run_checks()
    clock.set(at(order, 19, 10))
    for line in lines[8:]:
        evening.record_call_outcome(world.komy, tasks[line.id].id, CallTask.OUTCOME_REACHED,
                                    note="Synthetic note: farmer on the way")
    clock.set(at(order, 19, 30))
    delivery.mark_collection(world.pickup_actor(), lines[8].id, True)
    delivery.mark_collection(world.pickup_actor(), lines[9].id, True)
    clock.set(at(order, 20, 0))
    for line in lines[8:]:
        delivery.record_problem(world.helper_actor(), line.id, DeliveryProblem.TYPE_DEAD_CHICKS, 3)
    clock.set(evening.cutoff_end(order, "21:00"))
    evening.run_checks()
    week = order.delivery_date - dt.timedelta(days=order.delivery_date.weekday())
    clock.set(clock.start_of_day_eat(week + dt.timedelta(days=7)) + dt.timedelta(hours=8))
    delivery.send_weekly_digest(week)
    return order, lines


def delete_farmer(world, farmer):
    farmer.test_phone = phone_of(farmer)
    return delete(world, farmer)


def outlive_parents(order):
    """Parent records live longer, so a child is purged on its own date and
    not by cascade."""
    from apps.orders.models import GroupOrder, OrderLine

    far = clock.today_eat() + dt.timedelta(days=4000)
    with policy.system_scope("test"):
        GroupOrder.objects.filter(id=order.id).update(retain_until=far)
        OrderLine.objects.filter(order=order).update(retain_until=far)


def phone_of(farmer):
    with policy.system_scope("test"):
        return Phone.objects.get(farmer=farmer).number


# ------------------------------------------------------------------- AC1


def test_ac1_deletion_leaves_each_new_concept_as_the_retention_table_states(world):
    order, lines = evening_with_every_record_kind(world)
    a = lines[8]
    with policy.system_scope("test"):
        assert CollectionMark.objects.filter(line=a).count() == 2
        [task] = CallTask.objects.filter(farmer=a.farmer, reason=CallTask.REASON_UNCOLLECTED_CHICKS)
        assert task.note and task.called_at and task.line_id == a.id
    alert = UncollectedChickAlert.objects.get(order=order)
    assert alert.uncollected_lines == 2

    delete_farmer(world, a.farmer)

    with policy.system_scope("test"):
        assert not CollectionMark.objects.filter(line_id=a.id).exists()
        assert not CallTask.objects.filter(farmer_id=a.farmer_id).exists()
        kept = [t for t in CallTask.objects.filter(deidentified=True, reason=CallTask.REASON_UNCOLLECTED_CHICKS)]
        assert len(kept) == 1
        t = kept[0]
        assert (t.farmer_id, t.line_id, t.note, t.called_at, t.outcome_at) == (None, None, "", None, None)
        assert t.outcome == CallTask.OUTCOME_REACHED
        assert t.created_at == clock.start_of_day_eat(clock.quarter_start(task.created_at))
        # the other farmer's task is untouched
        assert CallTask.objects.filter(line=lines[9], deidentified=False).count() == 1
        assert not DeliveryProblem.objects.filter(farmer_id=a.farmer_id).exists()
    alert.refresh_from_db()
    assert (alert.uncollected_lines, alert.uncollected_chicks) == (2, 6)
    assert {f.name for f in UncollectedChickAlert._meta.get_fields()} >= {"report_at", "uncollected_lines"}
    assert not any(f.name in ("farmer", "line") for f in UncollectedChickAlert._meta.get_fields())
    problems = DeidentifiedRecord.objects.filter(kind=DeidentifiedRecord.KIND_PROBLEM)
    assert [r.fields for r in problems] == [{"problem_type": "dead_chicks"}]
    assert problems[0].quarter == clock.quarter_start(at(order, 20, 0))
    assert EndOfDayReport.objects.filter(order=order).exists() and EveningCheck.objects.filter(order=order).count() == 3


# ------------------------------------------------------------------- AC2


def test_ac2_no_kept_record_identifies_the_deleted_farmers_and_report_figures_hold(world):
    order, lines = evening_with_every_record_kind(world)
    victims = lines[8:]
    identifiers = []
    for line in victims:
        identifiers += [str(line.farmer_id), str(line.id), line.farmer.name, phone_of(line.farmer)]
    refs = [line.ref for line in victims]
    with policy.system_scope("test"):
        chick_alert_text = " ".join(a.message for a in Alert.objects.filter(kind__startswith="chick_"))
    assert any(ref in chick_alert_text for ref in refs)  # named before deletion
    day = order.delivery_date + dt.timedelta(days=7)
    before = pilot.report(day)

    for line in victims:
        delete_farmer(world, line.farmer)

    for table, column, value in every_text_value():
        for ident in identifiers:
            assert ident not in value, (table, column)
    with policy.system_scope("test"):
        texts = [a.message for a in Alert.objects.filter(kind__startswith="chick_")]
        texts += [m.body for m in OutboxMessage.objects.filter(template_id="ops.alert")]
        texts += [m.body for m in SmsMessage.objects.filter(template_id="ops.alert")]
    texts += [str(d.content) for d in WeeklyDigest.objects.all()]
    for text in texts:
        for ref in refs:
            assert not re.search(rf"\b{ref}\b", text), text
    with policy.system_scope("test"):
        for task in CallTask.objects.filter(reason=CallTask.REASON_UNCOLLECTED_CHICKS, deidentified=True):
            assert task.created_at == clock.start_of_day_eat(clock.quarter_start(task.created_at))
    assert pilot.report(day) == before


# ------------------------------------------------------------------- AC3


def test_ac3_new_records_get_retain_until_at_write_and_the_nightly_purge_covers_them(world):
    order, lines = evening_with_every_record_kind(world)
    outlive_parents(order)
    models = [CollectionMark, EndOfDayReport, UncollectedChickAlert, EveningCheck]
    with policy.system_scope("test"):
        for model in models:
            assert model._base_manager.exists() and not model._base_manager.filter(retain_until__isnull=True).exists()
        tasks = CallTask.objects.filter(reason=CallTask.REASON_UNCOLLECTED_CHICKS)
        assert tasks.exists() and all(t.retain_until for t in tasks)
    assert set(models) <= set(retention.retained_models())

    with policy.system_scope("test"):
        keep_until = clock.today_eat() + dt.timedelta(days=3 * 365)
        old_until = clock.today_eat() + dt.timedelta(days=1)
        for model in models:
            rows = list(model._base_manager.order_by("pk"))
            model._base_manager.filter(pk=rows[0].pk).update(retain_until=old_until)
            model._base_manager.exclude(pk=rows[0].pk).update(retain_until=keep_until)
    clock.set(clock.start_of_day_eat(old_until + dt.timedelta(days=1)) + dt.timedelta(hours=1))
    retention.purge_past_retention()
    with policy.system_scope("test"):
        for model in models:
            assert not model._base_manager.filter(retain_until__lt=clock.today_eat()).exists(), model
        assert CollectionMark.objects.exists()  # one day short of its date: kept
    assert retention.records_past_retention() == 0


def test_ac3_one_day_short_is_kept(world):
    order, _ = evening_with_every_record_kind(world)
    outlive_parents(order)
    report = EndOfDayReport.objects.get(order=order)
    clock.set(clock.start_of_day_eat(report.retain_until) + dt.timedelta(hours=1))
    retention.purge_past_retention()
    assert EndOfDayReport.objects.filter(id=report.id).exists()
    clock.set(clock.start_of_day_eat(report.retain_until + dt.timedelta(days=1)) + dt.timedelta(hours=1))
    retention.purge_past_retention()
    assert not EndOfDayReport.objects.filter(id=report.id).exists()


# ------------------------------------------------------------------- AC4


def test_ac4_build_check_fails_on_a_template_without_swahili_and_passes_without_the_probe():
    assert buildchecks.every_template_language_violations() == []
    assert buildchecks.screen_text_violations() == []
    probe = {**catalogue.TEMPLATES, "probe.chicks": {"farmer": False, "order": False, "en": "Probe", "sw": ""}}
    assert buildchecks.every_template_language_violations(probe) == ["probe.chicks lacks its sw version"]
    assert buildchecks.screen_text_violations({"CHICK_NOTE_PROBE": {"en": "x", "sw": ""}}) == [
        "CHICK_NOTE_PROBE lacks sw"]


def test_ac4_new_chick_order_sms_carry_the_role_line_within_3_segments():
    for template_id in NEW_TEMPLATES:
        t = catalogue.TEMPLATES[template_id]
        assert t["en"].strip() and t["sw"].strip(), template_id
        values = {**catalogue.keyword_values("en"), **catalogue.SAMPLE}
        for lang in ("en", "sw"):
            body = t[lang].format(**{**values, **catalogue.keyword_values(lang), "role_line": catalogue.ROLE_LINE[lang]})
            if t["order"]:
                assert catalogue.ROLE_LINE[lang] in body
            assert segments.count(body) <= 3, (template_id, lang)
    assert buildchecks.segment_violations() == [] and buildchecks.catalogue_completeness_violations() == []


# ------------------------------------------------------------------- AC5


def test_ac5_every_new_order_screen_shows_the_full_role_statement(world, client):
    from tests.test_task007_rights import komy_client

    chick_world(world)
    order, lines = delivered_chick_order(world, lines=10)
    clock.set(at(order, 17, 0))
    full = catalogue.ROLE_STATEMENT["en"]
    pages = []
    pages.append(signed_in_client(client, world.agrovet1, "pickup").get(f"/orders/{order.id}/"))  # report form
    evening.submit_report(world.pickup_actor(), order.id, entries(lines, range(8)))
    pages.append(signed_in_client(client.__class__(), world.supplier1, "supplier").get(f"/orders/{order.id}/"))
    pages.append(signed_in_client(client.__class__(), world.agrovet1, "pickup").get(f"/orders/{order.id}/"))
    pages.append(komy_client(client.__class__(), world).get(f"/komy/orders/{order.id}/evening/"))
    for response in pages:
        assert response.status_code == 200
        assert full in response.content.decode().replace("&#x27;", "'")
