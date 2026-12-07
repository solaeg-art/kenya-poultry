"""Server-side validation of the twelve allowed inputs (FR-001, FR-009).

One refusal for every input the rules cannot plan for: a select value
outside its fixed choices, a number the reader cannot read, or an input
outside the ranges. Since TASK-006, the range limits come from the rule
engine (apps.planner.engine), which reads them from the one loader, so
the form, the engine and the tests share one source of limits; the
behaviour is unchanged (the same five range checks T-016 made).
"""
from decimal import Decimal, InvalidOperation

from apps.planner import engine, fields


def _number(value):
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        return None


def invalid(values):
    """True when the rules cannot plan for these inputs (the view then
    shows the plain FR-009 message, counts one invalid input and asks the
    stand-in nothing)."""
    if engine.inputs_out_of_range(values):
        return True
    for field in fields.FIELDS:
        value = values.get(field["name"], "")
        if field["kind"] == "number":
            if _number(value) is None:
                return True
        elif value not in field["choices"]:
            return True
    return False
