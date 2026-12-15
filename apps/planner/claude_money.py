"""The Claude money limit (TASK-036, FR-008, BR-006, ADR-007, DEC-017
Option A): komy's Claude month is capped exactly at KES 25,000.

Everything here is decided in the platform database under one lock on the
current East Africa Time month row. Before Claude is asked for a new step 1
the planner holds the most that step 1 can cost and sets aside the most its
step 2 can cost (the set-aside carries a release time, the plan's first
start plus 7 days). Recorded cost plus every open hold and set-aside, at
komy's current rate, plus the new amounts must fit the cap, or the
request does not start. Open amounts are kept in US dollars and converted
at the current rate at every check, so a rate change re-values every open
amount at once. Settle replaces the hold with the actual cost; a start that
shows nothing releases the rest of its hold and its whole set-aside at once.

The ledger holds only random references, kinds, amounts, times, states and
rates (RISK-211): no token, no plan id, no answer, no address, no text.

TASK-037 adds the Confirm side: the first Confirm let through keeps the
plan's set-aside (its release time is cleared), the step 2 attempt draws on
it plus free room, and its rest is released once step 2 is shown or the
plan is deleted. A set-aside not kept is released at its release time,
inside the next locked step or by the hourly job. A Confirm with no usable
set-aside (a late confirmer, a plan made before the ledger) is checked for
room at that press (`confirm_admit`); each press is a new check.

Out of scope here (other tasks): stopped attempts, deletions and the re-sizing step (TASK-038),
the page's money sections (TASK-039).
"""
import datetime as dt
import hashlib
from decimal import ROUND_UP, Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum

from apps.core import alerts, audit, clock
from apps.planner.models import (
    ClaudeCost, ClaudeEntry, ClaudeEvent, ClaudeMonth, ClaudeRate, ClaudeSettings,
)

# What a verdict can be. The same function decides the fast check and the
# locked step, so the same state gives the same message.
OK = "ok"
PAUSED = "paused"        # the next start would not fit: the shared pause message
NO_RATE = "no_rate"      # komy has not set a rate: the busy message
SETTINGS_CHANGED = "settings_changed"  # the running money settings differ from the recorded ones
LATE = "late"            # a Confirm with no room for step 2 (the late-confirmer message)

# The money settings (made-up design figures on test copies; the cap is
# BR-006's). A copy may override them in its settings for tests.
CAP_KES = Decimal("25000")
STEP1_MOST_USD = Decimal("0.04")
STEP2_MOST_USD = Decimal("0.07")
RELEASE_AFTER = dt.timedelta(days=7)

RATE_MAX = Decimal("10000")
KES_STEP = Decimal("0.000001")


def _setting(name, default):
    value = getattr(settings, name, None)
    return default if value is None else Decimal(str(value))


def cap_kes():
    return _setting("PLANNER_CLAUDE_CAP_KES", CAP_KES)


def step1_most_usd():
    return _setting("PLANNER_CLAUDE_STEP1_MOST_USD", STEP1_MOST_USD)


def step2_most_usd():
    return _setting("PLANNER_CLAUDE_STEP2_MOST_USD", STEP2_MOST_USD)


def fingerprint():
    """The money-settings fingerprint (ADR-007 (1) step (1)): the most-costs
    the holds and set-asides are sized by."""
    text = f"claude-money|step1={step1_most_usd()}|step2={step2_most_usd()}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def this_month(moment=None):
    """The first day of the East Africa Time month of `moment` (now)."""
    moment = moment or clock.now()
    return moment.astimezone(clock.EAT).date().replace(day=1)


def current_rate():
    """komy's latest rate (KES for one US dollar), or None while none is set."""
    row = ClaudeRate.objects.order_by("-id").first()
    return None if row is None else row.kes_per_usd


def _kes(usd, rate):
    return (usd * rate).quantize(KES_STEP, rounding=ROUND_UP)


def _decide(recorded_kes, open_usd, rate, settings_ok):
    if rate is None:
        return NO_RATE
    if not settings_ok:
        return SETTINGS_CHANGED
    need = (open_usd + step1_most_usd() + step2_most_usd()) * rate
    return OK if recorded_kes + need <= cap_kes() else PAUSED


def _open_usd(now, include_due=False):
    """Dollars held and set aside and still open. A set-aside whose release
    time has passed is released at the start of the locked step, so the
    fast check leaves it out too (`include_due` False)."""
    rows = ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN)
    if not include_due:
        rows = rows.filter(Q(release_at__isnull=True) | Q(release_at__gt=now))
    return rows.aggregate(total=Sum("usd"))["total"] or Decimal(0)


def fast_verdict():
    """The check before a slot is taken or a row is made: no lock, the same
    arithmetic as the locked step. A request that passes here may still be
    turned away by the locked step; it never starts when this refuses."""
    now = clock.now()
    rate = current_rate()
    row = ClaudeSettings.objects.filter(id=1).first()
    settings_ok = row is None or row.fingerprint == fingerprint()
    month = ClaudeMonth.objects.filter(month=this_month(now)).first()
    recorded = Decimal(0) if month is None else month.recorded_kes
    return _decide(recorded, _open_usd(now), rate, settings_ok)


def _lock_month(moment=None):
    """Make the month row if this is the first check of the month (a racing
    loser re-reads the winner's row) and lock it. Call inside a transaction."""
    month = this_month(moment)
    ClaudeMonth.objects.get_or_create(month=month)
    return ClaudeMonth.objects.select_for_update().get(month=month)


class Admission:
    """The two entries one start holds: references only. For a Confirm,
    `hold` is the draw for the step 2 attempt, `set_aside` the plan's kept
    set-aside, `kept_at` the time it was kept and `created` whether this
    press made the set-aside."""

    def __init__(self, hold, set_aside, at, kept_at=None, created=False, drew=Decimal(0)):
        self.hold = hold
        self.set_aside = set_aside
        self.at = at
        self.kept_at = kept_at
        self.created = created
        self.drew = drew        # what the set-aside itself gave to the draw (dollars)


def _event(entry_ref, kind, now, release_at=None):
    late = None
    if release_at is not None:
        late = max(0, int((now - release_at).total_seconds()))
    return ClaudeEvent(entry_ref=entry_ref, kind=kind, at=now, late_seconds=late)


def _release_due(now, kind):
    """Release every open set-aside whose release time has passed and note
    how late each one was. Call inside the month lock."""
    due = list(ClaudeEntry.objects.select_for_update().filter(
        kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN, release_at__lte=now))
    if not due:
        return 0
    ClaudeEntry.objects.filter(ref__in=[row.ref for row in due]).update(
        state=ClaudeEntry.RELEASED, closed_at=now)
    ClaudeEvent.objects.bulk_create([_event(row.ref, kind, now, row.release_at) for row in due])
    return len(due)


def release_due():
    """The hourly release (ADR-007 (6)): every Claude set-aside whose
    release time has passed is released, whatever anyone visited. Reads
    nothing from the planner database. Returns how many it released."""
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        return _release_due(now, ClaudeEvent.BY_JOB)


def admit():
    """The locked step for a new step 1 (ADR-007 (1)): in one transaction on
    the current month row, (0) release every open set-aside whose release
    time has passed, (1) check the money-settings fingerprint, (4) check
    that recorded cost plus open amounts plus the new hold and set-aside fit
    the cap, then write the two entries. Returns (verdict, Admission); the
    Admission is None unless the verdict is OK."""
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        recorded = ClaudeSettings.objects.filter(id=1).first()
        if recorded is None and rate is not None:
            recorded = ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
        settings_ok = recorded is None or recorded.fingerprint == fingerprint()
        verdict = _decide(month.recorded_kes, _open_usd(now, include_due=True), rate, settings_ok)
        if verdict != OK:
            return verdict, None
        hold = ClaudeEntry.objects.create(
            kind=ClaudeEntry.HOLD, usd=step1_most_usd(), created_at=now)
        aside = ClaudeEntry.objects.create(
            kind=ClaudeEntry.SET_ASIDE, usd=step2_most_usd(), created_at=now,
            release_at=now + RELEASE_AFTER)
    return OK, Admission(hold.ref, aside.ref, now)


def _record_cost(month, hold, usd, now):
    """Record the actual cost of a request in KES with its rate in the
    locked month's row, and settle the hold. Returns the cost in dollars."""
    cost = hold.usd if usd is None else min(Decimal(str(usd)), hold.usd)
    rate = current_rate()
    kes = _kes(cost, rate)
    ClaudeCost.objects.create(
        month=month.month, usd=cost, kes_per_usd=rate, kes=kes, recorded_at=now)
    month.recorded_kes = month.recorded_kes + kes
    month.save(update_fields=["recorded_kes"])
    hold.state = ClaudeEntry.SETTLED
    hold.closed_at = now
    hold.save(update_fields=["state", "closed_at"])
    return cost


def settle(admission, usd=None, keep=True):
    """The request ended. The hold becomes the actual cost, recorded in KES
    with its rate (the most-cost when `usd` is None: no reply). The cost is
    never recorded above the hold, which is the most the request can cost.
    The cost belongs to the month whose cap admitted the start (komy, S9,
    2026-12-15), even when the request ends after 00:00 EAT on the 1st; it is
    valued at the rate current when it is recorded.
    With `keep` False (the start showed nothing) the whole set-aside is
    released at once too. A second call for the same admission changes
    nothing."""
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(admission.at)
        hold = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.hold, state=ClaudeEntry.OPEN).first()
        if hold is None:
            return False
        _record_cost(month, hold, usd, now)
        if not keep:
            ClaudeEntry.objects.filter(
                ref=admission.set_aside, state=ClaudeEntry.OPEN,
            ).update(state=ClaudeEntry.RELEASED, closed_at=now)
    return True


def release(admission, keep=False):
    """Give the hold back unrecorded, and the set-aside too unless `keep`:
    the way out when settle itself fails, so nothing stays open for ever."""
    now = clock.now()
    refs = [admission.hold] if keep else [admission.hold, admission.set_aside]
    with transaction.atomic(using="default"):
        ClaudeEntry.objects.filter(ref__in=refs, state=ClaudeEntry.OPEN).update(
            state=ClaudeEntry.RELEASED, closed_at=now)


def _kept_time(entry_ref):
    row = ClaudeEvent.objects.filter(entry_ref=entry_ref, kind=ClaudeEvent.KEPT).order_by("at").first()
    return None if row is None else row.at


def confirm_admit(set_aside_ref):
    """The locked step for a Confirm (ADR-007 (2), (3), design "The 7-day
    release"): in one transaction on the current month row, (0) release
    every due set-aside, (1) check the settings, then decide:
    - the plan's own set-aside is open and not yet due: keep it (clear its
      release time); a set-aside already kept stays kept;
    - there is none (late confirmer, plan made before the ledger, released
      or missing): a new kept set-aside is written.
    The attempt draws the step 2 most-cost from the set-aside plus free
    room: any shortfall must fit the cap (recorded plus open plus the
    shortfall), or nothing is written and the verdict is LATE. A Confirm is
    never turned away for a pause of new plans. Returns (verdict, Admission);
    the Admission is None unless the verdict is OK."""
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        recorded = ClaudeSettings.objects.filter(id=1).first()
        if recorded is None and rate is not None:
            recorded = ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
        if rate is None:
            return NO_RATE, None
        if recorded is not None and recorded.fingerprint != fingerprint():
            return SETTINGS_CHANGED, None
        entry = None
        if set_aside_ref is not None:
            entry = ClaudeEntry.objects.select_for_update().filter(
                ref=set_aside_ref, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN).first()
        most = step2_most_usd()
        have = Decimal(0) if entry is None else entry.usd
        shortfall = max(Decimal(0), most - have)
        open_usd = _open_usd(now, include_due=True)
        if month.recorded_kes + (open_usd + shortfall) * rate > cap_kes():
            return LATE, None
        created = entry is None
        kept_at = None
        if created:
            # the new kept set-aside is written at the step 2 most-cost (open
            # question 5), then the draw below takes it
            entry = ClaudeEntry.objects.create(
                kind=ClaudeEntry.SET_ASIDE, usd=most, created_at=now)
            have = most
            ClaudeEvent.objects.create(entry_ref=entry.ref, kind=ClaudeEvent.KEPT, at=now)
            kept_at = now
        elif entry.release_at is not None:
            entry.release_at = None
            ClaudeEvent.objects.create(entry_ref=entry.ref, kind=ClaudeEvent.KEPT, at=now)
            kept_at = now
        else:
            kept_at = _kept_time(entry.ref) or now
        hold = ClaudeEntry.objects.create(kind=ClaudeEntry.HOLD, usd=most, created_at=now)
        drew = min(have, most)
        entry.usd = have - drew
        entry.save(update_fields=["usd", "release_at"])
    return OK, Admission(hold.ref, entry.ref, now, kept_at=kept_at, created=created, drew=drew)


def settle_step2(admission, usd=None, shown=False):
    """The step 2 attempt ended. The draw becomes the actual cost, recorded
    in the month of the Confirm press that admitted it (komy, 2026-12-15).
    With `shown` (step 2 was written) the rest of the plan's set-aside is
    released; otherwise the set-aside stays kept and gets back what the
    attempt drew beyond its actual cost. A second call changes nothing."""
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(admission.at)
        hold = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.hold, state=ClaudeEntry.OPEN).first()
        if hold is None:
            return False
        cost = _record_cost(month, hold, usd, now)
        aside = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.set_aside, state=ClaudeEntry.OPEN).first()
        if aside is not None:
            if shown:
                aside.state = ClaudeEntry.RELEASED
                aside.closed_at = now
                aside.save(update_fields=["state", "closed_at"])
                ClaudeEvent.objects.create(entry_ref=aside.ref, kind=ClaudeEvent.BY_SHOWN, at=now)
            else:
                # only what the set-aside itself gave is given back to it; the
                # free-room part of the draw returns to the free room
                aside.usd = aside.usd + max(Decimal(0), admission.drew - min(cost, admission.drew))
                aside.save(update_fields=["usd"])
    return True


def keep_draw_open(admission):
    """`settle_step2` itself failed: never release the draw unrecorded. The
    hold stays OPEN, so the pot keeps accounting for the attempt (its
    most-cost, until TASK-038's tidy-up of stopped attempts records it), and
    the set-aside is restored to its pre-draw amount, so the cap is never
    under-counted. A set-aside that is no longer open is left as it is."""
    with transaction.atomic(using="default"):
        _lock_month(clock.now())
        aside = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.set_aside, state=ClaudeEntry.OPEN).first()
        hold = ClaudeEntry.objects.filter(ref=admission.hold, state=ClaudeEntry.OPEN).exists()
        if aside is not None and hold:
            aside.usd = aside.usd + admission.drew
            aside.save(update_fields=["usd"])


def undo_confirm(admission):
    """The plan row could not be written after the platform commit: give
    the draw back. A set-aside already kept stays kept (the next press finds
    it kept); one this press made is released, since nothing links it."""
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        hold = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.hold, state=ClaudeEntry.OPEN).first()
        aside = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.set_aside, state=ClaudeEntry.OPEN).first()
        if hold is not None:
            hold.state = ClaudeEntry.RELEASED
            hold.closed_at = now
            hold.save(update_fields=["state", "closed_at"])
            if aside is not None and not admission.created:
                aside.usd = aside.usd + admission.drew
                aside.save(update_fields=["usd"])
        if aside is not None and admission.created:
            aside.state = ClaudeEntry.RELEASED
            aside.closed_at = now
            aside.save(update_fields=["state", "closed_at"])


def release_refs(refs, kind=None):
    """Release the open set-asides under these references at once (the
    plan was deleted); `kind` names the release fact to note."""
    refs = [ref for ref in refs if ref is not None]
    if not refs:
        return 0
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        rows = list(ClaudeEntry.objects.select_for_update().filter(
            ref__in=refs, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN))
        if not rows:
            return 0
        ClaudeEntry.objects.filter(ref__in=[row.ref for row in rows]).update(
            state=ClaudeEntry.RELEASED, closed_at=now)
        if kind is not None:
            ClaudeEvent.objects.bulk_create([_event(row.ref, kind, now, row.release_at) for row in rows])
    return len(rows)


def kept_times(since=None, chunk=500):
    """(entry reference, kept time) of set-asides kept since `since`, in
    chunks, for the tidy-up that copies a missing kept time back to its plan."""
    rows = ClaudeEvent.objects.filter(kind=ClaudeEvent.KEPT)
    if since is not None:
        rows = rows.filter(at__gte=since)
    pairs = list(rows.order_by("at").values_list("entry_ref", "at"))
    return [pairs[i:i + chunk] for i in range(0, len(pairs), chunk)]


def set_rate(raw, actor=None):
    """komy's rate action: KES for one US dollar, a number above zero. The
    new row is written under the month lock, so no check runs half on the old
    rate; every open amount is re-valued at once because amounts are kept in
    dollars. Raises ValueError with a plain line when the rate cannot be used."""
    try:
        rate = Decimal((raw or "").strip())
    except InvalidOperation:
        raise ValueError("Type the rate as a number, for example 130.") from None
    if not rate.is_finite() or rate <= 0 or rate > RATE_MAX:
        raise ValueError("The rate must be above 0 and at most 10,000.")
    if rate != rate.quantize(Decimal("0.0001")):
        raise ValueError("Use at most 4 digits after the point.")
    with transaction.atomic(using="default"):
        _lock_month()
        ClaudeRate.objects.create(kes_per_usd=rate, set_at=clock.now())
    audit.event(actor, "planner.claude_rate_set", rate=str(rate))
    return rate


def history(limit=10):
    """The latest rates, newest first: (when, rate)."""
    return [(row.set_at, row.kes_per_usd)
            for row in ClaudeRate.objects.order_by("-id")[:limit]]


def rate_alert():
    """While no rate is set, komy gets one alert a day. The text holds no
    count of any plan and no plan data. Runs inside the hourly job."""
    if current_rate() is not None:
        return None
    return alerts.send(
        "planner_rate_missing",
        "No exchange rate is set for the planner's Claude limit, so no new plan starts. "
        "Set it on the planner page in the back office.",
        dedupe_key="planner-rate-missing", dedupe_hours=24)
