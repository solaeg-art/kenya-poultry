"""Data-subject requests, support requests, de-identified records, daily
pilot totals and the report definition (TASK-006, TASK-007, ADR-007).
"""
import uuid

from django.db import models

from apps.core import clock
from apps.core.guard import GuardedManager


class DataSubjectRequest(models.Model):
    TYPE_ACCESS = "access"
    TYPE_CORRECTION = "correction"
    TYPE_DELETION = "deletion"
    CHANNELS = [("sms", "SMS"), ("call", "Call"), ("helper", "Helper")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey("farmers.Farmer", null=True, blank=True, on_delete=models.SET_NULL, related_name="rights_requests")
    party = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="rights_requests")
    request_type = models.CharField(max_length=20)
    channel = models.CharField(max_length=10)
    received_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    done_at = models.DateTimeField(null=True, blank=True)
    result = models.CharField(max_length=200, blank=True, default="")
    day12_alerted_at = models.DateTimeField(null=True, blank=True)
    # De-identified form (05 Retention table): type, quarter received, days
    # to answer, result.
    deidentified = models.BooleanField(default=False)
    quarter_received = models.DateField(null=True, blank=True)
    days_to_answer = models.PositiveIntegerField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()


class SupportRequest(models.Model):
    """Support requests from farmers and helpers (NFR-005, VER-029)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey("farmers.Farmer", null=True, blank=True, on_delete=models.SET_NULL, related_name="support_requests")
    helper = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="support_requests")
    channel = models.CharField(max_length=10)
    category = models.CharField(max_length=40)
    received_at = models.DateTimeField()
    answered_at = models.DateTimeField(null=True, blank=True)
    summary = models.TextField(blank=True, default="")
    alerted_at = models.DateTimeField(null=True, blank=True)
    deidentified = models.BooleanField(default=False)
    quarter_received = models.DateField(null=True, blank=True)
    working_hours_to_answer = models.FloatField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()


class DeidentifiedLine(models.Model):
    """Replaces an order line on deletion (05 Data concepts). No link to the
    order, group, supplier, agrovet or helper; no product, price, quantity or
    exact date."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pseudonym = models.UUIDField(db_index=True)
    sequence = models.PositiveIntegerField()
    input_class = models.CharField(max_length=20)
    went_ahead = models.BooleanField()
    quarter = models.DateField()
    retain_until = models.DateField()


class DeidentifiedRecord(models.Model):
    """Other kept de-identified rows (05 Retention table): flock size band,
    notice acceptance, deposit and refund, delivery problem. Each row holds a
    pseudonym, a kind, a quarter and only the fields the table keeps."""

    KIND_FLOCK = "flock_band"
    KIND_NOTICE = "notice_acceptance"
    KIND_DEPOSIT = "deposit_refund"
    KIND_PROBLEM = "delivery_problem"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    pseudonym = models.UUIDField(db_index=True)
    kind = models.CharField(max_length=30)
    quarter = models.DateField()
    fields = models.JSONField(default=dict)
    retain_until = models.DateField()


class DailyPilotTotals(models.Model):
    """Counts and amounts only, per day (Q-065): no farmer, pseudonym, group
    or place. Written in the same transaction as a farmer's
    de-identification; added to identified records for any-date figures."""

    date = models.DateField(primary_key=True)
    first_orders = models.PositiveIntegerField(default=0)
    input_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    cohort_first_orders = models.PositiveIntegerField(default=0)
    cohort_reorders = models.PositiveIntegerField(default=0)
    retain_until = models.DateField()


class DeletionCheck(models.Model):
    """Pre-deletion consent check result with no identity (05 Retention
    step 1). With financing off it records zero lender reads."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    deletion_request_id = models.UUIDField()
    lender_reads = models.PositiveIntegerField()
    passed = models.BooleanField()
    at = models.DateTimeField(default=clock.now)
    retain_until = models.DateField()


class ReportDefinition(models.Model):
    """Versioned pilot report definition (FR-014). Configuration only."""

    version = models.CharField(max_length=20, primary_key=True)
    text = models.TextField()
    cohort_cutoff = models.DateField()
    measurement_date = models.DateField()
