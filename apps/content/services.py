"""Create, edit and list written items for komy (packet TASK-002), and the
published-only queries the reader pages will use (packet TASK-003).

Every action is komy's, behind the back office's second factor; the policy
module refuses and logs anyone else. The content fingerprint (ADR-011) is
recomputed inside the same transaction as every save, and each create and
edit writes exactly one event that names komy's account id and the item's
record id and carries no item text (apps.core.audit forbids it). Any edit
also clears the item's current approval in the same transaction (packet
TASK-003), so an old approval — even one whose fingerprint matches again
after an edit back to approved text — never publishes the item.

"Published" has one meaning here (ADR-011): a current, un-cleared approval
whose fingerprint equals the item's current fingerprint, and the item not
withdrawn. The reader pages of packet TASK-004 must read through
published_items / published_item so the meaning cannot drift.
"""
import hashlib

from django.db import transaction
from django.db.models import Exists, OuterRef

from apps.content.models import ItemApproval, ItemWithdrawal, WrittenItem
from apps.core import audit, clock, policy

# Field separator for the fingerprint payload, so that "ab" + "c" and
# "a" + "bc" cannot produce the same fingerprint.
SEPARATOR = "\x1f"


def fingerprint(kind, placement, title_en, title_sw, text_en, text_sw):
    """A sha256 fingerprint over kind, placement, both titles and both
    texts (ADR-011)."""
    payload = SEPARATOR.join((kind, placement, title_en, title_sw, text_en, text_sw))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ItemRefused(Exception):
    """The item form was incomplete; the message is shown to komy."""


def _clean(placement, title_en, title_sw, text_en, text_sw):
    if placement not in (WrittenItem.PLACEMENT_BLOG, WrittenItem.PLACEMENT_ACADEMY):
        raise ItemRefused("Choose where the item appears: blog article or academy lesson.")
    if not title_en.strip() or not title_sw.strip():
        raise ItemRefused("Both titles are needed: one in English and one in Swahili.")
    return placement, title_en.strip(), title_sw.strip(), text_en, text_sw


@transaction.atomic
def create_item(actor, *, placement, title_en, title_sw, text_en="", text_sw=""):
    policy.require_komy(actor, "content.create")
    placement, title_en, title_sw, text_en, text_sw = _clean(placement, title_en, title_sw, text_en, text_sw)
    item = WrittenItem.objects.create(
        kind=WrittenItem.KIND_WRITTEN,
        placement=placement,
        title_en=title_en,
        title_sw=title_sw,
        text_en=text_en,
        text_sw=text_sw,
        fingerprint=fingerprint(WrittenItem.KIND_WRITTEN, placement, title_en, title_sw, text_en, text_sw),
        author_account_id=actor.account_id,
    )
    audit.event(actor, "content.created", record=item)
    return item


@transaction.atomic
def edit_item(actor, item_id, *, placement, title_en, title_sw, text_en, text_sw):
    """Any save is an edit: one event and a recomputed fingerprint, even
    when nothing changed (planner decision in the task record). Any edit
    clears the item's current approval in the same transaction (packet
    TASK-003), also when the edit returns the item to text it had when it
    was approved earlier: an old approval must not publish the item
    again."""
    policy.require_komy(actor, "content.edit")
    placement, title_en, title_sw, text_en, text_sw = _clean(placement, title_en, title_sw, text_en, text_sw)
    item = WrittenItem.objects.select_for_update().get(id=item_id)
    item.placement = placement
    item.title_en = title_en
    item.title_sw = title_sw
    item.text_en = text_en
    item.text_sw = text_sw
    item.updated_at = clock.now()
    item.fingerprint = fingerprint(WrittenItem.KIND_WRITTEN, placement, title_en, title_sw, text_en, text_sw)
    item.save()
    ItemApproval.objects.filter(item=item, cleared=False).update(cleared=True)
    audit.event(actor, "content.edited", record=item)
    return item


def items_for_komy(actor):
    policy.require_komy(actor, "content.list")
    return list(WrittenItem.objects.order_by("-created_at", "-id"))


def item_for_komy(actor, item_id):
    policy.require_komy(actor, "content.view")
    return WrittenItem.objects.get(id=item_id)


# ------------------------------------------------------- published only


def published_items(placement=None):
    """Every published item (ADR-011): a current, un-cleared approval
    whose fingerprint equals the item's current fingerprint, and the item
    not withdrawn. Newest first. The reader pages of packet TASK-004 read
    through this service, so both tasks' meaning of "published" cannot
    drift; this task's tests use it for the reader half of AC5(b) and
    AC6."""
    qs = WrittenItem.objects.filter(
        Exists(ItemApproval.objects.filter(item=OuterRef("pk"), cleared=False,
                                           fingerprint=OuterRef("fingerprint"))),
        ~Exists(ItemWithdrawal.objects.filter(item=OuterRef("pk"))),
    ).order_by("-created_at", "-id")
    if placement is not None:
        qs = qs.filter(placement=placement)
    return qs


def published_item(item_id):
    """One published item by id, or None when it is a draft, withdrawn,
    edited-not-reapproved, cleared or unknown. No cache: the very next
    call after a withdrawal already reflects it."""
    return published_items().filter(id=item_id).first()
