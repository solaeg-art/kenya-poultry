"""The money side of what fits, and the combined land-and-money cut
(ADR-017 (10), (14); ADR-024 (5), (6); TASK-018).

Reached from no page. It sits beside fit_engine.py and uses its sizing and
its cut search without changing either: the same `decide_cut` scan is run
with a `fits` that asks land and money together, so the cut is the largest
share fitting both. Money needed counts every outflow up to and including
each type's first sales (the day-0 purchase included); it is judged at the
bad (high-cost) case: the money fits only if the budget covers the bad case's
need, and "about X more" is one range from the good case to the bad case.
"""
from fractions import Fraction

from . import fit_engine
from . import money_count as mc
from . import money_lines as lines
from . import money_tables as mt
from .fit_tables import TableSet

CASES = mt.CASES
SIZES = (20, 50, 100, 300, 1000, 5000)
MIXES = (("layers_broilers", {"layers": 300, "broilers": 300}),
         ("three_types", {"layers": 100, "broilers": 100, "kienyeji": 100}))
LAYER_STARTS = ("day_old_chicks", "young_birds", "ready_to_lay")
SAMPLE_ANSWERS = dict(water_source="piped", power="mains", warmth="warm", ground="flat_dry",
                      experience="first_time")


# ---------------------------------------------------------- money needed

def needs(plan_input, money):
    """Money needed per case, exact (ADR-017 (14)), and whether any value
    it needs has no source (then no figure). Returns (needs, no_figure)."""
    reads, missing = {}, set()
    out = {c: mc.CaseResult(c, plan_input, money, reads, missing, need_only=True).need["total"]
           for c in CASES}
    kinds = [k for k in mc.TYPE_ORDER if k in plan_input.types] + ["all"]
    used = set()
    for kind in kinds:
        for item in mt.SETUP + mt.BUY + mt.RUN + mt.TIME + mt.DEATHS:
            for key, ids in reads.items():
                if key[:2] == (kind, item) and (len(key) == 3 and key[2] in mc.NEED_PHASES):
                    used |= ids
    return out, bool(used & missing)


def money_fits(need, budget):
    """The money fits only if the budget covers the bad case's need
    (Q-149): a budget between the good and bad needs is not enough."""
    return Fraction(budget) >= need["bad"]


def money_about_more(need, budget):
    """None when the money fits, else {good, bad, text}: A is the good
    case's need less the budget (not below 0), B the bad case's."""
    budget = Fraction(budget)
    if budget >= need["bad"]:
        return None
    good = max(Fraction(0), need["good"] - budget)
    bad = need["bad"] - budget
    return {"good": good, "bad": bad, "text": lines.about_more_money(good, bad)}


def assert_does_not_fit(need, budget):
    """The build's check for VER-214 (6) (d): a plan whose need the budget
    does not cover must be reported as not fitting; a count that drops the
    purchase fails here."""
    assert not money_fits(need, budget), "money fits but the purchase should make it not fit"


# --------------------------------------------------------- land and money

def plan(land_unit, land_length, land_width, birds, budget, *, water_source, power,
         flock_start, warmth, ground, experience, tables=None, money=None, today=None):
    """fit_engine.plan with the money fit added: the same answers and
    result, with the cut judged on land and money together (ADR-024 (6)),
    plus the money figures for the birds placed."""
    tables = tables or TableSet()
    money = money or mt.MoneyTables()
    answers = {"water_source": water_source, "power": power, "flock_start": flock_start,
               "warmth": warmth, "ground": ground, "experience": experience}
    lo, hi = (int(tables.number("bird_range", "min_birds")),
              int(tables.number("bird_range", "max_birds")))
    asked = {k: birds[k] for k in fit_engine.TYPES if k in birds}
    if not asked or set(birds) - set(fit_engine.TYPES):
        raise ValueError("one to three of layers, broilers, kienyeji")
    for kind, n in asked.items():
        if not isinstance(n, int) or isinstance(n, bool) or not lo <= n <= hi:
            raise ValueError(f"{kind}: whole birds from {lo} to {hi}")
    land = fit_engine._land(land_unit, land_length, land_width)
    budget = Fraction(str(budget))
    if budget < 0:
        raise ValueError("the budget cannot be below zero")

    def both(vec):
        """Land fits, money fits, and the layout, for one bird set."""
        vec = {k: n for k, n in vec.items() if n > 0}
        if not vec:
            return True, True, None
        laid = fit_engine._layout(tables, vec, answers)
        f1, f2 = laid["_fp"]
        land_ok = f1 <= land[0] and f2 <= land[1]
        need, no_figure = needs(mc.inputs_from_engine(laid), money)
        money_ok = True if no_figure else money_fits(need, budget)
        return land_ok, money_ok, laid

    def fits(vec):
        land_ok, money_ok, _ = both(vec)
        return land_ok and money_ok

    minimums = {k: fit_engine.smallest_birds(tables, k) for k in asked}
    case, share, placed = fit_engine.decide_cut(asked, fits, minimums)

    result = fit_engine._layout(tables, placed, answers)
    asked_laid = result if placed == asked else fit_engine._layout(tables, asked, answers)
    footprint_asked = asked_laid["_fp"]
    del result["_fp"]
    asked_need, asked_missing = needs(mc.inputs_from_engine(asked_laid), money)
    placed_need, placed_missing = needs(mc.inputs_from_engine(result), money)
    land_more = fit_engine._about_more(land_unit, footprint_asked, land)
    money_more = None if asked_missing else money_about_more(asked_need, budget)
    result.update({
        "case": case, "land_unit": land_unit, "asked": asked, "birds": placed,
        "share": f"{share.numerator}/{share.denominator}", "smallest_birds": minimums,
        "footprint_asked_longer_m": fit_engine._dec(footprint_asked[0]),
        "footprint_asked_shorter_m": fit_engine._dec(footprint_asked[1]),
        "land_about_more": land_more,
        "experience_roadmap_key": tables.text("experience", experience, "roadmap_key"),
    })
    result["money"] = {
        "budget": budget,
        "needed_asked": None if asked_missing else asked_need,
        "needed_placed": None if placed_missing else placed_need,
        "fits_asked": None if asked_missing else money_fits(asked_need, budget),
        "about_more": money_more,
        "no_figure": asked_missing or placed_missing,
        "plan": mc.count(mc.inputs_from_engine(result), money, today),
    }
    result["versions"] = tables.versions()
    result["money_versions"] = money.versions()
    return result


# ------------------------------------------------------------- case order

class CaseOrderError(Exception):
    """A loaded money table version breaks the case order (ADR-003 (5))."""


def _key(month):
    return float("inf") if month is None else month


def in_order(good, typical, bad):
    """Good no later than typical, typical no later than bad; no payback
    counts as later than any month (ADR-017 (10))."""
    return _key(good) <= _key(typical) <= _key(bad)


def _start_ok(money, kind, start):
    if kind == "broilers":
        return start == "day_old_chicks"
    if start == "young_birds":
        return money.has("young_bird_price", kind) and money.has("arrival_weeks", kind, "young_birds")
    if start == "ready_to_lay":
        return money.has("ready_bird_price", kind) and money.has("arrival_weeks", kind, "ready_to_lay")
    return True


def _paybacks(plan_input, money):
    reads, missing = {}, set()
    return tuple(mc.CaseResult(c, plan_input, money, reads, missing).payback
                 for c in ("good", "typical", "bad"))


def _layout_input(money, kinds_birds, start_of):
    """A PlanInput from the engine's sizing for a bird set, each type at its
    flock start."""
    answers = dict(SAMPLE_ANSWERS, flock_start="day_old_chicks")
    tables = TableSet()
    laid = fit_engine._layout(tables, kinds_birds, answers)
    types = {}
    for kind, n in kinds_birds.items():
        start = start_of[kind]
        # the floor of the type at its own flock start (the engine takes one
        # start for layers and kienyeji, so each type is laid out alone)
        alone = fit_engine._layout(tables, {kind: n}, dict(answers, flock_start=start))
        types[kind] = mc.TypeInput(n, start, Fraction(str(alone["types"][kind]["floor_area_m2"])))
    area = sum(Fraction(str(p["length_m"])) * Fraction(str(p["width_m"]))
               for p in laid["layout"]["places"])
    return mc.PlanInput(types, area)


def case_order_report(money):
    """The case-order test (ADR-017 (10), VER-215 (1)) over one table
    version: every bird type the set holds and every flock start it holds
    values for, at 20, 50, 100, 300, 1,000 and 5,000 birds, and the two
    mixes (at each flock start the mix types all have). Returns a list of
    dicts: label, birds, start, good, typical, bad, ok."""
    rows = []
    held = money.kinds()
    for kind in held:
        for start in (("day_old_chicks",) if kind == "broilers" else LAYER_STARTS):
            if not _start_ok(money, kind, start):
                continue
            for n in SIZES:
                pin = _layout_input(money, {kind: n}, {kind: start})
                g, t, b = _paybacks(pin, money)
                rows.append({"label": kind, "birds": {kind: n}, "start": start, "good": g,
                             "typical": t, "bad": b, "ok": in_order(g, t, b)})
    for label, mix in MIXES:
        if not set(mix) <= set(held):
            continue
        for start in LAYER_STARTS:
            if not all(_start_ok(money, k, start) for k in mix if k != "broilers"):
                continue
            start_of = {k: ("day_old_chicks" if k == "broilers" else start) for k in mix}
            pin = _layout_input(money, mix, start_of)
            g, t, b = _paybacks(pin, money)
            rows.append({"label": label, "birds": dict(mix), "start": start, "good": g,
                         "typical": t, "bad": b, "ok": in_order(g, t, b)})
    return rows


def assert_case_order(money):
    """Refuse a table version that breaks the case order (the build, and
    production when it loads a set)."""
    bad = [r for r in case_order_report(money) if not r["ok"]]
    if bad:
        first = bad[0]
        raise CaseOrderError(
            f"{len(bad)} case(s) out of order, first: {first['label']} {first['birds']} "
            f"{first['start']}: good {first['good']}, typical {first['typical']}, bad {first['bad']}")
