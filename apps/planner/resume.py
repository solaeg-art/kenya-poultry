"""komy's resume after a harm pause (TASK-065, FR-014, ADR-007 (4), ADR-012,
design flow 9).

A resume is refused while a version a finding named is still loaded with no
newer approved one (and, for a table marked checked, no checker's re-check), or
while the finding step of the latest finding has not finished. A refused resume
changes nothing. Otherwise three steps run, each safe to run again:

1. admit: the pause reads "resuming" and the loaded versions are recorded;
2. remove: every held or unsettled result whose table versions changed, or that
   fails the check as built, is deleted and its remake marked due;
3. end: only if nothing changed in between, one platform transaction under the
   month-row lock dates what is held until resume and ends the pause.

A run that stops halfway leaves the pause "resuming": komy's "Finish resume" and
the planner's hourly job run the steps again. No step asks the AI or for a
picture. Nothing here names a plan in a record, a page or a log line.
"""
import datetime as dt
import logging

from django.db import Error as DatabaseFailure
from django.db import transaction
from django.db.models import Sum

from apps.core import clock
from apps.planner import check, claude_money, findings, fit_tables, plans, step1
from apps.planner.models import HarmFinding, HarmPause, ReportCount, ResumeRun

log = logging.getLogger(__name__)

# What a run ends as.
ENDED = "ended"
UNFINISHED = "unfinished"

# Why a resume is refused: (reason, table, version, fingerprint).
NOT_REPLACED = "not replaced"
NOT_RECHECKED = "not rechecked"
STEP_NOT_FINISHED = ("finding step not finished", None, None, None)
UNREADABLE = "unreadable"          # (reason, table, version or None, None)

# An approval-record row whose status starts so is a checker's re-check of the
# changed values, not komy's approval (made-up record shape, ADR-003 (2), (5)).
RECHECK = "re-check"


class Refused(ValueError):
    """The resume is refused; `reasons` says why. Nothing was changed."""

    def __init__(self, reasons):
        super().__init__("Resume refused.")
        self.reasons = reasons


def _key(table):
    return table.name, table.version, table.fingerprint


def _record(path, table):
    """(approved, re-checked) by the approval record beside a table file."""
    record = path.with_name(f"{path.stem}.approval.csv")
    if not record.is_file():
        return False, False
    statuses = [row.get("status") or "" for row in fit_tables.records(record)
                if (row.get("table"), row.get("fingerprint")) == (table.name, table.fingerprint)]
    return (any(not s.startswith(RECHECK) for s in statuses),
            any(s.startswith(RECHECK) for s in statuses))


def _checked_on_plans():
    """The version keys some plan records as checked by a checker."""
    try:
        return {findings._key(v) for v in plans.recorded_versions() if v.get("checked")}
    except DatabaseFailure:
        return set()        # an unread planner database also leaves the finding step unfinished


def refusal(files=None):
    """Every reason a resume is refused now, or an empty list. komy's page gives
    the `files` that can be read; a resume step reads them all or raises."""
    named = findings.named()
    files = list(findings.loaded_files()) if files is None else files
    loaded = {_key(table): table for _, table in files}
    wrong = sorted(named & set(loaded))
    reasons = []
    checked_on_plans = _checked_on_plans() if wrong else set()
    for key in wrong:
        name, version, _ = key
        checked = loaded[key].checked or key in checked_on_plans
        approved = rechecked = False
        for path, table in files:
            if table.name != name or table.version == version or _key(table) in named:
                continue
            has_approval, has_recheck = _record(path, table)
            approved = approved or has_approval
            rechecked = rechecked or (has_approval and (has_recheck or not (checked or table.checked)))
        if not rechecked:
            reasons.append((NOT_RECHECKED if approved else NOT_REPLACED, *key))
    if not findings.finished():
        reasons.append(STEP_NOT_FINISHED)
    return reasons


def press():
    """komy's "Resume": refused with nothing changed, or the pause reads
    "resuming" and the steps run. Returns ENDED or UNFINISHED."""
    if not HarmPause.objects.exists():
        raise ValueError("No harm pause is open. Nothing is changed.")
    _refuse()
    # checked again with the change, in one transaction: a reason that appeared
    # meanwhile refuses the press with the pause row as it was
    with transaction.atomic(using="default"):
        claude_money._lock_month(clock.now())
        _refuse()
        HarmPause.objects.filter(state=HarmPause.OPEN).update(state=HarmPause.RESUMING)
    return _run()


def _refuse():
    # a file that cannot be read refuses a press: nothing can be judged without it
    unreadable = findings.readable_files()[1]
    if not unreadable:
        try:
            reasons = refusal()
        except Exception:
            unreadable = findings.readable_files()[1]       # a file may have broken since the look above
            if not unreadable:
                raise
    if unreadable:
        reasons = [(UNREADABLE, name, version, None) for name, version in unreadable]
    if reasons:
        raise Refused(reasons)


def finish():
    """"Finish resume" and the hourly run: only a pause that reads "resuming".
    Returns ENDED, UNFINISHED, or None when none is resuming. A refusal that
    holds now is raised; any other failure leaves the pause resuming."""
    if not HarmPause.objects.filter(state=HarmPause.RESUMING).exists():
        return None
    _refuse()
    return _run()


def _run():
    """The three steps over a pause that reads "resuming"."""
    try:
        seen = _seen()
        versions = _admit()
        ended = _end(seen, versions, _remove(versions))
    except Exception:  # noqa: BLE001 - the pause stays resuming and the steps run again
        log.exception("the resume could not finish")
        return UNFINISHED
    return ENDED if ended else UNFINISHED


def _seen():
    """The harm reports and findings so far: either one grown stops the end."""
    return (ReportCount.objects.aggregate(total=Sum("harm"))["total"] or 0,
            HarmFinding.objects.order_by("-id").values_list("id", flat=True).first())


def _loaded():
    return {_key(table) for _, table in findings.loaded_files()}


def _admit():
    """Step 1: record the loaded versions."""
    versions = _loaded()
    ResumeRun.objects.update_or_create(id=1, defaults={
        "versions": [list(key) for key in sorted(versions)], "admitted_at": clock.now(), "ended_at": None})
    return versions


def _passes(kept, inputs, slots, layout):
    """Does a held reply still pass the check as built? With none kept: no."""
    if kept is None:
        return False
    try:
        check.check_reply(kept["text"], inputs, slots, kept["lang"], layout)
    except (check.Unparsed, check.Withheld):
        return False
    return True


def _remove(versions):
    """Step 2: remove every held or unsettled result that must not be shown.
    Returns ({references judged as step 1}, {references judged as step 2}); a
    result that cannot be judged yet (an attempt is running) is in neither."""
    named = findings.named()

    def changed(used):
        return any(findings._key(v) not in versions or findings._key(v) in named for v in used or [])

    def stale_step1(plan):
        return changed(plan.tables_used) or not _passes(
            plan.outputs.get(plans.HELD_REPLY), plan.inputs, step1.claude_outputs(plan.outputs),
            check.SECTIONS)

    def stale_step2(plan, held):
        outputs = held["outputs"]
        return changed(held["tables_used"]) or not _passes(
            held.get("reply"), plan.inputs, step1.claude_outputs(outputs["base"]),
            check.step2_layout(outputs["kinds"]))

    def stale_remake(plan, held):
        outputs = held["outputs"]
        step1_outputs = outputs if held["step"] == 1 else outputs["base"]
        layout = check.SECTIONS if held["step"] == 1 else check.step2_layout(outputs["kinds"])
        return changed(held["tables_used"]) or not _passes(
            held.get("reply"), plan.inputs, step1.claude_outputs(step1_outputs), layout)

    # TASK-066: a remade result kept back carries no money mark
    remade = plans.remakes_to_judge()
    for pk in remade:
        plans.judge_remade(pk, stale_remake)

    step1_done, step2_done = set(), set()
    first, second = claude_money.results_to_judge()
    for ref in first:
        if plans.judge_held_step1(ref, stale_step1):
            step1_done.add(ref)
    for ref in second:
        if plans.judge_held_step2(ref, stale_step2):
            step2_done.add(ref)
    return step1_done, step2_done, set(remade)


def _end(seen, versions, judged):
    """Step 3: end the pause only if nothing changed since step 1. The plan
    rows get their copy of the date first; then one platform transaction under
    the month-row lock dates what is held, clears the marks and ends the pause.
    Returns False with the pause still in force."""
    step1_done, step2_done, remade = judged
    if refusal():
        return False
    ended = clock.now()
    until = ended + claude_money.RELEASE_AFTER
    dated = claude_money.held_refs()
    plans.record_resumed(dated, step2_done, until)
    plans.record_remade_judged(remade)
    with transaction.atomic(using="default"):
        claude_money._lock_month(ended)
        if not HarmPause.objects.select_for_update().filter(state=HarmPause.RESUMING).exists():
            return False
        if _seen() != seen or _loaded() != versions:
            return False
        first, second = claude_money.results_to_judge(unsettled=False)
        if set(first) - step1_done or set(second) - step2_done or claude_money.held_refs() - dated \
                or set(plans.remakes_to_judge()) - remade:
            return False
        claude_money.date_held(until, step1_done | step2_done)
        HarmPause.objects.all().delete()
        ResumeRun.objects.filter(id=1).update(ended_at=ended)
    try:
        plans.clear_judged(step1_done, step2_done)
        plans.record_remade_judged(remade, ended=True)
    except Exception:  # noqa: BLE001 - the pause has ended; a copy left over is never read again
        log.exception("the copies of the judged results could not be cleared")
    return True
