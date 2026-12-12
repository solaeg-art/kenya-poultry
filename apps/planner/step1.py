"""Step 1 of the planner (TASK-019): the answers, read by the plain checks
(validate.py), go to TASK-017's fit engine and TASK-018's money count, and
come back as one JSON-safe result the page lays out (ADR-023: the planner
lays out every number and every fixed line; Claude writes slots only).

This module only wires: it does not change the behaviour of fit_engine,
fit_tables or the money modules. The one thing it adds is the flock start
per bird type (FR-001, ADR-024 (7)): the engine takes one flock-start
answer for layers and kienyeji together, so `layout` hands it the start of
each type in turn. A test proves the result equals the engine's own when
both types start the same way.

The refusal lines are composed here from fixed wording and the bird range
read from the bird table; nothing the farmer typed enters them (TB-1).
"""
from fractions import Fraction

from apps.core import clock
from apps.planner import fields, fit_engine, plans, validate, wording
from apps.planner import money_count as mc
from apps.planner import money_fit
from apps.planner import money_lines as lines
from apps.planner.fit_tables import TableSet
from apps.planner.money_tables import MoneyTables

SHAPE = 2  # the answer shape stored from TASK-019 on (the old shape was 1)
CASES = ("bad", "typical", "good")


# ------------------------------------------------------------ the checks

def bird_range(tables):
    """The bird range, read once from the bird table the engine also reads
    (ADR-016 (2)): (low, high)."""
    return (int(tables.number("bird_range", "min_birds")),
            int(tables.number("bird_range", "max_birds")))


def _plain_count(number):
    return f"{number:,}"


def refusal_lines(failing, lang, low, high, unreadable=()):
    """The heading line and one line per failing answer, in the order given
    (FR-009). Takes answer codes only, never a submitted value."""
    out = [wording.refusal_text("fr009_heading", lang)]
    for code in failing:
        name = wording.refusal_text("fr009_name_" + code, lang)
        if code in unreadable:
            line = wording.refusal_text("fr009_unreadable", lang).format(name=name)
        elif code in (validate.LENGTH, validate.WIDTH, validate.BUDGET):
            line = wording.refusal_text("fr009_number", lang).format(name=name)
        elif code == validate.TYPES:
            line = wording.refusal_text("fr009_types", lang)
        elif code in fields.BIRD_TYPES:
            line = wording.refusal_text("fr009_count", lang).format(
                name=name, low=_plain_count(low), high=_plain_count(high))
        elif code == validate.BUDGET_BAND:
            line = wording.refusal_text("fr009_budget_band", lang)
        else:
            line = wording.refusal_text("fr009_choice", lang).format(name=name)
        out.append(line)
    return out


def allowed_inputs(values, answers):
    """The answers that may be stored and sent to Claude: only the form's
    own fields, and only those of the chosen bird types (FR-007)."""
    out = {}
    for name in (fields.UNIT, fields.LENGTH, fields.WIDTH, fields.BUDGET, fields.COUNTY):
        out[name] = (values.get(name) or "").strip()
    for kind in answers["chosen"]:
        out[fields.type_flag(kind)] = "on"
        out[kind] = (values.get(kind) or "").strip()
    for name in (fields.WATER_SOURCE, fields.POWER):
        out[name] = answers[name]
    for kind, start in answers["flock_start"].items():
        out[fields.start_name(kind)] = start
    for name in (fields.WARMTH, fields.GROUND, fields.EXPERIENCE):
        out[name] = answers[name]
    return out


# --------------------------------------------------- the engine and count

def layout(tables, vec, base, starts):
    """fit_engine._layout with a flock start for each of layers and
    kienyeji. The engine reads the one answer `flock_start` once for each
    type above zero that is not broilers, in the order layers, kienyeji;
    this hands it that type's own start in turn."""
    order = [k for k in fit_engine.TYPES if k != "broilers" and vec.get(k, 0) > 0]
    queue = iter([starts[k] for k in order])

    class _Answers(dict):
        def __getitem__(self, key):
            if key == "flock_start":
                return next(queue)
            return super().__getitem__(key)

    laid = fit_engine._layout(tables, vec, _Answers(base))
    if next(queue, None) is not None:
        raise RuntimeError("the engine read fewer flock starts than were given")
    return laid


def plan(answers, tables=None, money=None, today=None):
    """money_fit.plan, with the flock start of each bird type: the same
    answers, the same cut on land and money together, the same count."""
    tables = tables or TableSet()
    money = money or MoneyTables()
    base = {key: answers[key] for key in (fields.WATER_SOURCE, fields.POWER,
                                          fields.WARMTH, fields.GROUND, fields.EXPERIENCE)}
    starts = answers["flock_start"]
    unit = answers[fields.UNIT]
    asked = {k: answers["birds"][k] for k in fit_engine.TYPES if k in answers["birds"]}
    land = fit_engine._land(unit, answers[fields.LENGTH], answers[fields.WIDTH])
    budget = Fraction(str(answers[fields.BUDGET]))

    def both(vec):
        vec = {k: n for k, n in vec.items() if n > 0}
        if not vec:
            return True, True, None
        laid = layout(tables, vec, base, starts)
        f1, f2 = laid["_fp"]
        land_ok = f1 <= land[0] and f2 <= land[1]
        need, no_figure = money_fit.needs(mc.inputs_from_engine(laid), money)
        money_ok = True if no_figure else money_fit.money_fits(need, budget)
        return land_ok, money_ok, laid

    def fits(vec):
        land_ok, money_ok, _ = both(vec)
        return land_ok and money_ok

    minimums = {k: fit_engine.smallest_birds(tables, k) for k in asked}
    case, share, placed = fit_engine.decide_cut(asked, fits, minimums)
    result = layout(tables, placed, base, starts)
    asked_laid = result if placed == asked else layout(tables, asked, base, starts)
    footprint_asked = asked_laid["_fp"]
    del result["_fp"]
    asked_need, asked_missing = money_fit.needs(mc.inputs_from_engine(asked_laid), money)
    placed_need, placed_missing = money_fit.needs(mc.inputs_from_engine(result), money)
    result.update({
        "case": case, "land_unit": unit, "asked": asked, "birds": placed,
        "share": f"{share.numerator}/{share.denominator}", "smallest_birds": minimums,
        "land_about_more": fit_engine._about_more(unit, footprint_asked, land),
        "experience_roadmap_key": tables.text("experience", base[fields.EXPERIENCE], "roadmap_key"),
    })
    # the month of the asked birds' money needed (the figure the budget check's
    # "about KES A to B more" is): the count of the asked plan, not the placed one
    if asked_missing:
        needed_month = None
    elif placed == asked:
        needed_month = None  # filled from the placed count below
    else:
        needed_month = mc.count(mc.inputs_from_engine(asked_laid), money, today).figures[
            "money_needed"].oldest_month
    result["money"] = {
        "needed_month": needed_month,
        "budget": budget,
        "needed_asked": None if asked_missing else asked_need,
        "fits_asked": None if asked_missing else money_fit.money_fits(asked_need, budget),
        "about_more": None if asked_missing else money_fit.money_about_more(asked_need, budget),
        "no_figure": asked_missing or placed_missing,
        "plan": mc.count(mc.inputs_from_engine(result), money, today),
    }
    result["versions"] = tables.versions()
    result["money_versions"] = money.versions()
    return result


def build(answers, today=None):
    """The step 1 result for one usable answer set, JSON-safe: whole numbers
    as ints, exact figures as display strings. Raises for a gap in a table
    (the view then gives the neutral message, ADR-017 (10))."""
    today = today or clock.today_eat()
    result = plan(answers, today=today)
    mp = result["money"]["plan"]
    asked, placed = result["asked"], result["birds"]
    money = result["money"]
    more = money["about_more"]
    money_more = None
    if more is not None:
        low, high = lines.outward_100(more["good"], more["bad"])
        money_more = {"low": low, "high": high,
                      "up_to": bool(Fraction(more["good"]) <= 0 or low == 0),
                      "text": more["text"],
                      "month": money["needed_month"] or mp.figures["money_needed"].oldest_month}
    kinds = list(mp.kinds)

    def figure(name):
        shown = mp.display(name)
        return None if shown is None else {c: shown[c] for c in CASES}

    def month(name):
        return mp.figures[name].oldest_month

    rows = [{"key": "setup", "values": figure("setup:total"), "month": month("setup:total")},
            {"key": "running", "values": figure("running:total"), "month": month("running:total")}]
    if len(kinds) > 1:
        for kind in kinds:
            rows.append({"key": "profit_type", "type": kind, "values": figure(f"profit:{kind}"),
                         "month": month(f"profit:{kind}"),
                         "lines": {c: mp.profit_lines[kind][c] for c in CASES},
                         "label": mp.labels[kind]})
    # one type: its own label; a mix: the whole plan's label naming the month
    # from which every type sells (requirements FR-002 (c))
    total_label = mp.labels[kinds[0]] if len(kinds) == 1 else mp.labels["total"]
    rows.append({"key": "profit_total", "values": figure("profit:total"),
                 "month": month("profit:total"),
                 "lines": {c: mp.profit_lines["total"][c] for c in CASES},
                 "label": total_label})
    rows.append({"key": "first_year", "values": figure("first_year"),
                 "month": month("first_year"),
                 "lines": {c: mp.first_year_lines[c] for c in CASES},
                 "label": mp.labels["first_year"]})
    out = {
        "shape": SHAPE,
        "unit": answers[fields.UNIT],
        "land_length": plans.fmt(answers[fields.LENGTH]),
        "land_width": plans.fmt(answers[fields.WIDTH]),
        "budget": plans.fmt(answers[fields.BUDGET]),
        "county": answers[fields.COUNTY],
        "case": result["case"],
        "asked": asked,
        "birds": placed,
        "asked_total": sum(asked.values()),
        "birds_total": sum(placed.values()),
        "land_more": result["land_about_more"],
        "money_enough": money["fits_asked"],
        "money_no_figure": bool(money["no_figure"]),
        "money_more": money_more,
        "rows": rows,
        "payback": {"text": mp.payback_line["text"], "setup_loss": mp.payback_line["setup_loss"]},
        # the case-order test failed at run time (ADR-017 (10)): the count's own
        # `in_order` is that test's result (no payback counts as later than any
        # month, so a plan with no payback in any case is in order); the line
        # above is then the no-figure line, and the view counts and alerts it once
        "case_order_failed": not mp.in_order,
        "restocks": [{"type": r["type"], "month": r["month"], "text": r["text"], "notes": r["notes"],
                      "month_checked": r["oldest_month"]}
                     for r in mp.restocks],
        "borrowed": mp.borrowed_line,
        "oldest_month": mp.oldest_month,
        "tables_used": result["versions"] + result["money_versions"],
    }
    return out


def claude_outputs(outputs):
    """The numbers Claude's text may carry (ADR-023 (2), ADR-004): the
    slot sources only. The planner lays out every other number itself, so
    none of them is a number the AI may write."""
    return {key: outputs[key] for key in plans._SLOTS.values()}


def is_old(month, today):
    """A range last checked more than 6 whole months before the current
    month (Kenya time) is flagged (FR-020); the count's own rule."""
    return mc.is_old(month, today)


def oldest_month():
    """The month the committed money tables were last checked, for the
    money warning on the form (the page's own month is the plan's)."""
    money = MoneyTables()
    months = sorted(money.month_checked(vid) for vid in money.value_ids())
    return months[0]
