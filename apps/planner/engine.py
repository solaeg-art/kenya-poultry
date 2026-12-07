"""The rule engine (ADR-003): the only source of plan numbers.

Every number a preliminary plan carries is read here from the made-up
rule tables and from nothing else: the deep-litter density, the
budget-to-birds limits, the feed and water amounts, the water storage
for water source "none", the sketch element sizes and their placement by
ground, the ventilation opening per warmth answer, the brooding corner,
warmth period and young-bird feed, the warmth method per power answer,
the step timings per flock start, and T-016's ranges.

The engine refuses an input the tables cannot plan for before any
request to the stand-in is made: an input outside the ranges
(RuleOutOfRange) or an input combination in range whose table has no row
(RuleTableGap). The four extra answers — how the flock starts, how warm
the area is, the ground, the farmer's experience — change the plan only
through these tables; the experience answer changes no number at all
(FR-015, FR-016; the packet names no experience table and TASK-006 AC3
requires zero numbers changed by experience).

No structural design, no cage and no siting distance exists anywhere in
these rules (BR-003, FR-002, BR-008).
"""
from decimal import Decimal, InvalidOperation, ROUND_DOWN

from apps.planner import fields, tables

# The house sketch's four places, in the order the plan shows them.
ELEMENTS = ("feed_store", "water_point", "manure_shed", "clean_entry")


class RuleRefusal(Exception):
    """The rules cannot plan for these inputs."""


class RuleOutOfRange(RuleRefusal):
    """An input outside the ranges table's limits."""


class RuleTableGap(RuleRefusal):
    """An input combination in range whose table has no row (AC6)."""


# The table is written in metres; a farmer who picks feet has his values
# converted before they are compared with it.
METRES_PER_FOOT = Decimal("0.3048")


def _decimal(value):
    number = None
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        return None
    if not number.is_finite():  # sNaN, NaN, Infinity are not inputs
        return None
    return number


def _in_metres(values):
    """(length, width) in metres, or None when a number cannot be read."""
    factor = METRES_PER_FOOT if values.get(fields.UNIT) == "feet" else Decimal(1)
    length = _decimal(values.get(fields.LENGTH))
    width = _decimal(values.get(fields.WIDTH))
    if length is None or width is None:
        return None
    return length * factor, width * factor


def inputs_out_of_range(values):
    """True when the ranges table cannot plan for these inputs. The same
    five checks T-016's validate made, now read from the one loader, so
    the form, the engine and the tests share one source of limits."""
    ranges = tables.load()
    pair = _in_metres(values)
    if pair is None:
        return True
    length, width = pair
    if not (ranges.rows["length"][0] <= length <= ranges.rows["length"][1]):
        return True
    if not (ranges.rows["width"][0] <= width <= ranges.rows["width"][1]):
        return True
    layers = _decimal(values.get(fields.LAYERS))
    if layers is None or layers != layers.to_integral_value():
        return True
    if not (ranges.rows["layers"][0] <= layers <= ranges.rows["layers"][1]):
        return True
    smallest_length, smallest_width = ranges.smallest_house
    if length < smallest_length or width < smallest_width:
        return True
    band = values.get(fields.BUDGET_BAND)
    if band not in fields.BUDGET_BANDS:
        return True
    if fields.BUDGET_BANDS.index(band) < ranges.lowest_budget_band:
        return True
    return False


def _single(table, column):
    """The value of a one-row table's column."""
    return Decimal(table.rows[0][column])


def rule_plan(values):
    """Every rule output for one preliminary plan, and the version,
    fingerprint and checked flag of every table used. Raises
    RuleOutOfRange (an input the ranges refuse) or RuleTableGap (an
    input combination in range with no row, including an empty step
    outline) before any request is made.

    FR-001 and FR-002: the farmer's length and width are his LAND; the
    house is sized by the rules — each bird that fits gets its made-up
    share of floor space (house table) and the house is a long rectangle
    of the made-up standard width along the land's long side. The birds
    are capped by what the land, the budget band and the fit allow: the
    fit is the room the land keeps for the house after the row of places
    beside it and the far-row places have their rule sizes inside the
    land, so the house and the four places always fit inside the land
    outline."""
    if inputs_out_of_range(values):
        raise RuleOutOfRange("the ranges table cannot plan for these inputs")
    length, width = _in_metres(values)
    layers = int(Decimal(values[fields.LAYERS]))
    try:
        used = ["house_ranges"]
        ranges = tables.load()
        density = _single(tables.load_table("bird_density"), "birds_per_m2")
        used.append("bird_density")
        area = length * width
        land_capacity = int((area * density).to_integral_value(rounding=ROUND_DOWN))
        budget = tables.load_table("budget_birds")
        used.append("budget_birds")
        budget_capacity = int(budget.row("band", values[fields.BUDGET_BAND])["largest_flock"])
        house_rule = {row["kind"]: row["value"] for row in tables.load_table("house").rows}
        used.append("house")
        space_per_bird = Decimal(house_rule["space_per_bird"])
        house_width_rule = Decimal(house_rule["house_width"])
        sizes = {row["element"]: row for row in tables.load_table("sketch_sizes").rows}
        placements = {
            row["element"]: row
            for row in tables.load_table("placement").rows_for(
                "ground", values[fields.GROUND])
        }
        used.extend(["sketch_sizes", "placement"])
        sketch = [
            {
                "element": element,
                "side": placements[element]["side"],
                "row": placements[element]["row"],
                "length_m": Decimal(sizes[element]["length_m"]),
                "width_m": Decimal(sizes[element]["width_m"]),
            }
            for element in ELEMENTS
        ]
        beside_length = sum(
            element["length_m"] for element in sketch if element["row"] == "bottom")
        far_depth = max(
            element["width_m"] for element in sketch if element["row"] == "top")
        far_length = sum(
            element["length_m"] for element in sketch if element["row"] == "top")
        long_side = length if length >= width else width
        short_side = width if length >= width else length
        # The house is a long rectangle of the rule width along the land's
        # long side, with the beside-row places in its row after it and the
        # far-row places on the far strip: the room it may take is what
        # this leaves of the land. The birds are capped by it, so the
        # house and the four places always fit inside the land (FR-001) —
        # the house gives way, never the places' rule sizes. A land that
        # cannot even hold the smallest house beside the places is
        # FR-009's plain refusal.
        smallest_length, smallest_width = tables.load().smallest_house
        house_length_max = long_side - beside_length
        house_width_max = min(house_width_rule, short_side - far_depth)
        if (house_length_max < smallest_length
                or house_width_max < smallest_width
                or far_length > long_side):
            raise RuleOutOfRange(
                "the land cannot hold the smallest house and the four places")
        fit_capacity = int((house_length_max * house_width_max / space_per_bird)
                           .to_integral_value(rounding=ROUND_DOWN))
        most = min(land_capacity, budget_capacity, fit_capacity)
        birds = layers if layers <= most else most
        limit = None
        if birds < layers:
            limit = "land" if min(land_capacity, fit_capacity) <= budget_capacity \
                else "budget"
        feed_water = tables.load_table("feed_water").row(
            "flock_start", values[fields.FLOCK_START])
        used.append("feed_water")
        feed_g = Decimal(feed_water["feed_g_per_bird_day"])
        water_l = Decimal(feed_water["water_l_per_bird_day"])
        storage_l = None
        if values[fields.WATER_SOURCE] == "none":
            days = int(tables.load_table("water_storage").row(
                "water_source", "none")["storage_days"])
            used.append("water_storage")
            storage_l = water_l * birds * days
        brooding_row = tables.load_table("brooding").row(
            "flock_start", values[fields.FLOCK_START])
        used.append("brooding")
        brooder_m2 = Decimal(brooding_row["brooder_m2"])
        warmth_weeks = int(brooding_row["warmth_weeks"])
        young_feed_g = int(brooding_row["young_feed_g"])
        warmth_method = tables.load_table("warmth_method").row(
            "power", values[fields.POWER])["method_key"]
        used.append("warmth_method")
        vent_opening = Decimal(tables.load_table("ventilation").row(
            "warmth", values[fields.WARMTH])["opening_m"])
        used.append("ventilation")
        house_area = birds * space_per_bird
        # The house's drawn size: it fills the room the fit capacity
        # allowed — along the room's full length when the birds' rule
        # space fits the rule width that way, otherwise along the room's
        # full width — shown to the centimetre (both dimensions round
        # down, so the drawn house stays inside the room).
        if house_area / house_length_max <= house_width_max:
            house_length = house_length_max
            house_width = house_area / house_length_max
        else:
            house_width = house_width_max
            house_length = house_area / house_width_max
        house_width = house_width.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        house_length = house_length.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        step_rows = tables.load_table("steps").rows_for(
            "flock_start", values[fields.FLOCK_START])
        if not step_rows:
            # An empty step outline is a gap, never a silent omission
            # (finding 1): a missing flock start must fail, not plan.
            raise RuleTableGap(
                f"steps: no row for flock_start={values[fields.FLOCK_START]}")
        used.append("steps")
        steps = [
            {
                "no": int(row["step_no"]),
                "day": int(row["day"]),
                "action_key": row["action_key"],
            }
            for row in step_rows
        ]
        outputs = {
            "land_length": length,
            "land_width": width,
            "house_length": house_length,
            "house_width": house_width,
            "birds": birds,
            "target": layers,
            "adjusted": birds < layers,
            "limit": limit,
            "feed_g_bird": feed_g,
            "feed_kg": feed_g * birds / 1000,
            "water_l_bird": water_l,
            "water_l": water_l * birds,
            "storage_l": storage_l,
            "brooder_m2": brooder_m2,
            "warmth_weeks": warmth_weeks,
            "young_feed_g": young_feed_g,
            "warmth_method": warmth_method,
            "vent_opening_m": vent_opening,
            "sketch": sketch,
            "steps": steps,
            "tables_used": [
                {"table": table, "version": tables.load_table(table).version,
                 "fingerprint": tables.load_table(table).fingerprint,
                 "checked": tables.load_table(table).checked}
                for table in used
            ],
        }
    except KeyError as gap:
        raise RuleTableGap(str(gap)) from None
    return outputs
