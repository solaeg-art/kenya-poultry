"""The separate answer-limits validator (ADR-016 (3) to (6), DEC-018 B).

It reads only its own made-up copy of the limits (apps/planner/
answer_limits/answer_limits.csv, in the table file format, outside the
folder the engine's loader reads) and the form's field lists. It never
reads the engine, its loader or a rule table; the drift checks
(apps/planner/driftcheck.py) are what keep the copy and the engine's
tables in step. It returns the answers it finds do not fit, each entry
holding only an answer code and numbers or a band key from the copy,
never a value the farmer typed.

FR-009's clauses (a) to (d) and the band part of (e): (a) a length or
width outside its range (the range already has the smallest house taken
into account), (b) layers not whole or outside the range, (c) a length,
width or layers value that is empty or cannot be read as a number, (d)
only when the length and width fit: land whose longer and shorter sides
are below the copy's smallest land for the ground answer, (e) an offered
budget band before the copy's lowest band. The off-list budget check is
not here (ADR-016 (4), (7)(ii)).
"""
from decimal import Decimal, InvalidOperation
from pathlib import Path

from apps.planner import fields, tables

COPY_FILE = Path(__file__).resolve().parent / "answer_limits" / "answer_limits.csv"
METRES_PER_FOOT = Decimal("0.3048")

# The answers a refusal names, in the fixed line order after the heading
# line and the budget-choice line (ADR-016 (6)).
LENGTH = "length"
WIDTH = "width"
LAND = "land"
BUDGET_BAND = "budget_band"
LAYERS = "layers"
ORDER = (LENGTH, WIDTH, LAND, BUDGET_BAND, LAYERS)

# The engine tables the copy records (ADR-016 (3)); the copy's own
# "checked_against" and "unaffected" rows name them.
ENGINE_TABLES = ("house_ranges", "sketch_sizes", "placement", "house")


class Limits:
    """The copy, read: ranges in metres, the smallest land per ground, the
    lowest offered band, the engine tables it names and its own version
    and fingerprint."""

    def __init__(self, table):
        self.name = table.name
        self.version = table.version
        self.checked = table.checked
        self.fingerprint = table.fingerprint
        rows = table.rows
        self.length = self._range(rows, "length")
        self.width = self._range(rows, "width")
        self.layers = self._range(rows, "layers")
        self.land = {
            row["key"]: (Decimal(row["first"]), Decimal(row["second"]))
            for row in rows if row["kind"] == "land"
        }
        self.lowest_band = next(row["first"] for row in rows if row["kind"] == "lowest_band")
        self.checked_against = {
            row["key"]: (row["first"], row["second"])
            for row in rows if row["kind"] == "checked_against"
        }
        self.unaffected = {
            (row["key"], row["first"], row["second"])
            for row in rows if row["kind"] == "unaffected"
        }
        self.signoff = {row["key"]: row["first"] for row in rows if row["kind"] == "signoff"}

    @staticmethod
    def _range(rows, kind):
        row = next(row for row in rows if row["kind"] == kind)
        return Decimal(row["first"]), Decimal(row["second"])


_CACHE = {}
# Test-only: replace the copy's file content (or None to clear), as
# tables.set_override does for an engine table. Nothing in the product
# calls this.
_OVERRIDE = {}


def set_copy_override(raw):
    if raw is None:
        _OVERRIDE.pop("copy", None)
    else:
        _OVERRIDE["copy"] = raw if isinstance(raw, bytes) else raw.encode("utf-8")


def load_copy():
    """The answer-limits copy (parsed fresh when a test overrides it)."""
    if "copy" in _OVERRIDE:
        return Limits(tables.parse(_OVERRIDE["copy"]))
    if "file" not in _CACHE:
        _CACHE["file"] = Limits(tables.parse(COPY_FILE.read_bytes()))
    return _CACHE["file"]


# ------------------------------------------------------------ the numbers

def read_number(value):
    """A finite decimal, or None (empty, text, NaN, Infinity)."""
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        return None
    return number if number.is_finite() else None


def to_metres(number, unit):
    return number * METRES_PER_FOOT if unit == "feet" else number


def _fits(number, limits):
    return number is not None and limits[0] <= number <= limits[1]


# ------------------------------------------------------------ the entries

def refused(values, limits=None):
    """The answers the copy says do not fit these values, in the fixed
    line order, as a list of dicts holding only an answer code (and, for
    the band, the copy's lowest band key). The numbers shown are read
    from the copy by the composing step, never from `values`."""
    limits = limits or load_copy()
    unit = values.get(fields.UNIT)
    length = read_number(values.get(fields.LENGTH))
    width = read_number(values.get(fields.WIDTH))
    layers = read_number(values.get(fields.LAYERS))
    length_m = None if length is None else to_metres(length, unit)
    width_m = None if width is None else to_metres(width, unit)
    found = []
    length_fits = _fits(length_m, limits.length)
    width_fits = _fits(width_m, limits.width)
    if not length_fits:
        found.append({"answer": LENGTH})
    if not width_fits:
        found.append({"answer": WIDTH})
    if length_fits and width_fits:
        smallest = limits.land.get(values.get(fields.GROUND))
        if smallest is not None:
            longer, shorter = max(length_m, width_m), min(length_m, width_m)
            if longer < smallest[0] or shorter < smallest[1]:
                found.append({"answer": LAND})
    band = values.get(fields.BUDGET_BAND)
    if band in fields.OFFERED_BUDGET_BANDS and (
            fields.OFFERED_BUDGET_BANDS.index(band)
            < _band_position(limits.lowest_band)):
        found.append({"answer": BUDGET_BAND})
    if layers is None or layers != layers.to_integral_value() or not _fits(layers, limits.layers):
        found.append({"answer": LAYERS})
    return found


def _band_position(band):
    """The copy's lowest band as a position in the offered list; a key the
    form does not offer sorts after every offered band, so every offered
    band is then before it (the drift checks fail such a copy)."""
    if band in fields.OFFERED_BUDGET_BANDS:
        return fields.OFFERED_BUDGET_BANDS.index(band)
    return len(fields.OFFERED_BUDGET_BANDS)
