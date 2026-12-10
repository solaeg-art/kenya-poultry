"""The drift checks of ADR-016 (8): the answer-limits copy against the
untouched engine and its tables.

One function, `run`, serves the build test (with the grid) and the
worker's runtime check (without it). It reads only the made-up tables
through the engine's own loader, the copy file and the form's field
lists, and probes the unchanged engine; it changes nothing.

(i) Structure: the four tables the engine's land and range outcomes read
have exactly the columns and key values ADR-016 (2) names, so a new key
column or a key value the form does not offer fails (this is how a
dependence of the engine on another answer would show, the engine code
being unchanged).
(ii) The copy: its recorded table versions and fingerprints equal the
loaded ones, or each changed table carries the "copy unaffected"
statement; every copy number equals the value recomputed from the loaded
tables by ADR-016 (2).
(iii) Probes: 2 units x 4 grounds x 2 offered bands = 16 combinations,
and every other fixed-choice answer varied through all its values in
turn for every unit and ground (8 x 65 = 520 combinations); the same 536
run in the build and at the worker. In the build only (`grid=True`) every
land on a grid from the smallest land up to the ranges' largest values
makes a plan, once per unit and ground.

A run stops after `limit` seconds (the worker's 5 minutes) with a fail.
"""
import time
from decimal import Decimal, ROUND_DOWN, ROUND_UP

from apps.planner import engine, fields, tables, validator

RANGE_KINDS = ("length", "width", "layers", "smallest_house", "lowest_budget_band")
RANGES_HEADER = ["kind", "unit", "smallest", "largest"]
SKETCH_HEADER = ["element", "length_m", "width_m"]
PLACEMENT_HEADER = ["ground", "element", "side", "row"]
HOUSE_HEADER = ["kind", "unit", "value"]
HOUSE_KINDS = ("space_per_bird", "house_width")

GRID_STEP_METRES = Decimal("0.5")
GRID_STEP_FEET = Decimal("1.5")
BEYOND = {"metres": Decimal("0.001"), "feet": Decimal("0.1")}
_ONE_PLACE = Decimal("0.1")

OTHER_FIELDS = (fields.WATER_SOURCE, fields.POWER, fields.FLOCK_START,
                fields.WARMTH, fields.EXPERIENCE, fields.COUNTY)


def _choices(name):
    return next(field["choices"] for field in fields.FIELDS if field["name"] == name)


# ------------------------------------------------------------ recompute

class Recomputed:
    """The limits ADR-016 (2) defines, recomputed from the loaded engine
    tables, in the copy's shape."""

    def __init__(self, length, width, layers, land, lowest_band):
        self.length = length
        self.width = width
        self.layers = layers
        self.land = land
        self.lowest_band = lowest_band


def recompute():
    """The answer limits as the loaded engine tables give them."""
    ranges = tables.load()
    smallest_length, smallest_width = ranges.smallest_house
    length = (max(ranges.rows["length"][0], smallest_length), ranges.rows["length"][1])
    width = (max(ranges.rows["width"][0], smallest_width), ranges.rows["width"][1])
    layers = ranges.rows["layers"]
    sizes = {row["element"]: row for row in tables.load_table("sketch_sizes").rows}
    placement = tables.load_table("placement")
    land = {}
    for ground in _choices(fields.GROUND):
        rows = placement.rows_for("ground", ground)
        bottom = sum(Decimal(sizes[row["element"]]["length_m"]) for row in rows if row["row"] == "bottom")
        top = [row for row in rows if row["row"] == "top"]
        top_length = sum(Decimal(sizes[row["element"]]["length_m"]) for row in top)
        top_depth = max(Decimal(sizes[row["element"]]["width_m"]) for row in top)
        long_need = max(smallest_length + bottom, top_length)
        short_need = smallest_width + top_depth
        land[ground] = (max(long_need, short_need), short_need)
    lowest = ranges.lowest_budget_band
    lowest_band = next(
        (band for band in fields.OFFERED_BUDGET_BANDS
         if fields.BUDGET_BANDS.index(band) >= lowest), None)
    return Recomputed(length, width, layers, land, lowest_band)


def engine_lows():
    """The lowest values the loaded engine tables accept, in the copy's
    shape: the fit set's source when the copy's own is refused (the
    ranges' smallest values with the smallest house taken into account,
    the lowest offered band)."""
    ranges = tables.load()
    smallest_length, smallest_width = ranges.smallest_house
    lowest = ranges.lowest_budget_band
    band = next((b for b in fields.OFFERED_BUDGET_BANDS
                 if fields.BUDGET_BANDS.index(b) >= lowest), fields.OFFERED_BUDGET_BANDS[-1])
    return Recomputed(
        (max(ranges.rows["length"][0], smallest_length), ranges.rows["length"][1]),
        (max(ranges.rows["width"][0], smallest_width), ranges.rows["width"][1]),
        ranges.rows["layers"], {}, band)


# ------------------------------------------------------------ the result

class Result:
    """One run's outcome: pass or fail, a short reason on a fail (a check
    name only, never a farmer's value), the engine runs made and the
    seconds taken."""

    def __init__(self, ok, reason="", runs=0, seconds=0.0, stopped=False):
        self.ok = ok
        self.reason = reason
        self.runs = runs
        self.seconds = seconds
        self.stopped = stopped

    def __repr__(self):
        return f"Result(ok={self.ok}, reason={self.reason!r}, runs={self.runs})"


class _Stop(Exception):
    """The time limit was reached."""


class _Failed(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


# ------------------------------------------------------------ (i) structure

def structure_problem():
    """The first structural problem, or None."""
    ranges = tables.load_table("house_ranges")
    if ranges.header != RANGES_HEADER:
        return "structure: house_ranges columns"
    kinds = [row["kind"] for row in ranges.rows]
    if sorted(kinds) != sorted(RANGE_KINDS):
        return "structure: house_ranges kinds"
    sizes = tables.load_table("sketch_sizes")
    if sizes.header != SKETCH_HEADER:
        return "structure: sketch_sizes columns"
    if sorted(row["element"] for row in sizes.rows) != sorted(engine.ELEMENTS):
        return "structure: sketch_sizes elements"
    placement = tables.load_table("placement")
    if placement.header != PLACEMENT_HEADER:
        return "structure: placement columns"
    wanted = sorted((ground, element) for ground in _choices(fields.GROUND)
                    for element in engine.ELEMENTS)
    if sorted((row["ground"], row["element"]) for row in placement.rows) != wanted:
        return "structure: placement keys"
    if any(row["row"] not in ("bottom", "top") for row in placement.rows):
        return "structure: placement rows"
    house = tables.load_table("house")
    if house.header != HOUSE_HEADER:
        return "structure: house columns"
    house_kinds = [row["kind"] for row in house.rows]
    if "house_width" not in house_kinds or not set(house_kinds) <= set(HOUSE_KINDS) \
            or len(set(house_kinds)) != len(house_kinds):
        return "structure: house kinds"
    for ground in _choices(fields.GROUND):
        if not any(row["row"] == "top" for row in placement.rows_for("ground", ground)):
            return "structure: placement top row"
    return None


# ------------------------------------------------------------ (ii) the copy

def copy_problem(copy):
    """The first problem between the copy and the loaded tables, or None."""
    if not copy.signoff:
        return "copy: no sign-off record"
    for name in validator.ENGINE_TABLES:
        loaded = tables.load_table(name)
        recorded = copy.checked_against.get(name)
        if recorded == (loaded.version, loaded.fingerprint):
            continue
        if (name, loaded.version, loaded.fingerprint) in copy.unaffected:
            continue
        return f"copy: table {name} changed"
    wanted = recompute()
    for answer in ("length", "width", "layers"):
        if getattr(copy, answer) != getattr(wanted, answer):
            return f"copy: {answer} number"
    if set(copy.land) != set(wanted.land) or any(
            copy.land[ground] != wanted.land[ground] for ground in wanted.land):
        return "copy: land number"
    if wanted.lowest_band is None or copy.lowest_band != wanted.lowest_band:
        return "copy: lowest band"
    return None


# ------------------------------------------------------------ (iii) probes

class _Runner:
    """Counts every engine run and stops the run at the time limit."""

    def __init__(self, limit, clock):
        self.runs = 0
        self.limit = limit
        self.clock = clock
        self.started = clock()

    def _tick(self):
        self.runs += 1
        if self.limit is not None and self.runs % 64 == 0 \
                and self.clock() - self.started > self.limit:
            raise _Stop()

    def out(self, values):
        self._tick()
        return engine.inputs_out_of_range(values)

    def plan(self, values):
        """True when the engine makes a plan, False when it refuses; a
        table gap is a failure of the check."""
        self._tick()
        try:
            engine.rule_plan(values)
        except engine.RuleOutOfRange:
            return False
        except engine.RuleTableGap:
            raise _Failed("probe: table gap") from None
        return True

    def over(self):
        if self.limit is not None and self.clock() - self.started > self.limit:
            raise _Stop()


def _up(metres, unit):
    if unit != "feet":
        return metres
    return (metres / validator.METRES_PER_FOOT).quantize(_ONE_PLACE, rounding=ROUND_UP)


def _down(metres, unit):
    if unit != "feet":
        return metres
    return (metres / validator.METRES_PER_FOOT).quantize(_ONE_PLACE, rounding=ROUND_DOWN)


def _s(number):
    return format(number, "f")


def _expect(condition, reason):
    if not condition:
        raise _Failed(reason)


def _probe_combination(runner, copy, unit, ground, band, others):
    """Every probe of ADR-016 (8)(iii) for one combination."""
    beyond = BEYOND[unit]
    lowest_position = fields.OFFERED_BUDGET_BANDS.index(copy.lowest_band)
    fit_band = band if fields.OFFERED_BUDGET_BANDS.index(band) >= lowest_position else copy.lowest_band
    low_l, high_l = _up(copy.length[0], unit), _down(copy.length[1], unit)
    low_w, high_w = _up(copy.width[0], unit), _down(copy.width[1], unit)
    low_n, high_n = copy.layers
    base = {
        fields.UNIT: unit, fields.GROUND: ground, fields.BUDGET_BAND: fit_band, **others,
        fields.LENGTH: _s(low_l), fields.WIDTH: _s(low_w), fields.LAYERS: _s(low_n),
    }
    # the fit set is accepted
    _expect(not runner.out(base), "probe: fit set refused")
    # each shown limit is accepted and one step beyond it is refused
    for field, low, high, step in ((fields.LENGTH, low_l, high_l, beyond),
                                   (fields.WIDTH, low_w, high_w, beyond),
                                   (fields.LAYERS, low_n, high_n, Decimal(1))):
        _expect(not runner.out({**base, field: _s(low)}), f"probe: {field} lower limit")
        _expect(runner.out({**base, field: _s(low - step)}), f"probe: {field} below lower limit")
        _expect(not runner.out({**base, field: _s(high)}), f"probe: {field} upper limit")
        _expect(runner.out({**base, field: _s(high + step)}), f"probe: {field} above upper limit")
    # the band: the lowest offered band accepted, an offered band before
    # it and the removed band refused
    _expect(not runner.out({**base, fields.BUDGET_BAND: copy.lowest_band}), "probe: lowest band")
    if fields.OFFERED_BUDGET_BANDS.index(band) < lowest_position:
        _expect(runner.out({**base, fields.BUDGET_BAND: band}), "probe: band before lowest")
    for removed in fields.BUDGET_BANDS:
        if removed not in fields.OFFERED_BUDGET_BANDS:
            _expect(runner.out({**base, fields.BUDGET_BAND: removed}), "probe: removed band")
    # the land of this ground answer
    longer, shorter = copy.land[ground]
    long_shown, short_shown = _up(longer, unit), _up(shorter, unit)
    # the other side as large as its range and the longer side allow,
    # kept two steps under the longer side so a step less on the longer
    # side really lowers the land's longer side
    width_cap = min(high_w, long_shown - 2 * beyond)
    length_cap = min(high_l, long_shown - 2 * beyond)

    def plan_with(length, width):
        return runner.plan({**base, fields.LENGTH: _s(length), fields.WIDTH: _s(width)})

    def in_length(value):
        return copy.length[0] <= value * _metres(unit) <= copy.length[1]

    def in_width(value):
        return copy.width[0] <= value * _metres(unit) <= copy.width[1]

    # (length = longer side, width = shorter side)
    _expect(plan_with(long_shown, short_shown), "probe: smallest land")
    _expect(not plan_with(long_shown - beyond, short_shown), "probe: land longer side")
    _expect(not plan_with(long_shown, short_shown - beyond), "probe: land shorter side")
    if in_length(long_shown) and in_width(width_cap):
        _expect(plan_with(long_shown, width_cap), "probe: longer side at its limit")
        _expect(not plan_with(long_shown - beyond, width_cap), "probe: longer side below limit")
    length_top = _down(copy.length[1], unit)
    if in_length(length_top) and in_width(short_shown):
        _expect(plan_with(length_top, short_shown), "probe: shorter side at its limit")
        _expect(not plan_with(length_top, short_shown - beyond), "probe: shorter side below limit")
    # the other label order (length = shorter side, width = longer side)
    if in_length(short_shown) and in_width(long_shown):
        _expect(plan_with(short_shown, long_shown), "probe: smallest land, other order")
        _expect(not plan_with(short_shown - beyond, long_shown), "probe: land shorter side, other order")
        _expect(not plan_with(short_shown, long_shown - beyond), "probe: land longer side, other order")
    if in_length(length_cap) and in_width(long_shown):
        _expect(plan_with(length_cap, long_shown), "probe: longer side at its limit, other order")
        _expect(not plan_with(length_cap, long_shown - beyond),
                "probe: longer side below limit, other order")
    width_top = _down(copy.width[1], unit)
    if in_length(short_shown) and in_width(width_top):
        _expect(plan_with(short_shown, width_top), "probe: shorter side at its limit, other order")
        _expect(not plan_with(short_shown - beyond, width_top),
                "probe: shorter side below limit, other order")


def _metres(unit):
    return validator.METRES_PER_FOOT if unit == "feet" else Decimal(1)


def _probe_grid(runner, copy, unit, ground, others):
    """Build test only: every land on the grid from the smallest land up
    to the ranges' largest values makes a plan."""
    step = GRID_STEP_FEET if unit == "feet" else GRID_STEP_METRES
    longer, shorter = copy.land[ground]
    start_length, start_width = _up(longer, unit), _up(shorter, unit)
    end_length, end_width = _down(copy.length[1], unit), _down(copy.width[1], unit)
    base = {fields.UNIT: unit, fields.GROUND: ground,
            fields.BUDGET_BAND: copy.lowest_band, fields.LAYERS: _s(copy.layers[0]), **others}
    length = start_length
    while length <= end_length:
        width = start_width
        while width <= end_width:
            _expect(runner.plan({**base, fields.LENGTH: _s(length), fields.WIDTH: _s(width)}),
                    "grid: a land not planned")
            width += step
        length += step


def combinations():
    """The 536 combinations of ADR-016 (8)(iii) as (unit, ground, band,
    others) in a fixed order: the 16 of the full product of unit, ground
    and offered band, then the 520 of every other fixed-choice answer
    varied in turn with the rest at their first value."""
    first = {name: _choices(name)[0] for name in OTHER_FIELDS}
    for unit in _choices(fields.UNIT):
        for ground in _choices(fields.GROUND):
            for band in fields.OFFERED_BUDGET_BANDS:
                yield unit, ground, band, dict(first)
    for unit in _choices(fields.UNIT):
        for ground in _choices(fields.GROUND):
            for name in OTHER_FIELDS:
                for value in _choices(name):
                    yield unit, ground, None, {**first, name: value}


def run(limit=None, grid=False, clock=time.monotonic):
    """One drift check. Returns a Result; raises only on a file or table
    the check cannot read at all (the caller decides what that means)."""
    started = clock()
    runner = _Runner(limit, clock)

    def result(ok, reason="", stopped=False):
        return Result(ok, reason, runs=runner.runs, seconds=clock() - started, stopped=stopped)

    problem = structure_problem()
    if problem:
        return result(False, problem)
    copy = validator.load_copy()
    problem = copy_problem(copy)
    if problem:
        return result(False, problem)
    try:
        for unit, ground, band, others in combinations():
            runner.over()
            _probe_combination(runner, copy, unit, ground, band or copy.lowest_band, others)
        if grid:
            first = {name: _choices(name)[0] for name in OTHER_FIELDS}
            for unit in _choices(fields.UNIT):
                for ground in _choices(fields.GROUND):
                    runner.over()
                    _probe_grid(runner, copy, unit, ground, first)
    except _Stop:
        return result(False, "time limit", stopped=True)
    except _Failed as failure:
        return result(False, failure.reason)
    return result(True)
