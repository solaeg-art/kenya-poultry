"""Uptime checks and the ledger write probe (04 Observability, TASK-006
AC4, TASK-008 AC2).

The uptime check is meant to run from an external monitor every 5 minutes
against /health/. `record_uptime_result` holds the platform's side of it:
2 consecutive failed checks alert komy by SMS and email and open an outage
entry, which closes on the first good check. In production the monitor
reports through `manage.py uptime_check` run from outside the app host, or
the monitor's own alerting with no personal data in its payload.
"""
from apps.core import alerts, clock
from apps.core.models import OutageEntry
from apps.ledger import adapter as ledger
from apps.ops.models import LedgerProbe, UptimeCheck

UPTIME_FAILURES_TO_ALERT = 2
LEDGER_FAILURES_TO_ALERT = 3
LEDGER_ESCALATE_HOURS = 12


def record_uptime_result(ok):
    UptimeCheck.objects.create(at=clock.now(), ok=ok)
    if ok:
        closed = alerts.close_outage(OutageEntry.KIND_UPTIME)
        if closed:
            alerts.send("uptime_recovered", "Health check passing again; outage entry closed.")
        return
    recent = list(UptimeCheck.objects.order_by("-at")[:UPTIME_FAILURES_TO_ALERT])
    if len(recent) == UPTIME_FAILURES_TO_ALERT and not any(c.ok for c in recent):
        entry, created = alerts.open_outage(OutageEntry.KIND_UPTIME, "2 failed health checks")
        if created:
            alerts.send("uptime_down", f"2 failed health checks; outage entry {entry.id} opened.")


def ledger_probe():
    """Write probe every minute; 3 failures in a row alert komy and open an
    outage entry; over 12 hours escalates."""
    try:
        ledger.append("probe", [], {})
        ok = True
    except ledger.LedgerUnavailable:
        ok = False
    LedgerProbe.objects.create(at=clock.now(), ok=ok)
    if ok:
        if alerts.close_outage(OutageEntry.KIND_LEDGER):
            alerts.send("ledger_recovered", "Deletion ledger store reachable again; outage entry closed.")
        return ok
    recent = list(LedgerProbe.objects.order_by("-at")[:LEDGER_FAILURES_TO_ALERT])
    if len(recent) == LEDGER_FAILURES_TO_ALERT and not any(p.ok for p in recent):
        entry, created = alerts.open_outage(OutageEntry.KIND_LEDGER, "3 failed ledger write probes")
        if created:
            alerts.send("ledger_down", f"3 failed ledger write probes; outage entry {entry.id} opened.")
        elif entry.escalated_at is None and (clock.now() - entry.opened_at).total_seconds() > LEDGER_ESCALATE_HOURS * 3600:
            entry.escalated_at = clock.now()
            entry.save(update_fields=["escalated_at"])
            alerts.send("ledger_down_escalation", f"Ledger store down over {LEDGER_ESCALATE_HOURS} hours (entry {entry.id}).")
    return ok
