"""The comparison of the three ways of getting houses (TASK-028, FR-021,
ADR-017 (15)): rent a ready-built house, lease land and build, build on
your own land.

The three ways are worked from the one money count (money_count.py), never
from a second count. The build-on-your-own-land way is the count's own
setup, running cost and profit, unchanged. The lease way is the same plus a
monthly land lease; the rent way has the equipment only as its setup (no
house or places to build) plus a monthly rent. The rent and lease values
come from one made-up, unchecked table of their own (made_up_comparison_
tables/), loaded and refused as the other tables are (ADR-003); it sits in
its own folder because the tests of the fit tables and of the money tables
list their folders exactly.

The rules (each value is read by the case rule: the bad case the high end,
the typical case the typical end, the good case the low end):

  rent a month  = sum over the plan's types of (house floor of the type x
                  rent per square metre of that type)
  lease a month = (floor of all the houses + the places' area) x lease per
                  square metre
  running cost  = the count's running cost per month + the rent or lease
  profit        = the count's profit per month - the rent or lease
                  (income less running costs and the rent or lease; the
                  setup cost is not taken away)
  setup         = build: the count's setup; lease: the same; rent: the
                  count's equipment only

Each way has its own running total series (the count's total less the rent
or lease for each month so far) and its own 36-month test of when the setup
comes back, counted month by month from the arrival of the first birds, as
the payback line is. A case whose profit is below zero gets the loss line;
a case not below zero whose setup is not back to stay within 36 months gets
the setup-loss line (the strong line when the good case of the way never
gets it back). A value with no source gives the no-figure line for that
figure, its running cost and its profit, and no number for any of them.
Money is rounded as the count rounds it (nearest KES 100, half up). A way's
month is the oldest month among the values it uses.
"""
import csv
import hashlib
from fractions import Fraction
from pathlib import Path

from . import money_count as mc
from . import money_lines as lines
from .fit_tables import TableRefused
from .tables import parse

TABLE_DIR = Path(__file__).resolve().parent / "made_up_comparison_tables"
NAME = "comparison"
NO_SOURCE = "no source"
KEY = ("item", "type", "detail")
ENDS = ("low", "typical", "high")
RENT, LEASE = "rent_m2", "lease_m2"
# The cases read the high end for a cost (the bad case), the low end for the good case.
# The `use` column names the safer end, as in the other tables: for a cost, the high end
# (the bad case reads it; the good case reads the low end, the typical case the typical end).
USE_END = "high"
END_OF_CASE = {"bad": "high", "typical": "typical", "good": "low"}
CASES = mc.CASES
TYPES = ("layers", "broilers", "kienyeji")
EXPECTED_IDS = [f"{RENT}|{kind}|-" for kind in TYPES] + [f"{LEASE}|all|-"]
WAYS = ("rent", "lease", "build")
UNSOURCED = "unsourced"


def _records(path):
    rows = [line for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    return list(csv.DictReader(rows))


def _value_id(row):
    return "|".join(row[k] for k in KEY)


def problems(directory=None):
    """Everything that makes the comparison table unfit to load: the layout,
    one value for each rent (per bird type) and for the lease, one source row
    per value in order, ends in order and not negative, a no-source value in
    all three ends and in its source row, a made-up approval naming the
    file's fingerprint, never marked checked. Empty means well formed."""
    directory = Path(directory) if directory else TABLE_DIR
    raw = (directory / f"{NAME}.csv").read_bytes()
    table = parse(raw)
    out = []
    if table.name != NAME or table.version != "1":
        out.append(f"names itself {table.name} version {table.version}")
    if table.header != list(KEY) + list(ENDS) + ["use"]:
        return out + [f"the columns are {table.header}"]
    ids = [_value_id(row) for row in table.rows]
    for row in table.rows:
        if row["use"] != USE_END:
            out.append(f"{_value_id(row)}: the use column must name the {USE_END} end (the bad case's)")
    if ids != EXPECTED_IDS:
        out.append(f"the values are {ids}")
    sources = _records(directory / f"{NAME}.sources.csv")
    if [s["value_id"] for s in sources] != ids:
        out.append("source rows are not one per value in order")
    by_id = {s["value_id"]: s for s in sources}
    for row, vid in zip(table.rows, ids):
        ends = [row[e] for e in ENDS]
        src = by_id.get(vid)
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


class ComparisonTables:
    """One read of the comparison table. A version that is not well formed
    never loads (it is refused, naming the table, its version and the
    reasons), as the other tables are (ADR-003)."""

    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else TABLE_DIR
        reasons = problems(self.directory)
        self.table = parse((self.directory / f"{NAME}.csv").read_bytes())
        if reasons:
            raise TableRefused(
                f"table {NAME} version {self.table.version} refused: " + "; ".join(reasons))
        self._rows = {_value_id(row): row for row in self.table.rows}
        self._sources = {s["value_id"]: s
                         for s in _records(self.directory / f"{NAME}.sources.csv")}

    def raw(self, item, kind, case):
        return self._rows[f"{item}|{kind}|-"][END_OF_CASE[case]]

    def no_source(self, item, kind):
        return self._sources[f"{item}|{kind}|-"]["source"] == NO_SOURCE

    def month_checked(self, item, kind):
        return self._sources[f"{item}|{kind}|-"]["month_checked"]

    def versions(self):
        return [{"table": NAME, "version": self.table.version,
                 "fingerprint": self.table.fingerprint, "checked": self.table.checked}]


def _plain(area):
    """A square-metre area as a display string (exact)."""
    return str(area.numerator) if area.denominator == 1 else f"{area.numerator}/{area.denominator}"


def _oldest(*months):
    held = [m for m in months if m]
    return min(held) if held else None


def _fig(exact, month):
    """A way's figure as it is stored: each case rounded as the count rounds
    money, or None (the no-figure line) with the month it was last checked."""
    return {"values": None if exact is None else {c: lines.half_up_100(exact[c]) for c in CASES},
            "month": month}


def _way(mp, key, setup_name, setup, monthly=None, item_month=None):
    """One way's figures from the count. `monthly` is None for the way with
    no rent or lease, UNSOURCED for a rent or lease with no source, else the
    exact monthly amount of each case."""
    figures = mp.figures
    setup_f, run_f, profit_f = figures[setup_name], figures["running:total"], figures["profit:total"]
    unsourced = monthly is UNSOURCED
    extra = monthly if monthly is not None and not unsourced else dict.fromkeys(CASES, Fraction(0))
    run_missing = run_f.no_figure or unsourced
    profit_missing = profit_f.no_figure or unsourced
    running = {c: mp.cases[c].cycle["total"]["cost"] + extra[c] for c in CASES}
    profit = {c: mp.cases[c].cycle["total"]["profit"] - extra[c] for c in CASES}

    way = {"key": key,
           "setup": _fig(None if setup_f.no_figure else setup, setup_f.oldest_month),
           "item": None if monthly is None else _fig(None if unsourced else monthly, item_month),
           "running": _fig(None if run_missing else running, _oldest(run_f.oldest_month, item_month)),
           "profit": _fig(None if profit_missing else profit,
                          _oldest(profit_f.oldest_month, item_month))}
    way["lines"] = dict.fromkeys(CASES)
    if profit_missing or setup_f.no_figure:
        return way
    paybacks = {}
    for c in CASES:
        cr = mp.cases[c]
        totals = [row["total"] - extra[c] * m for m, row in enumerate(cr.whole, 1)]
        paybacks[c] = mc.reach_and_payback(totals, setup[c])[1]
    for c in CASES:
        if profit[c] < 0:
            way["lines"][c] = lines.profit_loss_line(profit[c])
        elif paybacks[c] is None:
            way["lines"][c] = (lines.SETUP_LOSS_STRONG if paybacks["good"] is None
                               else lines.SETUP_LOSS)
    return way


def _monthly(tables, mp, item, areas):
    """The monthly rent or lease of each case (exact), or UNSOURCED when any
    value it needs has no source. `areas` maps the table's type to the
    square metres it applies to."""
    if any(tables.no_source(item, kind) for kind in areas):
        return UNSOURCED, None
    month = _oldest(*(tables.month_checked(item, kind) for kind in areas))
    return {c: sum((area * Fraction(tables.raw(item, kind, c)) for kind, area in areas.items()),
                   Fraction(0)) for c in CASES}, month


def build(mp, tables=None):
    """The three ways of one money count, JSON-safe: ints, strings and None.
    Order: rent, lease, build."""
    tables = tables or ComparisonTables()
    types = mp.input.types
    floors = {kind: types[kind].floor_area_m2 for kind in mp.kinds}
    rent, rent_month = _monthly(tables, mp, RENT, floors)
    floors_total = sum(floors.values(), Fraction(0))
    land = floors_total + mp.input.places_area_m2
    lease, lease_month = _monthly(tables, mp, LEASE, {"all": land})
    ways = [
        _way(mp, "rent", "setup:equipment", {c: mp.cases[c].setup["equipment"] for c in CASES},
             rent, rent_month),
        _way(mp, "lease", "setup:total", {c: mp.cases[c].setup["total"] for c in CASES},
             lease, lease_month),
        _way(mp, "build", "setup:total", {c: mp.cases[c].setup["total"] for c in CASES}),
    ]
    # the month the profit label names: the count's own start (the month from which
    # every type sells), never a value of this module
    return {"ways": ways, "mix": len(mp.kinds) > 1, "start_month": mp.labels["total_start_month"],
            "areas": {"houses_m2": _plain(floors_total), "places_m2": _plain(mp.input.places_area_m2)},
            "versions": tables.versions()}
