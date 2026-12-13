"""Step 2 of the planner (TASK-027): the full mini business plan a farmer
gets when he presses Confirm on step 1.

One computation path. The plan's stored answers are read again by the same
plain checks (validate.py), run through step 1's own functions
(`step1.build` for the outputs step 1 lays out, `step1.plan` for the engine
and the money count) and laid out here item by item. TASK-028 adds the comparison of renting, leasing
and building (comparison.py, worked from the same count) and the roadmap per
bird type (roadmap.py, from the tables' rows only); the stored shape is then 2. This module computes
no money figure of its own: every figure is read from the one money count
(`MoneyPlan`), with its month, and every quantity of the materials list is
worked from the engine's stored house design (the seven part sizes, "no
source" kept) by the rules of the materials table (materials.py).

The result is JSON-safe (numbers as ints or exact display strings) and is
what the plan row stores in `outputs` once the plan is step 2: step 1's outputs recomputed at
Confirm ("base"), the setup, running, income and materials items, the
engine's stored design values and layout positions (TASK-029 draws the site
plan and the house views from them and stores nothing more) and the version and fingerprint of every table used (ADR-003).
Step 1's own functions are not changed: if the tables changed between step
1 and Confirm, step 2 follows the tables at Confirm and records their own
versions.
"""
from decimal import Decimal
from fractions import Fraction

from apps.core import clock
from apps.planner import comparison, materials, plans, roadmap, step1, validate
from apps.planner import money_count as mc
from apps.planner import money_lines as lines
from apps.planner import money_tables as mt

SHAPE = 3  # 1: TASK-027 (money parts and the money meaning); 2: adds the comparison and the roadmap; 3: adds the laid-out houses, the drain strip and the footprint
CASES = step1.CASES
SETUP_ITEMS = ("houses", "places", "equipment")
RUNNING_ITEMS = ("feed", "labour", "health", "water_power", "chicks")
# the money-table item that prices the first birds, by flock start
_FIRST_BIRD_PRICE = {"day_old_chicks": "chick_price", "young_birds": "young_bird_price",
                     "ready_to_lay": "ready_bird_price"}


class Unreadable(ValueError):
    """The stored answers can no longer be read (they were readable when
    step 1 was made, so this means the tables or the rules changed)."""


def _safe(value):
    """A JSON-safe copy: every Decimal or Fraction as its exact display
    string, containers copied (the engine's design values are nested)."""
    if isinstance(value, dict):
        return {str(key): _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    if isinstance(value, Decimal):
        return plans.fmt(value)
    if isinstance(value, Fraction):
        return plans.fmt(Decimal(value.numerator) / Decimal(value.denominator))
    return value


def _figure(mp, name):
    """One count figure as the page lays it out: its three cases rounded as
    the count rounds them, and the month it was last checked; `values` is
    None for a no-figure (shown as the no-figure line, never a number)."""
    shown = mp.display(name)
    return {"values": None if shown is None else {c: shown[c] for c in CASES},
            "month": mp.figures[name].oldest_month}


def _first_birds(mp):
    """The first birds, a day-0 purchase the count keeps in the running
    series outside the setup total (ADR-017 (3)): their price in each case
    and the month of the buy values they use, read from the same count.
    The amount is the count's own one-off, not a figure of this module."""
    ids, amounts = set(), {c: Fraction(0) for c in CASES}
    for kind in mp.kinds:
        tin = mp.input.types[kind]
        start = mc.norm_start(kind, tin.flock_start)
        item = "chick_price" if kind == "broilers" else _FIRST_BIRD_PRICE[start]
        ids.add(mt.value_id(item, kind, "-"))
        for case in CASES:
            once = mp.cases[case].types[kind].flows.once
            amounts[case] += sum((a for k, name, day, a in once
                                  if k == "cost" and name == "birds_bought" and day == 0),
                                 Fraction(0))
    months = sorted(mp.tables.month_checked(i) for i in ids)
    if ids & mp.missing:
        return {"values": None, "month": months[0] if months else None}
    return {"values": {c: lines.half_up_100(amounts[c]) for c in CASES},
            "month": months[0] if months else None}


def _design(result):
    """The engine's stored house design and layout for this plan, JSON-safe,
    and nothing else: each type's houses, the seven part sizes ("no source"
    kept) and the floor, and the laid-out houses and places (position and
    size), the drain strip and the footprint the drawing draws from."""
    types = {}
    for kind, laid in result["types"].items():
        types[kind] = {"birds": laid["birds"], "flock_start": laid["flock_start"],
                       "houses": laid["houses"], "house_parts": laid["house_parts"],
                       "floor_area_m2": laid["floor_area_m2"]}
    laid = result["layout"]
    return _safe({"types": types, "places": laid["places"], "houses": laid["houses"],
                  "drain_strip_m": laid["drain_strip_m"],
                  "footprint_longer_m": laid["footprint_longer_m"],
                  "footprint_shorter_m": laid["footprint_shorter_m"]})


def build(inputs, today=None):
    """The step 2 outputs for one stored step 1 plan (its allowed inputs).
    Raises Unreadable when the stored answers do not read, and whatever
    step 1's build raises for a gap in a table (the caller then shows the
    busy message and nothing is kept)."""
    today = today or clock.today_eat()
    low, high = step1.bird_range(step1.TableSet())
    answers, failing = validate.read(inputs, low, high)
    if failing:
        raise Unreadable(",".join(failing))
    base = step1.build(answers, today=today)
    result = step1.plan(answers, today=today)
    mp = result["money"]["plan"]
    kinds = list(mp.kinds)
    design = _design(result)

    setup = [{"key": item, **_figure(mp, f"setup:{item}")} for item in SETUP_ITEMS]
    first_birds = {"key": "first_birds", **_first_birds(mp)}

    running = []
    for kind in kinds:
        running.append({
            "type": kind,
            "items": [{"key": item, **_figure(mp, f"running:{kind}:{item}")}
                      for item in RUNNING_ITEMS],
            "total": {"key": "total", **_figure(mp, f"running:{kind}:total")},
        })
    shared = ({"key": "shared", **_figure(mp, "running:shared")}
              if "running:shared" in mp.figures else None)
    feed_bags = [{"type": f["type"], "phase": f["phase"], "label": f["label"],
                  "month": f["month_checked"]} for f in mp.feed_prices]

    income = [{"type": kind, **_figure(mp, f"income:{kind}")} for kind in kinds] \
        if len(kinds) > 1 else []

    quantities = materials.quantities(result, materials.MaterialTables())
    ways = comparison.build(mp, comparison.ComparisonTables())
    steps = roadmap.build(result, mp.tables)
    return {
        "shape": SHAPE,
        "base": base,
        "kinds": kinds,
        "setup": setup, "first_birds": first_birds,
        "running": running, "running_shared": shared,
        "feed_bags": feed_bags,
        "income": income,
        "income_total": {"key": "total", **_figure(mp, "income:total")},
        "materials": quantities["types"],
        "design": design,
        "comparison": {"ways": ways["ways"], "mix": ways["mix"], "start_month": ways["start_month"],
                       "areas": ways["areas"]},
        "roadmap": steps,
        "tables_used": base["tables_used"] + quantities["versions"] + ways["versions"],
    }
