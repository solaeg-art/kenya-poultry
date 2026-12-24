"""A plan's picture rows, their keys and the counts (TASK-051, ADR-020 (2),
ADR-005). The loop that makes them is `picture_loop`.

Rows live in the planner database and go with their plan. Counts live in the
platform database and hold a day, an outcome and a number.
"""
import hashlib
import hmac

from django.conf import settings
from django.db import transaction
from django.db.models import F

from apps.core import alerts, clock, policy
from apps.planner import picture_money
from apps.planner.models import Picture, PictureCount, PictureEntry, Plan

NUMBERS = (1, 2, 3)
# The label language when none is known (a "wanted" write that was lost).
DEFAULT_LANG = "en"

STOPPED = "stopped"
# Outcomes counted. Every one but requested, made, oversize and estimated is a
# reason a picture was not made.
REQUESTED = "requested"
MADE = "made"
OVERSIZE = "oversize"
ESTIMATED = "estimated"
CONTENT = "content"
NOT_REASONS = (REQUESTED, MADE, OVERSIZE, ESTIMATED)

ALERT_CONTENT = "picture_content_refusals"

# Plan states in which a confirmed plan's pictures are wanted.
CONFIRMED = (Plan.STATE_CONFIRMING, Plan.STATE_STEP2)


def key_for(picture_id, attempt):
    """The 128-bit picture key of one attempt, recomputed from the server
    secret whenever a page needs it; never stored or logged."""
    message = f"planner-picture|{picture_id}|{attempt}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()[:32]


def key_hash(key):
    return hashlib.sha256(key.encode("utf-8", "replace")).hexdigest()


def _create_missing(plan_id, lang, **fields):
    have = set(Picture.objects.filter(plan_id=plan_id).values_list("number", flat=True))
    made = [Picture(plan_id=plan_id, number=number, lang=lang, wanted_at=clock.now(), **fields)
            for number in NUMBERS if number not in have]
    Picture.objects.bulk_create(made)
    return len(made)


def on_admission(plan, gate, lang):
    """At a step 2 admission, under the plan-row lock: the plan's missing
    picture rows are written wanted, or failed "stopped" when the gate's
    answer allows no picture. Rows already there are left as they are."""
    if picture_money.gate_open(gate):
        _create_missing(plan.pk, lang, state=Picture.WANTED)
        return
    count(STOPPED, _create_missing(plan.pk, lang, state=Picture.FAILED, reason=STOPPED,
                                   ended_at=clock.now()))


def want_missing(plan, lang=None, from_visit=True):
    """Want a confirmed plan's missing pictures again: the one call a counted
    visit uses (TASK-052). Failed rows and rows never written become wanted;
    each then goes through admission again. `from_visit` False is the loop's
    repair of a lost "wanted" write. With no `lang` each row keeps its stored
    language; a row never written takes its siblings', and with none stored a
    language must be given. Returns how many became wanted."""
    with policy.system_scope("planner: a plan's missing pictures are wanted"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update(skip_locked=True).filter(
                pk=plan.pk, state__in=CONFIRMED, no_pictures=False).first()
            if row is None:
                return 0
            found = list(Picture.objects.filter(plan_id=row.pk).values_list("lang", flat=True))
            other = lang or (found[0] if found else None)
            if other is None:
                raise ValueError("no language is stored for this plan's pictures: give one")
            changes = {"lang": lang} if lang else {}
            again = Picture.objects.filter(plan_id=row.pk, state=Picture.FAILED).update(
                state=Picture.WANTED, reason="", attempt=F("attempt") + 1, from_visit=from_visit,
                attempt_ref=None, wanted_at=clock.now(), ended_at=None, **changes)
            return again + _create_missing(row.pk, other, state=Picture.WANTED, from_visit=from_visit)


def delete_for(plan_ids):
    """The plans' pictures go with them (inside the transaction that deletes
    the plan rows)."""
    Picture.objects.filter(plan_id__in=list(plan_ids)).delete()


def release_if_complete(plan_id):
    """Release the rest of the set-aside of a plan that shows step 2 with all
    its pictures made. Returns True when it released one."""
    if Picture.objects.filter(plan_id=plan_id, state=Picture.MADE).count() < len(NUMBERS):
        return False
    with policy.system_scope("planner: the set-aside of a plan with all its pictures"):
        ref = Plan.objects.filter(pk=plan_id, state=Plan.STATE_STEP2).values_list(
            "set_aside_ref", flat=True).first()
    if ref is None or not PictureEntry.objects.filter(ref=ref, state=PictureEntry.OPEN).exists():
        return False
    return bool(picture_money.release([ref]))


# ------------------------------------------------------------------- counts


def count(outcome, number=1):
    """Add to today's count of one outcome."""
    if number <= 0:
        return
    day = clock.today_eat()
    PictureCount.objects.get_or_create(day=day, outcome=outcome)
    PictureCount.objects.filter(day=day, outcome=outcome).update(count=F("count") + number)
    if outcome == CONTENT:
        _content_alert(day)


def _content_alert(day):
    """Alert, once a day, when more than 1 in 4 of the day's pictures were
    refused for their content."""
    found = dict(PictureCount.objects.filter(day=day).values_list("outcome", "count"))
    refused, asked = found.get(CONTENT, 0), found.get(REQUESTED, 0)
    if refused * 4 > asked:
        alerts.send(ALERT_CONTENT,
                    f"Pictures: {refused} of {asked} requests today were refused for their content.",
                    dedupe_key=day.isoformat(), dedupe_hours=48)


def _count_text(found):
    made = [f"{found.get(name, 0)} {name}" for name in (REQUESTED, MADE)]
    reasons = ", ".join(f"{found[name]} {name}" for name in sorted(found) if name not in NOT_REASONS)
    not_made = sum(n for name, n in found.items() if name not in NOT_REASONS)
    extra = f"; of the made, {found[OVERSIZE]} oversize" if found.get(OVERSIZE) else ""
    return (f"{', '.join(made)}, {not_made} not made" + (f" ({reasons})" if reasons else "")
            + f"{extra}; {found.get(ESTIMATED, 0)} costs estimated.")


def count_lines(now):
    """komy's page: the picture counts of each month and of each day of this
    month, by outcome and reason."""
    months, days = {}, {}
    this_month = now.astimezone(clock.EAT).date().replace(day=1)
    for day, outcome, number in PictureCount.objects.values_list("day", "outcome", "count"):
        month = months.setdefault(day.strftime("%Y-%m"), {})
        month[outcome] = month.get(outcome, 0) + number
        if day >= this_month:
            days.setdefault(day.isoformat(), {})[outcome] = number
    return ([f"Pictures in {label}: {_count_text(months[label])}" for label in sorted(months, reverse=True)]
            + [f"Pictures on {label}: {_count_text(days[label])}" for label in sorted(days, reverse=True)])
