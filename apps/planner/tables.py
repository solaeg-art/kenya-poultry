"""The planner's made-up rule tables: the general loader (ADR-003).

One comma-separated table per kind of number a preliminary plan carries.
The ten tables TASK-006 adds live in apps/planner/rules/; T-016's thin
ranges table keeps its file apps/planner/ranges/houses.csv, is loaded by
the same machinery, and stays the one source of the form's limits
(validate reads it through load()).

Every table names itself, its version and its checked flag in the file,
and the loader records the fingerprint of the raw file bytes. On test
copies every table is marked unchecked and its values are made up
(CON-004); each table's "approximate" label is its wording-list entry
label_<table name>. Tests supply a gapped or toggled table through
set_override; nothing else changes what the loader reads.
"""
import csv
import hashlib
from decimal import Decimal
from pathlib import Path

PLANNER_DIR = Path(__file__).resolve().parent
RULES_DIR = PLANNER_DIR / "rules"
# The T-016 ranges table keeps its file (the form and its tests keep it).
FILE = PLANNER_DIR / "ranges" / "houses.csv"


class Table:
    """One loaded made-up table: its name, version, checked flag, the
    fingerprint of the raw file, the column headers and the rows (string
    values; the engine converts what it needs)."""

    def __init__(self, name, version, checked, fingerprint, header, rows):
        self.name = name
        self.version = version
        self.checked = checked
        self.fingerprint = fingerprint
        self.header = header
        self.rows = rows

    def row(self, key, value):
        """The one row whose `key` column equals value. KeyError means a
        gap: an input combination in range with no row (AC6); an unknown
        key raises too, so a broken header can never match silently."""
        for candidate in self.rows:
            if candidate[key] == value:
                return candidate
        raise KeyError(f"{self.name}: no row for {key}={value}")

    def rows_for(self, key, value):
        """Every row whose `key` column equals value, in file order."""
        return [candidate for candidate in self.rows if candidate[key] == value]


def parse(raw):
    """Parse one table from its raw bytes: meta line, version line,
    header line, then the rows."""
    fingerprint = hashlib.sha256(raw).hexdigest()
    lines = [
        line for line in raw.decode("utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    reader = csv.reader(lines)
    meta = next(reader)
    assert meta == ["table", "version", "checked"], meta
    name, version, checked = next(reader)
    header = next(reader)
    rows = [dict(zip(header, row)) for row in reader]
    return Table(
        name=name, version=version, checked=checked.lower() == "yes",
        fingerprint=fingerprint, header=header, rows=rows,
    )


def _file_table(path):
    return parse(path.read_bytes())


# name -> path, discovered once; the ranges table keeps its T-016 file.
_PATHS = None


def _paths():
    global _PATHS
    if _PATHS is None:
        found = {}
        for path in [FILE, *sorted(RULES_DIR.glob("*.csv"))]:
            found[parse(path.read_bytes()).name] = path
        _PATHS = found
    return _PATHS


def names():
    """Every loaded table's name, in load order."""
    return sorted(_paths())


_CACHE = {}
# Test-only overrides: table name -> raw bytes (a gapped or toggled table
# for AC6/AC5). Overridden tables are parsed fresh on every read, so a
# toggle takes effect at once.
_OVERRIDES = {}


def set_override(name, raw):
    """Test-only: replace one table's file content with raw text (or
    bytes); pass None to clear it. Used by TASK-006's gap and toggle
    tests; nothing in the product calls this."""
    if raw is None:
        _OVERRIDES.pop(name, None)
    else:
        _OVERRIDES[name] = raw if isinstance(raw, bytes) else raw.encode("utf-8")


def load_table(name):
    """One table by name."""
    if name in _OVERRIDES:
        return parse(_OVERRIDES[name])
    if name not in _CACHE:
        _CACHE[name] = _file_table(_paths()[name])
    return _CACHE[name]


class _RangesView:
    """The ranges table exactly as T-016's reader exposed it, now read
    through the general loader, so validation, the engine and the form
    share one source of limits."""

    def __init__(self, table):
        self._table = table
        self.version = table.version
        self.checked = table.checked
        self.fingerprint = table.fingerprint
        self.rows = {
            row["kind"]: (Decimal(row["smallest"]),
                          Decimal(row["largest"]) if row["largest"] else None)
            for row in table.rows
        }

    @property
    def smallest_house(self):
        """(smallest house length, width) in metres."""
        smallest = self.rows["smallest_house"]
        return smallest[0], smallest[1]

    @property
    def lowest_budget_band(self):
        """The lowest budget-band index that fits the smallest house. The
        bands themselves are fields.BUDGET_BANDS, lowest first."""
        return int(self.rows["lowest_budget_band"][0])


def load():
    """The ranges table, as T-016's reader exposed it (the form's limits
    come from here and from nowhere else)."""
    return _RangesView(load_table("house_ranges"))


# ADR-003: each table belongs, by this fixed mapping in code, to the
# LP-P1 list or the LP-P2 list. LP-P1's numbers are checked by a
# livestock officer or vet; LP-P2's by a fundi or quantity surveyor. In
# this slice the budget-to-birds table is the one LP-P2 table (materials
# quantities are SLICE-003 and are not built). The launch-precondition
# startup check (VER-028) reads this mapping; a table not named here
# fails tests/test_planner_rules.py's checker-list test.
LP_P1_TABLES = frozenset({
    "house_ranges", "house", "bird_density", "feed_water", "water_storage",
    "sketch_sizes", "placement", "ventilation", "steps", "brooding",
    "warmth_method",
})
LP_P2_TABLES = frozenset({"budget_birds"})


def checker_list(table_name):
    """The LP-P1 / LP-P2 checker list one table belongs to (KeyError for
    a table the mapping does not name)."""
    if table_name in LP_P1_TABLES:
        return "LP-P1"
    if table_name in LP_P2_TABLES:
        return "LP-P2"
    raise KeyError(table_name)
