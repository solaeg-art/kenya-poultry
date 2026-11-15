"""Cross-cutting records: event and access logs, switches, alerts, outages,
job runs and the Kenyan public holiday list.

Log tables identify people only by actor id, never by name or phone
(ADR-004). A build test checks that no log table has a name or phone column.
"""
import uuid

from django.db import models

from apps.core import clock

# One fixed marker shared by every deleted farmer (Q-069, 05 Retention table).
DELETED_SUBJECT = "deleted-subject"


class EventLog(models.Model):
    """Append-only record of every state change (ADR-004)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    at = models.DateTimeField(default=clock.now, db_index=True)
    actor_id = models.CharField(max_length=40, blank=True, default="")
    role = models.CharField(max_length=30, blank=True, default="")
    action = models.CharField(max_length=80)
    subject = models.CharField(max_length=40, blank=True, default="", db_index=True)
    record_type = models.CharField(max_length=60, blank=True, default="")
    record_id = models.CharField(max_length=40, blank=True, default="")
    detail = models.JSONField(default=dict, blank=True)
    retain_until = models.DateField()

    class Meta:
        indexes = [models.Index(fields=["action", "at"])]


class AccessLog(models.Model):
    """Reads of financing and repayment records, and every refused attempt
    (NFR-007, NFR-008, ADR-004). Append-only."""

    OUTCOME_ALLOWED = "allowed"
    OUTCOME_REFUSED = "refused"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    at = models.DateTimeField(default=clock.now, db_index=True)
    actor_id = models.CharField(max_length=40, blank=True, default="")
    role = models.CharField(max_length=30, blank=True, default="")
    action = models.CharField(max_length=80)
    outcome = models.CharField(max_length=10)
    subject = models.CharField(max_length=40, blank=True, default="")
    record_type = models.CharField(max_length=60, blank=True, default="")
    record_id = models.CharField(max_length=40, blank=True, default="")
    retain_until = models.DateField()


class Switch(models.Model):
    """Feature switch per pillar and per product class (ADR-008)."""

    key = models.CharField(max_length=40, primary_key=True)
    on = models.BooleanField(default=False)
    changed_at = models.DateTimeField(null=True, blank=True)


class FinancingPreconditions(models.Model):
    """Company registration, ODPC registration and DPIA completion dates.
    Financing cannot switch on until all three exist (FR-023, ADR-008)."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    company_registered_on = models.DateField(null=True, blank=True)
    odpc_registered_on = models.DateField(null=True, blank=True)
    dpia_completed_on = models.DateField(null=True, blank=True)


class Alert(models.Model):
    """An alert sent to komy by SMS and email. Payload holds no personal data
    (ADR-003): kinds, counts and internal ids only."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    at = models.DateTimeField(default=clock.now, db_index=True)
    kind = models.CharField(max_length=60, db_index=True)
    message = models.CharField(max_length=300)
    dedupe_key = models.CharField(max_length=120, blank=True, default="", db_index=True)
    emailed = models.BooleanField(default=False)
    sms_outbox_id = models.UUIDField(null=True, blank=True)


class OutageEntry(models.Model):
    """Outage log (NFR-004): opens automatically, closes on recovery."""

    KIND_UPTIME = "uptime"
    KIND_SMS = "sms_failure"
    KIND_LEDGER = "ledger_store"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=30)
    opened_at = models.DateTimeField(default=clock.now)
    closed_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True, default="")
    escalated_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_open(self):
        return self.closed_at is None


class JobRun(models.Model):
    """One row per scheduled job run, with its scheduled time (04 Failure,
    retry, idempotency). Heartbeats read the latest run."""

    id = models.BigAutoField(primary_key=True)
    job = models.CharField(max_length=60, db_index=True)
    scheduled_for = models.DateTimeField()
    started_at = models.DateTimeField(default=clock.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    ok = models.BooleanField(default=False)
    counts = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "scheduled_for"], name="one_run_per_slot")]


class Holiday(models.Model):
    """Kenyan public holiday list kept by komy from gazetted notices
    (Q-079 c). Changes are event-logged and take effect for running clocks."""

    date = models.DateField(primary_key=True)
    name = models.CharField(max_length=100)


class OneTimeCode(models.Model):
    """A one-time code: hash only, 15-minute expiry, deleted on use or expiry
    (05 Data concepts, ADR-005). Never stored or logged in clear."""

    PURPOSE_SIGNIN = "signin"
    PURPOSE_REGISTRATION = "registration"
    PURPOSE_NUMBER_CHANGE = "number_change"
    PURPOSE_RIGHTS = "rights_request"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purpose = models.CharField(max_length=30)
    owner_id = models.UUIDField(db_index=True)
    code_hash = models.CharField(max_length=200)
    created_at = models.DateTimeField(default=clock.now)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)


class WeeklyDigest(models.Model):
    """The weekly guardrail and cancellation digest sent to komy (VER-026)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    week_start = models.DateField(unique=True)
    sent_at = models.DateTimeField(default=clock.now)
    content = models.JSONField()
