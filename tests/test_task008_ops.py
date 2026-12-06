"""TASK-008: the build-side checks that pass before any real data. AC1 and
AC2 run here against staging and an example configuration; their production
runs wait for the production host (LP-1). Synthetic data only."""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.core import mail

from apps.core import clock, policy
from apps.core.models import Alert, EventLog, OutageEntry
from apps.ops import breach, catalogue_report, inventory, monitoring
from apps.sms import outbox
from apps.sms import standin as sms
from apps.sms.models import OutboxMessage
from tests import factories
from tests.test_task001_access import _shows_number, signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])
ROOT = Path(settings.BASE_DIR)


# ------------------------------------------------------------------- AC1


def test_ac1_inventory_lists_every_component_and_passes_for_kenya():
    config = inventory.load(ROOT / "deploy" / "inventory.example.json")
    rows, problems = inventory.check(config)
    assert problems == []
    assert {r["component"] for r in rows} >= set(inventory.REQUIRED)
    assert all(r["country"] == "KE" for r in rows if r["personal_data"])


def test_ac1_inventory_fails_for_personal_data_outside_kenya(tmp_path):
    config = json.loads((ROOT / "deploy" / "inventory.example.json").read_text())
    config["components"]["backups_and_wal_archive"]["country"] = "DE"
    del config["components"]["ledger_store_copy"]
    rows, problems = inventory.check(config)
    assert any("backups_and_wal_archive" in p and "outside Kenya" in p for p in problems)
    assert any("ledger_store_copy: missing" in p for p in problems)
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(config))
    proc = subprocess.run([sys.executable, "manage.py", "inventory", "--config", str(path)], cwd=ROOT,
                          capture_output=True, text=True, env={**__import__("os").environ,
                                                              "DJANGO_SETTINGS_MODULE": "config.settings.test"})
    assert proc.returncode != 0


def test_ac1_alert_payloads_and_health_page_carry_no_personal_data(world, client):
    farmer = factories.register_farmer(world, name="Synthetic Alert Probe")
    order = factories.open_order(world)
    from apps.orders import ordering

    for _ in range(6):
        with pytest.raises(policy.Refused):
            policy.farmer_card(world.helper_actor(factories.make_party(world.komy, "helper", ["helper"])), farmer.id)
    ordering.join(world.helper_actor(), order.id, farmer.id, 1)
    sms.STATE.fail_all = True
    for minutes in (0, 5, 10, 15):
        clock.advance(minutes=minutes)
        outbox.send_due()
    outbox.check_health()
    monitoring.record_uptime_result(False)
    monitoring.record_uptime_result(False)
    from apps.ledger import standin as ledger_standin

    ledger_standin.make_unreachable(True)
    for _ in range(3):
        monitoring.ledger_probe()
    ledger_standin.make_unreachable(False)
    kinds = set(Alert.objects.values_list("kind", flat=True))
    assert len(kinds) >= 4
    payloads = [a.message for a in Alert.objects.all()] + [m.body + m.subject for m in mail.outbox
                                                           if "platform alert" in m.subject]
    for payload in payloads:
        assert farmer.name not in payload and farmer.test_phone not in payload and not _shows_number(payload, farmer.flock_size)
    health = client.get("/health/")
    assert health.status_code == 200 and health.json() == {"status": "ok"}


# ------------------------------------------------------------------- AC2


def test_ac2_two_failed_checks_alert_and_open_an_outage_closed_on_recovery(client, monkeypatch):
    from django.db import connection

    def broken(*a, **k):
        raise RuntimeError("database unreachable")

    monkeypatch.setattr(connection, "cursor", broken)
    assert client.get("/health/").status_code == 503
    monkeypatch.undo()
    token = settings.UPTIME_TOKEN
    client.post(f"/ops/uptime/{token}/", data=json.dumps({"ok": False}), content_type="application/json")
    assert not OutageEntry.objects.exists()
    clock.advance(minutes=5)
    client.post(f"/ops/uptime/{token}/", data=json.dumps({"ok": False}), content_type="application/json")
    entry = OutageEntry.objects.get(kind="uptime")
    alert = Alert.objects.get(kind="uptime_down")
    assert alert.at - clock.now() <= dt.timedelta(minutes=10) and entry.opened_at == clock.now()
    assert any("uptime_down" in m.subject for m in mail.outbox)
    with policy.system_scope("test"):
        assert OutboxMessage.objects.filter(to_number=settings.KOMY_ALERT_PHONE, template_id="ops.alert").exists()
    clock.advance(minutes=5)
    client.post(f"/ops/uptime/{token}/", data=json.dumps({"ok": True}), content_type="application/json")
    entry.refresh_from_db()
    assert entry.closed_at == clock.now()
    assert client.post("/ops/uptime/wrong/", data="{}", content_type="application/json").status_code == 403


# ------------------------------------------------------------------- AC3


def test_ac3_sms_failure_burst_over_20_percent_opens_an_outage(world, client):
    farmers = [factories.register_farmer(world, complete=False) for _ in range(3)]
    factories.deliver_outbox()
    clock.advance(minutes=31)                                     # earlier sends leave the 30-minute window
    start = clock.now()
    for i in range(12):                                           # 12 sends over 22 minutes, all accepted
        clock.set(start + dt.timedelta(minutes=2 * i))
        outbox.queue_to_farmer(farmers[i % 3], "reply.help", {})
        outbox.send_due()
    with policy.system_scope("test"):
        burst = list(OutboxMessage.objects.filter(template_id="reply.help").order_by("created_at"))
    for n, msg in enumerate(burst[:3], 1):                        # the aggregator reports 3 failures: 25%
        clock.advance(minutes=1)
        sms.delivery_report(client, msg.aggregator_id, "failed")
        result = outbox.check_health()                            # the worker checks every minute
        if n < 3:
            assert not result["opened"] and not OutageEntry.objects.exists()   # 1/12 and 2/12 stay under 20%
    crossed_at = clock.now()
    entry = OutageEntry.objects.get(kind="sms_failure")
    alert = Alert.objects.get(kind="sms_outage")
    assert entry.opened_at - crossed_at <= dt.timedelta(minutes=5) and alert.at == entry.opened_at
    rate, total = outbox.failure_rate()
    assert total == 12 and rate == 0.25


def test_ac3_sms_outage_closes_on_recovery(world):
    farmer = factories.register_farmer(world, complete=False)
    sms.STATE.fail_all = True
    outbox.send_due()
    outbox.check_health()
    assert OutageEntry.objects.filter(kind="sms_failure", closed_at__isnull=True).exists()
    sms.STATE.fail_all = False
    clock.advance(minutes=31)
    for _ in range(3):
        outbox.queue_to_farmer(farmer, "reply.help", {})
    outbox.send_due()
    outbox.check_health()
    assert not OutageEntry.objects.filter(kind="sms_failure", closed_at__isnull=True).exists()


# ------------------------------------------------------------------- AC4


def test_ac4_breach_drill_lost_helper_phone(world, client):
    farmers = [factories.register_farmer(world) for _ in range(5)]
    other_helper = factories.make_party(world.komy, "helper", ["helper"])
    outsider = factories.register_farmer(world, helper=other_helper)
    from django.test import Client

    s1 = signed_in_client(client, world.helper, "helper")
    s2 = signed_in_client(Client(), world.helper, "helper")
    times = {}
    clock.advance(minutes=30)
    times["report"] = clock.now()                                 # the helper phones komy
    record = breach.record_report(world.komy, route="party_report", discovered_at=clock.now() - dt.timedelta(hours=2),
                                  aware_at=clock.now(), summary="Synthetic: helper's phone lost on a bus",
                                  reported_by_party_id=world.helper.id)
    clock.advance(minutes=3)
    breach.revoke_reporter_sessions(world.komy, record.id)
    times["revoked"] = clock.now()
    assert s1.get("/farmers/").status_code == 302 and s2.get("/farmers/").status_code == 302
    clock.advance(minutes=10)
    listed = breach.produce_farmer_list(world.komy, record.id)
    assert set(listed) == {str(f.id) for f in farmers} and str(outsider.id) not in listed
    clock.advance(minutes=20)
    notice = breach.prepare_odpc_notice(world.komy, record.id)
    for name in [f.name for f in farmers]:
        assert name not in notice
    assert "Data subjects likely affected: 5" in notice and "72-hour limit" in notice
    breach.tell_farmers(world.komy, record.id)
    with policy.system_scope("test"):
        told = OutboxMessage.objects.filter(template_id="breach.notice").count()
    assert told == 5
    record.refresh_from_db()
    for step in ("discovered_at", "aware_at", "sessions_revoked_at", "farmers_list_produced_at",
                 "odpc_notice_prepared_at", "farmers_told_at"):
        assert getattr(record, step) is not None, step
    assert record.odpc_notice_prepared_at - record.aware_at < dt.timedelta(hours=72)
    assert EventLog.objects.filter(action__startswith="breach.").count() >= 4


# ------------------------------------------------------------------- AC5


def test_ac5_catalogue_report_generated_for_approval(tmp_path):
    text, problems = catalogue_report.render()
    assert problems == []
    assert "Approved as written" in text and "KUBALI" in text and "reg.notice" in text
    from apps.core import buildchecks
    from apps.sms import catalogue

    probe = {**catalogue.TEMPLATES, "probe.sms": {"farmer": True, "order": False, "en": "Probe.", "sw": ""}}
    assert buildchecks.catalogue_completeness_violations(probe)
