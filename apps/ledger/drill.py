"""Timed restore drill on a staging copy (TASK-006 AC5, VER-101, limited to
SLICE-001's ledger actions). Synthetic data only.

It runs on its own throwaway databases, never on a real one: the database
name must end in "_drill". Run it with:

    NAKURU_PROCESS=owner NAKURU_DB_NAME=nakuru_drill \
    NAKURU_LEDGER_DB=nakuru_drill_ledger NAKURU_LEDGER_COPY_DB=nakuru_drill_ledger_copy \
    python manage.py restore_drill --settings=config.settings.staging --record docs/evidence/restore-drill.md

Steps: build a synthetic pilot; take a restore point (a database-level copy
of the staging database, as a point-in-time restore would give); within the
next hour perform a contact deletion, an unaccepted-registration purge, a
de-identification, a left date, a leave-then-rejoin and a
leave-rejoin-leave; copy the ledger to its second store; lose the database;
restore the restore point; replay the ledger from the second store; check
every outcome; inject a gap in the copy and prove it blocks older restore
points. Writes a record with the timings.
"""
import datetime as dt
import time
from pathlib import Path

import psycopg
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connections


class Drill:
    """The drill itself; `manage.py restore_drill` is a thin wrapper."""

    def __init__(self, stdout, style):
        self.stdout = stdout
        self.style = style

    # ----------------------------------------------------------- helpers

    def _admin(self, owner, password):
        cfg = settings.DATABASES["default"]
        return psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres", user=owner, password=password,
                               autocommit=True)

    def _recreate(self, admin, name, template=None):
        admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        admin.execute(f'CREATE DATABASE "{name}"' + (f' TEMPLATE "{template}"' if template else ""))

    def verify(self, label, ok, detail=""):
        self.results.append((label, bool(ok), detail))
        if not ok:
            self.failed = True

    # -------------------------------------------------------------- drill

    def handle(self, record=""):
        if settings.ENVIRONMENT not in ("staging",) or not settings.DATABASES["default"]["NAME"].endswith("_drill"):
            raise CommandError("the drill runs only with staging settings on a database whose name ends in _drill")
        self.results, self.failed = [], False
        db = settings.DATABASES["default"]
        app_admin = self._admin(db["USER"], db["PASSWORD"])
        ledger_admin = self._admin(settings.LEDGER["OWNER_USER"], settings.LEDGER["OWNER_PASSWORD"])
        for name in (settings.LEDGER["PRIMARY_DB"], settings.LEDGER["COPY_DB"]):
            if not name.endswith("_drill_ledger") and not name.endswith("_drill_ledger_copy"):
                raise CommandError("ledger stores for the drill must be throwaway *_drill_ledger databases")
            self._recreate(ledger_admin, name)
        connections.close_all()
        self._recreate(app_admin, db["NAME"])
        call_command("migrate", verbosity=0)
        from apps.ledger import standin

        standin.install("primary")
        standin.install("copy")
        log = self.run_drill(app_admin)
        self.write_record(record, log)
        if self.failed:
            raise CommandError("restore drill FAILED; see the record")
        self.stdout.write(self.style.SUCCESS("restore drill passed"))

    def run_drill(self, app_admin):
        from apps.core import clock, policy
        from apps.core.models import EventLog
        from apps.farmers import membership, registration
        from apps.farmers.models import Farmer, MembershipPeriod, Phone
        from apps.ledger.adapter import get_ledger
        from apps.ledger import replay, standin as ledger_standin
        from apps.orders import ordering
        from apps.parties.models import Account
        from apps.core.policy import Actor
        from apps.privacy import rights, deletion
        from apps.privacy.models import DailyPilotTotals, DeidentifiedLine
        from apps.sms import inbound, standin as sms
        from tests import factories

        db_name = settings.DATABASES["default"]["NAME"]
        log = {}
        t0 = clock.eat(2027, 2, 1, 8, 0)
        clock.set(t0)
        komy_account = Account.objects.create_account(factories.number(), is_komy=True)
        komy = Actor(account_id=str(komy_account.id), role="komy")
        world = factories.build_world(komy)

        def quit_by_sms(farmer, tag):
            inbound.handle(f"{tag}-1", farmer.test_phone, "QUIT")
            factories.deliver_outbox()
            body = [m.body for m in sms.messages_to(farmer.test_phone) if "To leave the pilot" in m.body][-1]
            ref = body.split("YES ")[1].split(".")[0].strip()
            return inbound.handle(f"{tag}-2", farmer.test_phone, f"QUIT YES {ref}")

        def rejoin(farmer, tag):
            registration.register(world.helper_actor(), name=farmer.name, county="Nakuru", segment="layer",
                                  flock_size=20, language="en", phone=farmer.test_phone)
            return inbound.handle(tag, farmer.test_phone, f"{factories.code_sent_to(farmer.test_phone)} ACCEPT")

        # The pilot before the restore point.
        to_delete = factories.register_farmer(world, name="Synthetic Drill Deleted")
        contact = factories.register_farmer(world, name="Synthetic Drill Contact")
        leaver = factories.register_farmer(world, name="Synthetic Drill Leaver")
        leave_rejoin = factories.register_farmer(world, name="Synthetic Drill Leave Rejoin")
        lrl = factories.register_farmer(world, name="Synthetic Drill Leave Rejoin Leave")
        others = [factories.register_farmer(world) for _ in range(9)]
        order = factories.open_order(world, minimum=10)
        for f in [to_delete] + others:
            ordering.join(world.helper_actor(), order.id, f.id, 3)
        clock.set(order.close_at)
        ordering.close_due()
        quit_by_sms(contact, "C")                                 # left before the restore point
        clock.set(t0 + dt.timedelta(days=200))
        unaccepted = factories.register_farmer(world, complete=False, name="Synthetic Drill Unaccepted")
        req = rights.log_request(komy, farmer_id=to_delete.id, request_type="deletion", channel="call")
        factories.deliver_outbox()
        rights.verify(komy, req.id, sms.last_to(to_delete.test_phone).body.split("code is ")[1][:6])
        rights.schedule_deletion(komy, req.id)
        factories.deliver_outbox()
        clock.set(t0 + dt.timedelta(days=215))

        # Restore point: a database-level copy, as point-in-time recovery gives.
        restore_point = clock.now()
        connections.close_all()
        self._recreate(app_admin, f"{db_name}_restorepoint", template=db_name)
        log["restore_point"] = restore_point

        # Within the next hour: the ledger actions the restore must not undo.
        clock.advance(minutes=5)
        self.verify("contact deletion runs", membership.delete_contact_data() == 1)
        self.verify("unaccepted registration purged", registration.purge_unaccepted() == 1)
        self.verify("deletion procedure runs", deletion.run_scheduled() == 1)
        clock.advance(minutes=5)
        self.verify("leaver leaves", quit_by_sms(leaver, "L") == "left")
        clock.advance(minutes=5)
        self.verify("leave then rejoin", quit_by_sms(leave_rejoin, "LR") == "left" and rejoin(leave_rejoin, "LR-J") == "rejoined")
        clock.advance(minutes=5)
        self.verify("leave, rejoin, leave", quit_by_sms(lrl, "LRL") == "left" and rejoin(lrl, "LRL-J") == "rejoined"
                   and quit_by_sms(lrl, "LRL2") == "left")
        with policy.system_scope("drill"):
            leaver_left = membership.current_period(Farmer.objects.get(id=leaver.id)).left_at
            lrl_left = membership.current_period(Farmer.objects.get(id=lrl.id)).left_at
        totals_before = {r.date: (r.first_orders, r.input_value, r.cohort_first_orders, r.cohort_reorders)
                         for r in DailyPilotTotals.objects.all()}
        copied = get_ledger().copy_new_entries()                  # the hourly copy to the second store
        self.verify("ledger copied to the second store", copied > 0, f"{copied} entries")

        # Loss and restore.
        clock.advance(minutes=30)
        loss_at = clock.now()
        log["loss_at"] = loss_at
        wall_start = time.monotonic()
        connections.close_all()
        self._recreate(app_admin, db_name, template=f"{db_name}_restorepoint")
        replay.check_restore_point(restore_point)
        result = replay.replay(store="copy", restore_point=restore_point)
        log["restore_seconds"] = time.monotonic() - wall_start
        log["applied"] = result.applied

        # Outcomes.
        with policy.system_scope("drill"):
            c = Farmer.objects.get(id=contact.id)
            self.verify("no deleted contact data returns", c.name == "" and not Phone.objects.filter(farmer=c).exists())
            self.verify("purged registration stays purged", not Farmer.objects.filter(id=unaccepted.id).exists())
            self.verify("deleted farmer stays deleted", not Farmer.objects.filter(id=to_delete.id).exists())
            new_left = membership.current_period(Farmer.objects.get(id=leaver.id)).left_at
            self.verify("left time not moved earlier (leaver)", new_left == leaver_left, f"{new_left} vs {leaver_left}")
            lrl_now = membership.current_period(Farmer.objects.get(id=lrl.id)).left_at
            self.verify("left time not moved earlier (leave-rejoin-leave)", lrl_now is not None and lrl_now >= lrl_left,
                       f"{lrl_now} vs {lrl_left}")
            pending = MembershipPeriod.objects.filter(farmer_id=leave_rejoin.id, status="pending_acceptance")
            self.verify("rejoin with lost acceptance opens pending", pending.count() == 1)
            ledger_ids = {i for e in get_ledger().read_from(1, "copy") for i in e.ids}
            deid_ids = {str(x) for x in DeidentifiedLine.objects.values_list("id", flat=True)}
            self.verify("de-identified rows have fresh ids absent from the ledger",
                       deid_ids and not (deid_ids & ledger_ids), f"{len(deid_ids)} rows")
            totals_after = {r.date: (r.first_orders, r.input_value, r.cohort_first_orders, r.cohort_reorders)
                            for r in DailyPilotTotals.objects.all()}
            self.verify("daily totals hold the de-identified farmer once", totals_after == totals_before and
                       sum(v[0] for v in totals_after.values()) == 1, str(totals_after))
            self.verify("audit gap recorded", EventLog.objects.filter(action="restore.audit_gap").exists())
        with policy.system_scope("drill"):
            lrl_periods = list(MembershipPeriod.objects.filter(farmer_id=lrl.id).order_by("joined_at"))
            self.verify("leave-rejoin-leave ends left on its latest period, needing no acceptance",
                        len(lrl_periods) == 2 and lrl_periods[1].status == "active" and lrl_periods[1].left_at is not None)
        clock.advance(days=15)
        lapsed = membership.lapse_pending_rejoins()
        with policy.system_scope("drill"):
            lr = Farmer.objects.get(id=leave_rejoin.id)
            self.verify("pending rejoin lapses at 14 days and the earlier left time applies again",
                        lapsed == 1 and membership.has_left(lr), f"lapsed {lapsed}")
            lrl_after = membership.current_period(Farmer.objects.get(id=lrl.id)).left_at
            self.verify("left time of leave-rejoin-leave still not moved earlier after the lapse run",
                        lrl_after >= lrl_left, f"{lrl_after}")

        # A gap in the second store blocks older restore points.
        entries = get_ledger().read_from(1, "copy")
        gap_seq = entries[len(entries) // 2].seq
        ledger_standin.inject_gap_in_copy(gap_seq)
        problems = get_ledger().sequence_check()
        self.verify("injected gap detected", any(gap_seq in p.get("missing", []) for p in problems), str(problems))
        try:
            replay.check_restore_point(restore_point)
            blocked = False
        except replay.RestoreBlocked:
            blocked = True
        allowed = replay.earliest_allowed_restore_point()
        self.verify("gap blocks older restore points", blocked and allowed is not None)
        log["rpo_minutes"] = (loss_at - restore_point).total_seconds() / 60
        self.verify("restore point within RPO 1 hour", log["rpo_minutes"] <= 60, f"{log['rpo_minutes']:.0f} min")
        self.verify("restore within RTO 12 hours", log["restore_seconds"] < 12 * 3600, f"{log['restore_seconds']:.1f} s")
        connections.close_all()
        app_admin.execute(f'DROP DATABASE IF EXISTS "{db_name}_restorepoint" WITH (FORCE)')
        clock.reset()
        return log

    def write_record(self, path, log):
        lines = [
            "# Restore drill record (VER-101, TASK-006 AC5)",
            "",
            f"Run at (real time): {dt.datetime.now().astimezone().isoformat(timespec='seconds')}",
            f"Environment: staging configuration on {settings.DATABASES['default']['HOST']}, throwaway databases "
            f"{settings.DATABASES['default']['NAME']}, {settings.LEDGER['PRIMARY_DB']}, {settings.LEDGER['COPY_DB']}",
            "Data: synthetic only. Ledger stores: the staging stand-in (SPIKE-008 not run).",
            f"Restore point (drill clock): {log.get('restore_point')}",
            f"Database lost at (drill clock): {log.get('loss_at')}",
            f"Restore point age at loss: {log.get('rpo_minutes', 0):.0f} minutes (RPO 1 hour)",
            f"Restore and replay duration: {log.get('restore_seconds', 0):.1f} seconds (RTO 12 hours)",
            f"Ledger entries applied by action: {log.get('applied')}",
            "",
            "| Check | Result | Detail |",
            "| --- | --- | --- |",
        ]
        lines += [f"| {label} | {'pass' if ok else 'FAIL'} | {detail} |" for label, ok, detail in self.results]
        lines += ["", f"Overall: {'FAIL' if self.failed else 'pass'}",
                  "", "Not covered here: point-in-time recovery from a real write-ahead log archive and the "
                  "production ledger stores, which depend on SPIKE-008 (LP-1). The production drill is LP-11."]
        text = "\n".join(lines) + "\n"
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(text, encoding="utf-8")
        self.stdout.write(text)
