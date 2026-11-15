"""TASK-007: data rights within 14 days, deletion with de-identification,
re-identification joins, the pilot report for any date and support answer
times. Synthetic data only."""
import csv
import datetime as dt
import io
from decimal import Decimal

import pytest
from django.db import connection

from apps.core import clock, policy
from apps.core.models import DELETED_SUBJECT, AccessLog, Alert, EventLog, Holiday
from apps.farmers import registration
from apps.farmers.models import CallTask, Farmer, HelperChoice, IdentityCallRecord, MembershipPeriod, Phone
from apps.orders import delivery, ordering
from apps.orders.models import CorrectionNote, DeliveryProblem, Deposit, GroupOrder, OrderLine
from apps.privacy import deletion, pilot, rights, support
from apps.privacy.models import (
    DailyPilotTotals,
    DataSubjectRequest,
    DeidentifiedLine,
    DeidentifiedRecord,
    DeletionCheck,
    SupportRequest,
)
from apps.sms import inbound
from apps.sms import standin as sms
from apps.sms.models import OutboxMessage, SmsMessage
from tests import factories
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def code_for(farmer):
    factories.deliver_outbox()
    body = [m.body for m in sms.messages_to(farmer.test_phone) if "check code is" in m.body][-1]
    return body.split("code is ")[1][:6]


def verified_request(world, farmer, request_type, channel="call", actor=None):
    req = rights.log_request(actor or world.komy, farmer_id=farmer.id, request_type=request_type, channel=channel)
    rights.verify(world.komy, req.id, code_for(farmer))
    return req


def R(request_id):
    with policy.system_scope("test"):
        return DataSubjectRequest.objects.get(id=request_id)


# ------------------------------------------------------------------- AC1


def test_ac1_access_requests_by_each_channel_answered_within_14_days(world):
    received = clock.now()
    for channel in ("sms", "call", "helper"):
        for _ in range(3):
            farmer = factories.register_farmer(world)
            actor = world.helper_actor() if channel == "helper" else world.komy
            req = rights.log_request(actor, farmer_id=farmer.id, request_type="access", channel=channel)
            assert R(req.id).received_at == received and R(req.id).channel == channel
            with pytest.raises(rights.RequestRefused):
                rights.answer_access(world.komy, req.id)          # not before verification
            rights.verify(world.komy, req.id, code_for(farmer))
            clock.advance(days=1)
            rights.answer_access(world.komy, req.id)
            r = R(req.id)
            assert r.done_at - r.received_at <= dt.timedelta(days=14)
            summary = [m.body for m in sms.messages_to(farmer.test_phone)]
            factories.deliver_outbox()
            assert any("Your data:" in m.body and farmer.name in m.body for m in sms.messages_to(farmer.test_phone))
            assert str(farmer.flock_size) not in "".join(m.body for m in sms.messages_to(farmer.test_phone)
                                                         if "Your data:" in m.body)
            clock.set(received)
            del summary


def test_ac1_wrong_code_verifies_nothing(world):
    farmer = factories.register_farmer(world)
    req = rights.log_request(world.komy, farmer_id=farmer.id, request_type="access", channel="call")
    real = code_for(farmer)
    with pytest.raises(rights.RequestRefused):
        rights.verify(world.komy, req.id, "000000" if real != "000000" else "111111")
    assert R(req.id).verified_at is None


def test_ac1_open_verified_deletion_alerts_on_day_12(world):
    farmer = factories.register_farmer(world)
    req = verified_request(world, farmer, "deletion")
    clock.advance(days=11, hours=23)
    assert rights.check_deadlines() == 0
    clock.advance(hours=1)
    assert rights.check_deadlines() == 1
    assert rights.check_deadlines() == 0
    alert = Alert.objects.get(kind="deletion_overdue")
    assert str(req.id) in alert.message and farmer.name not in alert.message


def test_ac1_party_requests_use_the_same_log(world):
    req = rights.log_party_request(world.komy, party_id=world.helper.id, request_type="access", channel="call")
    assert R(req.id).party_id == world.helper.id and R(req.id).farmer_id is None


# ------------------------------------------------------------------- AC2


def test_ac2_profile_corrected_in_place_and_transaction_by_note(world):
    farmer = factories.register_farmer(world, flock=120)
    order = factories.open_order(world)
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 8)
    req = verified_request(world, farmer, "correction")
    clock.advance(days=3)
    rights.correct_profile(world.komy, req.id, {"location": "Synthetic Ward East", "flock_size": "180"})
    with policy.system_scope("test"):
        f = Farmer.objects.get(id=farmer.id)
    assert f.location == "Synthetic Ward East" and f.flock_size == 180
    entry = EventLog.objects.get(action="farmer.corrected")
    assert entry.detail == {"fields": ["flock_size", "location"]} and "180" not in str(entry.detail)
    with policy.system_scope("test"):
        assert OutboxMessage.objects.filter(farmer_id=farmer.id, template_id="rights.corrected").count() == 1
    assert R(req.id).done_at - R(req.id).received_at <= dt.timedelta(days=14)

    req2 = verified_request(world, farmer, "correction")
    note = rights.correct_transaction(world.komy, req2.id, line.id, "Farmer ordered 6, not 8", corrected_quantity=6)
    with policy.system_scope("test"):
        line.refresh_from_db()
        assert line.quantity == 8                                   # original kept
        assert CorrectionNote.objects.get(id=note.id).at == clock.now()


# ------------------------------------------------- AC3 and AC4 fixture


@pytest.fixture
def small_group_world(world):
    """Small groups with orders, problems, refunds, call tasks, support and
    identity-call records; a thin quarter with one feed order; two farmers
    to delete in it."""
    order = factories.open_order(world, minimum=10)
    farmers = [factories.register_farmer(world) for _ in range(11)]
    lines = [ordering.join(world.helper_actor(), order.id, f.id, 2 + i % 3) for i, f in enumerate(farmers)]
    for line in lines[:2]:
        delivery.record_deposit(world.supplier_actor(), line.id, "200")
    clock.set(order.close_at)
    ordering.close_due()
    delivery.mark_delivered(world.pickup_actor(), order.id)
    delivery.mark_collection(world.pickup_actor(), lines[0].id, collected=True)
    delivery.record_problem(world.helper_actor(), lines[0].id, "short", 1)
    delivery.record_problem(world.helper_actor(), lines[1].id, "late")
    victims = farmers[:2]
    for f in victims:
        inbound.handle(f"STOP-{f.id}", f.test_phone, "STOP")              # call task
        registration.record_identity_call(world.komy, f.id, "number_change", "confirmed", note="synthetic note")
        support.log_request(world.komy, channel="call", category="order", summary="synthetic summary", farmer_id=f.id)
    note_req = verified_request(world, victims[0], "correction")
    rights.correct_transaction(world.komy, note_req.id, lines[0].id, "synthetic note")
    # Refused attempt naming the farmer, so an access-log entry exists.
    other = factories.make_party(world.komy, "helper", ["helper"])
    with pytest.raises(policy.Refused):
        policy.farmer_card(world.helper_actor(other), victims[0].id)
    return {"order": order, "farmers": farmers, "lines": lines, "victims": victims}


def delete(world, farmer):
    req = verified_request(world, farmer, "deletion")
    rights.schedule_deletion(world.komy, req.id)
    factories.deliver_outbox()
    assert deletion.run_scheduled() == 1
    return req


def every_text_value():
    """Every text value in the database, as a backup would hold it."""
    with connection.cursor() as cursor:
        cursor.execute("""SELECT table_name, column_name FROM information_schema.columns
                          WHERE table_schema='public' AND data_type IN ('text','character varying','jsonb','uuid')""")
        cols = cursor.fetchall()
        for table, column in cols:
            cursor.execute(f'SELECT "{column}"::text FROM "{table}" WHERE "{column}" IS NOT NULL')
            for (value,) in cursor.fetchall():
                yield table, column, value


# ------------------------------------------------------------------- AC3


def test_ac3_deletion_matches_the_retention_table_for_every_concept(small_group_world, world):
    s = small_group_world
    victim = s["victims"][0]
    report_before = pilot.report(clock.today_eat())
    with policy.system_scope("test"):
        ids = {
            "phone": list(Phone.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "helper_choice": list(HelperChoice.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "periods": list(MembershipPeriod.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "lines": list(OrderLine.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "notes": list(CorrectionNote.objects.filter(line__farmer_id=victim.id).values_list("id", flat=True)),
            "problems": list(DeliveryProblem.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "deposits": list(Deposit.objects.filter(line__farmer_id=victim.id).values_list("id", flat=True)),
            "sms": list(SmsMessage.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "tasks": list(CallTask.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "calls": list(IdentityCallRecord.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
            "support": list(SupportRequest.objects.filter(farmer_id=victim.id).values_list("id", flat=True)),
        }
    totals_before = DailyPilotTotals.objects.count()
    req = delete(world, victim)
    with policy.system_scope("test"):
        # Deleted outright.
        assert not Farmer.objects.filter(id=victim.id).exists()
        assert not Phone.objects.filter(id__in=ids["phone"]).exists()
        assert not HelperChoice.objects.filter(id__in=ids["helper_choice"]).exists()
        assert not MembershipPeriod.objects.filter(id__in=ids["periods"]).exists()
        assert not CorrectionNote.objects.filter(id__in=ids["notes"]).exists()
        assert not OutboxMessage.objects.filter(to_number=victim.test_phone).exists()
        # Order lines replaced by de-identified lines (fresh ids).
        assert not OrderLine.objects.filter(id__in=ids["lines"]).exists()
        deid_lines = list(DeidentifiedLine.objects.all())
        assert len(deid_lines) == len(ids["lines"]) and not {d.id for d in deid_lines} & set(ids["lines"])
        pseudonym = deid_lines[0].pseudonym
        assert deid_lines[0].input_class == "feed" and deid_lines[0].went_ahead
        assert deid_lines[0].quarter == clock.quarter_start(s["order"].opened_at)
        # Kept de-identified, with only the fields the table keeps.
        kinds = {r.kind: r.fields for r in DeidentifiedRecord.objects.filter(pseudonym=pseudonym)}
        assert kinds["flock_band"]["band"] in ("up to 100", "101 to 250", "251 to 500", "over 500")
        assert set(kinds["notice_acceptance"]) == {"notice_version"}
        assert set(kinds["deposit_refund"]) == {"refund_confirmed"}
        assert set(kinds["delivery_problem"]) == {"problem_type"}
        assert not DeliveryProblem.objects.filter(id__in=ids["problems"]).exists()
        assert not Deposit.objects.filter(id__in=ids["deposits"]).exists()
        assert not SmsMessage.objects.filter(id__in=ids["sms"]).exists()
        kept_sms = SmsMessage.objects.filter(deidentified=True)
        assert kept_sms.exists() and not kept_sms.exclude(aggregator_id="").exists()
        assert all(m.farmer_id is None and m.body == "" for m in kept_sms)
        assert not CallTask.objects.filter(id__in=ids["tasks"]).exists()
        task = CallTask.objects.get(deidentified=True)
        assert task.farmer_id is None and task.note == "" and task.reason == "opt_out"
        assert not IdentityCallRecord.objects.filter(id__in=ids["calls"]).exists()
        call = IdentityCallRecord.objects.get(deidentified=True)
        assert call.note == "" and call.farmer_id is None and call.purpose == "number_change"
        assert not SupportRequest.objects.filter(id__in=ids["support"]).exists()
        kept_support = SupportRequest.objects.get(deidentified=True)
        assert kept_support.summary == "" and kept_support.farmer_id is None and kept_support.quarter_received
        accountability = DataSubjectRequest.objects.filter(deidentified=True, request_type="deletion").get()
        assert accountability.farmer_id is None and accountability.days_to_answer is not None
        assert not DataSubjectRequest.objects.filter(id=req.id).exists()
        assert DeletionCheck.objects.get().lender_reads == 0          # no lender reads (financing off)
    # Daily totals written with the de-identification.
    assert DailyPilotTotals.objects.count() >= totals_before + 1
    # Log entries: shared marker, no actor id, quarter times.
    for model in (EventLog, AccessLog):
        manager = model.objects.using("default" if model is EventLog else "audit")
        assert not manager.filter(subject=str(victim.id)).exists()
        marked = manager.filter(subject=DELETED_SUBJECT)
        assert marked.exists()
        for e in marked:
            assert e.actor_id == ""
            local = e.at.astimezone(clock.EAT)
            assert (local.day, local.hour, local.minute) == (1, 0, 0) and local.month in (1, 4, 7, 10)
    # Nothing else in the database names the farmer.
    for table, column, value in every_text_value():
        assert str(victim.id) not in value, (table, column)
        assert victim.test_phone not in value, (table, column)
        assert victim.name not in value, (table, column)
    report_after = pilot.report(clock.today_eat())
    assert report_after == report_before


# ------------------------------------------------------------------- AC4


def test_ac4_reidentification_joins_fail_and_figures_unchanged(small_group_world, world):
    s = small_group_world
    before = pilot.report(clock.today_eat())
    for victim in s["victims"]:
        delete(world, victim)
    after = pilot.report(clock.today_eat())
    assert after == before

    with policy.system_scope("test"):
        deid = list(DeidentifiedLine.objects.all())
        pseudonyms = {d.pseudonym for d in deid}
        assert len(pseudonyms) == 2
        # De-identified lines carry nothing that names an order, group,
        # supplier, agrovet or helper, nor product, price, quantity or date.
        assert {f.name for f in DeidentifiedLine._meta.get_fields()} == {
            "id", "pseudonym", "sequence", "input_class", "went_ahead", "quarter", "retain_until"}
        # Join lines to orders on input type, sequence and quarter: the thin
        # quarter has one feed order, which lost two lines, so each pseudonym
        # matches two candidate deleted farmers, never one.
        for d in deid:
            candidates = [o for o in GroupOrder.objects.filter(product__product_class=d.input_class)
                          if clock.quarter_start(o.opened_at) == d.quarter]
            lost_lines = sum(
                1 for o in candidates
                for _ in range(len(s["farmers"]) - OrderLine.objects.filter(order=o).count())
            )
            assert len(candidates) != 1 or lost_lines >= 2
        # SMS and acceptance rows: no message ids, times coarsened to quarters.
        kept_sms = list(SmsMessage.objects.filter(deidentified=True))
        assert all(m.aggregator_id == "" for m in kept_sms)
        times = {m.at for m in kept_sms}
        assert all(t.astimezone(clock.EAT).day == 1 for t in times)
        for t in times:
            assert SmsMessage.objects.filter(deidentified=True, at=t).count() > 1
        notices = DeidentifiedRecord.objects.filter(kind="notice_acceptance")
        assert notices.count() == 2 and len({(n.quarter, str(n.fields)) for n in notices}) == 1
    # Logs: the subject marker is shared by both deleted farmers and actor
    # ids are gone, so no entry can be gathered into one farmer's history.
    marked = EventLog.objects.filter(subject=DELETED_SUBJECT)
    assert marked.count() > 1 and not marked.exclude(actor_id="").exists()
    assert len({e.at for e in marked}) <= 2
    # Gathering one deleted farmer's history from anything that identifies them.
    for victim in s["victims"]:
        for table, column, value in every_text_value():
            assert str(victim.id) not in value and victim.test_phone not in value and victim.name not in value


# ------------------------------------------------------------------- AC5


def test_ac5_report_reconciles_with_a_hand_count(world, client):
    """Cohort date 31 May 2027; fixture with identified and de-identified
    farmers on both sides of it, including reorders of the same input."""
    clock.set(clock.eat(2027, 4, 5, 9, 0))
    f = [factories.register_farmer(world) for _ in range(12)]
    first = factories.open_order(world, minimum=10)                     # closes 12 Apr: cohort
    for farmer in f[:11]:
        ordering.join(world.helper_actor(), first.id, farmer.id, 2)
    clock.set(first.close_at)
    ordering.close_due()
    clock.set(clock.eat(2027, 6, 7, 9, 0))
    second = factories.open_order(world, minimum=10, locked="3500.00", post=False)   # closes 14 Jun
    for farmer in f[:6] + [f[11]] + [factories.register_farmer(world) for _ in range(3)]:
        ordering.join(world.helper_actor(), second.id, farmer.id, 1)
    held = ordering.create_draft(world.supplier_actor(), group=world.group1, product=world.feed, locked_price=3900,
                                 delivery_cost=100, delivery_date=clock.today_eat() + dt.timedelta(days=12),
                                 minimum_quantity=1)
    held = ordering.open_order(world.supplier_actor(), held.id)
    ordering.cancel_held(world.komy, held.id)
    clock.set(second.close_at)
    ordering.close_due()
    # De-identify two cohort farmers: one who reordered, one who did not.
    delete(world, f[0])
    delete(world, f[8])
    report_date = dt.date(2027, 9, 30)
    clock.set(clock.eat(2027, 9, 30, 12, 0))
    r = pilot.report(report_date)

    # Hand count: identified records plus daily totals, counted directly.
    with policy.system_scope("hand count"):
        went = {o.id: o for o in GroupOrder.objects.filter(state__in=["going_ahead", "delivered"])}
        by_farmer = {}
        for line in OrderLine.objects.filter(order_id__in=went):
            by_farmer.setdefault(line.farmer_id, []).append(line)
    totals = list(DailyPilotTotals.objects.all())
    first_dates = {fid: min(went[l.order_id].close_at for l in ls).astimezone(clock.EAT).date() for fid, ls in by_farmer.items()}
    hand_farmers = len(first_dates) + sum(t.first_orders for t in totals)
    cohort = [fid for fid, d in first_dates.items() if d <= dt.date(2027, 5, 31)]
    reorders = [fid for fid in cohort if len({went[l.order_id].id for l in by_farmer[fid]}) >= 2]
    hand_cohort = len(cohort) + sum(t.cohort_first_orders for t in totals)
    hand_reorders = len(reorders) + sum(t.cohort_reorders for t in totals)
    hand_value = sum((went[l.order_id].locked_price * l.quantity for ls in by_farmer.values() for l in ls), Decimal(0))
    hand_value += sum((t.input_value for t in totals), Decimal(0))
    assert r["farmers_with_group_order"] == hand_farmers == 15
    assert r["cohort_farmers"] == hand_cohort == 11
    assert r["cohort_reorders"] == hand_reorders == 6
    assert r["total_input_value"] == hand_value
    assert r["guardrail_flags"] == [{"order": str(held.id), "outcome": "cancelled"}]
    assert r["orders_ahead_above_reference"] == 0

    from django_otp.plugins.otp_totp.models import TOTPDevice
    from apps.parties.models import Account

    account = Account.objects.get(id=world.komy.account_id)
    client.force_login(account, backend="apps.parties.auth.AccountBackend")
    session = client.session
    session.update({"nk_role": "komy", "nk_started": clock.now().timestamp(), "nk_last_seen": clock.now().timestamp()})
    session.save()
    device = TOTPDevice.objects.create(user=account, name="komy", confirmed=True)
    from django_otp import DEVICE_ID_SESSION_KEY

    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    export = client.get(f"/komy/report/export.csv?date={report_date.isoformat()}")
    assert export.status_code == 200
    rows = list(csv.reader(io.StringIO(export.content.decode())))
    text = export.content.decode()
    assert ["farmers_with_group_order", "15"] in rows
    with policy.system_scope("test"):
        for farmer in Farmer.objects.all():
            assert farmer.name not in text
        for phone in Phone.objects.all():
            assert phone.number not in text


# ------------------------------------------------------------------- AC6


def test_ac6_friday_1700_request_alerts_at_20_working_hours(world):
    clock.set(clock.eat(2027, 1, 15, 17, 0))                      # Friday 17:00
    req = support.log_request(world.helper_actor(), channel="helper", category="order", summary="synthetic")
    expected = clock.eat(2027, 1, 18, 13, 0)                      # 7 h Friday + 13 h Monday
    assert support.alert_due(req.received_at) == expected
    clock.set(expected - dt.timedelta(minutes=5))
    assert support.check_alerts() == 0
    clock.set(expected + dt.timedelta(minutes=5))                 # the job runs every 5 minutes
    assert support.check_alerts() == 1
    assert Alert.objects.get(kind="support_unanswered").at - expected <= dt.timedelta(minutes=15)


def test_ac6_day_before_a_listed_holiday_and_a_holiday_added_while_running(world, client):
    Holiday.objects.create(date=dt.date(2027, 1, 19), name="Synthetic holiday")   # Tuesday
    clock.set(clock.eat(2027, 1, 18, 10, 0))                      # Monday 10:00
    before_holiday = support.log_request(world.komy, channel="call", category="order")
    assert support.alert_due(before_holiday.received_at) == clock.eat(2027, 1, 20, 6, 0)   # 14 h Mon + 6 h Wed

    clock.set(clock.eat(2027, 1, 20, 12, 0))                      # Wednesday 12:00
    running = support.log_request(world.komy, channel="call", category="order")
    assert support.alert_due(running.received_at) == clock.eat(2027, 1, 21, 8, 0)
    # komy adds Thursday as a holiday in the event-logged back-office view.
    from tests.test_task007_rights import komy_client

    c = komy_client(client, world)
    c.post("/komy/holidays/", {"date": "2027-01-21", "name": "Synthetic short-notice holiday"})
    assert Holiday.objects.filter(date=dt.date(2027, 1, 21)).exists()
    assert EventLog.objects.filter(action="holiday.added", record_id="2027-01-21").exists()
    assert support.alert_due(running.received_at) == clock.eat(2027, 1, 22, 8, 0)
    clock.set(clock.eat(2027, 1, 21, 8, 5))
    with policy.system_scope("test"):
        assert SupportRequest.objects.get(id=running.id).alerted_at is None
    support.check_alerts()
    with policy.system_scope("test"):
        assert SupportRequest.objects.get(id=running.id).alerted_at is None   # the new holiday moved it
    clock.set(clock.eat(2027, 1, 22, 8, 5))
    support.check_alerts()
    with policy.system_scope("test"):
        assert SupportRequest.objects.get(id=running.id).alerted_at is not None


def test_ac6_answered_times_recorded(world):
    clock.set(clock.eat(2027, 1, 15, 17, 0))
    req = support.log_request(world.komy, channel="call", category="registration", summary="synthetic")
    clock.set(clock.eat(2027, 1, 18, 9, 0))
    support.answer(world.komy, req.id)
    with policy.system_scope("test"):
        r = SupportRequest.objects.get(id=req.id)
    assert r.answered_at == clock.now() and r.working_hours_to_answer == pytest.approx(16.0)


def komy_client(client, world):
    from django_otp import DEVICE_ID_SESSION_KEY
    from django_otp.plugins.otp_totp.models import TOTPDevice

    from apps.parties.models import Account

    account = Account.objects.get(id=world.komy.account_id)
    device, _ = TOTPDevice.objects.get_or_create(user=account, name="komy", defaults={"confirmed": True})
    client.force_login(account, backend="apps.parties.auth.AccountBackend")
    session = client.session
    now = clock.now().timestamp()
    session.update({"nk_role": "komy", "nk_started": now, "nk_last_seen": now, DEVICE_ID_SESSION_KEY: device.persistent_id})
    session.save()
    return client
