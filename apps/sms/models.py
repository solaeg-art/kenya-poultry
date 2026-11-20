"""SMS outbox and message log (ADR-005, 05 Data concepts: SMS message).

Outbound bodies are kept 30 days for support, then reduced to the template
id; outbox rows are purged 30 days after sending. Inbound text carrying a
code is never stored, only the parsed action; unparseable inbound text is
kept 7 days with every digit sequence masked. No phone hash is kept here.
"""
import uuid

from django.db import models

from apps.core import clock
from apps.core.guard import GuardedManager


class OutboxMessage(models.Model):
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
    WITHDRAWN = "withdrawn"  # a tip or information SMS not handed over (SLICE-003)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    to_number = models.CharField(max_length=20)
    body = models.TextField()
    template_id = models.CharField(max_length=60)
    language = models.CharField(max_length=2, default="en")
    farmer = models.ForeignKey("farmers.Farmer", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    party = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(default=clock.now)
    # Queue order: a database sequence, so messages queued at the same instant
    # are still sent in the order they were queued.
    seq = models.BigIntegerField(db_default=models.Func(models.Value("sms_outbox_seq"), function="nextval"),
                                 editable=False)
    next_attempt_at = models.DateTimeField(default=clock.now)
    attempts = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=10, default=QUEUED, db_index=True)
    aggregator_id = models.CharField(max_length=80, blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)
    delivery_reported_at = models.DateTimeField(null=True, blank=True)
    delivery_status = models.CharField(max_length=20, blank=True, default="")
    # A code-carrying message holds a placeholder; the worker creates the
    # code at send time, so the clear code is never stored (ADR-005).
    code_purpose = models.CharField(max_length=30, blank=True, default="")
    code_owner_id = models.UUIDField(null=True, blank=True)

    objects = GuardedManager()


class SmsMessage(models.Model):
    OUT = "out"
    IN = "in"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    direction = models.CharField(max_length=3)
    template_id = models.CharField(max_length=60, blank=True, default="")
    farmer = models.ForeignKey("farmers.Farmer", null=True, blank=True, on_delete=models.SET_NULL, related_name="sms")
    party = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    at = models.DateTimeField(default=clock.now)
    status = models.CharField(max_length=20, blank=True, default="")
    aggregator_id = models.CharField(max_length=80, blank=True, default="")
    outbox_id = models.UUIDField(null=True, blank=True)
    body = models.TextField(blank=True, default="")
    parsed_action = models.CharField(max_length=40, blank=True, default="")
    masked_text = models.TextField(blank=True, default="")
    masked_text_expires_at = models.DateTimeField(null=True, blank=True)
    deidentified = models.BooleanField(default=False)
    retain_until = models.DateField()

    objects = GuardedManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["aggregator_id"],
                condition=models.Q(direction="in") & ~models.Q(aggregator_id=""),
                name="inbound_dedupe_by_message_id",
            )
        ]
