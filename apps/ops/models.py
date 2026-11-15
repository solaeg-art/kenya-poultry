"""Breach register, uptime checks and ledger probes (TASK-006, TASK-008)."""
import uuid

from django.db import models

from apps.core import clock


class BreachRecord(models.Model):
    """Breach register entry (NFR-008, Q-050). Parties report within 24
    hours, komy notifies the ODPC within 72 hours of awareness, and farmers
    likely harmed are told by SMS."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    discovery_route = models.CharField(max_length=60)  # party_report, refused_access_alert, other
    discovered_at = models.DateTimeField()
    aware_at = models.DateTimeField()
    reported_by_party = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    summary = models.TextField()
    sessions_revoked_at = models.DateTimeField(null=True, blank=True)
    odpc_notice_prepared_at = models.DateTimeField(null=True, blank=True)
    odpc_notice_text = models.TextField(blank=True, default="")
    odpc_notified_at = models.DateTimeField(null=True, blank=True)
    farmers_list_produced_at = models.DateTimeField(null=True, blank=True)
    # Internal farmer ids while identified; becomes a count for any farmer
    # deleted later (05 Retention table).
    farmers_told = models.JSONField(default=list)
    farmers_told_deleted_count = models.PositiveIntegerField(default=0)
    farmers_told_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=clock.now)
    retain_until = models.DateField()

    @property
    def odpc_deadline(self):
        import datetime as dt

        return self.aware_at + dt.timedelta(hours=72)


class UptimeCheck(models.Model):
    at = models.DateTimeField(default=clock.now, db_index=True)
    ok = models.BooleanField()


class LedgerProbe(models.Model):
    at = models.DateTimeField(default=clock.now, db_index=True)
    ok = models.BooleanField()
