"""Who decides a submit, and the refusal lines (ADR-016 (6), (7), FR-009).

The validator (apps/planner/validator.py) lists the answers its own copy
says do not fit; the unchanged engine decides. `judge` runs the engine
once on the submitted answers (its result is the submit's only plan
computation), and when it refuses, or the form's budget list does, asks
it one answer at a time which answers it refuses. Every shown range is
the copy's when the engine accepts that range's limits, else the range
recomputed from the loaded engine tables when the engine accepts that,
else the answer's "no range" line. Any difference between the validator's
list and the engine's, or any line not using the copy's range, is a
disagreement (counted and alerted by the view).

`compose` builds the lines. It takes only answer codes, a unit key and
numbers or a band key that came from the copy or the recomputation,
never a value the farmer typed (AC6).
"""
from decimal import Decimal, ROUND_DOWN, ROUND_UP

from apps.planner import driftcheck, engine, fields, plans, validator, wording

PLAN = "plan"
REFUSED = "refused"
UNEXPLAINED = "unexplained"

METRES = "metres"
FEET = "feet"

_ONE_PLACE = Decimal("0.1")


class Judgement:
    """The outcome of one submit's judging: the plan's rule outputs, or
    the refusal (answers, each with its shown line, the budget-choice
    flag) and whether the validator and the engine disagreed."""

    def __init__(self, kind, outputs=None, lines=(), budget_choice=False,
                 disagree=False, listed=(), refused=()):
        self.kind = kind
        self.outputs = outputs
        self.lines = list(lines)
        self.budget_choice = budget_choice
        self.disagree = disagree
        self.listed = list(listed)
        self.refused = list(refused)


# ------------------------------------------------------- shown numbers

def _unit_key(unit):
    return FEET if unit == FEET else METRES


def _shown(metres, unit, direction):
    """A metre limit as the farmer's unit shows it: metres unrounded; in
    feet one decimal, a smallest value and a land side up, a largest
    value down (FR-009)."""
    if _unit_key(unit) == METRES:
        return metres
    feet = metres / validator.METRES_PER_FOOT
    return feet.quantize(_ONE_PLACE, rounding=ROUND_UP if direction == "up" else ROUND_DOWN)


def _text(number):
    """Metres: no trailing zeros. Feet: exactly one decimal place."""
    return plans.fmt(number)


def _feet_text(number):
    return format(number.quantize(_ONE_PLACE), "f")


def _show(number, unit):
    return _feet_text(number) if _unit_key(unit) == FEET else _text(number)


def _engine_text(number):
    """A number as the engine reads it (a plain decimal string)."""
    return format(number, "f")


# --------------------------------------------------------- the fit set

def _fit(limits, unit):
    """Values in the farmer's unit that the start-up check proved the
    engine accepts: the copy's lower length, width and layers limits and
    its lowest band (ADR-016 (7)(iv))."""
    return {
        fields.LENGTH: _engine_text(_shown(limits.length[0], unit, "up")),
        fields.WIDTH: _engine_text(_shown(limits.width[0], unit, "up")),
        fields.LAYERS: _engine_text(limits.layers[0]),
        fields.BUDGET_BAND: limits.lowest_band,
    }


def _out(values):
    return engine.inputs_out_of_range(values)


# -------------------------------------------------- the engine, asked

def _ask_ranges(values, fit, offered):
    """The range answers the engine refuses, one answer at a time with
    every other answer taken from the fit set (each condition reads one
    answer, so this is exact)."""
    refused = set()
    for answer, field in ((validator.LENGTH, fields.LENGTH),
                          (validator.WIDTH, fields.WIDTH),
                          (validator.LAYERS, fields.LAYERS)):
        if _out({**values, **fit, field: values[field]}):
            refused.add(answer)
    if offered and _out({**values, **fit, fields.BUDGET_BAND: values[fields.BUDGET_BAND]}):
        refused.add(validator.BUDGET_BAND)
    return refused


def _ask_land(values, fit, single_refused):
    """Is the land refused? Judged by the engine whenever the asks accept
    the length and width. If the submitted answers pass the ranges, the
    single run decides; otherwise a land ask runs the rules once more
    with fit values for the layers and the band. A RuleTableGap is not a
    refusal: it goes to the caller."""
    if not _out(values):
        return single_refused
    probe = {**values, fields.LAYERS: fit[fields.LAYERS],
             fields.BUDGET_BAND: fit[fields.BUDGET_BAND]}
    try:
        engine.rule_plan(probe)
    except engine.RuleOutOfRange:
        return True
    return False


# ----------------------------------------------- one line's shown range

def _range_accepted(values, fit, field, low, high):
    """Does the engine accept this answer at both shown limits with the
    other answers fit?"""
    return not _out({**values, **fit, field: low}) and not _out({**values, **fit, field: high})


def _line(answer, values, fit, unit, copy, recomputed, refused_set, offered):
    """(line spec, used the copy's range). The spec is only an answer
    code, a unit key and the numbers or band key shown."""
    unit_key = _unit_key(unit)
    for candidate, is_copy in ((copy, True), (recomputed, False)):
        if candidate is None:
            continue
        spec = _try_candidate(answer, values, fit, unit, unit_key, candidate, refused_set, offered)
        if spec is not None:
            return spec, is_copy
    return {"answer": answer, "unit": unit_key, "numbers": None}, False


def _try_candidate(answer, values, fit, unit, unit_key, limits, refused_set, offered):
    if answer in (validator.LENGTH, validator.WIDTH):
        pair = limits.length if answer == validator.LENGTH else limits.width
        field = fields.LENGTH if answer == validator.LENGTH else fields.WIDTH
        low, high = _shown(pair[0], unit, "up"), _shown(pair[1], unit, "down")
        if _range_accepted(values, fit, field, _engine_text(low), _engine_text(high)):
            return {"answer": answer, "unit": unit_key,
                    "numbers": {"low": _show(low, unit), "high": _show(high, unit)}}
        return None
    if answer == validator.LAYERS:
        low, high = limits.layers
        if _range_accepted(values, fit, fields.LAYERS, _engine_text(low), _engine_text(high)):
            return {"answer": answer, "unit": unit_key,
                    "numbers": {"low": _text(low), "high": _text(high)}}
        return None
    if answer == validator.BUDGET_BAND:
        band = limits.lowest_band
        if not _out({**values, **fit, fields.BUDGET_BAND: band}):
            return {"answer": answer, "unit": unit_key, "numbers": {"band": band}}
        return None
    # the land: the smallest land for the farmer's ground answer, longer
    # side as the length and shorter side as the width
    smallest = limits.land.get(values[fields.GROUND])
    if smallest is None:
        return None
    longer, shorter = _shown(smallest[0], unit, "up"), _shown(smallest[1], unit, "up")
    probe = {**values, fields.LENGTH: _engine_text(longer), fields.WIDTH: _engine_text(shorter)}
    if validator.LAYERS in refused_set:
        probe[fields.LAYERS] = fit[fields.LAYERS]
    if validator.BUDGET_BAND in refused_set or not offered:
        probe[fields.BUDGET_BAND] = fit[fields.BUDGET_BAND]
    try:
        engine.rule_plan(probe)
    except engine.RuleOutOfRange:
        return None
    return {"answer": answer, "unit": unit_key,
            "numbers": {"longer": _show(longer, unit), "shorter": _show(shorter, unit)}}


# ------------------------------------------------------------- judging

def judge(values):
    """Decide one submit whose fixed-choice answers (other than the
    budget band) are on their lists. Raises engine.RuleTableGap when a
    rule-table gap is met (the caller gives the neutral message)."""
    copy = validator.load_copy()
    unit = values[fields.UNIT]
    listed = [entry["answer"] for entry in validator.refused(values, copy)]
    offered = values[fields.BUDGET_BAND] in fields.OFFERED_BUDGET_BANDS
    outputs = None
    single_refused = False
    try:
        outputs = engine.rule_plan(values)
    except engine.RuleOutOfRange:
        single_refused = True
    if outputs is not None and offered:
        # The engine's tables are the signed rules: the plan goes ahead
        # even when only the validator refuses (a disagreement).
        return Judgement(PLAN, outputs=outputs, disagree=bool(listed), listed=listed)
    try:
        recomputed = driftcheck.recompute()
    except Exception:  # noqa: BLE001 - a table the recomputation cannot read: no range
        recomputed = None
    fit = _fit(copy, unit)
    if _out({**values, **fit}):
        # A copy looser than the engine (drift the checks missed): its fit
        # set is not accepted, so the asks would blame answers that fit.
        # The loaded engine tables give a fit set the engine accepts.
        fit = _fit(driftcheck.engine_lows(), unit)
    if outputs is not None:
        refused_set = set()  # the engine would plan; only the form's list refuses
    else:
        refused_set = _ask_ranges(values, fit, offered)
        if validator.LENGTH not in refused_set and validator.WIDTH not in refused_set:
            if _ask_land(values, fit, single_refused):
                refused_set.add(validator.LAND)
    answers = [answer for answer in validator.ORDER if answer in refused_set]
    disagree = set(listed) != refused_set or (outputs is not None and not offered)
    lines = []
    for answer in answers:
        spec, from_copy = _line(answer, values, fit, unit, copy, recomputed, refused_set, offered)
        lines.append(spec)
        if not from_copy:
            disagree = True
    if not lines and offered:
        # A refusal that names no answer, never the heading alone: the
        # drift checks should prevent it; counted as a disagreement.
        return Judgement(UNEXPLAINED, disagree=True, listed=listed)
    return Judgement(REFUSED, lines=lines, budget_choice=not offered, disagree=disagree,
                     listed=listed, refused=answers)


# ----------------------------------------------------------- composing

def _midsentence(label):
    """A band label inside a sentence: "Over KES 500,000" reads "over KES
    500,000"; "KES 200,000 to 500,000" is unchanged."""
    if label[:1].isupper() and label[1:2].islower():
        return label[0].lower() + label[1:]
    return label


def compose(judgement, lang):
    """The refusal's lines in the page's language: the heading line, the
    budget-choice line when the form's list refused the budget, then one
    line per refused answer in the fixed order. Takes no submitted value."""
    lines = [wording.refusal_text("fr009_heading", lang)]
    if judgement.budget_choice:
        lines.append(wording.refusal_text("fr009_budget_choice", lang))
    for spec in judgement.lines:
        answer, unit_key, numbers = spec["answer"], spec["unit"], spec["numbers"]
        if numbers is None:
            lines.append(wording.refusal_text(f"fr009_{answer}_no_range", lang))
            continue
        if answer in (validator.LENGTH, validator.WIDTH, validator.LAND):
            key = f"fr009_{answer}_{unit_key}"
            slots = numbers
        elif answer == validator.LAYERS:
            key = "fr009_layers"
            slots = numbers
        else:
            key = "fr009_budget_band"
            label = wording.ENTRIES.get("choice_" + numbers["band"])
            if label is None:  # a band key with no label: the answer's "no range" line
                lines.append(wording.refusal_text("fr009_budget_band_no_range", lang))
                continue
            slots = {"band": _midsentence(label[lang])}
        lines.append(wording.refusal_text(key, lang).format(**slots))
    return lines
