"""Catalogue, posted prices, group orders, order lines, deposits and
refunds, delivery problems and collection (TASK-003 to TASK-005).

The platform records statements only. No money is sent, received, stored or
processed (CON-003, BR-004), and no fee, commission or subscription exists
anywhere (FR-015, Q-031).
"""
import uuid

from django.db import models

from apps.core import clock
from apps.core.guard import GuardedManager

CLASS_FEED = "feed"
CLASS_NON_PRESCRIPTION = "non_prescription"
CLASS_CHICKS = "chicks"
CLASS_VACCINES = "vaccines"
# No prescription-only class exists: antibiotics and other prescription-only
# medicines cannot be products (FR-022, CON-004).
PRODUCT_CLASSES = [
    (CLASS_FEED, "Feed"),
    (CLASS_NON_PRESCRIPTION, "Non-prescription veterinary item"),
    (CLASS_CHICKS, "Chicks"),
    (CLASS_VACCINES, "Vaccine or injectable vitamin"),
]


class Product(models.Model):
    """Catalogue entry. Configuration, allow-listed in the admin."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    input_type = models.CharField(max_length=60)
    product_class = models.CharField(max_length=20, choices=PRODUCT_CLASSES)
    unit = models.CharField(max_length=30)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(product_class__in=[c for c, _ in PRODUCT_CLASSES]),
                name="product_class_known",
            )
        ]

    def clean(self):
        from apps.orders.catalogue import validate_product

        validate_product(self)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class PostedPrice(models.Model):
    """A supplier's single-buyer ex-depot price with delivery separate
    (FR-019, Q-034). History is kept; the latest is the posted price."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey("parties.Party", on_delete=models.PROTECT, related_name="posted_prices")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    ex_depot_price = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_cost = models.DecimalField(max_digits=12, decimal_places=2)
    posted_at = models.DateTimeField(default=clock.now)
    retain_until = models.DateField()

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(ex_depot_price__gt=0), name="price_positive")]


class GroupOrder(models.Model):
    DRAFT = "draft"
    HELD = "held"
    OPEN = "open"
    GOING_AHEAD = "going_ahead"
    DID_NOT_GO_AHEAD = "did_not_go_ahead"
    CANCELLED = "cancelled"
    DELIVERED = "delivered"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey("parties.Party", on_delete=models.PROTECT, related_name="supplied_orders")
    group = models.ForeignKey("parties.Group", on_delete=models.PROTECT, related_name="orders")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    unit = models.CharField(max_length=30)
    locked_price = models.DecimalField(max_digits=12, decimal_places=2)
    reference_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    delivery_cost = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_date = models.DateField(null=True, blank=True)
    minimum_quantity = models.PositiveIntegerField()
    state = models.CharField(max_length=20, default=DRAFT, db_index=True)
    created_at = models.DateTimeField(default=clock.now)
    held_at = models.DateTimeField(null=True, blank=True)
    opened_at = models.DateTimeField(null=True, blank=True)
    close_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=40, blank=True, default="")
    cancelled_by = models.CharField(max_length=20, blank=True, default="")
    guardrail_flagged = models.BooleanField(default=False)
    guardrail_outcome = models.CharField(max_length=20, blank=True, default="")  # relocked / cancelled
    below_minimum_flagged_at = models.DateTimeField(null=True, blank=True)
    supplier_decision = models.CharField(max_length=10, blank=True, default="")  # accept / cancel
    supplier_decision_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    # Close snapshot, written once at close and never recomputed (05).
    snapshot_total_quantity = models.PositiveIntegerField(null=True, blank=True)
    snapshot_total_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    snapshot_guardrail_ok = models.BooleanField(null=True, blank=True)
    snapshot_minimum_met = models.BooleanField(null=True, blank=True)
    snapshot_ten_farmers_met = models.BooleanField(null=True, blank=True)
    retain_until = models.DateField()

    @property
    def went_ahead(self):
        return self.state in (self.GOING_AHEAD, self.DELIVERED)


class OrderLine(models.Model):
    JOINED = "joined"
    LEFT = "left"
    DROPPED = "dropped_after_go_ahead"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(GroupOrder, on_delete=models.CASCADE, related_name="lines")
    farmer = models.ForeignKey("farmers.Farmer", on_delete=models.CASCADE, related_name="order_lines")
    quantity = models.PositiveIntegerField()
    acting_helper = models.ForeignKey("parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    ref = models.CharField(max_length=8)
    status = models.CharField(max_length=30, default=JOINED)
    joined_at = models.DateTimeField()
    left_at = models.DateTimeField(null=True, blank=True)
    collection = models.CharField(max_length=20, blank=True, default="")  # collected / not_collected
    collection_marked_at = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="line_quantity_positive"),
            models.UniqueConstraint(fields=["order", "farmer"], condition=models.Q(status="joined"), name="one_live_line_per_farmer"),
        ]


class CorrectionNote(models.Model):
    """Dated correction of a transaction record; the original stays (Q-054)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    line = models.ForeignKey(OrderLine, on_delete=models.CASCADE, related_name="corrections")
    note = models.TextField()
    corrected_quantity = models.PositiveIntegerField(null=True, blank=True)
    at = models.DateTimeField(default=clock.now)
    retain_until = models.DateField()

    objects = GuardedManager()


class Deposit(models.Model):
    """A supplier's statement that a farmer paid a deposit to it directly,
    and the refund due when the order is cancelled or the farmer leaves
    (Q-049). Statements only (CON-003)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    line = models.ForeignKey(OrderLine, on_delete=models.CASCADE, related_name="deposits")
    amount_stated = models.DecimalField(max_digits=12, decimal_places=2)
    stated_at = models.DateTimeField(default=clock.now)
    refund_due_on = models.DateField(null=True, blank=True)
    refund_confirmed_at = models.DateTimeField(null=True, blank=True)
    overdue_problem_created = models.BooleanField(default=False)
    retain_until = models.DateField()

    objects = GuardedManager()


class DeliveryProblem(models.Model):
    TYPE_LATE = "late"
    TYPE_SHORT = "short"
    TYPE_WRONG = "wrong_item"
    TYPE_REFUND_OVERDUE = "refund_overdue"
    TYPES = [(TYPE_LATE, "Late"), (TYPE_SHORT, "Short"), (TYPE_WRONG, "Wrong item"), (TYPE_REFUND_OVERDUE, "Refund overdue")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(GroupOrder, on_delete=models.CASCADE, related_name="problems")
    farmer = models.ForeignKey("farmers.Farmer", null=True, blank=True, on_delete=models.SET_NULL, related_name="problems")
    problem_type = models.CharField(max_length=20, choices=TYPES)
    quantity = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(default=clock.now)
    recorded_by_actor = models.CharField(max_length=40, blank=True, default="")
    komy_contact_at = models.DateTimeField(null=True, blank=True)
    retain_until = models.DateField()

    objects = GuardedManager()


class SupplierProblemTally(models.Model):
    """Supplier, problem time, nothing about the farmer, so the suspension
    count survives a farmer's deletion (05 Retention table, FR-025)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey("parties.Party", on_delete=models.CASCADE, related_name="problem_tally")
    problem_at = models.DateTimeField()
    retain_until = models.DateField()


class DeliveryNoticeSent(models.Model):
    """One 2-day delivery notice per farmer per order (04 idempotency)."""

    order = models.ForeignKey(GroupOrder, on_delete=models.CASCADE)
    farmer_id = models.UUIDField()
    sent_at = models.DateTimeField(default=clock.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "farmer_id"], name="one_notice_per_farmer")]
