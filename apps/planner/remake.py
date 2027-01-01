"""The remake of a plan after a harm pause (TASK-066, FR-014, FR-023, ADR-012
(3c), (5), (6), design flow 14).

Due for a result the resume removed and for a shown result that carries the
"figure since corrected" notice. It runs only inside a farmer's counted visit
("Open my plan" or "Confirm"), before anything else that visit does: through the
same computation, AI client, check and four-call limit as a first result, and
through its own locked money step. It touches neither daily limit and no
plan-time measure. The plan-row side is in `plans`; nothing here logs a plan. The one log
line (unreadable stored answers) holds fixed words only.
"""
import logging
import uuid
from decimal import Decimal

from apps.planner import (
    check, claude_alerts, claude_money, client, findings, limits, plans, step1, step2, tableerror, validate,
)
from apps.planner.fit_tables import TableSet

log = logging.getLogger(__name__)

# What a remake attempt ends as, for the page the visit shows.
DONE = "done"            # stored: show the remade result
PAUSE = "pause"          # no room, or a harm report came while it ran
BUSY = "busy"            # another attempt runs
NOTHING = "nothing"      # no new result: the visit shows the plan as it stands


def _compute(inputs, step):
    """The rule outputs under the tables loaded now; raises for stored answers
    that no longer read or a gap in a table."""
    if step == 2:
        return step2.build(inputs)
    tables = TableSet()
    low, high = step1.bird_range(tables)
    answers, failing = validate.read(inputs, low, high)
    if failing:
        raise step2.Unreadable(",".join(failing))
    return step1.build(answers)


def run(plan, step, lang, started, settle, wait):
    """One attempt for the due `step` ("step1" or "step2"). `settle(admission,
    cost, shown)` ends the money; `wait(plan)` waits for a remade step 2's
    pictures while the attempt keeps its call slot."""
    if plans.remake_running(plan):
        return BUSY
    number = 1 if step == "step1" else 2
    try:
        outputs = _compute(plan.inputs, number)
    except step2.Unreadable:    # TASK-067: not a table problem, so no count and no alert
        log.warning("planner remake not made: the stored answers no longer read")
        return NOTHING
    except Exception:  # noqa: BLE001 - a gap in the shipped tables is not the farmer's input
        tableerror.record(tableerror.GAP)
        return NOTHING
    if findings.noticed(outputs["tables_used"]):
        return NOTHING          # the corrected version is not loaded: nothing to ask for
    slot = limits.try_acquire()
    if slot is None:
        limits.count(limits.TURNED_AWAY)
        return NOTHING
    mark = uuid.uuid4().hex
    admission = stored = None
    asked = False
    cost = None
    try:
        try:
            verdict, admission = plans.begin_remake(plan, step, mark)
            if verdict != claude_money.OK:
                return {claude_money.PAUSED: PAUSE, plans.RUNNING: BUSY}.get(verdict, NOTHING)
            limits.count(limits.REQUESTED)
            plans.count_remake()
            if number == 1:
                if outputs.get("case_order_failed"):
                    tableerror.record(tableerror.ORDER)
                slots, layout, extra = step1.claude_outputs(outputs), check.SECTIONS, {}
            else:
                slots = step1.claude_outputs(outputs["base"])
                layout = check.step2_layout(outputs["kinds"])
                extra = {"layout": "step2", "kinds": outputs["kinds"]}
            try:
                asked = True
                reply = client.ask(plan.inputs, lang, slots, started, **extra)
            except client.Failure as failure:
                limits.count(limits.NOT_MADE)
                claude_alerts.refusal(failure.form)
                return NOTHING
            cost = getattr(reply, "usd", None)
            try:
                filled = check.check_reply(reply, plan.inputs, slots, lang, layout)
            except (check.Unparsed, check.Withheld):
                limits.count(limits.WITHHELD)
                return NOTHING
            stored = plans.store_remake(plan, mark, admission.at, {
                "step": number, "outputs": outputs, "result": check.result_text(filled, layout),
                "tables_used": outputs.get("tables_used", []),
                "reply": plans.kept_reply(reply, lang)}, lang)
        finally:
            if admission is not None:
                try:
                    if stored is None:
                        plans.abandon_remake(plan, mark)
                finally:
                    settle(admission, cost if asked else Decimal(0), number == 2 and stored == "stored")
        if stored == "held":
            return PAUSE
        if stored is None:
            return NOTHING
        if number == 2:
            wait(plan)
        return DONE
    finally:
        limits.release(slot)
