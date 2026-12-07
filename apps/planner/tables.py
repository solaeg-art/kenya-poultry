"""The tiny reader for the made-up ranges table (AC3).

TASK-006's versioned, fingerprinted loader and the rule engine replace
this reader without changing the form or the file (Decisions log, thin
pieces). The table is comma-separated, marked unchecked, and the reader
exposes its version, checked flag, the fingerprint of the raw file and
the smallest/largest values validation needs.
"""
import csv
import hashlib
from decimal import Decimal
from pathlib import Path

FILE = Path(__file__).resolve().parent / "ranges" / "houses.csv"


class Ranges:
    """One loaded made-up table: its version, checked flag, fingerprint
    and the rows validation reads."""

    def __init__(self, version, checked, fingerprint, rows):
        self.version = version
        self.checked = checked
        self.fingerprint = fingerprint
        self.rows = rows

    def __getitem__(self, kind):
        return self.rows[kind]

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


def _parse():
    raw = FILE.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    lines = [
        line for line in raw.decode("utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    reader = csv.reader(lines)
    meta = next(reader)
    assert meta == ["table", "version", "checked"], meta
    table_name, version, checked = next(reader)
    kinds = next(reader)
    assert kinds == ["kind", "unit", "smallest", "largest"], kinds
    rows = {}
    for row in reader:
        rows[row[0]] = (
            (Decimal(row[2]), Decimal(row[3])) if row[2] and row[3]
            else (Decimal(row[2]), None)
        )
    return Ranges(
        version=version, checked=checked.lower() == "yes",
        fingerprint=fingerprint, rows=rows,
    )


_LOADED = None


def load():
    """Load the ranges table; the file is read and hashed once per
    process (the file changes only with a release, and TASK-006's
    loader replaces this module)."""
    global _LOADED
    if _LOADED is None:
        _LOADED = _parse()
    return _LOADED
