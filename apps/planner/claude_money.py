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

Out of scope here (other tasks): Confirm, step 2 and the 7-day release job
(TASK-037), stopped attempts, deletions and the re-sizing step (TASK-038),
the page's money sections (TASK-039).
"""
import datetime as dt
import hashlib
from decimal import ROUND_UP, Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum

from apps.core import alerts, audit, clock
from apps.planner.models import ClaudeCost, ClaudeEntry, ClaudeMonth, ClaudeRate, ClaudeSettings

# What a verdict can be. The same function decides the fast check and the
# locked step, so the same state gives the same message.
OK = "ok"
PAUSED = "paused"        # the next start would not fit: the shared pause message
NO_RATE = "no_rate"      # komy has not set a rate: the busy message
SETTINGS_CHANGED = "settings_changed"  # the running money settings differ from the recorded ones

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
    """The two entries one start holds: references only."""

    def __init__(self, hold, set_aside, at):
        self.hold = hold
        self.set_aside = set_aside
        self.at = at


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
        ClaudeEntry.objects.filter(
            kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN, release_at__lte=now,
        ).update(state=ClaudeEntry.RELEASED, closed_at=now)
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
