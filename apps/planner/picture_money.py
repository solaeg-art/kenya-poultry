"""The picture pot (TASK-049, FR-025, NFR-007, ADR-019, design "Money rules"):
komy's picture month stays within KES 10,000 except for pictures already
running.

Every amount here is KES. Everything is decided under the one lock of the
Claude pot, the current East Africa Time month row (`claude_money`); the
functions marked "inside the month lock" are called from its transactions, so
the two set-asides of a plan never part. A picture set-aside carries the same
random reference and release time as the plan's Claude set-aside, so the plan
row needs no new column.

The tables hold random references, kinds, KES amounts, times and states only
(RISK-211): no token, no plan id, no answer, no text.

TASK-051 adds the holds of picture attempts (`PictureHold`): taken at
admission from the set-aside rest or free room, settled from the answer's
`usage`, counted in the open amounts until then.
"""
import datetime as dt
import hashlib
import logging
import uuid
from decimal import ROUND_UP, Decimal

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models import F, Q, Sum

from apps.core import alerts, clock
from apps.planner import picture_status
from apps.planner.models import (
    PictureDay, PictureEntry, PictureHold, PictureMonth, PicturePass, PictureSettings,
)

log = logging.getLogger(__name__)

# The money settings (komy's K9 and DEC-041). A copy may override them in its
# settings for tests.
BUDGET_KES = Decimal("10000")
LIMIT_KES = Decimal("20")          # kept back for each new plan
HOLD_KES = Decimal("6")            # one picture's hold
HOLD_USD = Decimal("0.040")        # the hold's dollar figure
MODEL = "gpt-image-2.6-flare"
MODEL_VERSION = "gpt-image-2.6-flare"
COMPLEXITY = "medium"
HOLDS_THAT_MUST_FIT = 3
# USD for 1M tokens (SRC-067 Q5).
PRICE_TEXT_IN_USD = Decimal("5")
PRICE_IMAGE_IN_USD = Decimal("8")
PRICE_IMAGE_OUT_USD = Decimal("30")

# What a picture admission can end as, besides a hold.
OVER_BUDGET = "over budget"
DID_NOT_FIT = "did not fit"

LOW_ROOM_KES = Decimal("1000")     # komy's page warns under this much free room
KES_STEP = Decimal("0.000001")

# What a late picture check ended as.
GIVEN = "pictures"
NO_ROOM = "no room"
GATE_CLOSED = "gate closed"

ALERT_PASSED = "picture_budget_passed"
ALERT_RATE = "picture_hold_below_cost"


def _setting(name, default):
    value = getattr(settings, name, None)
    return default if value is None else Decimal(str(value))


def budget_kes():
    return _setting("PLANNER_PICTURE_BUDGET_KES", BUDGET_KES)


def limit_kes():
    return _setting("PLANNER_PICTURE_LIMIT_KES", LIMIT_KES)


def hold_kes():
    return _setting("PLANNER_PICTURE_HOLD_KES", HOLD_KES)


def hold_usd():
    return _setting("PLANNER_PICTURE_HOLD_USD", HOLD_USD)


def model_alias():
    return getattr(settings, "PLANNER_PICTURE_MODEL", None) or MODEL


def model_version():
    return getattr(settings, "PLANNER_PICTURE_MODEL_VERSION", None) or MODEL_VERSION


def complexity():
    return getattr(settings, "PLANNER_PICTURE_COMPLEXITY", None) or COMPLEXITY


def prices():
    """(text input, image input, image output) in USD for 1M tokens."""
    return (_setting("PLANNER_PICTURE_PRICE_TEXT_IN_USD", PRICE_TEXT_IN_USD),
            _setting("PLANNER_PICTURE_PRICE_IMAGE_IN_USD", PRICE_IMAGE_IN_USD),
            _setting("PLANNER_PICTURE_PRICE_IMAGE_OUT_USD", PRICE_IMAGE_OUT_USD))


def cost_usd(usage):
    """The cost an answer's `usage` shows, in dollars, or None when it cannot
    be read. Input tokens with no text and image split are priced as image
    input, the higher price."""
    def count(source, name):
        value = source.get(name) if isinstance(source, dict) else None
        return value if type(value) is int and value >= 0 else None

    tokens_in, tokens_out = count(usage, "input_tokens"), count(usage, "output_tokens")
    if tokens_in is None or tokens_out is None:
        return None
    text_price, image_price, out_price = prices()
    detail = usage.get("input_tokens_details")
    text, image = count(detail, "text_tokens"), count(detail, "image_tokens")
    if text is None or image is None:
        text, image = 0, tokens_in
    return (text * text_price + image * image_price + tokens_out * out_price) / Decimal(1_000_000)


def gate_open(state):
    """Under this gate answer a plan may have pictures (allowed or stand-in)."""
    return state not in picture_status.NO_PICTURE_STATES


# ------------------------------------------------------------ the settings


def holds_fit():
    """3 picture holds are at most the per-plan limit (Q-220)."""
    return HOLDS_THAT_MUST_FIT * hold_kes() <= limit_kes()


def startup_check():
    """Refuse to start when 3 holds exceed the per-plan limit."""
    if not holds_fit():
        raise ImproperlyConfigured(
            f"{HOLDS_THAT_MUST_FIT} picture holds of KES {hold_kes()} exceed the per-plan limit "
            f"of KES {limit_kes()}")


def fingerprint():
    text = (f"picture-money|alias={model_alias()}|version={model_version()}|complexity={complexity()}"
            f"|hold_kes={hold_kes()}|limit={limit_kes()}"
            f"|prices={','.join(str(price) for price in prices())}")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def settings_match():
    """The running picture settings are the recorded ones (or none are yet)."""
    row = PictureSettings.objects.filter(id=1).first()
    return row is None or row.fingerprint == fingerprint()


def record_settings(now, replace=False):
    """Record the running settings: the first time, or (`replace`) at the
    re-sizing step. Inside the month lock."""
    row, made = PictureSettings.objects.get_or_create(
        id=1, defaults={"fingerprint": fingerprint(), "recorded_at": now})
    if not made and replace and row.fingerprint != fingerprint():
        row.fingerprint, row.recorded_at = fingerprint(), now
        row.save(update_fields=["fingerprint", "recorded_at"])


# --------------------------------------------------------- the pot's numbers


def _month_of(moment):
    return moment.astimezone(clock.EAT).date().replace(day=1)


def month_row(moment):
    """The month's picture row, made at its first use with the budget then in
    force. Inside the month lock."""
    row, _ = PictureMonth.objects.get_or_create(
        month=_month_of(moment), defaults={"budget_kes": budget_kes()})
    return row


def month_budget_kes(moment):
    """The month's own budget, which every check reads: the one on its row, or
    the setting when the month has no row yet (its row will be made with it)."""
    row = PictureMonth.objects.filter(month=_month_of(moment)).first()
    return budget_kes() if row is None else row.budget_kes


def resize_budget(now):
    """The re-sizing step, and nothing else, writes the running budget onto a
    month row already made. Returns whether it changed. Inside the month
    lock."""
    return PictureMonth.objects.filter(month=_month_of(now)).exclude(
        budget_kes=budget_kes()).update(budget_kes=budget_kes()) > 0


def recorded_kes(moment):
    row = PictureMonth.objects.filter(month=_month_of(moment)).first()
    return Decimal(0) if row is None else row.recorded_kes


def open_kes(now):
    """Every open picture amount, whatever its month. A set-aside already past
    its release time is left out: the next locked step releases it."""
    rows = PictureEntry.objects.filter(state=PictureEntry.OPEN).filter(
        Q(release_at__isnull=True) | Q(release_at__gt=now))
    return (rows.aggregate(total=Sum("kes"))["total"] or Decimal(0)) + held_kes()


def held_kes():
    """The holds of the picture attempts still open."""
    rows = PictureHold.objects.filter(state=PictureHold.OPEN)
    return rows.aggregate(total=Sum("kes"))["total"] or Decimal(0)


def free_room(now):
    """Budget less recorded less open: below zero while the budget is passed."""
    return month_budget_kes(now) - recorded_kes(now) - open_kes(now)


def has_room(now):
    """Is there room for one more per-plan limit?"""
    return free_room(now) >= limit_kes()


# ------------------------------------------- set aside, keep and release


def set_aside(ref, now, release_at=None):
    """Keep back the per-plan limit under the plan's set-aside reference.
    Inside the month lock, after `has_room`."""
    month_row(now)
    PictureEntry.objects.update_or_create(ref=ref, defaults={
        "kind": PictureEntry.SET_ASIDE, "state": PictureEntry.OPEN, "kes": limit_kes(),
        "release_at": release_at, "shown_at": None, "created_at": now, "closed_at": None})


def _open_set_asides(refs):
    return PictureEntry.objects.filter(
        ref__in=list(refs), kind=PictureEntry.SET_ASIDE, state=PictureEntry.OPEN)


def confirm(ref, gate, no_pictures, now):
    """The picture side of a Confirm the Claude check let through, inside the
    same transaction: an open set-aside is kept; otherwise (released, or a
    plan made before this release) the one picture check is made, unless the
    plan is already "no pictures". Returns None when no check was made, else
    GIVEN, NO_ROOM or GATE_CLOSED (the last two mark the plan for good)."""
    entry = _open_set_asides([ref]).select_for_update().first()
    if entry is not None:
        if entry.release_at is not None:
            entry.release_at = None
            entry.save(update_fields=["release_at"])
        return None
    if no_pictures:
        return None
    if not gate_open(gate):
        return GATE_CLOSED
    if not has_room(now):
        return NO_ROOM
    set_aside(ref, now)
    return GIVEN


def keep(ref):
    """Clear the release time of the plan's open set-aside (a held result).
    Inside the month lock."""
    _open_set_asides([ref]).update(release_at=None)


def date_held(refs, until):
    """The resume's date on the open set-asides held until it (TASK-065).
    Inside the month lock."""
    _open_set_asides(refs).update(release_at=until)


def release_due(now):
    """Release every picture set-aside whose release time has passed. Inside
    the month lock."""
    return PictureEntry.objects.filter(
        kind=PictureEntry.SET_ASIDE, state=PictureEntry.OPEN, release_at__lte=now,
    ).update(state=PictureEntry.RELEASED, closed_at=now)


def release_locked(refs, now):
    """Release the open set-asides under these references. Inside the month
    lock."""
    return _open_set_asides(refs).update(state=PictureEntry.RELEASED, closed_at=now)


def release(refs):
    """Release at once, in its own locked step."""
    from apps.planner import claude_money

    now = clock.now()
    with transaction.atomic(using="default"):
        claude_money._lock_month(now)
        return release_locked(refs, now)


def mark_shown(refs, now):
    """Step 2 of these plans was shown: what is still set aside is kept for
    the pictures still missing. Inside the month lock."""
    _open_set_asides(refs).filter(shown_at__isnull=True).update(shown_at=now)


def open_refs(created_before):
    return list(PictureEntry.objects.filter(
        kind=PictureEntry.SET_ASIDE, state=PictureEntry.OPEN, created_at__lt=created_before,
    ).values_list("ref", flat=True))


def delete_released(cutoff):
    PictureHold.objects.filter(state=PictureHold.CLOSED, closed_at__lte=cutoff).delete()
    return PictureEntry.objects.filter(
        state=PictureEntry.RELEASED, closed_at__lte=cutoff).delete()[0]


# ------------------------------------------------- recorded cost and passes


def _add_cost(month, kes, over, now):
    """Add a cost to the month's recorded total and, when `over` is above
    zero, note that pass of the budget. Inside the month lock."""
    month.recorded_kes = month.recorded_kes + kes
    month.save(update_fields=["recorded_kes"])
    if over > 0:
        PicturePass.objects.create(ref=uuid.uuid4(), month=month.month, kes=over, at=now)


def _passed_alert(over):
    if over <= 0:
        return
    try:
        alerts.send(ALERT_PASSED, f"The picture budget passed: KES {_num(over)} over. No picture "
                                  "starts until the month is back within it.")
    except Exception:  # noqa: BLE001 - the cost is recorded whatever the alert does
        log.exception("the picture budget alert could not be sent")


def record_cost(ref, kes, at=None):
    """Record a picture's real cost in KES in the month of `at` (now): taken
    from the plan's set-aside rest first, then free room; what neither covers
    passes the budget, which is recorded and alerted (Q-216). Due set-asides
    are released first (step (0) of every locked step), so free room counts
    every open amount. Returns the amount of the pass (0 when none)."""
    from apps.planner import claude_money
    from apps.planner.models import ClaudeEvent

    now = clock.now()
    at = at or now
    with transaction.atomic(using="default"):
        claude_money._lock_month(at)
        claude_money._release_due(now, ClaudeEvent.BY_JOB)
        over = _record_locked(ref, kes, at, now)
    _passed_alert(over)
    return over


def _record_locked(ref, kes, at, now):
    """`record_cost` inside the month lock, after the due releases."""
    month = month_row(at)
    entry = None if ref is None else _open_set_asides([ref]).select_for_update().first()
    free = max(Decimal(0), month.budget_kes - month.recorded_kes - open_kes(now))
    from_rest = Decimal(0) if entry is None else min(kes, entry.kes)
    if from_rest:
        entry.kes = entry.kes - from_rest
        entry.save(update_fields=["kes"])
    over = max(Decimal(0), kes - from_rest - free)
    _add_cost(month, kes, over, now)
    return over


# ------------------------------------------------- admission holds and settle


def take_hold(ref, from_visit, now, remake=False):
    """The pot rule of one picture admission (ADR-019 (5), (6), Q-216, Q-222),
    inside the month lock after the due releases. Returns (hold, None) or
    (None, OVER_BUDGET or DID_NOT_FIT). The hold comes from the plan's
    set-aside rest; a rest that cannot cover it is released at once. A plan
    with no rest is paid from free room only when its picture was wanted
    again at a counted visit. A remade step 2's new picture (`remake`,
    TASK-066) is paid from the rest plus free room, the rest first."""
    month_row(now)
    amount = hold_kes()
    if free_room(now) < 0:
        return None, OVER_BUDGET
    entry = None if ref is None else _open_set_asides([ref]).select_for_update().first()
    if remake:
        return _take_remake_hold(ref, entry, amount, now)
    if entry is not None:
        if entry.kes < amount:
            release_locked([ref], now)
            return None, DID_NOT_FIT
        entry.kes = entry.kes - amount
        entry.save(update_fields=["kes"])
    elif not from_visit or free_room(now) < amount:
        return None, DID_NOT_FIT
    return PictureHold.objects.create(
        set_aside_ref=ref, from_rest=entry is not None, kes=amount, created_at=now), None


def _take_remake_hold(ref, entry, amount, now):
    """ADR-019 (5)'s remake rule; a rest that cannot cover a hold even with the
    free room is released (the one rule). Inside the month lock."""
    rest = Decimal(0) if entry is None else entry.kes
    if rest + max(Decimal(0), free_room(now)) < amount:
        if entry is not None:
            release_locked([ref], now)
        return None, DID_NOT_FIT
    from_rest = min(rest, amount)
    if entry is not None:
        entry.kes = entry.kes - from_rest
        entry.save(update_fields=["kes"])
    return PictureHold.objects.create(
        set_aside_ref=ref, from_rest=from_rest > 0, rest_kes=from_rest, kes=amount, created_at=now), None


def settle_hold(hold_ref, usd, unstarted_only=False):
    """End one attempt's hold, once: what is left goes back where it came from
    and the real cost is recorded (`usd` None: the hold itself, marked
    estimated; 0: nothing) in the month that admitted it, converted at the
    rate now. Returns False when the hold was already settled, or, with
    `unstarted_only`, when its request has been let go."""
    from apps.planner import claude_money
    from apps.planner.models import ClaudeEvent

    now = clock.now()
    over = Decimal(0)
    with transaction.atomic(using="default"):
        hold = PictureHold.objects.filter(ref=hold_ref).first()
        if hold is None:
            return False
        claude_money._lock_month(hold.created_at)
        claude_money._release_due(now, ClaudeEvent.BY_JOB)
        hold = PictureHold.objects.select_for_update().filter(ref=hold_ref, state=PictureHold.OPEN).first()
        if hold is None or (unstarted_only and hold.started):
            return False
        rate = claude_money.current_rate()
        estimated = usd is None or (usd > 0 and rate is None)
        cost = hold.kes if estimated else (usd * rate).quantize(KES_STEP, rounding=ROUND_UP) if usd else Decimal(0)
        hold.state, hold.closed_at = PictureHold.CLOSED, now
        hold.cost_kes, hold.estimated = cost, estimated
        hold.save(update_fields=["state", "closed_at", "cost_kes", "estimated"])
        if hold.from_rest:
            # not onto a set-aside written anew since (a restore's re-creation)
            entry = _open_set_asides([hold.set_aside_ref]).select_for_update().filter(
                created_at__lte=hold.created_at).first()
            if entry is not None:
                entry.kes = entry.kes + (hold.kes if hold.rest_kes is None else hold.rest_kes)
                entry.save(update_fields=["kes"])
        if cost > 0:
            over = _record_locked(hold.set_aside_ref, cost, hold.created_at, now)
    _passed_alert(over)
    return True


def record_restore_correction(day, usd):
    """komy's "restore correction" for the picture pot: the whole figure of one
    UTC day from OpenAI's usage page, in US dollars (already validated),
    recorded in full at the current rate in that day's month. Returns (kes,
    month, recorded_kes); LookupError when no rate is set."""
    from apps.planner import claude_money
    from apps.planner.models import ClaudeEvent

    now = clock.now()
    moment = dt.datetime.combine(day, dt.time(12, 0), tzinfo=dt.timezone.utc)
    with transaction.atomic(using="default"):
        claude_money._lock_month(moment)
        rate = claude_money.current_rate()
        if rate is None:
            raise LookupError("No exchange rate is set.")
        claude_money._release_due(now, ClaudeEvent.BY_JOB)
        kes = (usd * rate).quantize(KES_STEP, rounding=ROUND_UP)
        month = month_row(moment)
        over = min(kes, max(Decimal(0), month.recorded_kes + kes + open_kes(now) - month.budget_kes))
        _add_cost(month, kes, over, now)
    _passed_alert(over)
    log.info("picture restore correction recorded for %s", day)
    return kes, month.month, month.recorded_kes


# ------------------------------------------------------------- the restore


def reconcile(facts, held=(), withdrawn=(), dated=None):
    """Put the picture set-asides right after a restore of the platform
    database, as `claude_money.reconcile` does for Claude's. `facts` holds
    (set_aside_ref, state, first_start_at, kept_at, no_pictures) per plan row.
    A plan showing step 2 gets none re-created (one restored open is kept
    again); a plan marked "no pictures" keeps none; a kept plan's set-aside is re-created or kept again; an
    unconfirmed one is re-created inside its release time and released past
    it. A held step 1's set-aside (`held`, TASK-063) is re-created or given
    the held state and never released by its first start time. A withdrawn
    pair (`withdrawn`, TASK-064) is treated the same, and left as it is once the
    resume has dated it. A date the resume gave (`dated`, TASK-065) stands where
    the restored marks do not show the pair as held. A second run changes
    nothing. Returns the counts."""
    from apps.planner import claude_money

    now = clock.now()
    counts = {"recreated": 0, "rekept": 0, "released": 0, "over_budget": False}
    with transaction.atomic(using="default"):
        claude_money._lock_month(now)
        for ref, plan_state, first_start_at, kept_at, no_pictures in facts:
            if ref is None or first_start_at is None:
                continue
            entry = PictureEntry.objects.select_for_update().filter(ref=ref).first()
            is_open = entry is not None and entry.state == PictureEntry.OPEN
            release_at = first_start_at + claude_money.RELEASE_AFTER
            until = (dated or {}).get(ref)
            if (until is not None and (kept_at is None or ref in withdrawn)
                    and not claude_money.step1_held(ref)):
                if no_pictures or until <= now:
                    if is_open:
                        counts["released"] += release_locked([ref], now)
                elif not is_open:
                    set_aside(ref, now, release_at=until)
                    counts["recreated"] += 1
                elif entry.release_at != until:
                    entry.release_at = until
                    entry.save(update_fields=["release_at"])
                    counts["rekept"] += 1
                continue
            # dated, and the restored marks show it held again (TASK-065)
            holding = (ref in held or until is not None) and kept_at is None
            if holding:
                claude_money.mark_held(ref, now)
            if ref in withdrawn:
                if not claude_money.restore_withdrawn(ref, now):
                    continue
                holding = True
            kept = kept_at is not None or holding       # no release time
            if no_pictures or (not kept and plan_state != "step2" and release_at <= now):
                if is_open:
                    counts["released"] += release_locked([ref], now)
                continue
            if plan_state == "step2":
                # nothing is re-created, but a restored one was confirmed
                # after the restore point: never released by its old time
                if is_open and entry.release_at is not None:
                    entry.release_at, entry.shown_at = None, now
                    entry.save(update_fields=["release_at", "shown_at"])
                    counts["rekept"] += 1
                continue
            due = None if kept else release_at
            if not is_open:
                set_aside(ref, now, release_at=due)
                counts["recreated"] += 1
            elif kept and entry.release_at is not None:
                entry.release_at = None
                entry.save(update_fields=["release_at"])
                counts["rekept"] += 1
        counts["over_budget"] = free_room(now) < 0
    log.info("picture pot reconciled: %s", counts)
    return counts


# --------------------------------------- pause days, late outcomes, komy's page


def _day_row(moment):
    day = moment.astimezone(clock.EAT).date()
    PictureDay.objects.get_or_create(day=day)
    return PictureDay.objects.select_for_update().get(day=day)


def note_pause(moment):
    try:
        with transaction.atomic(using="default"):
            row = _day_row(moment)
            row.paused = True
            row.save(update_fields=["paused"])
    except Exception:  # noqa: BLE001 - the pause message stands whatever this does
        log.exception("the picture pause day could not be recorded")


def note_late(outcome):
    """Count one late picture check. A closed gate made no room check and is
    not counted."""
    field = {GIVEN: "late_pictures", NO_ROOM: "late_no_room"}.get(outcome)
    if field is None:
        return
    try:
        with transaction.atomic(using="default"):
            row = _day_row(clock.now())
            PictureDay.objects.filter(day=row.day).update(**{field: F(field) + 1})
    except Exception:  # noqa: BLE001 - the Confirm answer stands whatever this does
        log.exception("the late picture check could not be recorded")


def _num(value):
    return format(value.normalize(), "f")


def rate_above_which_hold_is_low():
    return hold_kes() / hold_usd()


def hold_below_cost(rate):
    """At this rate the KES hold is below its dollar figure."""
    return rate is not None and hold_usd() * rate > hold_kes()


def rate_warning_alert(rate):
    """One alert for each rate at which the hold is below its dollar figure.
    Never stops the rate being saved."""
    if not hold_below_cost(rate):
        return None
    try:
        return alerts.send(
            ALERT_RATE,
            f"Picture hold below cost at this rate: at {_num(rate)} KES a dollar the hold of KES "
            f"{_num(hold_kes())} is below USD {hold_usd()}. Please confirm the hold and the "
            "per-plan limit again.",
            dedupe_key=f"picture-hold-rate-{_num(rate)}", dedupe_hours=24 * 3650)
    except Exception:  # noqa: BLE001 - the rate is saved whatever the alert does
        log.exception("the picture hold alert could not be sent")
        return None


def report(now, first_day):
    """Everything komy's page shows about the picture pot, read from the
    ledger at `now`. `first_day` starts the pause-day window. A set-aside
    drawn to zero is not counted."""
    rows = list(PictureEntry.objects.filter(state=PictureEntry.OPEN, kes__gt=0))
    unconfirmed = sorted((row.release_at, row.kes) for row in rows if row.release_at is not None)
    from apps.planner import claude_money

    held_marks = claude_money.held_refs()
    withdrawn_marks = claude_money.withdrawn_refs()
    held_results = [row.kes for row in rows
                    if row.release_at is None and row.ref in held_marks - withdrawn_marks]
    withdrawn = [row.kes for row in rows
                 if row.release_at is None and row.ref in held_marks & withdrawn_marks]
    month = _month_of(now)
    month_days = list(PictureDay.objects.filter(day__gte=month))
    recorded = recorded_kes(now)
    total_open = sum((row.kes for row in rows), Decimal(0))
    held = held_kes()
    budget = month_budget_kes(now)
    return {
        "budget_kes": budget, "recorded_kes": recorded, "open_kes": total_open,
        "held_kes": held, "free_kes": budget - recorded - total_open - held,
        "unconfirmed": unconfirmed,
        "kept": [row.kes for row in rows
                 if row.release_at is None and row.shown_at is None and row.ref not in held_marks],
        "held_results": held_results,
        "withdrawn": withdrawn,
        "missing": [row.kes for row in rows if row.release_at is None and row.shown_at is not None],
        "next_release": unconfirmed[0][0] if unconfirmed else None,
        "late_pictures": sum(day.late_pictures for day in month_days),
        "late_no_room": sum(day.late_no_room for day in month_days),
        "paused_days": set(PictureDay.objects.filter(day__gte=first_day, paused=True)
                           .values_list("day", flat=True)),
        "passes": [(row.at, row.kes) for row in PicturePass.objects.filter(month=month).order_by("at")],
    }
