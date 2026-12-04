"""komy's approval service (packet TASK-003, ADR-011, DEC-011).

komy is the only person who can make a written item public, and only
after seeing the rules: the content rule word for word (read from
apps.academy.services, never copied), the no-building-measurements and
no-group-buying-supplier limits, the current group-buying supplier names,
the page weight per language and the rendered page in both languages.
Approval binds to the fingerprint shown (the carried value is compared
with the item's current stored fingerprint under the item row lock, in
the one transaction that writes the approval record), publishes at once
on every copy (no go-public step), and any edit clears it.

Supplier names are party data, read only here behind the komy check,
shown to komy only, and never stored with the item, in an approval
record, in any content table, in an event or in a session message. A
refused approval writes no event (owner's answer to open question 4);
komy sees the reason on the page, and access refusals are access-logged
by the policy module.
"""
import re
from urllib.parse import urlsplit

from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string

from apps.academy.services import CONTENT_RULE
from apps.content import render as render_marks
from apps.content import services
from apps.content.models import ItemApproval, ItemWithdrawal, WrittenItem
from apps.core import audit, clock, policy

# VER-102: the limit is 100,000 bytes per language page, layout included,
# uncompressed (owner's answer to open question 1 for how the page is
# measured before packet TASK-004's reader pages exist).
PAGE_WEIGHT_LIMIT = 100000

# The two limits shown on the approval page, each stating its whole limit
# (BR-004, BR-006, FR-005; wording delegated to the implementer).
NO_BUILDING_LIMIT = (
    "No building measurements or building specifications: do not write building measurements or building "
    "specifications here; those stay in the building project. Feed and water amounts per bird are allowed."
)
NO_SUPPLIER_LIMIT = (
    "No group-buying suppliers: never name a supplier who is in group buying, in any language, in a link "
    "address, or in what any video says."
)

# The written fields the supplier check searches, in order; the first
# field that matches is the one the refusal names. The text check covers
# the whole text including link text; the host of each link address is
# matched on the host name only (never the path, user or port part).
_FIELDS = (
    ("title_en", "English title"),
    ("title_sw", "Swahili title"),
    ("text_en", "English text"),
    ("text_sw", "Swahili text"),
)
_LINK_MARK = re.compile(r"\[([^\]]*)\]\(([^()]*)\)")
_SCHEMES = ("http://", "https://")


class ApprovalRefused(Exception):
    """An approval or withdrawal rule refused the action; the message is
    shown to komy. It names the field or rule only, never a supplier name
    or item text."""


# --------------------------------------------------------- supplier names


def supplier_names():
    """The names the approval page shows and the check matches, under
    Q-079 (a): a party counts as a supplier if it holds a supplier role
    assignment (active or switched off) or its kind is supplier; it is
    checked unless its ended_at is set; a suspension does not take it off
    the list; a tombstoned party that has not ended is checked by its
    organisation name (the tombstone empties its contact name). Empty or
    blank-only names are skipped and never match."""
    from apps.parties.models import Party

    rows = Party.objects.filter(
        Q(kind=Party.KIND_SUPPLIER) | Q(roles__role="supplier"),
        ended_at__isnull=True,
    ).distinct()
    names, seen = [], set()
    for party in rows:
        for name in (party.organisation, party.contact_name):
            name = name.strip()
            if name and name.lower() not in seen:
                seen.add(name.lower())
                names.append(name)
    return sorted(names, key=str.lower)


def _link_hosts(text):
    """The host name of every link address in the text that may become a
    link (http or https), lowercased; urlsplit drops any user or port
    part, so the match is on the host name only."""
    hosts = []
    for match in _LINK_MARK.finditer(text or ""):
        address = match.group(2).strip()
        if address.lower().startswith(_SCHEMES):
            host = urlsplit(address).hostname
            if host:
                hosts.append(host)
    return hosts


def _supplier_problem(item, names):
    """The reason when a checked field names a supplier, naming the field
    only, or None."""
    lowered = [name.lower() for name in names]
    for field, label in _FIELDS:
        value = (getattr(item, field) or "").lower()
        for name in lowered:
            if name in value:
                return f"The {label} names a supplier who is in group buying."
        for host in _link_hosts(getattr(item, field)):
            for name in lowered:
                if name in host:
                    return f"The {label} has a link address naming a supplier who is in group buying."
    return None


# ------------------------------------------------------------ page weight


def page_weights(item):
    """The page weight per language (owner's answer to open question 1):
    the size in bytes (UTF-8, uncompressed) of the item's rendered text
    (through render_text, the same renderer the preview uses) plus its
    title, plus the current reader layout as rendered for that language.
    Packet TASK-004's builder keeps using this, or replaces it with a
    measure of the real reader page, before TASK-004's AC7 and VER-105;
    the weight stays a gate at approval (VER-102)."""
    weights = {}
    for lang in ("en", "sw"):
        layout = render_to_string("content/reader_layout.html", {"lang": lang})
        size = len(item.title(lang).encode("utf-8"))
        size += len(render_marks.render_text(item.text(lang)).encode("utf-8"))
        size += len(layout.encode("utf-8"))
        weights[lang] = size
    return weights


def _weight_problem(item):
    weights = page_weights(item)
    if all(weight <= PAGE_WEIGHT_LIMIT for weight in weights.values()):
        return None
    return (f"The Swahili page is {weights['sw']} bytes and the English page is {weights['en']} bytes; "
            f"the limit is {PAGE_WEIGHT_LIMIT} bytes per language page.")


# ------------------------------------------------------ the content rules


def _language_problems(item):
    """The both-languages rule: every one of the four parts present, each
    missing part named (AC2)."""
    problems = []
    for lang, label in (("sw", "Swahili"), ("en", "English")):
        if not item.title(lang).strip():
            problems.append(f"The {label} title is missing.")
        if not item.text(lang).strip():
            problems.append(f"The {label} text is missing.")
    return problems


def _content_problems(item):
    names = supplier_names()
    problems = _language_problems(item)
    supplier_problem = _supplier_problem(item, names)
    if supplier_problem:
        problems.append(supplier_problem)
    weight_problem = _weight_problem(item)
    if weight_problem:
        problems.append(weight_problem)
    return problems


# ----------------------------------------------------------- item state


def item_state(item):
    """draft, approved or withdrawn, derived (ADR-011): withdrawn beats
    approved; approved means a current, un-cleared approval whose
    fingerprint equals the item's current fingerprint."""
    if ItemWithdrawal.objects.filter(item=item).exists():
        return "withdrawn"
    if ItemApproval.objects.filter(item=item, cleared=False, fingerprint=item.fingerprint).exists():
        return "approved"
    return "draft"


# ---------------------------------------------------------------- actions


@transaction.atomic
def approve(actor, item_id, *, rule_confirmed, no_building_measurements, no_group_buying_supplier,
            people_agreed, fingerprint):
    """Approve exactly the version shown (ADR-011). The item row is locked
    before the fingerprint compare and the approval record write; the
    carried fingerprint is compared with the item's current stored
    fingerprint, and the record and its one event are written in this one
    transaction. A second identical approval does nothing: no second
    record, no second event. A refused approval writes no event."""
    policy.require_komy(actor, "content.approve")
    item = WrittenItem.objects.select_for_update().get(id=item_id)
    if ItemWithdrawal.objects.filter(item=item).exists():
        raise ApprovalRefused("This item was withdrawn; write a new item.")
    if (fingerprint or "") != item.fingerprint:
        raise ApprovalRefused("The item changed since you opened it. Open it again and approve the version shown.")
    if not (rule_confirmed and no_building_measurements and no_group_buying_supplier and people_agreed):
        raise ApprovalRefused("Tick all four confirmations before approving.")
    problems = _content_problems(item)
    if problems:
        raise ApprovalRefused("Not approved. " + " ".join(problems))
    if ItemApproval.objects.filter(item=item, cleared=False, fingerprint=item.fingerprint).exists():
        return item
    ItemApproval.objects.create(
        item=item,
        rule_confirmed=rule_confirmed,
        no_building_measurements=no_building_measurements,
        no_group_buying_supplier=no_group_buying_supplier,
        people_agreed=people_agreed,
        fingerprint=item.fingerprint,
        approved_at=clock.now(),
        approved_by_account_id=actor.account_id,
    )
    audit.event(actor, "content.approved", record=item)
    return item


@transaction.atomic
def withdraw(actor, item_id):
    """Take a published item off the public pages on the next request
    (FR-006, Q-067). komy only, one event, the item row kept for the
    record. Withdrawal is final (owner's answer to open question 2): a
    second withdraw of an already withdrawn item does nothing and writes
    no second event, and withdrawing an item that is not public now is
    refused with a plain reason, writes no event and changes nothing
    (open question 3)."""
    policy.require_komy(actor, "content.withdraw")
    item = WrittenItem.objects.select_for_update().get(id=item_id)
    if ItemWithdrawal.objects.filter(item=item).exists():
        return item
    if services.published_item(item_id) is None:
        raise ApprovalRefused("Only an item that is public now can be withdrawn.")
    ItemWithdrawal.objects.create(item=item, withdrawn_by_account_id=actor.account_id)
    audit.event(actor, "content.withdrawn", record=item)
    return item


# ------------------------------------------------------------ page data


def approval_page(actor, item_id):
    """Everything the approval page shows, behind the komy check: the
    content rule and the two limits, the current supplier names (read
    only here, shown to komy only, never stored), the page weight per
    language and both rendered pages. Raises WrittenItem.DoesNotExist for
    an unknown item; the view turns that into a 404."""
    policy.require_komy(actor, "content.approve.page")
    item = WrittenItem.objects.get(id=item_id)
    return {
        "item": item,
        "state": item_state(item),
        "content_rule": CONTENT_RULE,
        "no_building_limit": NO_BUILDING_LIMIT,
        "no_supplier_limit": NO_SUPPLIER_LIMIT,
        "supplier_names": supplier_names(),
        "weights": page_weights(item),
        "weight_limit": PAGE_WEIGHT_LIMIT,
        "rendered_en": render_marks.render_text(item.text_en),
        "rendered_sw": render_marks.render_text(item.text_sw),
        "published_now": services.published_item(item_id) is not None,
    }
