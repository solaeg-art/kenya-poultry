"""Server-side validation of the twelve allowed inputs against the
made-up ranges table (FR-001, FR-009; TASK-006's rule engine replaces
this module without changing the form).

One refusal for every input the rules cannot plan for: a select value
outside its fixed choices, a number the reader cannot read, a length,
width or target number of layers below the rules' minimum or above their
maximum, a target number of layers that is not a whole number, or land
or a budget band that cannot fit the smallest house the rules allow.
"""
from decimal import Decimal, InvalidOperation

from apps.planner import fields, tables

# The table is written in metres; a farmer who picks feet has his values
# converted before they are compared with it.
METRES_PER_FOOT = Decimal("0.3048")


def _number(value):
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        return None


def _in_metres(values):
    factor = METRES_PER_FOOT if values[fields.UNIT] == "feet" else Decimal(1)
    return _number(values[fields.LENGTH]) * factor, _number(values[fields.WIDTH]) * factor


def invalid(values):
    """True when the rules cannot plan for these inputs (the view then
    shows the plain FR-009 message, counts one invalid input and asks the
    stand-in nothing)."""
    ranges = tables.load()
    for field in fields.FIELDS:
        value = values.get(field["name"], "")
        if field["kind"] == "number":
            if _number(value) is None:
                return True
        elif value not in field["choices"]:
            return True
    length, width = _in_metres(values)
    if not (ranges.rows["length"][0] <= length <= ranges.rows["length"][1]):
        return True
    if not (ranges.rows["width"][0] <= width <= ranges.rows["width"][1]):
        return True
    layers = _number(values[fields.LAYERS])
    if layers != layers.to_integral_value():
        return True
    if not (ranges.rows["layers"][0] <= layers <= ranges.rows["layers"][1]):
        return True
    smallest_length, smallest_width = ranges.smallest_house
    if length < smallest_length or width < smallest_width:
        return True
    if fields.BUDGET_BANDS.index(values[fields.BUDGET_BAND]) < ranges.lowest_budget_band:
        return True
    return False
