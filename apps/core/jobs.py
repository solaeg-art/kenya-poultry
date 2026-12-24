"""Scheduled jobs run by the worker process (04 Failure, retry,
idempotency and consistency).

Each job records a run row with its scheduled slot. Jobs are idempotent and
process everything due, so a missed run catches up on the next one. A
heartbeat alert fires when a job has not completed a run for its interval
plus 2 hours.
"""
import datetime as dt
import logging

from django.db import IntegrityError, transaction
from django.utils.module_loading import import_string

from apps.core import alerts, clock
from apps.core.models import JobRun

log = logging.getLogger(__name__)
MINUTE = 60
HOUR = 3600
DAY = 86400

# name: (interval in seconds, offset into the interval, callable)
JOBS = {
    "sms_send": (MINUTE, 0, "apps.sms.outbox.send_due"),
    "sms_health": (MINUTE, 0, "apps.sms.outbox.check_health"),
    "ledger_probe": (MINUTE, 0, "apps.ops.monitoring.ledger_probe"),
    "order_close": (5 * MINUTE, 0, "apps.orders.ordering.close_due"),
    "held_auto_cancel": (5 * MINUTE, 0, "apps.orders.ordering.auto_cancel_held"),
    "support_alerts": (5 * MINUTE, 0, "apps.privacy.support.check_alerts"),
    "rights_deadlines": (HOUR, 0, "apps.privacy.rights.check_deadlines"),
    "deletions": (5 * MINUTE, 0, "apps.privacy.deletion.run_scheduled"),
    "delivery_notices": (HOUR, 0, "apps.orders.delivery.send_delivery_notices"),
    "refund_day7": (HOUR, 0, "apps.orders.delivery.refund_day7"),
    "chick_evening": (MINUTE, 0, "apps.orders.evening.run_checks"),
    "tip_run": (5 * MINUTE, 0, "apps.academy.run.run_tips"),
    "ledger_copy": (HOUR, 0, "apps.core.jobs.ledger_copy"),
    "unaccepted_purge": (HOUR, 0, "apps.farmers.registration.purge_unaccepted"),
    "retention_nightly": (DAY, 1 * HOUR, "apps.privacy.retention.nightly"),
    "inactivity_checks": (DAY, 2 * HOUR, "apps.farmers.membership.send_inactivity_checks"),
    "refusals_daily": (DAY, 6 * HOUR, "apps.core.jobs.refusals_daily"),
    "ledger_sequence_check": (DAY, 3 * HOUR, "apps.core.jobs.ledger_sequence_check"),
    "weekly_digest": (7 * DAY, 0, "apps.core.jobs.weekly_digest"),
    "planner_sweep": (HOUR, 0, "apps.planner.jobs.sweep"),
    "planner_pictures": (MINUTE, 0, "apps.planner.jobs.pictures"),
    "log_age": (DAY, 4 * HOUR, "apps.content.logage.check"),
    "heartbeats": (15 * MINUTE, 0, "apps.core.jobs.heartbeats"),
}

HEARTBEAT_GRACE = 2 * HOUR


def _slot(now, interval, offset):
    eat = now.astimezone(clock.EAT)
    if interval == 7 * DAY:  # weekly: Mondays 07:00 EAT
        monday = eat.date() - dt.timedelta(days=eat.weekday())
        start = clock.start_of_day_eat(monday) + dt.timedelta(hours=7)
        return start if eat >= start else start - dt.timedelta(days=7)
    epoch = clock.start_of_day_eat(dt.date(2026, 1, 5))
    seconds = (eat - epoch).total_seconds() - offset
    return epoch + dt.timedelta(seconds=offset + (seconds // interval) * interval)


def run_due(now=None, only=None):
    now = now or clock.now()
    results = {}
    for name, (interval, offset, path) in JOBS.items():
        if only and name not in only:
            continue
        slot = _slot(now, interval, offset)
        try:
            with transaction.atomic():
                run = JobRun.objects.create(job=name, scheduled_for=slot, started_at=now)
        except IntegrityError:
            continue
        try:
            counts = import_string(path)()
            run.ok = True
            run.counts = counts if isinstance(counts, dict) else {"result": str(counts)[:200]}
        except Exception:  # noqa: BLE001 - a failed job is recorded and retried next slot
            log.exception("job %s failed", name)
            run.ok = False
        run.finished_at = clock.now()
        run.save()
        results[name] = run.ok
    return results


def run_now(name):
    """Run one job immediately (tests and drills)."""
    return import_string(JOBS[name][2])()


# ------------------------------------------------------- small job bodies


def ledger_copy():
    from apps.ledger.adapter import get_ledger

    return {"copied": get_ledger().copy_new_entries()}


def ledger_sequence_check():
    from apps.ledger.adapter import get_ledger

    problems = get_ledger().sequence_check()
    if problems:
        alerts.send("ledger_sequence_gap", f"Ledger sequence check found {len(problems)} problem(s): {problems}"[:300])
    return {"problems": len(problems)}


def refusals_daily():
    """Daily list of refused out-of-scope attempts for the data-owner
    (NFR-008). Actor ids, roles, actions and counts only."""
    from django.conf import settings
    from django.core.mail import send_mail
    from django.db.models import Count

    from apps.core.models import AccessLog

    since = clock.now() - dt.timedelta(days=1)
    rows = list(
        AccessLog.objects.filter(outcome="refused", at__gte=since)
        .values("actor_id", "role", "action").annotate(n=Count("id")).order_by("-n")
    )
    lines = [f"Refused attempts in the last 24 hours: {sum(r['n'] for r in rows)}"]
    lines += [f"{r['n']:>4}  actor {r['actor_id'] or '-'} ({r['role']}) {r['action']}" for r in rows]
    send_mail("[platform] daily refused-attempt list", "\n".join(lines), settings.DEFAULT_FROM_EMAIL,
              [settings.KOMY_ALERT_EMAIL])
    return {"refusals": sum(r["n"] for r in rows)}


def weekly_digest():
    from apps.orders.delivery import send_weekly_digest

    today = clock.today_eat()
    last_monday = today - dt.timedelta(days=today.weekday() + 7)
    send_weekly_digest(last_monday)
    return {"week": last_monday.isoformat()}


def heartbeats():
    now = clock.now()
    late = []
    for name, (interval, _offset, _path) in JOBS.items():
        if name == "heartbeats":
            continue
        last = JobRun.objects.filter(job=name, ok=True).order_by("-started_at").first()
        if last is None:
            continue
        if (now - last.started_at).total_seconds() > interval + HEARTBEAT_GRACE:
            late.append(name)
            alerts.send("job_heartbeat_missed", f"Job {name} has not run for over its interval plus 2 hours.",
                        dedupe_key=name, dedupe_hours=2)
    return {"late": late}
