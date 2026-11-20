"""Academy content: SMS learning tips (SLICE-003 TASK-001; 05 Academy content).

komy writes each tip in English and Swahili and approves it (Q-093). The
consultant attribute stays empty until SLICE-006. No farmer data:
configuration that only komy changes, through the back office.
"""
import uuid

from django.db import models

from apps.core import clock
from apps.core.guard import GuardedManager


class AcademyContent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=120)
    text_en = models.TextField(blank=True, default="")
    text_sw = models.TextField(blank=True, default="")
    author_account_id = models.CharField(max_length=40)
    consultant = models.CharField(max_length=120, blank=True, default="")  # SLICE-006
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by_account_id = models.CharField(max_length=40, blank=True, default="")
    position = models.PositiveIntegerField(null=True, blank=True)  # send order (Q-098)
    created_at = models.DateTimeField(default=clock.now)
    updated_at = models.DateTimeField(default=clock.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["position"], condition=models.Q(position__isnull=False),
                                               name="one_tip_per_position")]

    @property
    def approved(self):
        return self.approved_at is not None

    def text(self, language):
        return self.text_sw if language == "sw" else self.text_en

    def __str__(self):
        return self.title


class TipSettings(models.Model):
    """The one tip weekday komy sets (Q-092); 0 is Monday. Configuration."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    weekday = models.PositiveSmallIntegerField(null=True, blank=True)
    changed_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(id=1)[0]


class TipSend(models.Model):
    """One tip or information SMS queued for one farmer at one weekly slot
    (SLICE-003 TASK-003, TASK-004). The outbox row carries the message; this
    record carries what the Q-092 limits and the Q-098 order need."""

    KIND_TIP = "tip"
    KIND_INFO = "info"

    QUEUED = "queued"
    HANDED = "handed"  # handed to the SMS provider
    WITHDRAWN = "withdrawn"  # not handed over: failed a check or missed the window
    FAILED = "failed"  # ran out of retries before hand-over (Q-099)
    REPORT_FAILED = "report_failed"  # handed over, then reported failed (Q-098)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey("farmers.Farmer", on_delete=models.CASCADE, related_name="tip_sends")
    tip = models.ForeignKey(AcademyContent, null=True, blank=True, on_delete=models.SET_NULL, related_name="sends")
    kind = models.CharField(max_length=10, default=KIND_TIP)
    language = models.CharField(max_length=2)
    slot_date = models.DateField()
    outbox_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=20, default=QUEUED)
    reason = models.CharField(max_length=30, blank=True, default="")
    queued_at = models.DateTimeField(default=clock.now)
    handed_at = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["farmer", "slot_date", "kind"], name="one_send_per_slot")]
