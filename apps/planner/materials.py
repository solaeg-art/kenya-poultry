"""The materials list of step 2 (TASK-027, FR-005 (a), ADR-003 (9), ADR-024
(1a)): quantities only, no prices, from one made-up, unchecked table of its
own (made_up_materials_tables/). It sits in its own folder because the
tests of the fit tables and of the money tables list their folders exactly.

The table holds five values (the area one roof sheet covers, the length of
one ridge cap, the face of one dwarf-wall block, the wall area one bag of
cement lays, and the spacing of the timber posts). The rules below turn a
house's length and width (the engine's) and its stored part sizes (the
seven sizes of ADR-024 (1a), read through the engine's stored outputs) into
whole pieces, house by house, and add the houses of a type:

  roof sheets   = ceil(L x (W + 2 x (ridge - eave)) / sheet cover)
  ridge caps    = ceil(L / ridge cap length)
  wire mesh m2  = ceil(2 x (L + W) x (eave - dwarf wall) - door width x (door height - dwarf wall))
  dwarf blocks  = ceil((2 x (L + W) - door width) x dwarf wall / block face)
  cement bags   = ceil((2 x (L + W) - door width) x dwarf wall / wall area per bag)
  timber posts  = ceil(2 x (L + W) / post spacing)

An item whose rule reads a part recorded "no source" has no figure: the
page shows the no-figure line and no number. Sums are exact (fractions).
"""
import csv
import hashlib
from fractions import Fraction
from math import ceil
from pathlib import Path

from .fit_tables import NO_SOURCE, TableRefused
from .tables import parse

TABLE_DIR = Path(__file__).resolve().parent / "made_up_materials_tables"
NAME = "materials"
VALUES = ("sheet_cover_m2", "ridge_cap_length_m", "block_face_m2",
          "cement_wall_m2_per_bag", "post_spacing_m")

# item -> the house parts its rule reads (none: the rule reads only the
# house's length and width)
NEEDS = {
    "roof_sheets": ("eave_height_m", "ridge_height_m"),
    "ridge_caps": (),
    "wire_mesh": ("eave_height_m", "dwarfwall_height_m", "door_width_m", "door_height_m"),
    "dwarf_blocks": ("dwarfwall_height_m", "door_width_m"),
    "cement_bags": ("dwarfwall_height_m", "door_width_m"),
    "timber_posts": (),
}
ITEMS = tuple(NEEDS)


def _records(path):
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


def problems(directory=None):
    """Everything that makes the materials table unfit to load: the layout,
    one source row per value in order, numbers above zero, a made-up
    approval naming the file's fingerprint, never marked checked. Empty
    means well formed."""
    directory = Path(directory) if directory else TABLE_DIR
    raw = (directory / f"{NAME}.csv").read_bytes()
    table = parse(raw)
    out = []
    if table.name != NAME or table.version != "1":
        out.append(f"names itself {table.name} version {table.version}")
    if table.header != ["value", "amount", "unit"]:
        return out + [f"the columns are {table.header}"]
    names = [row["value"] for row in table.rows]
    if names != list(VALUES):
        out.append(f"the values are {names}")
    sources = _records(directory / f"{NAME}.sources.csv")
    if [s["value_id"] for s in sources] != names:
        out.append("source rows are not one per value in order")
    for row in table.rows:
        try:
            if Fraction(row["amount"]) <= 0:
                out.append(f"{row['value']}: must be above zero")
        except (ValueError, ZeroDivisionError):
            out.append(f"{row['value']}: not a number")
    approvals = _records(directory / f"{NAME}.approval.csv")
    if len(approvals) != 1:
        out.append("needs one approval row")
    else:
        a = approvals[0]
        if a["fingerprint"] != hashlib.sha256(raw).hexdigest():
            out.append("approval does not name the fingerprint")
        if "made up" not in a["status"] or "unchecked" not in a["status"]:
            out.append("approval is not marked made up and unchecked")
    if table.checked:
        out.append("marked checked")
    return out


class MaterialTables:
    """One read of the materials table. A version that is not well formed
    never loads (it is refused, naming the table, its version and the
    reasons), as the other tables are (ADR-003)."""

    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else TABLE_DIR
        reasons = problems(self.directory)
        self.table = parse((self.directory / f"{NAME}.csv").read_bytes())
        if reasons:
            raise TableRefused(
                f"table {NAME} version {self.table.version} refused: " + "; ".join(reasons))
        self.amounts = {row["value"]: Fraction(row["amount"]) for row in self.table.rows}

    def versions(self):
        return [{"table": NAME, "version": self.table.version,
                 "fingerprint": self.table.fingerprint, "checked": self.table.checked}]


def _part(parts, item):
    value = parts[item]
    return None if value == NO_SOURCE else Fraction(str(value))


def house_quantities(length, width, parts, tables):
    """The six quantities of one house: whole pieces, or None where the rule
    reads a part recorded "no source"."""
    v = tables.amounts
    length, width = Fraction(str(length)), Fraction(str(width))
    around = 2 * (length + width)
    p = {item: _part(parts, item) for item in parts}
    out = dict.fromkeys(ITEMS)
    if p["eave_height_m"] is not None and p["ridge_height_m"] is not None:
        out["roof_sheets"] = ceil(
            length * (width + 2 * (p["ridge_height_m"] - p["eave_height_m"])) / v["sheet_cover_m2"])
    out["ridge_caps"] = ceil(length / v["ridge_cap_length_m"])
    out["timber_posts"] = ceil(around / v["post_spacing_m"])
    if all(p[i] is not None for i in NEEDS["wire_mesh"]):
        out["wire_mesh"] = ceil(
            around * (p["eave_height_m"] - p["dwarfwall_height_m"])
            - p["door_width_m"] * (p["door_height_m"] - p["dwarfwall_height_m"]))
    if all(p[i] is not None for i in NEEDS["dwarf_blocks"]):
        wall = (around - p["door_width_m"]) * p["dwarfwall_height_m"]
        out["dwarf_blocks"] = ceil(wall / v["block_face_m2"])
        out["cement_bags"] = ceil(wall / v["cement_wall_m2_per_bag"])
    return out


def quantities(result, tables):
    """The materials list of one engine result: for each bird type, each
    item's quantity (the houses of the type added up, house by house), or
    None when any house of the type needs a part recorded "no source"."""
    types = []
    for kind, laid in result["types"].items():
        sums = dict.fromkeys(ITEMS, 0)
        for house in laid["houses"]:
            each = house_quantities(house["length_m"], house["width_m"],
                                    laid["house_parts"], tables)
            for item in ITEMS:
                sums[item] = None if sums[item] is None or each[item] is None \
                    else sums[item] + each[item]
        types.append({"type": kind, "items": [{"key": item, "quantity": sums[item]}
                                              for item in ITEMS]})
    return {"types": types, "versions": tables.versions()}
