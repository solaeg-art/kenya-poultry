"""A plan's picture rows, their keys and the counts (TASK-051, ADR-020 (2),
ADR-005). The loop that makes them is `picture_loop`.

Rows live in the planner database and go with their plan. Counts live in the
platform database and hold a day, an outcome and a number.
"""
import hashlib
import hmac
import logging

from django.conf import settings
from django.db import transaction
from django.db.models import F

from apps.core import alerts, clock, policy
from apps.planner import harm, picture_money, picture_request
from apps.planner.models import Picture, PictureCount, PictureEntry, PictureLoop, Plan

log = logging.getLogger(__name__)

NUMBERS = (1, 2, 3)
# The label language when none is known (a "wanted" write that was lost).
DEFAULT_LANG = "en"

STOPPED = "stopped"
# TASK-062: refused at admission by the harm pause.
PAUSED = "paused"
# Outcomes counted. Every one but requested, made, oversize and estimated is a
# reason a picture was not made.
REQUESTED = "requested"
MADE = "made"
OVERSIZE = "oversize"
ESTIMATED = "estimated"
CONTENT = "content"
# NFR-002's picture measure (TASK-052, ADR-020 (6)): one for each first step 2
# page after a Confirm press, sent with all pictures within the limit or not.
PAGE_ALL = "page all"
PAGE_MISS = "page miss"
NOT_REASONS = (REQUESTED, MADE, OVERSIZE, ESTIMATED, PAGE_ALL, PAGE_MISS)
PAGE_SECONDS = 120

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


def details_of(request):
    """The house details one picture request sends (its prompt: bird types and
    numbers, houses, part names, county), as a hash (TASK-066)."""
    return hashlib.sha256(request["prompt"].encode("utf-8")).hexdigest()


def _drop_if_changed(plan):
    """TASK-066 (FR-023): delete the plan's pictures when the house details of
    its current outputs differ from those sent for them. A made picture with no
    record of what was sent counts as changed. The comparison is made in the
    old rows' language. Returns True when the rows were deleted."""
    rows = list(Picture.objects.filter(plan_id=plan.pk).order_by("number")
                .values_list("number", "lang", "state", "details"))
    if not rows:
        return False
    requests = picture_request.for_plan(plan, rows[0][1])
    if not any((sent or state == Picture.MADE) and sent != details_of(requests[number - 1])
               for number, _, state, sent in rows):
        return False
    Picture.objects.filter(plan_id=plan.pk).delete()
    return True


def on_remade(plan, lang):
    """A remade step 2 was stored, under the plan-row lock: unchanged house
    details keep the old pictures and ask for nothing; changed ones delete them
    and want new ones under the remake rule (ADR-019), in `lang`, the language
    of the press that made the remake. A "no pictures" plan gets none."""
    if plan.no_pictures:
        return
    had = Picture.objects.filter(plan_id=plan.pk).exists()
    dropped = _drop_if_changed(plan)
    if dropped or not had:
        _create_missing(plan.pk, lang, state=Picture.WANTED, remake=True)


def on_admission(plan, gate, lang, remade=False):
    """At a step 2 admission, under the plan-row lock: the plan's missing
    picture rows are written wanted, or failed "stopped" when the gate's
    answer allows no picture. Rows already there are left as they are, except
    on a remade plan whose house details have changed (TASK-066)."""
    changed = {"remake": True} if remade and _drop_if_changed(plan) else {}
    if picture_money.gate_open(gate):
        _create_missing(plan.pk, lang, state=Picture.WANTED, **changed)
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
                attempt_ref=None, wanted_at=clock.now(), ended_at=None, remake=False, **changes)
            return again + _create_missing(row.pk, other, state=Picture.WANTED, from_visit=from_visit)


def want_at_visit(plan, lang):
    """A counted visit (TASK-052): want the plan's missing pictures once. A
    plan with rows keeps its stored language; only a plan with none takes the
    page's. A visit never fails because of this. During a harm pause nothing
    is wanted again (TASK-062)."""
    try:
        if harm.paused():
            return
        want_missing(plan, None if rows_of(plan.pk) else lang)
    except Exception:  # noqa: BLE001 - the page is shown all the same
        log.exception("a visit could not want the plan's missing pictures")


def rows_of(plan_id):
    """(number, state, id, attempt) of the plan's pictures, without their bytes."""
    with policy.system_scope("planner: the states of a plan's pictures"):
        return list(Picture.objects.filter(plan_id=plan_id).order_by("number")
                    .values_list("number", "state", "pk", "attempt"))


def waiting(plan_id):
    """Is a picture of this plan still wanted or running?"""
    return any(state in (Picture.WANTED, Picture.RUNNING) for _, state, _, _ in rows_of(plan_id))


def _loop_row():
    """The row of a picture loop that the job entry has started (its
    generation is 1 or more), or None on a copy where none ever ran."""
    return PictureLoop.objects.filter(id=1, generation__gt=0).first()


def loop_alive():
    """Has the picture loop beaten recently (its own replacement limit)? Only
    then can a wanted picture arrive while a request waits."""
    from apps.planner import picture_loop

    row = _loop_row()
    return row is not None and clock.now() - row.heartbeat_at < picture_loop.REPLACE_AFTER


def count_first_showing(plan_id, all_made, seconds):
    """NFR-002's picture measure for one first step 2 page after a Confirm
    press: a day count only, no plan id. A "no pictures" plan is left out, and
    so is a copy on which no picture loop has ever been started."""
    with policy.system_scope("planner: is the plan marked no pictures"):
        left_out = Plan.objects.filter(pk=plan_id, no_pictures=True).exists()
    if left_out or _loop_row() is None:
        return
    count(PAGE_ALL if all_made and seconds <= PAGE_SECONDS else PAGE_MISS)


def stored(key):
    """(format, bytes) of the made picture this key names, or None."""
    with policy.system_scope("planner: a picture is fetched by its key"):
        found = Picture.objects.filter(key_hash=key_hash(key), state=Picture.MADE).values_list(
            "image_format", "data").first()
    if found is None or found[1] is None:
        return None
    return found[0], bytes(found[1])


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
    all_made, missed = found.get(PAGE_ALL, 0), found.get(PAGE_MISS, 0)
    pages = (f" Step 2 pages after Confirm: {all_made} with all pictures within {PAGE_SECONDS} seconds, "
             f"{missed} missed." if all_made or missed else "")
    return (f"{', '.join(made)}, {not_made} not made" + (f" ({reasons})" if reasons else "")
            + f"{extra}; {found.get(ESTIMATED, 0)} costs estimated." + pages)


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
