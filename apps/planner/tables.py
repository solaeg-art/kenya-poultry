"""The planner's made-up rule tables: the shared file parser (ADR-003).

One comma-separated table per kind of number. A table names itself, its
version and its checked flag in the file, and the parser records the
fingerprint of the raw file bytes. Step 1's own tables (fit_tables.py) and
the money tables (money_tables.py) both read their files through `parse`.
TASK-023 removed the old layers-only loader and its tables.
"""
import csv
import hashlib


class Table:
    """One loaded made-up table: its name, version, checked flag, the
    fingerprint of the raw file, the column headers and the rows (string
    values; the readers convert what they need)."""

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
