"""Planner data access for the views (design "Containers and boundaries",
TB-1, TB-2).

The views reach the plan row only through these functions: the guarded
manager is reachable through the access-policy module, and the service
enters policy.system_scope only after the token matches. The arrangement
record and the invalid-input count live in the platform database and hold
nothing about any farmer, so they need no policy scope.

TASK-006: the row stores the rule outputs (JSON-safe, numbers as their
exact display strings), the filled result text and the running attempt
with its start; the stand-in's slot-only text is filled here (ADR-004).
TASK-019: the outputs are step 1's (apps/planner/step1.py).
"""
import datetime as dt
import hashlib
import logging
from contextlib import contextmanager
from decimal import Decimal
from string import Formatter

from django.db import IntegrityError, transaction
from django.db.models import F

from apps.core import clock, policy
from apps.planner import claude_money, findings, limits, picture_money, pictures
from apps.planner.models import Arrangement, ClaudeEvent, InvalidInputCount, Plan, Step2Count


log = logging.getLogger(__name__)

# A "writing" attempt older than this is stuck and is cleared (TASK-008).
STALE_AFTER = dt.timedelta(minutes=5)
# A plan is deleted when its last visit is older than this (TASK-008).
KEEP_FOR = dt.timedelta(days=30)
# The keys of the plan row's `outputs` that copy a held result (TASK-063).
HELD_STEP1 = "held"
HELD_STEP2 = "held_step2"
# The key of `outputs` that records a Confirm withdrawn by a finding (TASK-064).
WITHDRAWN = "withdrawn"
WITHDRAWN_TEXT = "confirm withdrawn by finding"
# TASK-065. The keys of `outputs` for: which step's result the resume removed
# ("step1" or "step2"), whose remake is then due; the AI's reply to a held step
# 1, unfilled and with its language, for the resume's check (a held step 2 keeps
# it as "reply"); and
# the date the resume gave the set-asides held until it (on a held step 2, the
# mark that the resume kept it).
REMAKE_DUE = "remake_due"
HELD_REPLY = "held_reply"
RESUMED = "resumed"
# Plans deleted per statement by the hourly job (the job repeats until none
# is left, so a large backlog never holds one long statement).
BATCH = 1000


def token_hash(token):
    """The token is stored only as its SHA-256 hash and never logged
    (data handling policy). Any text hashes: a character that cannot be
    encoded is replaced, so a mistyped token never raises."""
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def claim(token, inputs):
    """Flow 2b: claim the form token once, by a unique insert of the plan
    row in state writing. A repeat tap, the back button or two taps at
    the same moment meet the existing row: the request then touches no
    plan row of its own and shows that plan, or the busy message while
    its attempt runs. Returns (plan, created). The running attempt and
    its start are recorded on the row (TASK-006's Migration line)."""
    digest = token_hash(token)
    moment = clock.now()
    try:
        # One transaction of its own, so the claim is complete and
        # committed before the stand-in is asked, and a repeat tap's
        # failed insert leaves the connection usable.
        with transaction.atomic(using="planner"):
            plan = Plan.objects.create(
                token_hash=digest, state=Plan.STATE_WRITING, inputs=inputs,
                attempt=1, attempt_started_at=moment,
                last_visit=moment,
            )
        return plan, True
    except IntegrityError:
        # The token matches an existing plan; only now does the service
        # enter the policy scope to read it (TB-2).
        with policy.system_scope("planner: repeated submit of a matching token"):
            plan = Plan.objects.get(token_hash=digest)
        if clear_if_stale(plan):
            # The earlier attempt was stuck: its row is gone and counted
            # once as not made; this request shows the busy message and
            # asks for nothing (the farmer's next press is a new submit).
            return None, False
        return plan, False


def record_first_start(plan, moment, set_aside_ref=None):
    """TASK-036 (ADR-007 (6)): the plan row's copy of its first step 1
    start, written after the ledger's own transaction has committed. Under
    the plan-row lock (TASK-037, T-055 review finding 10). TASK-037 also
    records the random reference of the plan's own set-aside, so a Confirm
    finds it; the ledger itself holds no reference to the plan."""
    changes = {"first_start_at": moment}
    if set_aside_ref is not None:
        changes["set_aside_ref"] = set_aside_ref
    with policy.system_scope("planner: the plan's first start time is copied"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(pk=plan.pk).first()
            if row is not None:
                Plan.objects.filter(pk=plan.pk).update(**changes)
    plan.first_start_at = moment
    if set_aside_ref is not None:
        plan.set_aside_ref = set_aside_ref


def mark_no_pictures(plan):
    """TASK-048 (ADR-021 (4)): mark the plan "no pictures" for good. Written
    once under the plan-row lock; nothing ever sets it back."""
    with policy.system_scope("planner: the plan is marked no pictures"):
        with transaction.atomic(using="planner"):
            Plan.objects.select_for_update().filter(pk=plan.pk).update(no_pictures=True)
    plan.no_pictures = True


def find(token):
    """The plan of this token if one exists, else None (no row is made).
    The copy of the first start time (TASK-036) is left out of this read,
    which never needs it, so a plan can still be read while the planner
    database is at an older migration (TASK-023's upgrade test); a caller
    that wants the copy reads `plan.first_start_at`, which loads it. The
    TASK-037 set-aside link and kept time are left out the same way."""
    with policy.system_scope("planner: a repeated submit of a matching token"):
        return (Plan.objects.filter(token_hash=token_hash(token))
                .defer("first_start_at", "set_aside_ref", "kept_at", "no_pictures").first())


def clear_if_stale(plan):
    """Clear an attempt that started more than 5 minutes ago and count it
    once as not made. A "writing" row is deleted; a "confirming" row (a
    step 2 attempt) goes back to step 1 and is never deleted (TASK-027).
    The count is taken only by the caller whose change took effect, so the
    job and a press racing never count twice. Returns True when this call
    cleared it."""
    if plan.state not in (Plan.STATE_WRITING, Plan.STATE_CONFIRMING) \
            or plan.attempt_started_at is None:
        return False
    cutoff = clock.now() - STALE_AFTER
    if plan.attempt_started_at >= cutoff:
        return False
    with policy.system_scope("planner: a stuck attempt is cleared"):
        if plan.state == Plan.STATE_WRITING:
            # TASK-038: the stopped first attempt's set-aside goes with its
            # row, under the row lock so a press that finished the row in
            # between keeps its set-aside; released first, so a failure
            # leaves the row, never an entry nothing could release.
            with transaction.atomic(using="planner"):
                row = Plan.objects.select_for_update().filter(
                    pk=plan.pk, state=Plan.STATE_WRITING, attempt_started_at__lt=cutoff,
                ).first()
                removed = 0
                if row is not None:
                    claude_money.release_refs([row.set_aside_ref], ClaudeEvent.BY_JOB)
                    removed, _ = Plan.objects.filter(pk=row.pk).delete()
        else:
            removed = Plan.objects.filter(
                pk=plan.pk, state=Plan.STATE_CONFIRMING, attempt_started_at__lt=cutoff,
            ).update(state=Plan.STATE_PRELIMINARY)
    if removed:
        limits.count(limits.NOT_MADE)
    return bool(removed)


def lookup(token):
    """The plan of this token, or None. Reads one row, writes nothing,
    never raises for any text (a mistyped link is just not found). Only
    token-shape failures are caught: a database failure surfaces as the
    error it is (a 500 whose report the log filter withholds)."""
    if not isinstance(token, str):
        return None
    try:
        return find(token)
    except (UnicodeError, ValueError):
        return None


def record_visit(plan):
    """An "Open my plan" press that shows the plan (step 1 or step 2): move
    the last visit to now and nothing else. Returns False when the row is
    already gone."""
    with policy.system_scope("planner: a plan is opened by its link"):
        return Plan.objects.filter(
            pk=plan.pk, state__in=(Plan.STATE_PRELIMINARY, Plan.STATE_STEP2),
        ).update(last_visit=clock.now()) == 1


def delete_expired():
    """Delete every plan whose last visit is more than 30 days before now;
    returns how many. Deletes in batches by primary key and takes no lock
    on the call slots."""
    cutoff = clock.now() - KEEP_FOR
    total = 0
    with policy.system_scope("planner: plans past 30 days after the last visit"):
        while True:
            found = list(Plan.objects.filter(last_visit__lt=cutoff)
                         .values_list("pk", "set_aside_ref")[:BATCH])
            if not found:
                return total
            ids = [pk for pk, _ in found]
            # The set-asides go first: a failure leaves the plan, never an
            # open entry that nothing could release (TASK-037).
            claude_money.release_refs([ref for _, ref in found], ClaudeEvent.BY_DELETE)
            with transaction.atomic(using="planner"):
                still = list(Plan.objects.select_for_update().filter(
                    pk__in=ids, last_visit__lt=cutoff).values_list("pk", flat=True))
                pictures.delete_for(still)
                total += Plan.objects.filter(pk__in=still).delete()[0]


def clear_stale_attempts():
    """Clear every stuck "writing" or "confirming" row; returns how many
    this call cleared."""
    cutoff = clock.now() - STALE_AFTER
    with policy.system_scope("planner: stuck attempts are listed"):
        stale = list(Plan.objects.filter(
            state__in=(Plan.STATE_WRITING, Plan.STATE_CONFIRMING),
            attempt_started_at__lt=cutoff))
    return sum(1 for plan in stale if clear_if_stale(plan))


def clear_every_running_attempt():
    """TASK-040 (restore, design "Rollback" step (2)): clear every "writing"
    and "confirming" row whatever its age, as `clear_if_stale` clears one: a
    "writing" row is deleted with its set-aside, a "confirming" row goes back
    to step 1, and each is counted once as not made by the call whose change
    took effect. The plans were not restored, so no attempt of theirs is
    running any more. Returns how many this call cleared."""
    with policy.system_scope("planner: every running attempt is cleared after a restore"):
        running = list(Plan.objects.filter(
            state__in=(Plan.STATE_WRITING, Plan.STATE_CONFIRMING)).values_list("pk", "state"))
        cleared = 0
        for pk, state in running:
            if state == Plan.STATE_WRITING:
                with transaction.atomic(using="planner"):
                    row = Plan.objects.select_for_update().filter(
                        pk=pk, state=Plan.STATE_WRITING).first()
                    removed = 0
                    if row is not None:
                        claude_money.release_refs([row.set_aside_ref], ClaudeEvent.BY_JOB)
                        removed, _ = Plan.objects.filter(pk=row.pk).delete()
            else:
                removed = Plan.objects.filter(
                    pk=pk, state=Plan.STATE_CONFIRMING).update(state=Plan.STATE_PRELIMINARY)
            if removed:
                limits.count(limits.NOT_MADE)
                cleared += 1
    return cleared


def release_facts(pictures=False):
    """The release facts of every plan row that names a set-aside, read in
    batches: (set-aside reference, state, first start, kept time). Reads
    nothing else of a plan; with `pictures`, the "no pictures" mark as well."""
    facts = []
    last = None
    with policy.system_scope("planner: the release facts of every plan are read"):
        while True:
            rows = Plan.objects.filter(set_aside_ref__isnull=False)
            if last is not None:
                rows = rows.filter(pk__gt=last)
            batch = list(rows.order_by("pk").values_list(
                "pk", "set_aside_ref", "state", "first_start_at", "kept_at",
                *(["no_pictures"] if pictures else []))[:BATCH])
            if not batch:
                return facts
            last = batch[-1][0]
            facts.extend(batch_row[1:] for batch_row in batch)


def reconcile_claude_pot():
    """The restore reconciliation of the Claude pot (TASK-040): clear every
    running attempt, then rebuild the set-asides from the plan rows' release
    facts. Returns (verdict, counts) as `claude_money.reconcile` does, with
    the number of attempts cleared added. With no rate set nothing is
    cleared or changed."""
    if claude_money.current_rate() is None:
        return claude_money.NO_RATE, {"cleared": 0, "recreated": 0, "rekept": 0, "released": 0,
                                      "over_cap": False}
    cleared = clear_every_running_attempt()
    held, held_step2 = held_copies()
    verdict, counts = claude_money.reconcile(
        release_facts(), held, held_step2, withdrawn_copies(), dated=dated_copies())
    return verdict, {**counts, "cleared": cleared}


def reconcile_picture_pot():
    """The restore reconciliation of the picture pot (TASK-049): clear every
    running attempt, then rebuild the picture set-asides from the plan rows'
    release facts. Returns the counts of `picture_money.reconcile` with the
    number of attempts cleared added."""
    cleared = clear_every_running_attempt()
    counts = picture_money.reconcile(
        release_facts(pictures=True), held_copies()[0], withdrawn_copies(), dated=dated_copies())
    return {**counts, "cleared": cleared}


def held_copies():
    """The plan rows' copies of held results (TASK-063, for the restore): the
    set-aside references of held step 1 results and of held step 2 ones. A held
    step 2 the resume kept is held no longer (TASK-065)."""
    with policy.system_scope("planner: the held results of every plan are read"):
        rows = Plan.objects.filter(set_aside_ref__isnull=False)
        return (set(rows.filter(outputs__has_key=HELD_STEP1).values_list("set_aside_ref", flat=True)),
                set(rows.filter(outputs__has_key=HELD_STEP2).exclude(outputs__held_step2__has_key=RESUMED)
                    .values_list("set_aside_ref", flat=True)))


def withdrawn_copies():
    """The set-aside references of plan rows that record a withdrawn Confirm
    (TASK-064, for the restore)."""
    with policy.system_scope("planner: the withdrawn Confirms of every plan are read"):
        return set(Plan.objects.filter(set_aside_ref__isnull=False, outputs__has_key=WITHDRAWN)
                   .values_list("set_aside_ref", flat=True))


def dated_copies():
    """{set-aside reference: the date the resume gave it}, from the plan rows
    (TASK-065, for the restore)."""
    with policy.system_scope("planner: the dates the resume gave are read"):
        found = Plan.objects.filter(set_aside_ref__isnull=False, outputs__has_key=RESUMED).values_list(
            "set_aside_ref", "outputs__resumed")
        return {ref: dt.datetime.fromisoformat(until) for ref, until in found}


def recorded_versions():
    """Every table version recorded on a plan, held step 2 results included
    (TASK-064). Reads nothing else of a plan."""
    with policy.system_scope("planner: the table versions on plans are listed"):
        lists = list(Plan.objects.values_list("tables_used", flat=True).distinct())
        lists += [held.get("tables_used") for held in Plan.objects.filter(
            outputs__has_key=HELD_STEP2).values_list("outputs__held_step2", flat=True)]
    return [version for used in lists for version in used or []]


def withdrawal_candidates(refs, states):
    """(plan key, step 1's table versions) of the rows in `states` naming one of
    these set-asides, with no step 2 held and no withdrawal recorded (TASK-064)."""
    found = []
    with policy.system_scope("planner: the plans a finding may withdraw are read"):
        for start in range(0, len(refs), BATCH):
            found.extend(Plan.objects.filter(set_aside_ref__in=refs[start:start + BATCH], state__in=states)
                         .exclude(outputs__has_key=HELD_STEP2).exclude(outputs__has_key=WITHDRAWN)
                         .values_list("pk", "tables_used"))
    return found


def withdraw_confirm(pk):
    """TASK-064 (ADR-012 (3b)): withdraw one kept Confirm. Under the plan-row
    lock, then the month-row lock: the ledger marks the set-asides and commits
    first (`claude_money.withdraw`), then the row clears the confirm choice and
    records the withdrawal. Stopped between the two, a later call ends the same.
    Returns True when this call recorded it."""
    with policy.system_scope("planner: a finding withdraws a kept Confirm"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(pk=pk, state=Plan.STATE_PRELIMINARY).first()
            if row is None or WITHDRAWN in row.outputs or not findings.noticed(row.tables_used):
                return False
            if not claude_money.withdraw(row.set_aside_ref):
                return False
            _write_withdrawal(row)
    return True


def _write_withdrawal(row):
    """The plan row's side of a withdrawal. A separate step so the write order
    (platform commit first) can be tested with a failure here."""
    outputs = {key: value for key, value in row.outputs.items() if key != "confirm"}
    Plan.objects.filter(pk=row.pk).update(outputs={**outputs, WITHDRAWN: WITHDRAWN_TEXT})


def set_aside_of(plan):
    """The reference of the plan's own set-aside (`find` leaves it out)."""
    with policy.system_scope("planner: a plan's set-aside reference is read"):
        return Plan.objects.filter(pk=plan.pk).values_list("set_aside_ref", flat=True).first()


def kept_reply(reply, lang):
    """What the resume checks again (TASK-065): the unfilled reply and the
    language it was asked in, which the plan row holds nowhere else."""
    return {"text": str(reply), "lang": lang}


def record_held(plan, reply=None):
    """TASK-063 (ADR-007 (6)): the plan row's copy of a held step 1 result,
    written after the ledger's commit. The ledger is the truth; this copy
    serves the restore."""
    with policy.system_scope("planner: a held result is copied to its plan"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(pk=plan.pk).first()
            if row is not None:
                kept = {} if reply is None or REMAKE_DUE in row.outputs else {HELD_REPLY: reply}
                Plan.objects.filter(pk=plan.pk).update(outputs={**row.outputs, HELD_STEP1: True, **kept})


def drop_held_reply(plan):
    """The result settled and is not held: the reply kept for the resume's
    check goes (TASK-065)."""
    with policy.system_scope("planner: the reply of a result not held is dropped"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(pk=plan.pk).first()
            if row is not None and HELD_REPLY in row.outputs:
                Plan.objects.filter(pk=plan.pk).update(
                    outputs={key: value for key, value in row.outputs.items() if key != HELD_REPLY})


def hold_step2(plan, attempt, outputs, result, reply=None):
    """TASK-063: a held step 2 result. The row goes back to step 1, whose own
    outputs and text stay (a remake may need them), with the step 2 result
    beside them; nothing that treats a step 2 plan as shown sees it. It is
    counted as step 2 here, once (ADR-012 (6)): the stored outputs say so.
    Only while this attempt holds the row."""
    with policy.system_scope("planner: a step 2 result is held"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(
                pk=plan.pk, state=Plan.STATE_CONFIRMING, attempt=attempt).first()
            if row is None:
                return False
            _add_step2_count()
            held = {"outputs": {**outputs, "counted": True}, "result": result,
                    "tables_used": outputs.get("tables_used", [])}
            if reply is not None:
                held["reply"] = reply               # TASK-065: what the resume checks again
            Plan.objects.filter(pk=plan.pk).update(
                state=Plan.STATE_PRELIMINARY, outputs={**row.outputs, HELD_STEP2: held},
                updated_at=clock.now())
    return True


# ------------------------------------------------------- the resume (TASK-065)

@contextmanager
def _row_of(set_aside_ref):
    """The plan row naming this set-aside (or None), under its row lock."""
    with policy.system_scope("planner: the resume judges a held result"):
        with transaction.atomic(using="planner"):
            yield Plan.objects.select_for_update().filter(set_aside_ref=set_aside_ref).first()


def judge_held_step1(set_aside_ref, stale):
    """Step 2 of the resume, for a held or unsettled step 1 result: where
    `stale(plan)`, the text and its figures are deleted and the remake marked
    due; the answers, the table versions and the ledger's marks stay. Returns
    False, not judged, for a plan that is not step 1. The one exception is a
    step 2 plan with no held mark: it was shown before the pause, and only a
    mark its step 1's settle never removed is left."""
    with _row_of(set_aside_ref) as row:
        if row is None:
            return True
        if row.state != Plan.STATE_PRELIMINARY:
            return row.state == Plan.STATE_STEP2 and not claude_money.step1_held(set_aside_ref)
        if row.outputs.get(REMAKE_DUE) != "step1" and stale(row):
            held = {key: row.outputs[key] for key in (HELD_STEP1,) if key in row.outputs}
            Plan.objects.filter(pk=row.pk).update(
                result="", outputs={**held, REMAKE_DUE: "step1"}, updated_at=clock.now())
    return True


def judge_held_step2(set_aside_ref, stale):
    """Step 2 of the resume, for a held step 2 result: where `stale(plan,
    held)`, it is deleted, its remake marked due and its mark removed, so the
    plan is step 1 again; it stays counted and its set-aside stays kept.
    Returns False while the attempt that made it still runs."""
    with _row_of(set_aside_ref) as row:
        if row is None:
            return True
        if row.state == Plan.STATE_CONFIRMING:
            return False
        held = row.outputs.get(HELD_STEP2)
        if held is not None and stale(row, held):
            outputs = {key: value for key, value in row.outputs.items() if key != HELD_STEP2}
            Plan.objects.filter(pk=row.pk).update(
                outputs={**outputs, REMAKE_DUE: "step2"}, updated_at=clock.now())
            claude_money.drop_held_step2(set_aside_ref)
    return True


def record_resumed(dated, kept_step2, until):
    """The plan rows' copy of the pause's end, written before the platform
    transaction (it counts only once the ledger no longer shows the result as
    held): the date of every set-aside in `dated`, and on each held step 2 in
    `kept_step2` that it was kept."""
    for ref in set(dated) | set(kept_step2):
        with _row_of(ref) as row:
            if row is None:
                continue
            outputs = dict(row.outputs)
            if ref in dated:
                outputs[RESUMED] = until.isoformat()
            if ref in kept_step2 and HELD_STEP2 in outputs:
                outputs[HELD_STEP2] = {**outputs[HELD_STEP2], RESUMED: True}
            Plan.objects.filter(pk=row.pk).update(outputs=outputs)


def clear_judged(step1, step2):
    """After the pause has ended: the reply kept for the check, and the copy
    that the result was held, go from every result the resume judged and
    kept."""
    for ref in step1:
        with _row_of(ref) as row:
            if row is None or row.outputs.get(REMAKE_DUE) == "step1":
                continue
            outputs = {key: value for key, value in row.outputs.items()
                       if key not in (HELD_STEP1, HELD_REPLY)}
            if outputs != row.outputs:
                Plan.objects.filter(pk=row.pk).update(outputs=outputs)
    for ref in step2:
        with _row_of(ref) as row:
            held = None if row is None else row.outputs.get(HELD_STEP2)
            if held and held.get(RESUMED) and "reply" in held:
                held = {key: value for key, value in held.items() if key != "reply"}
                Plan.objects.filter(pk=row.pk).update(outputs={**row.outputs, HELD_STEP2: held})


def resumed_step2(plan):
    """A held step 2 the resume kept and no opening has shown yet, or None."""
    if plan.state != Plan.STATE_PRELIMINARY:
        return None
    held = (plan.outputs or {}).get(HELD_STEP2)
    return held if held and held.get(RESUMED) else None


def as_step2(plan):
    """The plan as its kept held step 2 shows it, in memory only: a help
    opening writes nothing."""
    held = resumed_step2(plan)
    plan.state, plan.outputs, plan.result = Plan.STATE_STEP2, held["outputs"], held["result"]
    plan.tables_used = held["tables_used"]
    return plan


def show_held_step2(plan):
    """The first opening that shows a kept held step 2: the row becomes step 2
    as written (already counted, in the month it was produced) and its
    set-asides are released under the shown-step-2 rules. Returns the plan read
    again, or None when it is gone."""
    with policy.system_scope("planner: a held step 2 is shown after the resume"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(
                pk=plan.pk, state=Plan.STATE_PRELIMINARY).first()
            held = None if row is None else resumed_step2(row)
            if held:
                Plan.objects.filter(pk=row.pk).update(
                    state=Plan.STATE_STEP2, outputs=held["outputs"], result=held["result"],
                    tables_used=held["tables_used"], updated_at=clock.now())
        shown = Plan.objects.filter(pk=plan.pk).first()
    if held:
        try:
            claude_money.release_refs([row.set_aside_ref], ClaudeEvent.BY_SHOWN, pictures=False)
            pictures.release_if_complete(plan.pk)
        except Exception:  # noqa: BLE001 - step 2 stands; the hourly job releases the rest
            log.exception("the set-asides of a shown step 2 could not be released")
    return shown


def confirm_in_pause(plan):
    """TASK-063 (ADR-007 (3), (6)): a Confirm on a step 1 plan during a harm
    pause. Under the plan-row lock, then the month-row lock: the ledger keeps
    or checks (`claude_money.confirm_in_pause`) and commits first; then the
    plan row records the confirm choice and kept time. The press is a visit
    whatever it ends as, except on a held plan. Returns the verdict, or None
    when the plan is not (or no longer) a step 1 plan."""
    moment = clock.now()
    with policy.system_scope("planner: a plan is confirmed during a pause"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(
                pk=plan.pk, state=Plan.STATE_PRELIMINARY).first()
            if row is None:
                return None
            if REMAKE_DUE in row.outputs:           # TASK-065: keeps nothing
                return claude_money.REMAKE_DUE
            verdict, admission = claude_money.confirm_in_pause(
                row.set_aside_ref, row.no_pictures, row.tables_used)
            if verdict == claude_money.HELD:
                return verdict
            if verdict != claude_money.OK:
                Plan.objects.filter(pk=row.pk).update(last_visit=moment)
                return verdict
            try:
                _write_pause_confirm(row, moment, admission)
            except Exception:
                claude_money.undo_pause_confirm(admission)
                raise
    return verdict


def _write_pause_confirm(row, moment, admission):
    """The plan row's side of a paused press: the visit, the set-aside link,
    the kept time and the confirm choice. A separate step so the write order
    (platform commit first) can be tested with a failure here."""
    Plan.objects.filter(pk=row.pk).update(
        last_visit=moment, set_aside_ref=admission.set_aside, kept_at=admission.kept_at,
        **({"outputs": {**row.outputs, "confirm": "kept in pause"}} if admission.in_pause else {}),
        **({"no_pictures": True} if admission.marks_no_pictures else {}))


def set_asides_with_a_plan(refs):
    """Of these set-aside references, the ones a plan row names (the
    hourly tidy-up, TASK-038). Raises when the planner database cannot be
    read: the caller then releases nothing for lack of a plan."""
    refs = list(refs)
    found = set()
    with policy.system_scope("planner: which set-asides have a live plan"):
        for start in range(0, len(refs), BATCH):
            found.update(Plan.objects.filter(set_aside_ref__in=refs[start:start + BATCH])
                         .values_list("set_aside_ref", flat=True))
    return found


def set_asides_of_shown_plans(refs):
    """Of these set-aside references, the ones whose plan shows step 2."""
    refs = list(refs)
    found = set()
    with policy.system_scope("planner: which set-asides belong to a shown step 2"):
        for start in range(0, len(refs), BATCH):
            found.update(Plan.objects.filter(
                set_aside_ref__in=refs[start:start + BATCH], state=Plan.STATE_STEP2,
            ).values_list("set_aside_ref", flat=True))
    return found


def discard(plan):
    """A plan that was not made leaves no row: the row claimed for the
    attempt is removed (TASK-007, failure paths)."""
    with policy.system_scope("planner: a plan that was not made leaves no row"):
        Plan.objects.filter(pk=plan.pk).delete()


def delete_now(plan):
    """The farmer's own "Delete my plan now" (ADR-009): the plan row is
    removed at once, by one conditional delete of that one row, and nothing
    is written or counted about the farmer. A plan whose first attempt is
    still running (state writing) is left alone, and a row already gone
    changes nothing. A Confirm running on the plan then finds no row to
    update and keeps nothing. Returns True when this call removed the row."""
    with policy.system_scope("planner: a farmer deletes his plan now"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(
                pk=plan.pk,
                state__in=(Plan.STATE_PRELIMINARY, Plan.STATE_CONFIRMING, Plan.STATE_STEP2),
            ).first()
            if row is None:
                return False
            # TASK-037: the plan's set-aside is released at once, before the
            # row goes (a failure leaves the plan, never an unreleasable entry).
            claude_money.release_refs([row.set_aside_ref], ClaudeEvent.BY_DELETE)
            pictures.delete_for([row.pk])
            removed, _ = Plan.objects.filter(pk=row.pk).delete()
    return removed == 1


def fmt(value):
    """One rule number as the page shows it: no trailing zeros."""
    number = value if isinstance(value, Decimal) else Decimal(str(value))
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def jsonify(outputs):
    """The rule outputs as JSON-safe values: every Decimal as its exact
    display string (whole-number counts keep their int type), so the
    stored row shows exactly the same plan when it is read back (the
    second same-token submit shows the plan, TASK-005 AC6)."""
    converted = {}
    for key, value in outputs.items():
        if isinstance(value, Decimal):
            converted[key] = fmt(value)
        elif isinstance(value, list):
            converted[key] = [
                jsonify(item) if isinstance(item, dict) else item for item in value
            ]
        else:
            converted[key] = value
    return converted


# The named slots the stand-in's text and the plan's fixed texts carry
# (ADR-004, ADR-023 (2)), and the step 1 output each one is filled from.
# Money figures are never slots: the planner lays them out itself.
_SLOTS = {
    "land_length": "land_length",
    "land_width": "land_width",
    "asked": "asked_total",
    "birds": "birds_total",
    "budget": "budget",
}


def fill(text, outputs, lang):
    """Fill the named number slots in one made-up text with the step 1
    outputs (ADR-004): numbers enter the text only through these slots.
    A slot the text needs but the plan does not supply raises a clear
    ValueError naming the slot, so a wording typo fails the tests
    instead of showing a farmer an unfilled slot or a 500."""
    slots = {}
    for slot, key in _SLOTS.items():
        value = outputs.get(key)
        if value is None:
            continue
        slots[slot] = fmt(value) if isinstance(value, (Decimal, str)) else str(value)
    for _, name, _, _ in Formatter().parse(text):
        if name is not None and name not in slots:
            raise ValueError(
                f"{name}: the plan text needs a slot this plan does not supply")
    return text.format(**slots)


def finish(plan, outputs, result):
    """The stand-in answered: the row moves to preliminary with the rule
    outputs and the filled result text; outputs["tables_used"] carries
    the version and fingerprint of every table used (ADR-003). One
    conditional update (TASK-038): a row cleared or deleted meanwhile is
    never revived, and then nothing is stored. Returns the plan, or None
    when the row was no longer this writing attempt."""
    moment = clock.now()
    with policy.system_scope("planner: a plan became step 1"):
        changed = Plan.objects.filter(
            pk=plan.pk, state=Plan.STATE_WRITING, attempt=plan.attempt,
        ).update(state=Plan.STATE_PRELIMINARY, outputs=outputs, result=result,
                 tables_used=outputs.get("tables_used", []), updated_at=moment)
    if changed != 1:
        return None
    plan.state = Plan.STATE_PRELIMINARY
    plan.outputs = outputs
    plan.result = result
    plan.tables_used = outputs.get("tables_used", [])
    plan.updated_at = moment
    return plan


# ----------------------------------------------------------- step 2 (TASK-027)
# Every write below is one conditional update of one row, so a plan deleted
# meanwhile is never revived and a press that lost a race changes nothing.

def begin_confirm(plan):
    """Flow 4: Confirm on a step 1 plan. One conditional update moves the
    row from step 1 to "confirming", moves the last visit (Confirm counts
    as a visit) and records the attempt and its start. Returns the attempt
    number this press now holds, or None when another press holds the row,
    the plan is not step 1 or it is gone."""
    moment = clock.now()
    with policy.system_scope("planner: a plan is confirmed by its farmer"):
        changed = Plan.objects.filter(pk=plan.pk, state=Plan.STATE_PRELIMINARY).update(
            state=Plan.STATE_CONFIRMING, last_visit=moment, attempt_started_at=moment,
            attempt=F("attempt") + 1)
        if changed != 1:
            return None
        return Plan.objects.filter(pk=plan.pk).values_list("attempt", flat=True).first()


def _write_confirm(row, moment, admission):
    """The plan row's side of a Confirm let through: the state, the visit,
    the attempt and, with them, the set-aside link and its kept time. A
    separate step so the write order (platform commit first) can be tested
    with a failure here."""
    return Plan.objects.filter(pk=row.pk, state=Plan.STATE_PRELIMINARY).update(
        state=Plan.STATE_CONFIRMING, last_visit=moment, attempt_started_at=moment,
        attempt=F("attempt") + 1, set_aside_ref=admission.set_aside,
        kept_at=admission.kept_at,
        # TASK-049: a failed late picture check marks the plan for good
        **({"no_pictures": True} if admission.marks_no_pictures else {}))


def begin_confirm_money(plan, lang=pictures.DEFAULT_LANG):
    """Flow 4 with money (ADR-007): under the plan-row lock, then the month-row
    lock, the Confirm keeps the plan's set-aside or is checked for room
    (`claude_money.confirm_admit`); the platform transaction commits first,
    then the plan row records the confirming state, the link and the kept
    time. Returns (attempt, verdict, admission): attempt None with verdict
    None when another press holds the plan, the plan is not step 1 or it is
    gone (nothing touched); attempt None with a verdict when the money step
    refused (nothing written). If the plan-row write fails, the draw is
    given back, a kept set-aside stays kept, and the error is raised."""
    moment = clock.now()
    with policy.system_scope("planner: a plan is confirmed by its farmer"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(
                pk=plan.pk, state=Plan.STATE_PRELIMINARY).first()
            if row is None:
                return None, None, None
            if REMAKE_DUE in row.outputs:           # TASK-065: keeps nothing, asks nothing
                return None, claude_money.REMAKE_DUE, None
            verdict, admission = claude_money.confirm_admit(
                row.set_aside_ref, row.no_pictures, row.tables_used)
            if verdict != claude_money.OK:
                return None, verdict, None
            try:
                if _write_confirm(row, moment, admission) != 1:
                    raise RuntimeError("the plan row changed under its lock")
            except Exception:
                claude_money.undo_confirm(admission)
                raise
            # TASK-051 (ADR-020 (2)): after the platform commit, still under
            # the plan-row lock, the pictures are wanted (or failed
            # "stopped"). A lost write is repaired by the loop's minute check.
            if not (row.no_pictures or admission.marks_no_pictures):
                try:
                    with transaction.atomic(using="planner"):
                        pictures.on_admission(row, admission.picture_gate, lang)
                except Exception:  # noqa: BLE001 - the Confirm goes on
                    log.exception("the plan's pictures could not be marked wanted")
            attempt = Plan.objects.filter(pk=plan.pk).values_list("attempt", flat=True).first()
    return attempt, claude_money.OK, admission


def copy_back_kept_times():
    """The hourly tidy-up (ADR-007 (6)): a plan whose kept time was not
    written after the platform commit gets it copied back from the ledger,
    the source of truth. Reads the ledger's kept facts of the last 31 days,
    then only the plans they name. Returns how many plans were repaired."""
    repaired = 0
    since = clock.now() - KEEP_FOR - dt.timedelta(days=1)
    for pairs in claude_money.kept_times(since):
        times = dict(pairs)
        with policy.system_scope("planner: a missing kept time is copied back"):
            for ref in list(Plan.objects.filter(
                    set_aside_ref__in=list(times), kept_at__isnull=True,
            ).values_list("set_aside_ref", flat=True)):
                repaired += Plan.objects.filter(
                    set_aside_ref=ref, kept_at__isnull=True).update(kept_at=times[ref])
    return repaired


def finish_step2(plan, attempt, outputs, result):
    """The checked step 2 text came back: the row moves to step 2, with
    step 2's outputs in `outputs`, its text in `result` and its table
    versions in `tables_used`, only if this attempt still holds it (a
    deleted plan, a cleared attempt or a newer press changes nothing). The
    step 2 count is raised once for the plan. Returns True when the row is
    now step 2."""
    outputs = {**outputs, "counted": False}
    with policy.system_scope("planner: a plan became step 2"):
        changed = Plan.objects.filter(
            pk=plan.pk, state=Plan.STATE_CONFIRMING, attempt=attempt,
        ).update(state=Plan.STATE_STEP2, outputs=outputs, result=result,
                 tables_used=outputs.get("tables_used", []), updated_at=clock.now())
    if changed != 1:
        return False
    plan.state, plan.outputs = Plan.STATE_STEP2, outputs
    count_step2(plan)
    try:
        pictures.release_if_complete(plan.pk)
    except Exception:  # noqa: BLE001 - step 2 stands; the hourly job releases the rest
        log.exception("the picture rest could not be released")
    return True


def abandon_confirm(plan, attempt):
    """The step 2 attempt ended without a checked text: the plan goes back
    to step 1 with its step 1 text unchanged and nothing of step 2 kept; a
    later press may succeed."""
    with policy.system_scope("planner: a failed step 2 attempt leaves step 1"):
        Plan.objects.filter(
            pk=plan.pk, state=Plan.STATE_CONFIRMING, attempt=attempt,
        ).update(state=Plan.STATE_PRELIMINARY)


def count_step2(plan):
    """Raise today's step 2 count once for this plan. The plan row is locked,
    the count is raised first and the marker in the step 2 outputs is set
    after it, so a crash before the count leaves the marker unset and the
    next open raises the count (nothing is lost); a second press, a
    reopened plan or a repeated call finds the marker and adds nothing. The
    two databases cannot share one transaction, so a crash in the instant
    between the count and the marker could raise the count a second time:
    a count is never lost, and at most doubled in that one instant.
    Returns True when this call raised the count."""
    if plan.state != Plan.STATE_STEP2 or not isinstance(plan.outputs, dict):
        return False
    with policy.system_scope("planner: the step 2 count is raised once"):
        with transaction.atomic(using="planner"):
            row = Plan.objects.select_for_update().filter(
                pk=plan.pk, state=Plan.STATE_STEP2).first()
            if row is None or row.outputs.get("counted") is not False:
                return False
            _add_step2_count()
            Plan.objects.filter(pk=plan.pk).update(outputs={**row.outputs, "counted": True})
    return True


def _add_step2_count():
    day = clock.today_eat()
    Step2Count.objects.get_or_create(day=day, defaults={"count": 0})
    Step2Count.objects.filter(day=day).update(count=F("count") + 1)


def arrangement_value():
    """The recorded arrangement (ADR-008). With no record, standard
    keeping applies; a value outside the two allowed ones is read as
    standard until a release fixes it."""
    row = Arrangement.objects.filter(id=1).first()
    if row is not None and row.value in (Arrangement.STANDARD, Arrangement.ZERO):
        return row.value
    return Arrangement.STANDARD


def count_invalid_input():
    """Add one to today's daily count of refused submits (AC3; TASK-009
    shows the counts). One write, exactly one increment per call."""
    day = clock.today_eat()
    InvalidInputCount.objects.get_or_create(day=day, defaults={"count": 0})
    InvalidInputCount.objects.filter(day=day).update(count=F("count") + 1)
