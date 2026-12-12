"""The new made-up tables for the sizing and fit engine (ADR-003, ADR-024).

Every table is a comma-separated file in made_up_tables/ that names itself
and its version. Each row is one value with low, typical and high ends and
a `use` column naming the end the engine reads (the safer one, Q-151). Each
table has a source record (one row per value) and an approval record naming
the table's fingerprint (the sha256 of the file's bytes); all are made up
and unchecked (CON-004). This loader sits beside the old tables.py and
shares nothing with it except the plain file parser.
"""
import csv
from fractions import Fraction
from pathlib import Path

from .tables import parse

TABLE_DIR = Path(__file__).resolve().parent / "made_up_tables"
ENDS = ("low", "typical", "high")


def table_names():
    """Every table name, from the file names, sorted."""
    return sorted(
        p.name[: -len(".csv")] for p in TABLE_DIR.glob("*.csv")
        if p.name.count(".") == 1
    )


def _records(path):
    lines = [
        line for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    return list(csv.DictReader(lines))


def source_rows(name):
    return _records(TABLE_DIR / f"{name}.sources.csv")


def approval_rows(name):
    return _records(TABLE_DIR / f"{name}.approval.csv")


class TableSet:
    """One read of the tables. It records each table it is asked a value
    from, so an output can name exactly the versions and fingerprints it
    used (ADR-003 (6), AC4)."""

    def __init__(self):
        self._tables = {}
        self._used = []
        self._rows = {}

    def _table(self, name):
        if name not in self._tables:
            self._tables[name] = parse((TABLE_DIR / f"{name}.csv").read_bytes())
            keys = [h for h in self._tables[name].header if h not in ENDS + ("use",)]
            self._rows[name] = {
                tuple(row[k] for k in keys): row for row in self._tables[name].rows
            }
        if name not in self._used:
            self._used.append(name)
        return self._tables[name]

    def text(self, name, *key):
        """The value the row's `use` column names, as written."""
        self._table(name)
        row = self._rows[name][tuple(key)]  # KeyError: a gap, never a guess
        return row[row["use"]]

    def number(self, name, *key):
        """The same value as an exact fraction."""
        return Fraction(self.text(name, *key))

    def has(self, name, *key):
        self._table(name)
        return tuple(key) in self._rows[name]

    def keys(self, name):
        self._table(name)
        return list(self._rows[name])

    def versions(self):
        """Each table read so far: name, version, fingerprint, checked."""
        return [
            {"table": n, "version": self._tables[n].version,
             "fingerprint": self._tables[n].fingerprint,
             "checked": self._tables[n].checked}
            for n in self._used
        ]
