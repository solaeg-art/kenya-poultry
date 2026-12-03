"""Create, edit and list written items for komy (packet TASK-002).

Every action is komy's, behind the back office's second factor; the policy
module refuses and logs anyone else. The content fingerprint (ADR-011) is
recomputed inside the same transaction as every save, and each create and
edit writes exactly one event that names komy's account id and the item's
record id and carries no item text (apps.core.audit forbids it).
"""
import hashlib

from django.db import transaction

from apps.content.models import WrittenItem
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
    when nothing changed (planner decision in the task record)."""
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
    audit.event(actor, "content.edited", record=item)
    return item


def items_for_komy(actor):
    policy.require_komy(actor, "content.list")
    return list(WrittenItem.objects.order_by("-created_at", "-id"))


def item_for_komy(actor, item_id):
    policy.require_komy(actor, "content.view")
    return WrittenItem.objects.get(id=item_id)
