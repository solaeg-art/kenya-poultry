"""The roadmap per bird type of step 2 (TASK-028, FR-005 (d), (e), FR-016,
ADR-024 (7)).

The planner writes the steps and their numbers; Claude writes none of them.
Every step is a wording key plus the table values it shows. The brooding
corner, the warmth method and its weeks, the drainage note and the timings
come only from the tables' rows for this type and these answers: the
engine's own result (flock_start, warmth_method, drainage and experience
tables) and the money-performance table's timings (typical end). A value the
tables hold as "no source" shows the no-figure line and no number. No value
is written here. The roadmap names no size, no structural detail, no siting
distance and no medicine, vaccine product, dose, schedule or diagnosis; every
health step refers to a registered vet or para-professional.

The experience answer changes only the learning steps' wording: each
experience key has the same number of learning steps, placed last, so the
step numbers and every number on the roadmap are the same for all three.

The stored roadmap is language-neutral (keys and number strings); the page
turns a step into text in the page's language (views.py).
"""
from decimal import Decimal
from fractions import Fraction

from . import money_count as mc
from . import plans
from . import step2_wording as w

LEARNING_STEPS = ("a", "b")


def _show(raw):
    """A table number as the page shows it (no trailing zeros)."""
    return plans.fmt(Decimal(str(raw)))


def _timing(kind, start, money_tables):
    """The step naming when the birds arrive and when they start to lay or
    are ready to sell: a wording key and the table values it shows, or the
    no-figure step when a value it needs has no source."""
    tables = money_tables

    def value(item, detail="-"):
        if tables.no_source(item, kind, detail):
            return None
        return tables.raw(item, kind, detail, "typical")

    if kind == "broilers":
        weeks = value("market_weeks")
        return ("timing_broiler", {"weeks": weeks}) if weeks is not None else None
    start = mc.norm_start(kind, start)
    if start == "day_old_chicks":
        weeks = value("first_egg_weeks")
        return ("timing_day_old", {"weeks": weeks}) if weeks is not None else None
    if start == "young_birds":
        arrival, weeks = value("arrival_weeks", "young_birds"), value("first_egg_weeks")
        if arrival is None or weeks is None:
            return None
        return "timing_young", {"arrival": arrival, "weeks": weeks}
    arrival, lag = value("arrival_weeks", "ready_to_lay"), value("ready_lag_weeks")
    if arrival is None or lag is None:
        return None
    if Fraction(str(lag)) == 0:
        return "timing_ready", {"arrival": arrival}
    return "timing_ready_lag", {"arrival": arrival, "lag": lag}


def _step(key, values=None, health=False, no_figure=False, needs_power=False):
    """One step before it is numbered: the wording key, the table values as
    display strings, whether it is a bird-health step and whether it holds
    the no-figure line in place of a number."""
    if not w.has("roadmap." + key):
        raise KeyError(f"no wording for roadmap step {key}")
    return {"key": key, "values": {name: _show(v) for name, v in (values or {}).items()},
            "health": health, "no_figure": no_figure, "needs_power": needs_power}


def build(result, money_tables):
    """The roadmap of one engine result: for each bird type its numbered
    steps, in this order: the site, the drainage note, the brooding corner,
    the warmth, the timing, two health steps and two learning steps. Raises
    KeyError when a table value has no wording (a gap, as any table gap)."""
    drainage = result["layout"]["drainage_note"]
    learning = result["experience_roadmap_key"]
    types = []
    for kind, laid in result["types"].items():
        steps = [_step("site"), _step(drainage)]
        weeks = Decimal(str(laid["brooding_weeks"]))
        if weeks == 0:
            steps.append(_step("brood_none"))
        else:
            steps.append(_step("brood", {"pct": laid["extra_floor_pct"], "weeks": weeks}))
        method = laid["warmth_method"]
        if method == "none_needed":
            steps.append(_step("warmth_none_needed"))
        else:
            steps.append(_step("warmth_" + method, {"weeks": weeks},
                               needs_power=laid["warmth_needs_power"] == "yes"))
        timing = _timing(kind, laid["flock_start"], money_tables)
        steps.append(_step(*timing) if timing is not None
                     else _step("timing_label_none", no_figure=True))
        steps.append(_step("health_plan", health=True))
        steps.append(_step("health_sick", health=True))
        for letter in LEARNING_STEPS:
            steps.append(_step(f"{learning}.{letter}"))
        for number, step in enumerate(steps, 1):
            step["number"] = number
        types.append({"type": kind, "steps": steps})
    return {"types": types, "experience_key": learning}
