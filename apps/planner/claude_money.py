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

TASK-038 adds the tidy-up of every failure: the hourly job records a hold
older than its budget plus 10 minutes at its most-cost (a stopped attempt,
or a settle that failed), releases set-asides no plan names after 2 hours
(only when the planner database answered) and of plans that show step 2,
and deletes released entries; the re-sizing step (`resize`) sizes untouched
set-asides to a new step 2 most-cost before the new web process starts; a
running copy whose settings differ from the recorded ones alerts komy.

TASK-039 adds the read side for komy's page (`report`), the pause days and
late confirmations by outcome (`ClaudeDay`, written only on the pause and
late paths) and the monthly summary (`monthly_summary`).

TASK-040 adds the restore (design "Rollback" steps (2) and (3), Claude pot
only): `reconcile` rebuilds the set-asides from what each plan row holds, and
`record_restore_correction` enters komy's "restore correction" cost.

TASK-056 adds the day's overall limit of new plans (ADR-013): the locked step
for a new step 1 checks it before both pots and raises the day's count only
when it lets the start through.

TASK-063 (ADR-007 (3), (4), (6)) adds the pause side of the money. A Confirm
pressed during a harm pause makes no request: it keeps the plan's open
set-asides, or, when they were released, makes the late checks and writes new
kept ones (`confirm_in_pause`). A first step 1 settle that finds a pause in
force holds the result: both set-asides lose their release time and are marked
"held until resume". A step 2 result that passes then is held, paid from its
set-aside, which stays kept (`settle_held_step2`). The marks (`ResultMark`) are
written under the same month lock a harm report takes. Held is not kept: an
open set-aside with no release time is kept by a Confirm unless it carries the
"held" mark.

TASK-064 (ADR-007 (3a)) adds the withdrawal: a finding that names a version a
plan's step 1 used withdraws a Confirm kept during a pause; the set-asides are
marked "held until resume" and "withdrawn" (`withdraw`), and both locked
Confirm steps keep nothing on a noticed step 1.

TASK-065 (ADR-007 (4)) adds the money side of the resume: the transaction
that ends the pause dates every set-aside marked "held until resume" (pause
end plus 7 days) and clears the marks (`date_held`); a Confirm kept during a
pause then makes its step 2 from the kept amounts with no room check.

TASK-066 (ADR-012 (3c), ADR-007 (3a), (4), (5)) adds the locked step of a
remake (`admit_remake`): a hold only for step 1; for step 2 the set-aside's
rest plus free room. A remake sets no mark and moves no release time. A
Confirm on a remade plan draws on the plan's own kept amounts with no room
check when they cover it, and clears a withdrawal's marks.

TASK-049 adds the picture pot (`picture_money`), which shares this module's
month lock: its set-aside is written, kept and released in the same
transactions as the Claude one, under the same reference.
"""
import datetime as dt
import hashlib
import logging
from decimal import ROUND_UP, Decimal, InvalidOperation

from django.conf import settings
from django.db import ProgrammingError, transaction
from django.db.models import F, Q, Sum

from apps.core import alerts, audit, clock
from apps.planner import alert_hold, client, findings, harm, limits, picture_money, picture_status
from apps.planner.models import (
    ClaudeCost, ClaudeDay, ClaudeDrawLink, ClaudeEntry, ClaudeEvent, ClaudeMonth, ClaudeRate,
    ClaudeSettings, ResultMark,
)

log = logging.getLogger(__name__)

# What a verdict can be. The same function decides the fast check and the
# locked step, so the same state gives the same message.
OK = "ok"
PAUSED = "paused"        # the next start would not fit: the shared pause message
NO_RATE = "no_rate"      # komy has not set a rate: the busy message
SETTINGS_CHANGED = "settings_changed"  # the running money settings differ from the recorded ones
LATE = "late"            # a Confirm with no room for step 2 (the late-confirmer message)
PICTURES_FULL = "pictures_full"  # inside `admit` only: given out as PAUSED
DAY_FULL = "day_full"    # a new step 1 past the day's overall limit: the daily-limit message
HARM_PAUSED = "harm_paused"  # TASK-062: a harm pause is in force: nothing is written
HELD = "held"            # TASK-063: the plan's result is held: a press changes nothing
NOT_PAUSED = "not_paused"  # TASK-063: the pause ended before the paused press's locked step
NOTICED = "noticed"      # TASK-064: a finding names a version the step 1 used: nothing is kept
REMAKE_DUE = "remake_due"  # TASK-065: the resume removed a result of the plan: nothing is kept

# PostgreSQL's "undefined table".
_NO_TABLE = "42P01"

# The money settings (made-up design figures on test copies; the cap is
# BR-006's). A copy may override them in its settings for tests.
CAP_KES = Decimal("25000")
STEP1_MOST_USD = Decimal("0.04")
STEP2_MOST_USD = Decimal("0.07")
RELEASE_AFTER = dt.timedelta(days=7)

# The hourly tidy-up (TASK-038, ADR-007 (6), design flow 7).
HOLD_GRACE = dt.timedelta(minutes=10)     # a hold is stopped when older than its budget plus this
NO_PLAN_AFTER = dt.timedelta(hours=2)     # a set-aside no plan names is released after this
RELEASED_KEPT_FOR = dt.timedelta(hours=1)  # a released entry is deleted by the first run after this

# What the re-sizing step can end as.
RESIZED = "resized"
UNCHANGED = "unchanged"
REFUSED = "refused"      # the higher most-costs would not fit: nothing changed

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
    settings_ok = settings_ok and picture_money.settings_match()
    verdict = _decide(recorded, _open_usd(now), rate, settings_ok)
    if verdict == SETTINGS_CHANGED:
        settings_alert(in_request=True)
    elif verdict == PAUSED:
        note_pause(recorded, rate, now)
    elif (verdict == OK and not picture_money.has_room(now)
          # the gate is asked only when the pot is full: once per new step 1
          # otherwise, in the locked step (TASK-048)
          and picture_money.gate_open(picture_status.gate())):
        picture_money.note_pause(now)
        verdict = PAUSED
    return verdict


def _lock_month(moment=None):
    """Make the month row if this is the first check of the month (a racing
    loser re-reads the winner's row) and lock it. Call inside a transaction."""
    month = this_month(moment)
    ClaudeMonth.objects.get_or_create(month=month)
    return ClaudeMonth.objects.select_for_update().get(month=month)


# ------------------------------------------- the pause days and late outcomes
# TASK-039 (FR-008, design "Observability"). Nothing else records either. They
# are written after the locked step has ended, only on the pause path and the
# late-check path, and a failure to write never changes the farmer's answer.

def _month_recorded(moment=None):
    month = ClaudeMonth.objects.filter(month=this_month(moment)).first()
    return Decimal(0) if month is None else month.recorded_kes


def _day_row(moment):
    """Make the day's row if it is the first fact of the day and return it
    locked (a racing loser re-reads the winner's row)."""
    day = moment.astimezone(clock.EAT).date()
    ClaudeDay.objects.get_or_create(day=day)
    return ClaudeDay.objects.select_for_update().get(day=day)


def pause_cause(recorded_kes, rate):
    """Why the pot paused: BY_COST when recorded cost plus the new start's two
    most-costs would not fit even with nothing open, otherwise BY_SET_ASIDES
    (open holds and set-asides fill the rest)."""
    need = (step1_most_usd() + step2_most_usd()) * rate
    return BY_COST if recorded_kes + need > cap_kes() else BY_SET_ASIDES


def note_pause(recorded_kes, rate, moment):
    try:
        cause = pause_cause(recorded_kes, rate)
        with transaction.atomic(using="default"):
            row = _day_row(moment)
            if cause == BY_COST:
                row.paused_by_cost = True
            else:
                row.paused_by_set_asides = True
            row.save(update_fields=["paused_by_cost", "paused_by_set_asides"])
    except Exception:  # noqa: BLE001 - the pause message stands whatever this does
        log.exception("the pause day could not be recorded")


def note_late(passed):
    try:
        field = "late_passed" if passed else "late_turned_away"
        with transaction.atomic(using="default"):
            row = _day_row(clock.now())
            ClaudeDay.objects.filter(day=row.day).update(**{field: F(field) + 1})
    except Exception:  # noqa: BLE001 - the Confirm answer stands whatever this does
        log.exception("the late confirmation could not be recorded")


BY_COST = "by recorded cost"
BY_SET_ASIDES = "by set-asides"


class Admission:
    """The two entries one start holds: references only. For a Confirm,
    `hold` is the draw for the step 2 attempt, `set_aside` the plan's kept
    set-aside, `kept_at` the time it was kept and `created` whether this
    press made the set-aside."""

    def __init__(self, hold, set_aside, at, kept_at=None, created=False, drew=Decimal(0),
                 picture_gate=None, late_pictures=None, in_pause=False):
        self.hold = hold
        self.set_aside = set_aside
        self.at = at
        self.kept_at = kept_at
        self.created = created
        self.drew = drew        # what the set-aside itself gave to the draw (dollars)
        self.picture_gate = picture_gate        # the gate's answer at a new step 1 or a Confirm
        self.late_pictures = late_pictures      # a Confirm's late picture check, if one was made
        self.in_pause = in_pause                # these set-asides were kept by a press during a pause

    @property
    def marks_no_pictures(self):
        return self.late_pictures in (picture_money.NO_ROOM, picture_money.GATE_CLOSED)


def _event(entry_ref, kind, now, release_at=None):
    late = None
    if release_at is not None:
        late = max(0, int((now - release_at).total_seconds()))
    return ClaudeEvent(entry_ref=entry_ref, kind=kind, at=now, late_seconds=late)


def _release_due(now, kind):
    """Release every open set-aside whose release time has passed and note
    how late each one was; the picture ones go with them. Returns the number
    of Claude ones. Call inside the month lock."""
    picture_money.release_due(now)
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


def settings_alert(*, in_request=False):
    """The running copy's money settings differ from the recorded ones: komy
    gets one alert a day for each pot that differs. The text holds no count
    and no plan data, and a failure to send never changes the farmer's answer
    (the busy message). Inside a farmer's request (`in_request`) each alert is
    sent whole or not at all, through the process's hold; the picture job
    calls it without."""
    try:
        recorded = ClaudeSettings.objects.filter(id=1).first()
        differing = []
        if recorded is not None and recorded.fingerprint != fingerprint():
            differing.append(("Claude", "planner-settings-changed"))
        if not picture_money.settings_match():
            differing.append(("picture", "planner-picture-settings-changed"))
        for pot, key in differing:
            def send():
                alerts.send(
                    "planner_settings_changed",
                    f"A running copy of the planner has {pot} money settings that differ from the "
                    "recorded ones, so it starts nothing new. Run the re-sizing step, or restart "
                    "that copy with the recorded settings.",
                    dedupe_key=key, dedupe_hours=24)

            if in_request:
                alert_hold.send("planner_settings_changed", send)
            else:
                send()
    except Exception as error:  # noqa: BLE001 - the busy message stands whatever the alert does
        if in_request:  # the class only: an error's own text could name the mail server
            log.error("planner: the planner_settings_changed alert could not be sent: %s",
                      type(error).__name__)
        else:
            log.exception("the settings alert could not be sent")


def admit():
    """The locked step for a new step 1 (see `_admit`); a settings mismatch
    also alerts komy, after the locked step has ended."""
    gate = picture_status.gate()
    verdict, admission = _admit(gate)
    if verdict == SETTINGS_CHANGED:
        settings_alert(in_request=True)
    elif verdict == PAUSED:
        note_pause(_month_recorded(), current_rate(), clock.now())
    elif verdict == PICTURES_FULL:
        picture_money.note_pause(clock.now())
        verdict = PAUSED
    return verdict, admission


def _admit(gate):
    """The locked step for a new step 1 (ADR-007 (1)): in one transaction on
    the current month row, (0) release every open set-aside whose release
    time has passed, (1) check the money-settings fingerprint and that the
    day's count of new starts is below the overall limit (TASK-056), (4) check
    that recorded cost plus open amounts plus the new hold and set-aside fit
    the cap, then write the two entries and raise the day's count. When the picture gate is open the
    picture pot is checked too and its set-aside written with them (TASK-049).
    Returns (verdict, Admission); the Admission is None unless the verdict is
    OK."""
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        if harm.paused():
            return HARM_PAUSED, None
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        recorded = ClaudeSettings.objects.filter(id=1).first()
        if recorded is None and rate is not None:
            recorded = ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
        if rate is not None:
            picture_money.record_settings(now)
        settings_ok = ((recorded is None or recorded.fingerprint == fingerprint())
                       and picture_money.settings_match())
        verdict = _decide(month.recorded_kes, _open_usd(now, include_due=True), rate, settings_ok)
        # (`include_due` only matters before `_release_due`: it has just closed
        # every set-aside due at `now`, and a closed entry is never counted.)
        day = now.astimezone(clock.EAT).date()
        if verdict in (OK, PAUSED) and limits.day_full(day):
            return DAY_FULL, None
        if verdict != OK:
            return verdict, None
        pictures = picture_money.gate_open(gate)
        if pictures and not picture_money.has_room(now):
            return PICTURES_FULL, None
        hold = ClaudeEntry.objects.create(
            kind=ClaudeEntry.HOLD, usd=step1_most_usd(), created_at=now)
        aside = ClaudeEntry.objects.create(
            kind=ClaudeEntry.SET_ASIDE, usd=step2_most_usd(), created_at=now,
            release_at=now + RELEASE_AFTER)
        if pictures:
            picture_money.set_aside(aside.ref, now, release_at=aside.release_at)
        # TASK-063: until this start's settle, a pause finds the result unsettled
        _mark(aside.ref, ResultMark.PENDING, now)
        limits.count_start(day)
    return OK, Admission(hold.ref, aside.ref, now, picture_gate=gate)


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
    nothing.

    TASK-063: with `keep` True (the reply passed and was stored) and a harm
    pause in force, the result is held in this same transaction. The pause is
    read under the current month's lock, which a report takes, as well as the
    admission's. Only the plan's first step 1 is held (ADR-007 (4)): the one
    whose "pending" mark `_admit` wrote and no settle has removed yet."""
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
            picture_money.release_locked([admission.set_aside], now)
        elif _paused_under_lock(now) and ResultMark.PENDING in marks_of(admission.set_aside):
            _hold(admission.set_aside, now)
        _settled(admission.set_aside)
    return True


def _paused_under_lock(now):
    """Is a harm pause in force? Read under the current month's lock, the one a
    report takes (a request admitted last month holds only that month's). Call
    inside a transaction."""
    _lock_month(now)
    return harm.paused()


def _settled(set_aside_ref):
    """This start's result is settled: it is no longer pending."""
    _on_marks(ResultMark.objects.filter(entry_ref=set_aside_ref, kind=ResultMark.PENDING).delete)


def _mark(set_aside_ref, kind, now):
    _on_marks(lambda: ResultMark.objects.get_or_create(
        entry_ref=set_aside_ref, kind=kind, defaults={"at": now}))


def mark_held(set_aside_ref, now):
    """Mark a set-aside "held until resume" (the picture pot's restore)."""
    _mark(set_aside_ref, ResultMark.HELD, now)


def _on_marks(action, without=None):
    """Read or write the marks. A platform database still at an older migration
    has no mark table, so nothing was ever held there (TASK-023's upgrade run
    starts a plan on one): only that one error is read so."""
    try:
        with transaction.atomic(using="default"):     # a failed statement leaves the caller's transaction usable
            return action()
    except ProgrammingError as error:
        if getattr(error.__cause__, "sqlstate", None) != _NO_TABLE:
            raise
        return without


def _hold(set_aside_ref, now):
    """Hold a first step 1 result (ADR-007 (4)): both set-asides lose their
    release time and are marked "held until resume". Inside the month lock. A
    set-aside no longer open (the plan was deleted) is left alone."""
    aside = ClaudeEntry.objects.select_for_update().filter(
        ref=set_aside_ref, state=ClaudeEntry.OPEN).first()
    if aside is None:
        return
    aside.release_at = None
    aside.save(update_fields=["release_at"])
    picture_money.keep(set_aside_ref)
    _mark(set_aside_ref, ResultMark.HELD, now)


def marks_of(set_aside_ref):
    """The kinds of mark on a plan's set-aside."""
    return _on_marks(lambda: set(ResultMark.objects.filter(
        entry_ref=set_aside_ref).values_list("kind", flat=True)), set())


def any_marks():
    """Is there any mark at all? Asked before a plan's set-aside reference is
    read."""
    return _on_marks(ResultMark.objects.exists, False)


def result_held(set_aside_ref, unsettled_too=True):
    """May this plan's result not be shown? Yes when it is held, and, with
    `unsettled_too`, while a pause is in force over a step 1 result that is not
    settled yet (the settle is running, failed or was stopped): the reply is
    not shown, and no held mark is invented for it."""
    if set_aside_ref is None:
        return False
    marks = marks_of(set_aside_ref)
    if _result_held_back(marks) or ResultMark.HELD_STEP2 in marks:
        return True
    return unsettled_too and ResultMark.PENDING in marks and harm.paused()


def _result_held_back(marks):
    """A held step 1 result: the "held" mark, unless it is there for a withdrawn
    Confirm (TASK-064), whose step 1 is still shown."""
    return ResultMark.HELD in marks and ResultMark.WITHDRAWN not in marks


def results_to_judge(unsettled=True):
    """(references of step 1 results, references of step 2 results) the resume
    must judge: the held ones and, with `unsettled`, the step 1 results whose
    settle never removed their mark (TASK-065). A withdrawn Confirm's "held"
    mark is for no held result."""
    def of(kind):
        return set(_on_marks(lambda: list(ResultMark.objects.filter(kind=kind).values_list(
            "entry_ref", flat=True)), []))

    first = held_refs() - withdrawn_refs()
    if unsettled:
        first |= of(ResultMark.PENDING)
    return sorted(first), sorted(of(ResultMark.HELD_STEP2))


def date_held(until, judged):
    """The ledger side of the pause's end (ADR-007 (4)): every open set-aside of
    both pots marked "held until resume" gets the release time `until`; the
    "held" and "step 2 held" marks go, and the unsettled marks of the `judged`
    results. "withdrawn" stays. Call inside the month lock."""
    held = held_refs()
    ClaudeEntry.objects.filter(
        kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN, ref__in=held).update(release_at=until)
    picture_money.date_held(held, until)
    ResultMark.objects.filter(
        Q(kind__in=(ResultMark.HELD, ResultMark.HELD_STEP2))
        | Q(kind=ResultMark.PENDING, entry_ref__in=judged)).delete()


def kept_confirm_waits(set_aside_ref):
    """Was this plan's Confirm kept during a harm pause, not withdrawn and with
    its step 2 still to make (TASK-065)?"""
    if set_aside_ref is None:
        return False
    marks = marks_of(set_aside_ref)
    if ResultMark.KEPT_IN_PAUSE not in marks or marks & {ResultMark.WITHDRAWN, ResultMark.HELD_STEP2}:
        return False
    return ClaudeEntry.objects.filter(
        ref=set_aside_ref, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN,
        release_at__isnull=True).exists()


def kept_in_pause_refs():
    """The references of open set-asides whose Confirm was kept during a pause
    and that hold no step 2 result (TASK-064)."""
    held_step2 = ResultMark.objects.filter(kind=ResultMark.HELD_STEP2).values("entry_ref")
    kept = ResultMark.objects.filter(kind=ResultMark.KEPT_IN_PAUSE).exclude(entry_ref__in=held_step2)
    return list(ClaudeEntry.objects.filter(
        kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN, ref__in=kept.values("entry_ref"),
    ).order_by("ref").values_list("ref", flat=True))


def withdraw(set_aside_ref):
    """The ledger side of a withdrawal (TASK-064, ADR-007 (3a)), in one
    transaction under the month-row lock: the kept set-asides of both pots are
    marked "held until resume" and "withdrawn". A pair already withdrawn is left
    as it is, so a retry never marks it again after the resume. Returns False
    when the Confirm is not one the finding withdraws."""
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        marks = marks_of(set_aside_ref)
        if ResultMark.KEPT_IN_PAUSE not in marks or ResultMark.HELD_STEP2 in marks:
            return False
        aside = ClaudeEntry.objects.select_for_update().filter(
            ref=set_aside_ref, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN).first()
        if aside is None:
            return False
        if ResultMark.WITHDRAWN not in marks:
            _hold(set_aside_ref, now)
            _mark(set_aside_ref, ResultMark.WITHDRAWN, now)
    return True


def restore_withdrawn(set_aside_ref, now):
    """The restore's side of a withdrawn pair (both pots): write its marks again
    if the restore point lost them. Returns False when the marks show that the
    resume has already given the pair its date, which then stands."""
    if ResultMark.WITHDRAWN not in marks_of(set_aside_ref):
        _mark(set_aside_ref, ResultMark.HELD, now)
        _mark(set_aside_ref, ResultMark.WITHDRAWN, now)
    return ResultMark.HELD in marks_of(set_aside_ref)


def step1_held(set_aside_ref):
    return ResultMark.HELD in marks_of(set_aside_ref)


def settle_held_step2(admission, usd=None):
    """A step 2 reply passed the check: when a harm pause is in force the result
    is held (ADR-012 (4)). In one transaction the draw becomes the actual cost,
    the rest of the set-aside stays kept (never "held until resume") and the
    mark is written. Returns False, with nothing changed, when no pause is in
    force."""
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(admission.at)
        if not _paused_under_lock(now):
            return False
        settle_step2(admission, usd, shown=False)
        _mark(admission.set_aside, ResultMark.HELD_STEP2, now)
    return True


def drop_held_step2(set_aside_ref):
    """The held step 2 result could not be stored (the plan is gone or another
    press holds it): nothing is held, so the mark goes."""
    _on_marks(ResultMark.objects.filter(entry_ref=set_aside_ref, kind=ResultMark.HELD_STEP2).delete)


def keep_hold_open(admission, keep=False):
    """`settle` itself failed (TASK-038, komy's answer to question 9): never
    release the hold unrecorded, since a billed request would then be missing
    from the recorded cost. The hold stays OPEN, so the pot keeps counting
    it and the hourly tidy-up records it at its most-cost once it is older
    than its budget plus 10 minutes. The set-aside goes back at once unless
    a plan was made (`keep`). A plan made while a pause is in force stays
    pending, so it is not shown (TASK-063)."""
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        if keep:
            if not harm.paused():
                _settled(admission.set_aside)
            return
        ClaudeEntry.objects.filter(ref=admission.set_aside, state=ClaudeEntry.OPEN).update(
            state=ClaudeEntry.RELEASED, closed_at=now)
        picture_money.release_locked([admission.set_aside], now)
        _settled(admission.set_aside)


def _kept_time(entry_ref):
    row = ClaudeEvent.objects.filter(entry_ref=entry_ref, kind=ClaudeEvent.KEPT).order_by("at").first()
    return None if row is None else row.at


def admit_remake(set_aside_ref, step):
    """The locked step for a remake (TASK-066): refused during a harm pause;
    then (0) every due set-aside is released, (1) the settings are checked and
    the money must fit. A remade step 1 takes only a hold and sets nothing
    aside. A remade step 2 draws on the set-aside's rest plus free room. No day
    count, no picture set-aside, no mark and no release time changes. The
    attempt is settled by `settle_step2`. Returns (verdict, Admission or None)."""
    verdict, admission = _admit_remake(set_aside_ref, step)
    if verdict == SETTINGS_CHANGED:
        settings_alert(in_request=True)
    return verdict, admission


def _admit_remake(set_aside_ref, step):
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        if harm.paused():
            return HARM_PAUSED, None
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        recorded = ClaudeSettings.objects.filter(id=1).first()
        if recorded is None and rate is not None:
            recorded = ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
        if rate is None:
            return NO_RATE, None
        picture_money.record_settings(now)
        if ((recorded is not None and recorded.fingerprint != fingerprint())
                or not picture_money.settings_match()):
            return SETTINGS_CHANGED, None
        entry = None
        if step == 2 and set_aside_ref is not None:
            entry = ClaudeEntry.objects.select_for_update().filter(
                ref=set_aside_ref, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN).first()
        most = step1_most_usd() if step == 1 else step2_most_usd()
        drew = Decimal(0) if entry is None else min(entry.usd, most)
        if month.recorded_kes + (_open_usd(now, include_due=True) + most - drew) * rate > cap_kes():
            return PAUSED, None
        hold = ClaudeEntry.objects.create(kind=ClaudeEntry.HOLD, usd=most, created_at=now)
        if entry is not None:
            entry.usd = entry.usd - drew
            entry.save(update_fields=["usd"])
    return OK, Admission(hold.ref, None if entry is None else entry.ref, now, drew=drew)


def paused_now(admitted_at):
    """Is a harm pause in force, read under the month locks a report takes
    (TASK-066: a remake that ran when the report came is not shown)."""
    with transaction.atomic(using="default"):
        _lock_month(admitted_at)
        return _paused_under_lock(clock.now())


def _clear_withdrawal(set_aside_ref):
    """A withdrawn Confirm pressed again on the remade step 1 (TASK-066): the
    withdrawal's marks and the old press's mark go. Inside the month lock."""
    if set_aside_ref is not None and ResultMark.WITHDRAWN in marks_of(set_aside_ref):
        ResultMark.objects.filter(entry_ref=set_aside_ref, kind__in=(
            ResultMark.WITHDRAWN, ResultMark.KEPT_IN_PAUSE)).delete()


def confirm_admit(set_aside_ref, no_pictures=False, tables_used=(), remade=False):
    """The locked step for a Confirm (see `_confirm_admit`); a settings
    mismatch also alerts komy, after the locked step has ended."""
    gate = None if no_pictures else picture_status.gate()
    verdict, admission = _confirm_admit(set_aside_ref, gate, no_pictures, tables_used, remade)
    if verdict == OK:
        picture_money.note_late(admission.late_pictures)
    if verdict == SETTINGS_CHANGED:
        settings_alert(in_request=True)
    elif verdict == LATE:
        note_late(passed=False)
    elif verdict == OK and admission.created:
        note_late(passed=True)
    return verdict, admission


def _confirm_admit(set_aside_ref, gate, no_pictures, tables_used=(), remade=False):
    """The locked step for a Confirm (ADR-007 (2), (3), design "The 7-day
    release"): in one transaction on the current month row, a step 1 that
    carries the notice is refused with nothing written (TASK-064), then (0) release
    every due set-aside, (1) check the settings, then decide:
    - the plan's own set-aside is open and not yet due: keep it (clear its
      release time); a set-aside already kept stays kept;
    - there is none (late confirmer, plan made before the ledger, released
      or missing): a new kept set-aside is written.
    The attempt draws the step 2 most-cost from the set-aside plus free
    room: any shortfall must fit the cap (recorded plus open plus the
    shortfall), or nothing is written and the verdict is LATE. A Confirm kept
    during a harm pause and not withdrawn makes its step 2 from the kept
    amounts with no room check (TASK-065). So does a Confirm on a remade plan
    whose kept or withdrawn set-aside covers the whole attempt (TASK-066). A
    Confirm is never turned away for a pause of new plans. A Confirm let through then
    keeps the picture set-aside or makes the one picture check
    (`picture_money.confirm`). Returns (verdict, Admission); the Admission is
    None unless the verdict is OK."""
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        if findings.noticed(tables_used):
            return NOTICED, None
        if harm.paused():
            return HARM_PAUSED, None
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        recorded = ClaudeSettings.objects.filter(id=1).first()
        if recorded is None and rate is not None:
            recorded = ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
        if rate is None:
            return NO_RATE, None
        picture_money.record_settings(now)
        if ((recorded is not None and recorded.fingerprint != fingerprint())
                or not picture_money.settings_match()):
            return SETTINGS_CHANGED, None
        entry = None
        if set_aside_ref is not None:
            entry = ClaudeEntry.objects.select_for_update().filter(
                ref=set_aside_ref, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN).first()
        most = step2_most_usd()
        have = Decimal(0) if entry is None else entry.usd
        shortfall = max(Decimal(0), most - have)
        open_usd = _open_usd(now, include_due=True)
        kept_in_pause = (entry is not None and entry.release_at is None
                         and ResultMark.KEPT_IN_PAUSE in marks_of(entry.ref)
                         and ResultMark.WITHDRAWN not in marks_of(entry.ref))
        # TASK-066: a remade plan confirmed before (outside a pause, or in one
        # and then withdrawn) and wholly covered by its own set-aside
        kept_money = (remade and entry is not None and shortfall == 0
                      and (entry.release_at is None or ResultMark.WITHDRAWN in marks_of(entry.ref)))
        if not (kept_in_pause or kept_money) and month.recorded_kes + (open_usd + shortfall) * rate > cap_kes():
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
        late_pictures = picture_money.confirm(entry.ref, gate, no_pictures, now)
        if remade:
            _clear_withdrawal(set_aside_ref)
    return OK, Admission(hold.ref, entry.ref, now, kept_at=kept_at, created=created, drew=drew,
                         late_pictures=late_pictures, picture_gate=gate)


def confirm_in_pause(set_aside_ref, no_pictures=False, tables_used=(), remade=False):
    """A Confirm pressed during a harm pause (TASK-063, ADR-007 (3), (5),
    ADR-019 (4)): it counts when pressed and makes no request. In one
    transaction on the current month row:
    - the plan's set-aside is still open: it is kept (release time cleared, on
      the picture one too); this needs no rate and no matching settings;
    - there is none (released, or a plan made before the ledger): the late
      Claude check at this press, and only if it passes a new kept set-aside
      and then the one picture check.
    No hold is made. Returns (verdict, Admission or None): OK, LATE, NO_RATE,
    SETTINGS_CHANGED, HELD, NOT_PAUSED or NOTICED (a step 1 that carries the
    notice keeps nothing, TASK-064)."""
    gate = None if no_pictures else picture_status.gate()
    verdict, admission = _confirm_in_pause(set_aside_ref, gate, no_pictures, tables_used, remade)
    if verdict == OK:
        picture_money.note_late(admission.late_pictures)
        if admission.created:
            note_late(passed=True)
    elif verdict == LATE:
        note_late(passed=False)
    elif verdict == SETTINGS_CHANGED:
        settings_alert(in_request=True)
    return verdict, admission


def _confirm_in_pause(set_aside_ref, gate, no_pictures, tables_used=(), remade=False):
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        if not harm.paused():
            return NOT_PAUSED, None
        if set_aside_ref is not None:
            marks = marks_of(set_aside_ref)
            if _result_held_back(marks) or ResultMark.PENDING in marks:
                return HELD, None
        if findings.noticed(tables_used):
            return NOTICED, None
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        recorded = ClaudeSettings.objects.filter(id=1).first()
        settings_ok = ((recorded is None or recorded.fingerprint == fingerprint())
                       and picture_money.settings_match())
        entry = None
        if set_aside_ref is not None:
            entry = ClaudeEntry.objects.select_for_update().filter(
                ref=set_aside_ref, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN).first()
        created = entry is None
        newly_kept = created
        if created:
            if rate is None:
                return NO_RATE, None
            if not settings_ok:
                return SETTINGS_CHANGED, None
            if recorded is None:
                ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
            picture_money.record_settings(now)
            most = step2_most_usd()
            if month.recorded_kes + (_open_usd(now, include_due=True) + most) * rate > cap_kes():
                return LATE, None
            entry = ClaudeEntry.objects.create(
                kind=ClaudeEntry.SET_ASIDE, usd=most, created_at=now)
        elif entry.release_at is not None:
            entry.release_at = None
            entry.save(update_fields=["release_at"])
            newly_kept = True
        if remade:
            _clear_withdrawal(set_aside_ref)
        if newly_kept:
            ClaudeEvent.objects.create(entry_ref=entry.ref, kind=ClaudeEvent.KEPT, at=now)
            _mark(entry.ref, ResultMark.KEPT_IN_PAUSE, now)
            kept_at = now
        else:
            kept_at = _kept_time(entry.ref) or now
        # An open pair is kept whatever the settings; a late picture check is
        # made only under the recorded ones, and never by a press that finds
        # the pair already kept.
        late_pictures = picture_money.confirm(
            entry.ref, gate, no_pictures or not settings_ok or not newly_kept, now)
        in_pause = ResultMark.KEPT_IN_PAUSE in marks_of(entry.ref)
    admission = Admission(None, entry.ref, now, kept_at=kept_at, created=created,
                          late_pictures=late_pictures, picture_gate=gate, in_pause=in_pause)
    return OK, admission


def undo_pause_confirm(admission):
    """The plan row could not be written after a paused press's commit. A pair
    already there stays kept (the next press finds it kept); a new one this
    press made is released, since nothing links it."""
    if not admission.created:
        return
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        ClaudeEntry.objects.filter(ref=admission.set_aside, state=ClaudeEntry.OPEN).update(
            state=ClaudeEntry.RELEASED, closed_at=now)
        picture_money.release_locked([admission.set_aside], now)
        _on_marks(ResultMark.objects.filter(entry_ref=admission.set_aside).delete)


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
        if shown:
            picture_money.mark_shown([admission.set_aside], now)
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
    most-cost, until the hourly tidy-up of stopped attempts records it), and
    the set-aside is restored to its pre-draw amount, so the cap is never
    under-counted. A set-aside that is no longer open is left as it is.
    The link from the hold to the set-aside it drew from (and what it gave)
    is written with the restore, so that the hourly tidy-up, when it records
    the hold at its most-cost, takes the drawn amount off the restored
    set-aside again (TASK-038 pass 2, finding 1): recorded plus open is then
    the true commitment, not one step 2 most-cost more."""
    with transaction.atomic(using="default"):
        _lock_month(clock.now())
        aside = ClaudeEntry.objects.select_for_update().filter(
            ref=admission.set_aside, state=ClaudeEntry.OPEN).first()
        hold = ClaudeEntry.objects.filter(ref=admission.hold, state=ClaudeEntry.OPEN).exists()
        if aside is not None and hold:
            aside.usd = aside.usd + admission.drew
            aside.save(update_fields=["usd"])
            if admission.drew > 0:
                ClaudeDrawLink.objects.update_or_create(
                    hold_ref=admission.hold,
                    defaults={"set_aside_ref": admission.set_aside, "usd": admission.drew})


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
        if admission.created:
            picture_money.release_locked([admission.set_aside], now)


def release_refs(refs, kind=None, pictures=True):
    """Release the open set-asides under these references at once (the
    plan was deleted); `kind` names the release fact to note. The picture
    set-asides go with them unless `pictures` is False. Returns how many
    Claude ones."""
    refs = [ref for ref in refs if ref is not None]
    if not refs:
        return 0
    now = clock.now()
    with transaction.atomic(using="default"):
        _lock_month(now)
        if kind == ClaudeEvent.BY_DELETE:       # TASK-063: the marks go with the plan
            _on_marks(ResultMark.objects.filter(entry_ref__in=refs).delete)
        if pictures:
            picture_money.release_locked(refs, now)
        else:
            picture_money.mark_shown(refs, now)
        rows = list(ClaudeEntry.objects.select_for_update().filter(
            ref__in=refs, kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN))
        if not rows:
            return 0
        ClaudeEntry.objects.filter(ref__in=[row.ref for row in rows]).update(
            state=ClaudeEntry.RELEASED, closed_at=now)
        if kind is not None:
            ClaudeEvent.objects.bulk_create([_event(row.ref, kind, now, row.release_at) for row in rows])
    return len(rows)


def withdrawn_refs():
    """The set-aside references of Confirms a finding withdrew (TASK-064)."""
    return _on_marks(lambda: set(ResultMark.objects.filter(kind=ResultMark.WITHDRAWN).values_list(
        "entry_ref", flat=True)), set())


def held_refs():
    """The set-aside references marked "held until resume" (held step 1 results
    and withdrawn Confirms): their set-asides have no release time and are not
    kept."""
    return _on_marks(lambda: set(ResultMark.objects.filter(kind=ResultMark.HELD).values_list(
        "entry_ref", flat=True)), set())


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
    picture_money.rate_warning_alert(rate)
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


# ------------------------------------------------- the hourly money tidy-up
# TASK-038 (ADR-007 (6), design flow 7). `release_due` above is the first
# step; the steps below never need the planner database except where a
# function takes plan answers as an argument.

def record_stopped_holds():
    """Every hold still open after its budget plus 10 minutes belongs to an
    attempt that was stopped (a killed process) or whose settle failed: it
    is recorded at its most-cost, once, in the month of its own admission
    (komy, 2026-12-15), valued as `settle` values it. Needs a rate; with
    none nothing is recorded (no start can happen then either). Returns how
    many holds were recorded."""
    now = clock.now()
    cutoff = now - dt.timedelta(seconds=client.budget_seconds()) - HOLD_GRACE
    if current_rate() is None:
        return 0
    stale = list(ClaudeEntry.objects.filter(
        kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN, created_at__lt=cutoff
    ).values_list("created_at", flat=True))
    recorded = 0
    for first_of_month in sorted({this_month(created) for created in stale}):
        with transaction.atomic(using="default"):
            month = _lock_month(dt.datetime.combine(
                first_of_month, dt.time(12, 0), tzinfo=clock.EAT))
            for hold in ClaudeEntry.objects.select_for_update().filter(
                    kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN, created_at__lt=cutoff):
                if this_month(hold.created_at) == first_of_month:
                    _record_cost(month, hold, None, now)
                    _take_back_draw(hold.ref)
                    recorded += 1
    # TASK-063: a start stopped before its settle stays pending; once its
    # attempt is long over and no pause is in force, the mark is dropped
    pending = ResultMark.objects.filter(kind=ResultMark.PENDING, at__lt=cutoff)
    if _on_marks(pending.exists, False):
        with transaction.atomic(using="default"):
            if not _paused_under_lock(now):
                pending.delete()
    # a link whose hold is no longer open has nothing left to repair
    ClaudeDrawLink.objects.exclude(hold_ref__in=ClaudeEntry.objects.filter(
        kind=ClaudeEntry.HOLD, state=ClaudeEntry.OPEN).values("ref")).delete()
    return recorded


def _take_back_draw(hold_ref):
    """The hold of a failed step 2 settle was just recorded at its most-cost,
    which pays for what the attempt drew: take that amount off the restored
    set-aside, if it is still open (never below zero). Call inside the month
    lock."""
    link = ClaudeDrawLink.objects.filter(hold_ref=hold_ref).first()
    if link is None:
        return
    aside = ClaudeEntry.objects.select_for_update().filter(
        ref=link.set_aside_ref, state=ClaudeEntry.OPEN).first()
    if aside is not None:
        aside.usd = max(Decimal(0), aside.usd - link.usd)
        aside.save(update_fields=["usd"])
    link.delete()


def open_set_aside_refs(created_before=None):
    """References of the open set-asides (made before `created_before`, when
    given): the hourly tidy-up asks the planner database which have a plan."""
    rows = ClaudeEntry.objects.filter(kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN)
    if created_before is not None:
        rows = rows.filter(created_at__lt=created_before)
    return list(rows.values_list("ref", flat=True))


def release_without_plan(has_plan):
    """Release every open set-aside older than 2 hours that no plan names.
    `has_plan` answers, for a list of references, the set that a plan names;
    it raises when the planner database is unreachable, and then nothing is
    released for lack of a plan. Returns how many were released."""
    before = clock.now() - NO_PLAN_AFTER
    refs = list(set(open_set_aside_refs(before)) | set(picture_money.open_refs(before)))
    if not refs:
        return 0
    named = has_plan(refs)
    return release_refs([ref for ref in refs if ref not in named], ClaudeEvent.BY_JOB)


def release_shown(shown_refs):
    """Release every open set-aside whose plan shows step 2 (a release that
    was lost to a failure or a kill). `shown_refs` answers, for a list of
    references, the set whose plan shows step 2. Returns how many."""
    refs = open_set_aside_refs()
    if not refs:
        return 0
    return release_refs(list(shown_refs(refs)), ClaudeEvent.BY_SHOWN, pictures=False)


def delete_released():
    """Released entries are deleted by the first run that finds them closed
    at least an hour earlier. Costs and release facts stay. Returns how many."""
    cutoff = clock.now() - RELEASED_KEPT_FOR
    picture_money.delete_released(cutoff)
    return ClaudeEntry.objects.filter(state=ClaudeEntry.RELEASED, closed_at__lte=cutoff).delete()[0]


def resize():
    """The re-sizing step (ADR-007, design flow 17), run by hand before the
    new web process starts, with the new settings in force. When the
    recorded fingerprint differs from this process's: in one locked step,
    every untouched set-aside (open, still carrying a release time, so never
    drawn on) is sized to the new step 2 most-cost; a set-aside drawn on and
    every hold stay as they are. Higher most-costs must fit the cap (recorded
    plus open plus the increase) or nothing changes and the step is refused,
    the old settings staying in use. On success the new fingerprint is
    recorded, so a process still on the old settings is refused at its next
    locked step. Returns (verdict, how many set-asides were re-sized).

    TASK-049: settings in which 3 picture holds exceed the per-plan limit are
    refused. Changed picture settings are recorded here too, and the running
    picture budget is written on this month's row (only here once the row is
    made); open picture set-asides keep their amounts."""
    if not picture_money.holds_fit():
        return REFUSED, 0
    now = clock.now()
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        _release_due(now, ClaudeEvent.BY_LOCKED_STEP)
        rate = current_rate()
        if rate is None:
            return NO_RATE, 0
        recorded = ClaudeSettings.objects.filter(id=1).first()
        claude_same = recorded is not None and recorded.fingerprint == fingerprint()
        if claude_same and picture_money.settings_match():
            picture_money.record_settings(now)
            # the budget is no part of a fingerprint; this step still writes it
            return (RESIZED if picture_money.resize_budget(now) else UNCHANGED), 0
        untouched = []
        if not claude_same:
            most = step2_most_usd()
            untouched = list(ClaudeEntry.objects.select_for_update().filter(
                kind=ClaudeEntry.SET_ASIDE, state=ClaudeEntry.OPEN, release_at__isnull=False))
            increase = sum((max(Decimal(0), most - row.usd) for row in untouched), Decimal(0))
            if increase > 0 and month.recorded_kes + (
                    _open_usd(now, include_due=True) + increase) * rate > cap_kes():
                return REFUSED, 0
            for row in untouched:
                row.usd = most
                row.save(update_fields=["usd"])
            if recorded is None:
                ClaudeSettings.objects.create(fingerprint=fingerprint(), recorded_at=now)
            else:
                recorded.fingerprint = fingerprint()
                recorded.recorded_at = now
                recorded.save(update_fields=["fingerprint", "recorded_at"])
        picture_money.record_settings(now, replace=True)
        picture_money.resize_budget(now)
    picture_money.rate_warning_alert(rate)
    return RESIZED, len(untouched)


# ------------------------------------------- komy's page and the monthly summary
# TASK-039 (FR-008, design flow 8 and "Observability"). Read only, except the
# alert the summary sends. Nothing here holds a reference, token, input or
# address, and nothing opens a plan.

WINDOW_DAYS = 7           # "the last 7 days": today and the 6 East Africa Time days before it
PAUSE_WARNING_DAYS = 3    # the page warns at this many paused days of the last 7
SUMMARY_KIND = "planner_month"


def _window_start(now):
    today = now.astimezone(clock.EAT).date()
    first = today - dt.timedelta(days=WINDOW_DAYS - 1)
    return first, clock.eat(first.year, first.month, first.day)


def report(now=None):
    """Everything komy's page shows about the Claude pot, read from the
    ledger at `now`. Amounts are US dollars until `rate` converts them; a
    zero entry (a kept set-aside given back in full) adds nothing and is not
    counted. `unconfirmed` is [(release time, dollars)] by release time."""
    now = now or clock.now()
    rate = current_rate()
    recorded = _month_recorded(now)
    rows = list(ClaudeEntry.objects.filter(state=ClaudeEntry.OPEN, usd__gt=0))
    unconfirmed = sorted(
        ((row.release_at, row.usd) for row in rows
         if row.kind == ClaudeEntry.SET_ASIDE and row.release_at is not None), key=lambda pair: pair[0])
    held_marks = held_refs()
    no_time = [row for row in rows if row.kind == ClaudeEntry.SET_ASIDE and row.release_at is None]
    kept = [row.usd for row in no_time if row.ref not in held_marks]
    withdrawn_marks = withdrawn_refs()
    held = [row.usd for row in no_time if row.ref in held_marks - withdrawn_marks]
    withdrawn = [row.usd for row in no_time if row.ref in held_marks & withdrawn_marks]
    holds = [row.usd for row in rows if row.kind == ClaudeEntry.HOLD]
    open_usd = sum((row.usd for row in rows), Decimal(0))
    first_day, since = _window_start(now)
    days = list(ClaudeDay.objects.filter(day__gte=first_day))
    month_days = ClaudeDay.objects.filter(day__gte=this_month(now))
    events = ClaudeEvent.objects.filter(at__gte=since)
    counts = {kind: events.filter(kind=kind).count() for kind, _ in ClaudeEvent.KINDS}
    # the latest release by time (not the largest delay)
    latest = events.exclude(late_seconds__isnull=True).order_by("-at", "-late_seconds").values_list(
        "late_seconds", flat=True).first()
    return {
        "rate": rate, "recorded_kes": recorded, "open_usd": open_usd,
        "unconfirmed": unconfirmed, "kept": kept, "held": held, "withdrawn": withdrawn,
        "holds": holds,
        "next_release": unconfirmed[0][0] if unconfirmed else None,
        "late_passed": sum(day.late_passed for day in month_days),
        "late_turned_away": sum(day.late_turned_away for day in month_days),
        "paused_days": sum(1 for day in days if day.paused_by_set_asides or day.paused_by_cost),
        "paused_by_set_asides": sum(1 for day in days if day.paused_by_set_asides),
        "paused_by_cost": sum(1 for day in days if day.paused_by_cost),
        "over_cap": rate is not None and recorded + open_usd * rate > cap_kes(),
        "released": counts, "latest_late_seconds": latest, "window_first_day": first_day,
    }


def monthly_summary(now=None):
    """On the first East Africa Time day of a month, one alert to komy with
    last month's counts and recorded Claude cost and the reminder to check
    the bill against the rate. One a month: the alert's de-duplication key
    carries the month and its window is longer than a month; a missed day
    is not caught up on later days. Counts and cost only: no input, text,
    token, reference or address. Reads only the platform database. Returns
    the alert, or None."""
    from apps.planner import backoffice  # late: the page module needs the web app

    now = now or clock.now()
    today = now.astimezone(clock.EAT).date()
    if today.day != 1:
        return None
    last = (today - dt.timedelta(days=1)).replace(day=1)
    label = last.strftime("%Y-%m")
    figures = backoffice.monthly(backoffice.daily()).get(label, dict.fromkeys(backoffice.FIELDS, 0))
    month = ClaudeMonth.objects.filter(month=last).first()
    cost = Decimal(0) if month is None else month.recorded_kes
    rate = current_rate()
    check = "Check the Claude bill against your rate" + ("" if rate is None else f" of {_num(rate)}") + "."
    message = (
        f"Planner {label}: {check} Claude cost recorded KES {_num(cost)}. "
        f"Asked for {figures['requested']}, withheld {figures['withheld']}, not made {figures['not_made']}, "
        f"turned away {figures['turned_away']}, refused {figures['invalid']}, "
        f"table errors {figures['table_errors']}, step 2 plans {figures['step2']}.")
    return alerts.send(SUMMARY_KIND, message, dedupe_key=f"planner-month-{label}",
                       dedupe_hours=24 * 40)


def _num(value):
    """A ledger amount exactly, without trailing zeros."""
    return format(value.normalize(), "f")


# --------------------------------------------------- the restore (TASK-040)
# Design "Rollback" steps (2) and (3), Claude pot only. Run by hand, guided,
# by komy after a platform database restore, with the planner closed. The
# ledger holds no plan data: the plan rows' release facts come in as an
# argument (RISK-211), and only counts go out.

RECONCILED = "reconciled"


def _kept_event_exists(ref):
    return ClaudeEvent.objects.filter(entry_ref=ref, kind=ClaudeEvent.KEPT).exists()


def reconcile(facts, held=(), held_step2=(), withdrawn=(), dated=None, kept_in_pause=()):
    """Put the Claude pot's set-asides right after a restore of the platform
    database (the plans in the planner database were not restored).

    `facts` is a list of (set_aside_ref, state, first_start_at, kept_at), one
    for each plan row that names a set-aside; `state` is the plan's state,
    given as "step2" for a plan that shows step 2. In one locked step on the
    current month row:
    - a plan that shows step 2 gets none (its set-aside is released once step
      2 is shown); a plan with no first start time gets none;
    - a plan kept (`kept_at` set): its entry is re-created if missing or
      released, or, if restored but not kept, given the kept state (release
      time cleared, kept fact written);
    - a plan not kept, still inside its release time (first start plus 7
      days ahead): its entry is re-created with that release time if missing
      or released;
    - a plan not kept whose release time has passed: its open entry is
      released.
    TASK-063: `held` names the references whose plan row copies a held step 1
    result and `held_step2` a held step 2 one. A held pair is re-created if
    missing, given the held state if the restore point lost it, and never
    released by its first start time; a held step 2's mark is written again.
    TASK-064: `withdrawn` names the references whose plan row copies a withdrawn
    Confirm. Such a pair is never kept again nor released by its first start
    time; its marks are written again if lost, and once the resume has dated it
    the date stands.

    TASK-065: `dated` maps the references whose plan row copies the date the
    resume gave to that date. Where the restored marks do not show the pair as
    held, that date stands: the pair is neither held again nor kept again, and
    never released by its first start time.
    TASK-067: `kept_in_pause` names the references whose plan row copies a
    Confirm kept during a pause; its mark is written again if lost, so that a
    re-recorded finding can withdraw it and a visit after the resume makes its
    step 2.

    A re-created entry is written at the step 2 most-cost. Holds and draw
    links are left to the hourly tidy-up. A second run changes nothing.
    Returns (verdict, counts): verdict NO_RATE when komy has set no rate
    (nothing changed), else RECONCILED; counts has recreated, rekept,
    released and over_cap (whether recorded cost plus open amounts is over
    the cap afterwards)."""
    now = clock.now()
    counts = {"recreated": 0, "rekept": 0, "released": 0, "over_cap": False}
    with transaction.atomic(using="default"):
        month = _lock_month(now)
        rate = current_rate()
        if rate is None:
            return NO_RATE, counts
        wanted = {}
        for ref, plan_state, first_start_at, kept_at in facts:
            if ref is None or plan_state == "step2" or first_start_at is None:
                continue
            wanted[ref] = (first_start_at + RELEASE_AFTER, kept_at)
        existing = {}
        refs = list(wanted)
        for start in range(0, len(refs), 500):
            for entry in ClaudeEntry.objects.select_for_update().filter(
                    ref__in=refs[start:start + 500], kind=ClaudeEntry.SET_ASIDE):
                existing[entry.ref] = entry
        most = step2_most_usd()
        for ref in set(held_step2) & set(wanted):
            _mark(ref, ResultMark.HELD_STEP2, now)
        for ref in set(kept_in_pause) & set(wanted):
            _mark(ref, ResultMark.KEPT_IN_PAUSE, now)
        for ref, (release_at, kept_at) in wanted.items():
            entry = existing.get(ref)
            kept = kept_at is not None
            until = (dated or {}).get(ref)
            if (until is not None and (not kept or ref in withdrawn)
                    and ResultMark.HELD not in marks_of(ref)):
                if ref in withdrawn:
                    _mark(ref, ResultMark.WITHDRAWN, now)
                is_open = entry is not None and entry.state == ClaudeEntry.OPEN
                if until <= now:
                    if is_open:
                        entry.state, entry.closed_at = ClaudeEntry.RELEASED, now
                        entry.save(update_fields=["state", "closed_at"])
                        ClaudeEvent.objects.create(
                            entry_ref=ref, kind=ClaudeEvent.BY_JOB, at=now,
                            late_seconds=max(0, int((now - until).total_seconds())))
                        counts["released"] += 1
                elif not is_open:
                    if entry is None:
                        entry = ClaudeEntry(ref=ref, kind=ClaudeEntry.SET_ASIDE)
                    entry.state, entry.usd, entry.release_at = ClaudeEntry.OPEN, most, until
                    entry.created_at, entry.closed_at = now, None
                    entry.save()
                    counts["recreated"] += 1
                elif entry.release_at != until:
                    entry.release_at = until
                    entry.save(update_fields=["release_at"])
                    counts["rekept"] += 1
                continue
            # a dated pair that the restored marks show as held again stays held
            # (the resume cleared its plan row's "held" copy, TASK-065)
            holding = (ref in held or until is not None) and not kept
            if holding:
                _mark(ref, ResultMark.HELD, now)
            if ref in withdrawn:
                if not restore_withdrawn(ref, now):
                    continue
                kept, holding = False, True
            if not kept and not holding and release_at <= now:
                if entry is not None and entry.state == ClaudeEntry.OPEN:
                    entry.state = ClaudeEntry.RELEASED
                    entry.closed_at = now
                    entry.save(update_fields=["state", "closed_at"])
                    ClaudeEvent.objects.create(
                        entry_ref=ref, kind=ClaudeEvent.BY_JOB, at=now,
                        late_seconds=max(0, int((now - entry.release_at).total_seconds()))
                        if entry.release_at is not None else None)
                    counts["released"] += 1
                continue
            due = None if kept or holding else release_at
            if entry is None or entry.state != ClaudeEntry.OPEN:
                if entry is None:
                    entry = ClaudeEntry(ref=ref, kind=ClaudeEntry.SET_ASIDE)
                entry.state = ClaudeEntry.OPEN
                entry.usd = most
                entry.release_at = due
                entry.created_at = now
                entry.closed_at = None
                entry.save()
                if kept and not _kept_event_exists(ref):
                    ClaudeEvent.objects.create(entry_ref=ref, kind=ClaudeEvent.KEPT, at=kept_at)
                counts["recreated"] += 1
            elif holding and entry.release_at is not None:
                entry.release_at = None
                entry.save(update_fields=["release_at"])
                counts["rekept"] += 1
            elif kept and (entry.release_at is not None or not _kept_event_exists(ref)):
                if entry.release_at is not None:
                    entry.release_at = None
                    entry.save(update_fields=["release_at"])
                if not _kept_event_exists(ref):
                    ClaudeEvent.objects.create(entry_ref=ref, kind=ClaudeEvent.KEPT, at=kept_at)
                counts["rekept"] += 1
        counts["over_cap"] = month.recorded_kes + _open_usd(now, include_due=True) * rate > cap_kes()
    log.info("claude pot reconciled: %s", counts)
    return RECONCILED, counts


COST_USD_MAX = Decimal("100000000")


def record_restore_correction(day, raw_usd):
    """komy's "restore correction" cost entry (design "Rollback" step (3)):
    the whole figure of one UTC day from Anthropic's usage page, in US
    dollars, recorded in full as one cost at komy's current rate in the East
    Africa Time month that UTC day falls in, under that month's lock. Run
    once for every UTC day from the restore point's day; each run adds. The
    safe side is to count more: no ceiling on the figure. Raises ValueError
    with a plain line when the day or the figure cannot be used, and
    LookupError when no rate is set. Returns (kes, month, recorded_kes)."""
    if not isinstance(day, dt.date):
        raise ValueError("Type the day as year-month-day, for example 2027-06-14.")
    if day > clock.now().astimezone(dt.timezone.utc).date():
        raise ValueError("That UTC day has not come yet.")
    try:
        usd = Decimal((raw_usd or "").strip())
    except InvalidOperation:
        raise ValueError("Type the figure in US dollars as a number, for example 3.25.") from None
    if not usd.is_finite() or usd <= 0 or usd >= COST_USD_MAX:
        raise ValueError("The figure must be above 0 dollars.")
    if usd != usd.quantize(Decimal("0.000001")):
        raise ValueError("Use at most 6 digits after the point.")
    moment = dt.datetime.combine(day, dt.time(12, 0), tzinfo=dt.timezone.utc)
    with transaction.atomic(using="default"):
        month = _lock_month(moment)
        rate = current_rate()
        if rate is None:
            raise LookupError("No exchange rate is set.")
        kes = _kes(usd, rate)
        ClaudeCost.objects.create(
            month=month.month, usd=usd, kes_per_usd=rate, kes=kes, recorded_at=clock.now())
        month.recorded_kes = month.recorded_kes + kes
        month.save(update_fields=["recorded_kes"])
    log.info("restore correction recorded for %s", day)
    return kes, month.month, month.recorded_kes
