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

# The house-parts table (ADR-003 (9), TASK-033): the seven overall part sizes
# of one standard house design per bird type and house width, and nothing else.
HOUSE_PARTS = "house_parts"
NO_SOURCE = "no source"
PART_ITEMS = ("eave_height_m", "ridge_height_m", "dwarfwall_height_m", "door_width_m",
              "door_height_m", "footbath_length_m", "footbath_width_m")
# The four heights, lowest first: dwarf wall < door top < eave < ridge.
HEIGHT_ORDER = ("dwarfwall_height_m", "door_height_m", "eave_height_m", "ridge_height_m")
HEIGHT_NAME = {"dwarfwall_height_m": "dwarf wall", "door_height_m": "door top",
               "eave_height_m": "eave", "ridge_height_m": "ridge"}


class TableRefused(ValueError):
    """A table version that must not load: names the table, its version and
    the reasons (ADR-003 (9), ADR-011 (3a))."""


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


def records(path):
    """The rows of a record file beside a table file (TASK-065)."""
    return _records(path)


def source_rows(name):
    return _records(TABLE_DIR / f"{name}.sources.csv")


def approval_rows(name):
    return _records(TABLE_DIR / f"{name}.approval.csv")


def _number(text):
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def _plain(value):
    """A fraction as the plain decimal a reader of the table expects."""
    return f"{float(value):g}"


def placeholders(width, stored):
    """ADR-011 (3a): (drawn, reasons). `drawn` holds every height's stored
    value or placeholder; `reasons` says, if any, that a height recorded "no
    source" (None in `stored`, which maps each height item to its stored
    number or None) has no room for its drawn placeholder. The heights are worked in
    the order eave, ridge, door top, dwarf wall; a placeholder's bounds are
    the highest drawn value below it and the lowest above it in the order
    dwarf wall < door top < eave < ridge, less and plus the margin m = 5
    percent of the width. Only the bounds matter here: the placeholder is
    the default moved into [L + m, U - m], which is empty when U - L < 2m."""
    margin = width * Fraction(5, 100)
    drawn = {k: v for k, v in stored.items() if v is not None}
    rank = {k: i for i, k in enumerate(HEIGHT_ORDER)}
    for item in ("eave_height_m", "ridge_height_m", "door_height_m", "dwarfwall_height_m"):
        if stored[item] is not None:
            continue
        eave = drawn.get("eave_height_m", width / 2)
        default = {
            "eave_height_m": width / 2,
            "ridge_height_m": max(width * Fraction(3, 4), eave + width / 4),
            "door_height_m": min(width * Fraction(4, 10), Fraction(9, 10) * eave),
            "dwarfwall_height_m": min(width * Fraction(15, 100), eave / 2),
        }[item]
        below = [v for k, v in drawn.items() if rank[k] < rank[item]]
        above = [v for k, v in drawn.items() if rank[k] > rank[item]]
        lower = max(below) + margin if below else None
        upper = min(above) - margin if above else None
        if lower is not None and upper is not None and lower > upper:
            return drawn, [f"the {HEIGHT_NAME[item]} has no room for its placeholder: "
                    f"{_plain(upper - lower + 2 * margin)} m between its neighbours is less "
                    f"than twice the margin ({_plain(2 * margin)} m)"]
        value = default
        if lower is not None and value < lower:
            value = lower
        if upper is not None and value > upper:
            value = upper
        drawn[item] = value
    return drawn, []


def house_parts_problems(directory=None):
    """Everything that makes the house-parts version in `directory` (default
    the committed tables) unfit to load: a part item outside the seven, a
    missing row for any width the house table gives, ends that are not
    numbers or "no source", stored heights not strictly in the order dwarf
    wall < door top < eave < ridge at the end each row's `use` names, and a
    "no source" height with no room for its placeholder. An empty list means
    the version may load."""
    directory = Path(directory) if directory else TABLE_DIR
    parts = parse((directory / f"{HOUSE_PARTS}.csv").read_bytes())
    houses = parse((directory / "house_sizes.csv").read_bytes())
    out = []
    if parts.name != HOUSE_PARTS:
        out.append(f"the file names itself {parts.name}")
    if parts.header != ["type", "width_m", "item", *ENDS, "use"]:
        return out + [f"the columns are {parts.header}"]
    held = {}
    for row in parts.rows:
        where = f"{row['type']} width {row['width_m']} m {row['item']}"
        if row["item"] not in PART_ITEMS:
            out.append(f"{where}: an item outside the seven part sizes")
            continue
        key = (row["type"], row["width_m"], row["item"])
        if key in held:
            out.append(f"{where}: listed twice")
        held[key] = row
        if row["use"] not in ENDS:
            out.append(f"{where}: the use column names no end")
            continue
        ends = [row[e] for e in ENDS]
        if ends == [NO_SOURCE] * 3:
            continue
        numbers = [_number(e) for e in ends]
        if None in numbers or any(n <= 0 for n in numbers):
            out.append(f"{where}: ends must be numbers above zero or no source in all three")
        elif not numbers[0] <= numbers[1] <= numbers[2]:
            out.append(f"{where}: ends out of order")
    for hrow in houses.rows:
        if hrow["item"] != "width_m":
            continue
        kind, width = hrow["type"], hrow[hrow["use"]]
        missing = [i for i in PART_ITEMS if (kind, width, i) not in held]
        for item in missing:
            out.append(f"{kind} width {width} m: no row for {item}")
        if missing:
            continue
        stored, readable = {}, True
        for item in HEIGHT_ORDER:
            row = held[(kind, width, item)]
            value = row.get(row["use"], "")
            stored[item] = None if value == NO_SOURCE else _number(value)
            readable = readable and (value == NO_SOURCE or stored[item] is not None)
        if not readable:
            continue  # a value that is no number is already named above
        sourced = [(i, stored[i]) for i in HEIGHT_ORDER if stored[i] is not None]
        wrong = [f"{kind} width {width} m: the {HEIGHT_NAME[a]} ({_plain(x)}) is not below the "
                 f"{HEIGHT_NAME[b]} ({_plain(y)})" for (a, x), (b, y) in zip(sourced, sourced[1:]) if not x < y]
        out += wrong
        if not wrong:
            out += [f"{kind} width {width} m: {r}" for r in placeholders(Fraction(width), stored)[1]]
    return out


def check_house_parts(directory=None):
    """Raise TableRefused, naming table, version and reasons, when the
    house-parts version in `directory` is not fit to load."""
    directory = Path(directory) if directory else TABLE_DIR
    reasons = house_parts_problems(directory)
    if reasons:
        version = parse((directory / f"{HOUSE_PARTS}.csv").read_bytes()).version
        raise TableRefused(f"table {HOUSE_PARTS} version {version} refused: " + "; ".join(reasons))


class TableSet:
    """One read of the tables. It records each table it is asked a value
    from, so an output can name exactly the versions and fingerprints it
    used (ADR-003 (6), AC4)."""

    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else TABLE_DIR
        self._tables = {}
        self._used = []
        self._rows = {}

    def _table(self, name):
        if name not in self._tables:
            if name == HOUSE_PARTS:
                check_house_parts(self.directory)  # a refused version never loads
            self._tables[name] = parse((self.directory / f"{name}.csv").read_bytes())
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
