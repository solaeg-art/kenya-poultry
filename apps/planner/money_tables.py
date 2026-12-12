"""The made-up money tables for the money count (ADR-003, ADR-017, TASK-018).

A money table set is one folder holding three tables, each a comma-separated
file that names itself and its version, with a source record (one row per
value) and an approval record naming the sha256 of the file's bytes. All
values are made up and unchecked (CON-004). The committed set is in
made_up_money_tables/; it sits beside, not inside, TASK-017's made_up_tables/
because TASK-017's own tests list that folder's files exactly.

Each row is one value with low, typical and high ends. The three cases
(ADR-017 (1)) read the ends so: the bad case takes high costs, low prices
and poor results; the good case the opposite; the typical case the typical
end. BAD_END says, per kind of value, which end the bad case takes.

A value with no source is written "no source" in all three ends and in its
source row; it is never read as a number (ADR-003 (3), FR-020).
"""
import csv
import hashlib
from fractions import Fraction
from pathlib import Path

from .tables import parse

TABLE_DIR = Path(__file__).resolve().parent / "made_up_money_tables"
TABLES = ("money_setup", "money_prices", "money_performance")
KEY = ("item", "type", "detail")
ENDS = ("low", "typical", "high")
NO_SOURCE = "no source"
CASES = ("bad", "typical", "good")

# Which end the bad case takes for each kind of value: costs, deaths and
# times that make money slower take the high end; prices, egg numbers and
# the spent age (an earlier sale) take the low end.
BAD_END = {
    "house_cost_m2": "high", "place_cost_m2": "high", "equipment_bird": "high",
    "chick_price": "high", "young_bird_price": "high", "ready_bird_price": "high",
    "egg_price": "low", "spent_hen_price": "low", "market_bird_price": "low",
    "feed_bag_price": "high", "feed_bag_kg": "high", "feed_kg_month": "high",
    "labour_month": "high", "health_month": "high", "power_water_month": "high",
    "shared_run_month": "high",
    "eggs_month": "low",
    "first_egg_weeks": "high", "arrival_weeks": "high", "ready_lag_weeks": "high",
    "spent_weeks": "low", "empty_days": "high", "market_weeks": "high", "batches_year": "low",
    "rearing_death_pct": "high", "laying_death_pct": "high", "batch_death_pct": "high",
}
# The kinds of value a figure can depend on (used for dates and no-source).
SETUP = ("house_cost_m2", "place_cost_m2", "equipment_bird")
BUY = ("chick_price", "young_bird_price", "ready_bird_price")
INCOME = ("egg_price", "eggs_month", "spent_hen_price", "market_bird_price")
RUN = ("feed_bag_price", "feed_bag_kg", "feed_kg_month", "labour_month", "health_month",
       "power_water_month", "shared_run_month")
TIME = ("first_egg_weeks", "arrival_weeks", "ready_lag_weeks", "spent_weeks", "empty_days",
        "market_weeks", "batches_year")
# kinds of value that must be above zero (a time, a size or a count a division uses)
POSITIVE = ("first_egg_weeks", "spent_weeks", "market_weeks", "batches_year", "feed_bag_kg")
DEATHS = ("rearing_death_pct", "laying_death_pct", "batch_death_pct")


def value_id(item, kind, detail):
    return f"{item}|{kind}|{detail}"


def end_for(item, case):
    """The end of a value the case reads (ADR-017 (1))."""
    if case == "typical":
        return "typical"
    bad = BAD_END[item]
    good = "low" if bad == "high" else "high"
    return bad if case == "bad" else good


def _records(path):
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


class MoneyTables:
    """One read of a money table set. `reads` records every value id read,
    by (type, item), so a figure can name the values it used."""

    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else TABLE_DIR
        self.tables = {}
        self._rows = {}
        self.sources = {}
        for name in TABLES:
            table = parse((self.directory / f"{name}.csv").read_bytes())
            self.tables[name] = table
            for row in table.rows:
                key = tuple(row[k] for k in KEY)
                if key in self._rows:
                    raise ValueError(f"{name}: duplicate value {key}")
                self._rows[key] = row
            for src in _records(self.directory / f"{name}.sources.csv"):
                self.sources[src["value_id"]] = src

    def versions(self):
        return [{"table": n, "version": t.version, "fingerprint": t.fingerprint,
                 "checked": t.checked} for n, t in self.tables.items()]

    def kinds(self):
        """The bird types the set holds any value for, in plan order."""
        held = {k[1] for k in self._rows}
        return [k for k in ("layers", "broilers", "kienyeji") if k in held]

    def has(self, item, kind, detail="-"):
        return (item, kind, detail) in self._rows

    def raw(self, item, kind, detail, case):
        """The case's end as written. KeyError: a gap, never a guess."""
        row = self._rows[(item, kind, detail)]  # KeyError on a gap
        return row[end_for(item, case)]

    def no_source(self, item, kind, detail="-"):
        return self.sources[value_id(item, kind, detail)]["source"] == NO_SOURCE

    def month_checked(self, vid):
        return self.sources[vid]["month_checked"]

    def confidence(self, vid):
        src = self.sources[vid]
        return "low" if src["borrowed"] == "yes" else src["confidence"]

    def borrowed(self, vid):
        return self.sources[vid]["borrowed"] == "yes"

    def value_ids(self):
        return [value_id(*k) for k in self._rows]


def problems(directory=None):
    """Everything wrong with a table set as a version (ADR-003 (1) to (3)):
    the layout, one source row per value in order, ends in order, a
    made-up approval naming the file's fingerprint, borrowed values marked
    low, a feed price with its bag size. An empty list means well formed."""
    directory = Path(directory) if directory else TABLE_DIR
    out = []
    for name in TABLES:
        path = directory / f"{name}.csv"
        raw = path.read_bytes()
        table = parse(raw)
        if table.name != name or table.version != "1":
            out.append(f"{name}: names itself {table.name} version {table.version}")
        if table.header != list(KEY) + list(ENDS) + ["use"]:
            out.append(f"{name}: header {table.header}")
            continue
        ids = [value_id(*(r[k] for k in KEY)) for r in table.rows]
        if len(set(ids)) != len(ids):
            out.append(f"{name}: a value is listed twice")
        sources = _records(directory / f"{name}.sources.csv")
        if [s["value_id"] for s in sources] != ids:
            out.append(f"{name}: source rows are not one per value in order")
        by_id = {s["value_id"]: s for s in sources}
        for row, vid in zip(table.rows, ids):
            ends = [row[e] for e in ENDS]
            src = by_id.get(vid)
            if row["item"] not in BAD_END:
                out.append(f"{vid}: unknown kind of value")
            if src is None:
                continue
            if ends == [NO_SOURCE] * 3:
                if src["source"] != NO_SOURCE:
                    out.append(f"{vid}: no number but a source is named")
                continue
            if src["source"] == NO_SOURCE:
                out.append(f"{vid}: a number but the source says no source")
            try:
                low, typical, high = (Fraction(e) for e in ends)
            except ValueError:
                out.append(f"{vid}: ends are not numbers")
                continue
            if not low <= typical <= high:
                out.append(f"{vid}: ends out of order")
            if low < 0:
                out.append(f"{vid}: a negative value")
            if row["item"] in POSITIVE and low <= 0:
                out.append(f"{vid}: must be above zero")
            if src["borrowed"] == "yes" and src["confidence"] != "low":
                out.append(f"{vid}: borrowed but not marked low")
            if row["item"] == "feed_bag_price" and not src.get("bag_kg"):
                out.append(f"{vid}: a feed price without its bag size")
        approvals = _records(directory / f"{name}.approval.csv")
        if len(approvals) != 1:
            out.append(f"{name}: needs one approval row")
        else:
            a = approvals[0]
            if a["fingerprint"] != hashlib.sha256(raw).hexdigest():
                out.append(f"{name}: approval does not name the fingerprint")
            if "made up" not in a["status"] or "unchecked" not in a["status"]:
                out.append(f"{name}: approval is not marked made up and unchecked")
        if table.checked:
            out.append(f"{name}: marked checked")
    return out
