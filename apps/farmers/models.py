"""Farmers, phones, notices, helper choices, membership periods, komy call
tasks, identity-call records and opt-out marks (05 Data concepts).

Every model that holds farmer data uses GuardedManager, so it can be read
only through the access-policy module (ADR-004).
"""
import uuid

from django.db import models

from apps.core import clock
from apps.core.guard import GuardedManager

SEGMENT_BROILER = "broiler"
SEGMENT_LAYER = "layer"
SEGMENT_KIENYEJI = "kienyeji"
SEGMENTS = [(SEGMENT_BROILER, "Broiler"), (SEGMENT_LAYER, "Layer"), (SEGMENT_KIENYEJI, "Kienyeji")]
LANGUAGES = [("en", "English"), ("sw", "Swahili")]


class NoticeVersion(models.Model):
    """Joining notice text and lawful basis (FR-027, Q-046). Configuration,
    allow-listed in the admin."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.CharField(max_length=20, unique=True)
    lawful_basis = models.CharField(max_length=200, default="performance of the farmer's order (contract, Q-046)")
    recipients = models.JSONField(default=list)
    request_route = models.CharField(max_length=300)
    current = models.BooleanField(default=False)
    published_at = models.DateTimeField(default=clock.now)
    # SLICE-003 TASK-004 (Q-095): this version's notice carries the sentence
    # about SMS tips, sent as a second message after the notice.
    mentions_tips = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["current"], condition=models.Q(current=True), name="one_current_notice")]

    def __str__(self):
        return f"notice {self.version}"


class Farmer(models.Model):
    # SLICE-003: the tips preference is part of the farmer's record and is
    # deleted with it (Q-094); on by default (Q-095).
    tips_on = models.BooleanField(default=True)
    # SLICE-003 TASK-004: when the one information SMS about tips was handed
    # over to a farmer who accepted a notice without the tips sentence (Q-095).
    tips_info_sent_at = models.DateTimeField(null=True, blank=True)

    STATUS_PENDING = "pending"
    STATUS_REGISTERED = "registered"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    county = models.CharField(max_length=40)
    location = models.CharField(max_length=120, blank=True, default="")
    segment = models.CharField(max_length=20, choices=SEGMENTS)
    flock_size = models.PositiveIntegerField()
    language = models.CharField(max_length=2, choices=LANGUAGES)
    group = models.ForeignKey("parties.Group", null=True, blank=True, on_delete=models.PROTECT, related_name="farmers")
    lead_farmer_party = models.OneToOneField("parties.Party", null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, default=STATUS_PENDING)
    created_at = models.DateTimeField(default=clock.now)
    registered_at = models.DateTimeField(null=True, blank=True)
    registered_by_helper = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    inactivity_check_sent_at = models.DateTimeField(null=True, blank=True)
    last_reply_at = models.DateTimeField(null=True, blank=True)
    contact_deleted_at = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()

    @property
    def is_registered(self):
        return self.status == self.STATUS_REGISTERED


class PendingNumberChange(models.Model):
    """A number change waiting for the new number's code reply. It can only
    be started after a recorded komy identity call (FR-027, Q-047)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="number_changes")
    new_number = models.CharField(max_length=20)
    lookup_key = models.CharField(max_length=64, db_index=True)
    identity_call = models.ForeignKey("IdentityCallRecord", on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=clock.now)

    objects = GuardedManager()


class Phone(models.Model):
    """A phone number: stored for sending and as a keyed hash for lookups.
    Single-farmer phones only in this slice (Q-071)."""

    KIND_FARMER = "farmer"
    KIND_PARTY = "party"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20)
    lookup_key = models.CharField(max_length=64, db_index=True)
    kind = models.CharField(max_length=10)
    farmer = models.OneToOneField(Farmer, null=True, blank=True, on_delete=models.CASCADE, related_name="phone")
    party = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.CASCADE, related_name="phones")
    verified_at = models.DateTimeField(null=True, blank=True)
    opted_out_at = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()


class OptOut(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.ForeignKey(Phone, on_delete=models.CASCADE, related_name="opt_outs")
    source = models.CharField(max_length=20)  # stop_reply or aggregator
    at = models.DateTimeField(default=clock.now)
    cleared_at = models.DateTimeField(null=True, blank=True)
    # SLICE-003 TASK-005 (Q-094): only komy clears a mark, after the farmer
    # asked on komy's opt-out call (linked to that call task) or in person.
    cleared_route = models.CharField(max_length=20, blank=True, default="")
    cleared_call_task = models.ForeignKey("farmers.CallTask", null=True, blank=True, on_delete=models.SET_NULL,
                                          related_name="+")
    cleared_by_account_id = models.CharField(max_length=40, blank=True, default="")

    objects = GuardedManager()


class NoticeAcceptance(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, null=True, blank=True, on_delete=models.CASCADE, related_name="acceptances")
    notice_version = models.ForeignKey(NoticeVersion, on_delete=models.PROTECT)
    language = models.CharField(max_length=2)
    accepted_at = models.DateTimeField()
    inbound_message_id = models.CharField(max_length=80, blank=True, default="")
    retain_until = models.DateField()

    objects = GuardedManager()


class HelperChoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="helper_choices")
    helper = models.ForeignKey("parties.Party", on_delete=models.CASCADE, related_name="chosen_by")
    chosen_at = models.DateTimeField(default=clock.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()


class MembershipPeriod(models.Model):
    """A period of pilot membership (F-018). The FR-018 contact clock reads
    the current period's left time; a rejoin opens a new period."""

    STATUS_ACTIVE = "active"
    STATUS_PENDING = "pending_acceptance"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="periods")
    joined_at = models.DateTimeField()
    left_at = models.DateTimeField(null=True, blank=True)
    left_route = models.CharField(max_length=20, blank=True, default="")
    status = models.CharField(max_length=20, default=STATUS_ACTIVE)
    pending_since = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()


class PendingReply(models.Model):
    """A request reference a farmer must quote (QUIT YES ref, ADR-005)."""

    KIND_QUIT = "quit_confirm"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="pending_replies")
    kind = models.CharField(max_length=20)
    ref = models.CharField(max_length=8)
    created_at = models.DateTimeField(default=clock.now)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)

    objects = GuardedManager()


class CallTask(models.Model):
    REASON_OPT_OUT = "opt_out"
    REASON_REFUND = "refund_overdue"
    REASON_OTHER = "other"
    REASON_UNCOLLECTED_CHICKS = "uncollected_chicks"

    # Outcome codes for uncollected-chick calls (SLICE-002 TASK-002; Q-089 (3)).
    OUTCOME_REACHED = "reached"
    OUTCOME_NOT_REACHED = "not_reached"
    OUTCOME_COLLECTED_LATER = "collected_later"
    OUTCOME_NO_CALL_NEEDED = "collected_no_call_needed"
    CHICK_OUTCOMES = [
        (OUTCOME_REACHED, "Reached"),
        (OUTCOME_NOT_REACHED, "Not reached"),
        (OUTCOME_COLLECTED_LATER, "Collected later"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, null=True, blank=True, on_delete=models.SET_NULL, related_name="call_tasks")
    # One uncollected-chick call task covers one order line (Q-089 (1)).
    line = models.ForeignKey("orders.OrderLine", null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="call_tasks")
    reason = models.CharField(max_length=30)
    created_at = models.DateTimeField(default=clock.now)
    due_at = models.DateTimeField()
    outcome = models.CharField(max_length=30, blank=True, default="")
    outcome_at = models.DateTimeField(null=True, blank=True)
    outcome_late = models.BooleanField(default=False)
    called_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True, default="")
    deidentified = models.BooleanField(default=False)
    retain_until = models.DateField()

    objects = GuardedManager()


class IdentityCallRecord(models.Model):
    PURPOSE_NUMBER_CHANGE = "number_change"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(Farmer, null=True, blank=True, on_delete=models.SET_NULL, related_name="identity_calls")
    purpose = models.CharField(max_length=30)
    result = models.CharField(max_length=20)  # confirmed / not_confirmed
    at = models.DateTimeField(default=clock.now)
    note = models.TextField(blank=True, default="")
    deidentified = models.BooleanField(default=False)
    retain_until = models.DateField()

    objects = GuardedManager()
