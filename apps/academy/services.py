"""komy writes, approves and orders tips (SLICE-003 TASK-001, Q-093, Q-098).

Every action is komy's, behind the back office's second factor; any other
role is refused through the policy module and the refusal is logged.
"""
from django.db import transaction

from apps.academy.models import AcademyContent
from apps.core import audit, clock, policy
from apps.sms import catalogue, segments

# Q-093, shown in full at approval; komy confirms it was applied.
CONTENT_RULE = (
    "General husbandry only: no medicine, vaccine product, dose or diagnosis, and health problems are referred "
    "to a registered vet or para-professional."
)
MAX_SEGMENTS = 3


class TipRefused(Exception):
    """A tip rule refused the action; the message is shown to komy."""


def form_problems(text_en, text_sw):
    """The Q-093 form rules, one reason per broken rule."""
    problems = []
    for lang, text, name in (("en", text_en, "English"), ("sw", text_sw, "Swahili")):
        text = (text or "").strip()
        if not text:
            problems.append(f"The {name} text is missing.")
            continue
        stop = catalogue.TIP_STOP_LINE[lang]
        if not text.endswith(stop):
            problems.append(f"The {name} text must end with: {stop}")
        n = segments.count(text)
        if n > MAX_SEGMENTS:
            problems.append(f"The {name} text needs {n} SMS segments; the limit is {MAX_SEGMENTS}.")
    return problems


@transaction.atomic
def create_tip(actor, *, title, text_en="", text_sw=""):
    policy.require_komy(actor, "tip.create")
    tip = AcademyContent.objects.create(title=title.strip() or "Untitled tip", text_en=text_en.strip(),
                                        text_sw=text_sw.strip(), author_account_id=actor.account_id)
    audit.event(actor, "tip.created", record=tip)
    return tip


@transaction.atomic
def edit_tip(actor, tip_id, *, title=None, text_en=None, text_sw=None):
    """Any change to either text of an approved tip clears its approval."""
    policy.require_komy(actor, "tip.edit")
    tip = AcademyContent.objects.select_for_update().get(id=tip_id)
    changed_text = False
    if title is not None:
        tip.title = title.strip() or tip.title
    for field, value in (("text_en", text_en), ("text_sw", text_sw)):
        if value is not None and value.strip() != getattr(tip, field):
            setattr(tip, field, value.strip())
            changed_text = True
    tip.updated_at = clock.now()
    cleared = changed_text and tip.approved
    if cleared:
        tip.approved_at = None
        tip.approved_by_account_id = ""
    tip.save()
    audit.event(actor, "tip.edited", record=tip, text_changed=changed_text)
    if cleared:
        audit.event(actor, "tip.approval_cleared", record=tip)
    return tip


@transaction.atomic
def approve_tip(actor, tip_id, *, rule_confirmed):
    policy.require_komy(actor, "tip.approve")
    tip = AcademyContent.objects.select_for_update().get(id=tip_id)
    if not rule_confirmed:
        raise TipRefused("Confirm that the content rule was applied before approving.")
    problems = form_problems(tip.text_en, tip.text_sw)
    if problems:
        raise TipRefused("Not approved. " + " ".join(problems))
    tip.approved_at = clock.now()
    tip.approved_by_account_id = actor.account_id
    tip.save(update_fields=["approved_at", "approved_by_account_id"])
    audit.event(actor, "tip.approved", record=tip)
    return tip


@transaction.atomic
def set_order(actor, tip_ids):
    """Set the send order: the given tips take positions 1, 2, 3 ... in that
    order; tips left out leave the order."""
    policy.require_komy(actor, "tip.order")
    ids = [str(t) for t in tip_ids]
    if len(set(ids)) != len(ids):
        raise TipRefused("Each tip can appear once in the send order.")
    AcademyContent.objects.update(position=None)
    for n, tip_id in enumerate(ids, 1):
        if not AcademyContent.objects.filter(id=tip_id).update(position=n):
            raise TipRefused("Unknown tip in the send order.")
    audit.event(actor, "tip.order_set", record_type="academy.academycontent", count=len(ids))


def ordered_tips():
    """The send order, each with whether it can be sent now."""
    return [(tip, sendable(tip)) for tip in
            AcademyContent.objects.filter(position__isnull=False).order_by("position")]


def sendable(tip):
    return tip.approved and tip.position is not None and not form_problems(tip.text_en, tip.text_sw)


def tips_for_komy(actor):
    policy.require_komy(actor, "tip.list")
    return list(AcademyContent.objects.order_by("position", "created_at"))
