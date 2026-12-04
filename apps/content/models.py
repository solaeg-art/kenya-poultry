"""Written content for the learning section (packet TASK-002, T-002) and
komy's approval and withdrawal records (packet TASK-003, T-003).

komy writes blog articles (placement blog) and written lessons (placement
academy) in English and Swahili. Approval and withdrawal are records of
their own (packet TASK-003's additive migration), so the WrittenItem table
keeps exactly the fields T-002 gave it. The records hold komy's typed
content, not farmer data, so they use a plain manager (no GuardedManager)
and are reached through the content services, which apply the policy
module's komy check.
"""
import uuid

from django.db import models

from apps.core import clock


class WrittenItem(models.Model):
    """One written item: a blog article or an academy lesson, in two
    languages, saved as an unapproved draft (packet TASK-002)."""

    KIND_WRITTEN = "written"
    PLACEMENT_BLOG = "blog"
    PLACEMENT_ACADEMY = "academy"
    PLACEMENTS = [
        (PLACEMENT_BLOG, "Blog article"),
        (PLACEMENT_ACADEMY, "Academy lesson"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, default=KIND_WRITTEN)
    placement = models.CharField(max_length=10, choices=PLACEMENTS)
    title_en = models.CharField(max_length=200)
    title_sw = models.CharField(max_length=200)
    text_en = models.TextField(blank=True, default="")
    text_sw = models.TextField(blank=True, default="")
    fingerprint = models.CharField(max_length=64)
    author_account_id = models.CharField(max_length=40)
    created_at = models.DateTimeField(default=clock.now)
    updated_at = models.DateTimeField(default=clock.now)

    def title(self, language):
        return self.title_sw if language == "sw" else self.title_en

    def text(self, language):
        return self.text_sw if language == "sw" else self.text_en

    def __str__(self):
        return self.title_en


class ItemApproval(models.Model):
    """komy's approval of one version of a written item (packet TASK-003,
    ADR-011): the four confirmations, the fingerprint approved, the time
    and komy's account id. An edit clears the current approval (cleared),
    so "published" is derived, never stored on the item: a current,
    un-cleared approval whose fingerprint equals the item's current
    fingerprint, on an item that is not withdrawn. No supplier name is
    ever stored here."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The reverse accessor is hidden (related_name="+") so the WrittenItem
    # model keeps exactly the field names T-002's tests know (they assert
    # no approval, withdrawal or visibility name among its fields, and
    # _meta.get_fields() lists reverse relations); ask this model directly
    # (ItemApproval.objects.filter(item=...)).
    item = models.ForeignKey(WrittenItem, on_delete=models.CASCADE, related_name="+")
    rule_confirmed = models.BooleanField(default=False)
    no_building_measurements = models.BooleanField(default=False)
    no_group_buying_supplier = models.BooleanField(default=False)
    people_agreed = models.BooleanField(default=False)
    fingerprint = models.CharField(max_length=64)
    approved_at = models.DateTimeField(default=clock.now)
    approved_by_account_id = models.CharField(max_length=40)
    cleared = models.BooleanField(default=False)

    def __str__(self):
        return f"approval of {self.item_id}"


class ItemWithdrawal(models.Model):
    """komy's withdrawal of a written item (packet TASK-003, Q-067): one
    record of its own, so the T-002 table keeps the fields its tests know.
    Withdrawal is final (the owner's answer to open question 2); the item
    row is kept for the record."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Hidden reverse accessor, for the same reason as on ItemApproval.
    item = models.OneToOneField(WrittenItem, on_delete=models.CASCADE, related_name="+")
    withdrawn_at = models.DateTimeField(default=clock.now)
    withdrawn_by_account_id = models.CharField(max_length=40)

    def __str__(self):
        return f"withdrawal of {self.item_id}"
