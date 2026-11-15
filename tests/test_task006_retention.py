"""TASK-006: farmers leave and rejoin, records expire on time, and every
ledger action is written before it commits. Staging stand-ins for SMS and
the ledger. Synthetic data only. The restore drill (AC5) is in
tests/test_task006_restore_drill.py."""
import datetime as dt

import pytest

from apps.core import clock, jobs, policy
from apps.core.models import Alert, EventLog, OutageEntry
from apps.farmers import membership, registration
from apps.farmers.models import CallTask, Farmer, MembershipPeriod, OptOut, Phone
from apps.ledger import adapter as ledger_adapter
from apps.ledger import standin as ledger_standin
from apps.ledger.standin import StandInLedger
from apps.ops import monitoring
from apps.orders import ordering
from apps.privacy import retention, rights
from apps.privacy import deletion as deletion_module
from apps.sms import inbound
from apps.sms.models import OutboxMessage, SmsMessage
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def F(farmer_id):
    with policy.system_scope("test"):
        return Farmer.objects.get(id=farmer_id)


def quit_by_sms(farmer, msg_prefix="Q"):
    assert inbound.handle(f"{msg_prefix}1", farmer.test_phone, "QUIT") == "quit_confirmation_sent"
    factories.deliver_outbox()
    from apps.sms import standin

    body = standin.last_to(farmer.test_phone).body
    ref = body.split("YES ")[1].split(".")[0].strip()
    return inbound.handle(f"{msg_prefix}2", farmer.test_phone, f"QUIT YES {ref}")


def ledger_actions(fresh=True):
    return [(e.action, e.ids) for e in StandInLedger().read_from(1) if e.action != "probe"]


# ------------------------------------------------------------------- AC1


def test_ac1_contact_deleted_six_months_after_leaving_by_eat_day(world, fresh_ledger):
    start = clock.eat(2027, 1, 11, 22, 30)                       # late evening EAT
    clock.set(start)
    old = factories.register_farmer(world)
    young = factories.register_farmer(world)
    assert quit_by_sms(old, "O") == "left"
    clock.set(start + dt.timedelta(days=2))
    assert quit_by_sms(young, "Y") == "left"
    # 6 months and 1 day after the old farmer left; 6 months less 1 day for the young one.
    clock.set(clock.eat(2027, 7, 12, 1, 0))
    assert membership.delete_contact_data() == 1
    old_f, young_f = F(old.id), F(young.id)
    assert old_f.name == "" and old_f.contact_deleted_at is not None
    with policy.system_scope("test"):
        assert not Phone.objects.filter(farmer_id=old.id).exists()
        assert Phone.objects.filter(farmer_id=young.id).exists()
    assert young_f.name != ""
    assert ("delete", [str(old.id), *[a for a in ledger_actions() if a[0] == "delete"][0][1][1:]]) in ledger_actions()


def test_ac1_left_time_set_only_by_the_three_routes(world):
    by_sms, by_komy, inactive, canceller, rejoiner, never = (factories.register_farmer(world) for _ in range(6))
    order = factories.open_order(world)
    line = ordering.join(world.helper_actor(), order.id, canceller.id, 2)
    assert inbound.handle("CX", canceller.test_phone, f"CANCEL {line.ref}") == "line_left"
    assert quit_by_sms(by_sms, "S") == "left"
    membership.komy_record_leave(world.komy, by_komy.id)
    with pytest.raises(ValueError):
        membership.komy_mark_inactive(world.komy, inactive.id)      # not yet 12 months
    clock.advance(days=366)
    for f in (inactive, rejoiner, never, canceller):
        pass
    assert membership.send_inactivity_checks() >= 1
    assert inbound.handle("NR", never.test_phone, "HELP") == "help_sent"   # replied, so not marked
    candidates = membership.inactive_candidates()
    assert inactive.id in candidates and never.id not in candidates
    membership.komy_mark_inactive(world.komy, inactive.id)
    with policy.system_scope("test"):
        routes = {f.id: membership.current_period(F(f.id)).left_route for f in (by_sms, by_komy, inactive)}
        assert routes == {by_sms.id: "sms", by_komy.id: "komy_request", inactive.id: "inactivity"}
        assert membership.current_period(F(canceller.id)).left_at is None
        assert membership.current_period(F(never.id)).left_at is None


def test_ac1_rejoin_opens_a_new_period_and_ends_the_old_clock(world):
    farmer = factories.register_farmer(world)
    assert quit_by_sms(farmer, "R") == "left"
    clock.advance(days=100)
    outcome = registration.register(world.helper_actor(), name=farmer.name, county="Nakuru", segment="layer",
                                    flock_size=50, language="en", phone=farmer.test_phone)
    assert outcome.rejoin
    code = factories.code_sent_to(farmer.test_phone)
    assert inbound.handle("RJ", farmer.test_phone, f"{code} ACCEPT") == "rejoined"
    with policy.system_scope("test"):
        periods = list(MembershipPeriod.objects.filter(farmer_id=farmer.id).order_by("joined_at"))
        assert len(periods) == 2 and periods[0].left_at and periods[1].left_at is None
        assert not membership.has_left(F(farmer.id))
    clock.advance(days=200)                                      # past 6 months from the old left date
    assert membership.delete_contact_data() == 0
    assert F(farmer.id).name == farmer.name


# ------------------------------------------------------------------- AC2


def _farmer_with_everything(world, label):
    farmer = factories.register_farmer(world, name=f"Synthetic {label}")
    order = factories.open_order(world)
    line = ordering.join(world.helper_actor(), order.id, farmer.id, 3)
    from apps.orders import delivery

    delivery.record_deposit(world.supplier_actor(), line.id, "100")
    inbound.handle(f"{label}-H", farmer.test_phone, "HELP")
    inbound.handle(f"{label}-STOP", farmer.test_phone, "STOP")
    registration.record_identity_call(world.komy, farmer.id, "number_change", "confirmed")
    from apps.privacy import support

    support.log_request(world.komy, channel="call", category="order", summary="synthetic", farmer_id=farmer.id)
    rights.log_request(world.komy, farmer_id=farmer.id, request_type="access", channel="call")
    return farmer, order


def test_ac2_every_record_has_retain_until_and_the_nightly_run_purges_on_time(world, fresh_ledger):
    t0 = clock.now()
    old, old_order = _farmer_with_everything(world, "Old")
    old_party = factories.make_party(world.komy, "helper", ["helper"])
    clock.set(t0 + dt.timedelta(days=2))
    young, _ = _farmer_with_everything(world, "Young")
    for model in retention.retained_models():
        nulls = model._base_manager.filter(retain_until__isnull=True).count()
        assert nulls == 0, model
    from apps.parties.models import Party

    assert not Party.objects.filter(retain_until__isnull=True).exists()

    # 3 years and 1 day after the old records; 1 day short for the young ones.
    clock.set(clock.start_of_day_eat(clock.add_years(t0.astimezone(clock.EAT).date(), 3) + dt.timedelta(days=1))
              + dt.timedelta(hours=1))
    result = retention.nightly()
    assert retention.records_past_retention() == 0
    with policy.system_scope("test"):
        assert not Farmer.objects.filter(id=old.id).exists()
        assert Farmer.objects.filter(id=young.id).exists()
        assert SmsMessage.objects.filter(farmer_id=young.id).exists()
    assert sum(result["purged"].values()) > 0
    old_party.refresh_from_db()
    assert old_party.tombstoned_at is not None and old_party.contact_name == "" and old_party.organisation
    nightly = EventLog.objects.filter(action="job.retention_nightly").latest("at")
    assert set(nightly.detail) <= {"contact_deleted", "pending_rejoins_lapsed", "parties_tombstoned",
                                   "bodies_reduced", "outbox_purged", "masked_cleared", "purged_total"}
    assert all(isinstance(v, int) for v in nightly.detail.values())
    purge_entries = [e for e in StandInLedger().read_from(1) if e.action == "purge"]
    assert any(str(old.id) in e.ids for e in purge_entries)
    assert not Alert.objects.filter(kind="retention_overdue").exists()


def test_ac2_outbound_bodies_reduced_to_template_after_30_days(world):
    farmer = factories.register_farmer(world)
    factories.deliver_outbox()
    clock.advance(days=31)
    retention.reduce_bodies()
    with policy.system_scope("test"):
        outs = list(SmsMessage.objects.filter(farmer_id=farmer.id, direction="out"))
        assert outs and all(m.body == "" and m.template_id for m in outs)
        assert not OutboxMessage.objects.filter(farmer_id=farmer.id).exists()


# ------------------------------------------------------------------- AC3


def test_ac3_stop_and_aggregator_opt_out_create_call_task_and_withdraw_nothing(world, client):
    from apps.sms import standin

    f1, f2, f3 = (factories.register_farmer(world) for _ in range(3))
    clock.set(clock.eat(2027, 1, 15, 16, 0))                     # a Friday afternoon
    assert inbound.handle("ST1", f1.test_phone, "STOP") == "opted_out"
    standin.opt_out(client, f2.test_phone)
    with policy.system_scope("test"):
        for f, source in ((f1, "stop_reply"), (f2, "aggregator")):
            assert OptOut.objects.filter(phone__farmer_id=f.id, source=source).exists()
            assert Phone.objects.get(farmer_id=f.id).opted_out_at is not None
            task = CallTask.objects.get(farmer_id=f.id)
            assert task.reason == "opt_out" and task.due_at == clock.eat(2027, 1, 19)  # end of Monday
            assert F(f.id).status == Farmer.STATUS_REGISTERED and not membership.has_left(F(f.id))
        assert not CallTask.objects.filter(farmer_id=f3.id).exists()


def test_ac3_quit_alone_records_nothing_until_quit_yes_with_the_ref(world):
    farmer = factories.register_farmer(world)
    assert inbound.handle("QA", farmer.test_phone, "QUIT") == "quit_confirmation_sent"
    with policy.system_scope("test"):
        assert not membership.has_left(F(farmer.id))
    assert inbound.handle("QB", farmer.test_phone, "QUIT YES ZZZZ") == "quit_ref_unknown"
    with policy.system_scope("test"):
        assert not membership.has_left(F(farmer.id))
    factories.deliver_outbox()
    from apps.sms import standin

    confirm = [m.body for m in standin.messages_to(farmer.test_phone) if "To leave the pilot" in m.body][-1]
    ref = confirm.split("YES ")[1].split(".")[0].strip()
    assert inbound.handle("QC", farmer.test_phone, f"quit yes {ref}") == "left"


# ------------------------------------------------------------------- AC4


def test_ac4_ledger_entry_confirmed_before_each_commit(world, fresh_ledger, monkeypatch):
    """Each write-ahead call sees the database change not yet made."""
    seen = []
    real_append = ledger_adapter.append

    def spy(action, ids, payload=None):
        with policy.system_scope("test"):
            if action == "left_date_set":
                seen.append((action, MembershipPeriod.objects.get(id=ids[0]).left_at is None))
            elif action == "rejoined":
                seen.append((action, not MembershipPeriod.objects.filter(id=ids[1]).exists()))
            elif action in ("deidentify", "purge"):
                seen.append((action, Farmer.objects.filter(id=ids[0]).exists()))
            elif action == "delete":
                seen.append((action, F(ids[0]).contact_deleted_at is None))
        return real_append(action, ids, payload)

    monkeypatch.setattr(ledger_adapter, "append", spy)
    a, b, c = (factories.register_farmer(world) for _ in range(3))
    quit_by_sms(a, "LA")                                           # left_date_set
    registration.register(world.helper_actor(), name=a.name, county="Nakuru", segment="layer", flock_size=5,
                          language="en", phone=a.test_phone)
    inbound.handle("LRJ", a.test_phone, f"{factories.code_sent_to(a.test_phone)} ACCEPT")   # rejoined
    factories.register_farmer(world, complete=False)
    clock.advance(days=15)
    registration.purge_unaccepted()                                # purge
    quit_by_sms(b, "LB")
    clock.advance(days=200)
    membership.delete_contact_data()                               # delete
    req = rights.log_request(world.komy, farmer_id=c.id, request_type="deletion", channel="call")
    factories.deliver_outbox()
    from apps.sms import standin

    code = standin.last_to(c.test_phone).body.split("code is ")[1][:6]
    rights.verify(world.komy, req.id, code)
    rights.schedule_deletion(world.komy, req.id)
    factories.deliver_outbox()
    assert deletion_module.run_scheduled() == 1                   # deidentify
    assert {action for action, _ in seen} == {"left_date_set", "rejoined", "purge", "delete", "deidentify"}
    assert all(before for _, before in seen)
    recorded = {e.action for e in StandInLedger().read_from(1)}
    assert {"left_date_set", "rejoined", "purge", "delete", "deidentify"} <= recorded


def test_ac4_ledger_down_fails_closed(world, fresh_ledger):
    quitter, rejoiner, deleted = (factories.register_farmer(world) for _ in range(3))
    quit_by_sms(rejoiner, "PRE")
    registration.register(world.helper_actor(), name=rejoiner.name, county="Nakuru", segment="layer", flock_size=5,
                          language="en", phone=rejoiner.test_phone)
    rejoin_code = factories.code_sent_to(rejoiner.test_phone)
    assert inbound.handle("Q1", quitter.test_phone, "QUIT") == "quit_confirmation_sent"
    factories.deliver_outbox()
    from apps.sms import standin

    ref = standin.last_to(quitter.test_phone).body.split("YES ")[1].split(".")[0].strip()
    req = rights.log_request(world.komy, farmer_id=deleted.id, request_type="deletion", channel="call")
    factories.deliver_outbox()
    rights.verify(world.komy, req.id, standin.last_to(deleted.test_phone).body.split("code is ")[1][:6])
    rights.schedule_deletion(world.komy, req.id)
    factories.deliver_outbox()
    pending = factories.register_farmer(world, complete=False)

    ledger_standin.make_unreachable(True)
    assert inbound.handle("Q2", quitter.test_phone, f"QUIT YES {ref}") == "ledger_down_reply_again"
    assert inbound.handle("RJ2", rejoiner.test_phone, f"{rejoin_code} ACCEPT") == "ledger_down_reply_again"
    with policy.system_scope("test"):
        assert not membership.has_left(F(quitter.id))
        assert MembershipPeriod.objects.filter(farmer_id=rejoiner.id).count() == 1
        assert OutboxMessage.objects.filter(farmer_id=quitter.id, template_id="reply.try_again").count() == 1
        assert OutboxMessage.objects.filter(farmer_id=rejoiner.id, template_id="reply.try_again").count() == 1
    assert deletion_module.run_scheduled() == 0                   # deletion job waits
    clock.advance(days=15)
    with pytest.raises(ledger_adapter.LedgerUnavailable):
        registration.purge_unaccepted()                           # purge job waits (and retries next run)
    with policy.system_scope("test"):
        assert Farmer.objects.filter(id=deleted.id).exists() and Farmer.objects.filter(id=pending.id).exists()

    for _ in range(2):
        monitoring.ledger_probe()
        clock.advance(minutes=1)
    assert not Alert.objects.filter(kind="ledger_down").exists()
    monitoring.ledger_probe()                                     # third failed probe
    assert Alert.objects.filter(kind="ledger_down").count() == 1
    assert OutageEntry.objects.filter(kind="ledger_store", closed_at__isnull=True).count() == 1

    ledger_standin.make_unreachable(False)
    monitoring.ledger_probe()
    assert OutageEntry.objects.filter(kind="ledger_store", closed_at__isnull=True).count() == 0
    assert deletion_module.run_scheduled() == 1                   # resumes when the store returns
    assert registration.purge_unaccepted() == 1


def test_ac4_ledger_outage_over_12_hours_escalates(world):
    ledger_standin.make_unreachable(True)
    for _ in range(3):
        monitoring.ledger_probe()
        clock.advance(minutes=1)
    clock.advance(hours=12)
    monitoring.ledger_probe()
    assert Alert.objects.filter(kind="ledger_down_escalation").count() == 1


def test_ledger_standin_contract(fresh_ledger):
    """The stand-in's minimum contract from the packet, points (1) to (7)."""
    import psycopg
    from django.conf import settings

    ledger = StandInLedger()
    e1 = ledger.append("purge", ["a"], {})
    e2 = ledger.append("delete", ["b"], {"reason": "x"})
    assert (e1.seq, e2.seq) == (1, 2)                                       # (2) gap-free, increasing
    assert [e.entry_id for e in ledger.read_from(2)] == [e2.entry_id]       # (4) read from any number
    assert set(vars(e1)) >= {"seq", "entry_id", "action", "ids", "at", "payload"}   # (5)
    cfg = settings.LEDGER
    with psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname=cfg["PRIMARY_DB"], user=cfg["APP_USER"],
                         password=cfg["APP_PASSWORD"], autocommit=True) as c:
        for sql in ("UPDATE ledger_entry SET action = 'x'", "DELETE FROM ledger_entry", "TRUNCATE ledger_entry",
                    "INSERT INTO ledger_entry VALUES (99, gen_random_uuid(), 'x', '[]', now(), '{}')"):
            with pytest.raises(psycopg.Error):
                c.execute(sql)                                              # (1) append-only for the app
    # (3) a confirmed entry survives a new connection (the append committed).
    assert [e.seq for e in StandInLedger().read_from(1)] == [1, 2]
    assert ledger.copy_new_entries() == 2 and ledger.sequence_check() == []  # (6)
    e3 = ledger.append("purge", ["c"], {})
    ledger.copy_new_entries()
    ledger_standin.inject_gap_in_copy(2)
    assert {"store": "copy", "missing": [2]} in ledger.sequence_check()
    ledger_standin.inject_gap_in_copy(1)
    assert {"store": "copy", "missing": [1, 2]} in ledger.sequence_check()
    ledger_standin.make_unreachable(True)                                   # (7)
    with pytest.raises(ledger_adapter.LedgerUnavailable):
        ledger.append("purge", ["d"], {})
    assert e3.seq == 3


def test_jobs_record_runs_and_heartbeat_alerts(world):
    results = jobs.run_due(only={"order_close", "held_auto_cancel"})
    assert results == {"order_close": True, "held_auto_cancel": True}
    assert jobs.run_due(only={"order_close"}) == {}               # same slot: not run twice
    clock.advance(hours=3)
    jobs.heartbeats()
    assert Alert.objects.filter(kind="job_heartbeat_missed").count() >= 2
