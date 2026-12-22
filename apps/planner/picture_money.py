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

Set-asides are the only picture entries here.
Not here (TASK-051): picture admissions, holds, settles and retries, and the
release when step 2 is shown with all its pictures. `record_cost` and
`release` are what that settle uses.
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
    PictureDay, PictureEntry, PictureMonth, PicturePass, PictureSettings,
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
            f"|hold_kes={hold_kes()}|limit={limit_kes()}")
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
        claude_money._release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        month = month_row(at)
        entry = _open_set_asides([ref]).select_for_update().first()
        free = max(Decimal(0), month.budget_kes - month.recorded_kes - open_kes(now))
        from_rest = Decimal(0) if entry is None else min(kes, entry.kes)
        if from_rest:
            entry.kes = entry.kes - from_rest
            entry.save(update_fields=["kes"])
        over = max(Decimal(0), kes - from_rest - free)
        _add_cost(month, kes, over, now)
    _passed_alert(over)
    return over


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
        claude_money._release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        kes = (usd * rate).quantize(KES_STEP, rounding=ROUND_UP)
        month = month_row(moment)
        over = min(kes, max(Decimal(0), month.recorded_kes + kes + open_kes(now) - month.budget_kes))
        _add_cost(month, kes, over, now)
    _passed_alert(over)
    log.info("picture restore correction recorded for %s", day)
    return kes, month.month, month.recorded_kes


# ------------------------------------------------------------- the restore


def reconcile(facts):
    """Put the picture set-asides right after a restore of the platform
    database, as `claude_money.reconcile` does for Claude's. `facts` holds
    (set_aside_ref, state, first_start_at, kept_at, no_pictures) per plan row.
    A plan showing step 2 gets none re-created (one restored open is kept
    again); a plan marked "no pictures" keeps none; a kept plan's set-aside is re-created or kept again; an
    unconfirmed one is re-created inside its release time and released past
    it. A second run changes nothing. Returns the counts."""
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
            kept = kept_at is not None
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
    month = _month_of(now)
    month_days = list(PictureDay.objects.filter(day__gte=month))
    recorded = recorded_kes(now)
    total_open = sum((row.kes for row in rows), Decimal(0))
    budget = month_budget_kes(now)
    return {
        "budget_kes": budget, "recorded_kes": recorded, "open_kes": total_open,
        "free_kes": budget - recorded - total_open,
        "unconfirmed": unconfirmed,
        "kept": [row.kes for row in rows if row.release_at is None and row.shown_at is None],
        "missing": [row.kes for row in rows if row.release_at is None and row.shown_at is not None],
        "next_release": unconfirmed[0][0] if unconfirmed else None,
        "late_pictures": sum(day.late_pictures for day in month_days),
        "late_no_room": sum(day.late_no_room for day in month_days),
        "paused_days": set(PictureDay.objects.filter(day__gte=first_day, paused=True)
                           .values_list("day", flat=True)),
        "passes": [(row.at, row.kes) for row in PicturePass.objects.filter(month=month).order_by("at")],
    }
