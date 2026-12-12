"""The plain checks of a submit (FR-001, FR-009 v026; ADR-016 (2) to (4)).

Since TASK-019 the form is decided here, with no validator copy and no
engine run: each answer is read, and the answers that are missing or
cannot be used are listed in a fixed order. Length, width and budget are
never refused for being small or large, only when empty, not a plain
number, zero or less, or above the storage bound that exists only so the
number fits its column (ADR-016 (2); a larger number is named as
unreadable). Each chosen bird type needs a whole number inside the
range the bird table holds (the same table the engine reads). A fixed
choice is missing or not on its list (an old budget band value is named
as a choice not on this form).

Nothing the farmer typed is ever returned as text: `read` gives the
numbers it could read for the engine, and a list of answer codes, never
a value.
"""
import re
from decimal import Decimal

from apps.planner import fields

# The answers a refusal names, in the fixed line order (FR-009).
LENGTH = "length"
WIDTH = "width"
BUDGET = "budget"
BUDGET_BAND = "budget_band"
TYPES = "bird_types"
UNIT = "unit"
COUNTY = "county"
WATER = "water_source"
POWER = "power"
WARMTH = "warmth"
GROUND = "ground"
EXPERIENCE = "experience"
ORDER = (
    LENGTH, WIDTH, BUDGET, BUDGET_BAND, TYPES,
    "layers", "broilers", "kienyeji",
    UNIT, COUNTY, WATER, POWER,
    "flock_start_layers", "flock_start_kienyeji",
    WARMTH, GROUND, EXPERIENCE,
)

# A number as a farmer types it: digits with an optional decimal part. No
# sign, no exponent, no thousands comma (a typed "150,000" is not read).
_NUMBER = re.compile(r"[0-9]+(\.[0-9]+)?|\.[0-9]+")
# The storage bound (ADR-016 (2)): well above any real value, only so a
# number fits its column.
STORAGE_BOUND = Decimal(10) ** 12
# More characters than this is not a number a farmer types.
MAX_CHARS = 40


def number_state(text):
    """How a typed length, width or budget reads: "ok" (a plain number
    above zero and within the storage bound), "low" (empty, zero or
    below: "type a number greater than 0" is true advice) or
    "unreadable" (not a number, or above the storage bound: ADR-016 (2),
    "named as unreadable")."""
    text = (text or "").strip()
    if not text:
        return "low"
    if len(text) <= MAX_CHARS and re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", text):
        number = Decimal(text)
        if number <= 0:
            return "low"
        if number <= STORAGE_BOUND:
            return "ok"
    return "unreadable"


def read_number(text):
    """A typed number above zero and within the storage bound, as an
    exact Decimal, or None."""
    text = (text or "").strip()
    if not text or len(text) > MAX_CHARS or not _NUMBER.fullmatch(text):
        return None
    number = Decimal(text)
    if number <= 0 or number > STORAGE_BOUND:
        return None
    return number


def read_count(text, low, high):
    """A typed whole number from `low` to `high`, as an int, or None. "300"
    and "300.0" are whole; "150.5" and "1e3" are not read."""
    text = (text or "").strip()
    if not text or len(text) > MAX_CHARS or not _NUMBER.fullmatch(text):
        return None
    number = Decimal(text)
    if number != number.to_integral_value() or not low <= number <= high:
        return None
    return int(number)


def read(values, low, high):
    """Read one submit. Returns (answers, failing): `answers` holds what
    could be read for the engine (numbers as Decimal, birds as ints, the
    choices as posted) and `failing` the answer codes that are missing or
    cannot be used, in the fixed order. Empty `failing` means every answer
    is usable. `values` maps a posted name to its text."""
    failing = set()
    answers = {}
    length = read_number(values.get(fields.LENGTH))
    width = read_number(values.get(fields.WIDTH))
    budget = read_number(values.get(fields.BUDGET))
    for code, number in ((LENGTH, length), (WIDTH, width), (BUDGET, budget)):
        if number is None:
            failing.add(code)
    answers.update(length=length, width=width, budget=budget)
    # the failing numbers that cannot be read (not "low"): they get their
    # own line, not "type a number greater than 0"
    answers["unreadable"] = {
        code for code, name in ((LENGTH, fields.LENGTH), (WIDTH, fields.WIDTH),
                                (BUDGET, fields.BUDGET))
        if number_state(values.get(name)) == "unreadable"}
    # An old form's budget band is not one of this form's choices: under
    # FR-009 (d) a fixed-choice answer that is not one of its listed
    # choices is named, and the band is deliberately not on this form's
    # list (ADR-016 (2): "an old band value is named under (d)"). It gets
    # its own line, not the generic "choose one" line, because the farmer
    # has no list to choose from. A posted band is never read as a budget.
    if (values.get(fields.BUDGET_BAND) or "").strip():
        failing.add(BUDGET_BAND)
    chosen = [kind for kind in fields.BIRD_TYPES
              if (values.get(fields.type_flag(kind)) or "").strip()]
    if not chosen:
        failing.add(TYPES)
    birds = {}
    for kind in chosen:
        count = read_count(values.get(kind), low, high)
        if count is None:
            failing.add(kind)
        else:
            birds[kind] = count
    answers["birds"] = birds
    answers["chosen"] = chosen
    for field in fields.FIELDS:
        if field["kind"] != "choice":
            continue
        if field["name"] == fields.FLOCK_START:
            starts = {}
            for kind in field["per_type"]:
                if kind not in chosen:
                    continue
                posted = (values.get(fields.start_name(kind)) or "").strip()
                if posted in field["choices"]:
                    starts[kind] = posted
                else:
                    failing.add(fields.start_name(kind))
            answers["flock_start"] = starts
            continue
        posted = (values.get(field["name"]) or "").strip()
        if posted in field["choices"]:
            answers[field["name"]] = posted
        else:
            failing.add(field["name"])
    return answers, [code for code in ORDER if code in failing]
