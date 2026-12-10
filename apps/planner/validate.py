"""Server-side reading of the submitted fixed choices (FR-001, FR-009).

Since TASK-015 the number ranges are no longer judged here: the
separate validator (apps/planner/validator.py) and the unchanged engine
decide which answers do not fit, and apps/planner/refusals.py words the
lines. What stays here is the one check that comes before them
(ADR-016 (7)(i)): a fixed-choice answer other than the budget band that
is not on its list means the form could not be read. The budget band is
judged by the form's offered list in apps/planner/refusals.py
(ADR-016 (7)(ii)).
"""
from apps.planner import fields


def unreadable(values):
    """True when a fixed-choice answer other than the budget band is not
    on its list (the view then shows the "form could not be read"
    message, counts one invalid input and asks the stand-in nothing)."""
    for field in fields.FIELDS:
        if field["kind"] == "choice" and field["name"] != fields.BUDGET_BAND:
            if values.get(field["name"], "") not in field["choices"]:
                return True
    return False
