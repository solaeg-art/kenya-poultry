"""Writes made-up money table sets for TASK-018 (I-002), in the ADR-003
format the money count reads (apps/planner/money_tables.py).

The committed set apps/planner/made_up_money_tables/ is written by
`write_set(dir, **base_spec())`; a test proves the committed bytes equal
what this writes. Fixture sets (the requirements' worked examples, dated
and no-source variants, the one breaking version) are written into a
temporary folder by the same code, so the build runs the fixtures on
tables in exactly the production format.

A spec gives each value as (good, typical, bad), the three cases of
ADR-017 (1); the writer turns that into low / typical / high ends using
the bad end each kind of value takes (money_tables.BAD_END). All values are
made up (CON-004).
"""
import hashlib
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from apps.planner import fit_engine, fit_tables, money_tables as mt

SOURCE = "made-up-T037"
APPROVER = "made-up approver"
APPROVED_ON = "2026-12-12"
HEADERS = {
    "money_setup": "Money needed to set up: houses, places and equipment, per square metre or per bird.",
    "money_prices": "Prices of birds, eggs, spent hens, market birds and feed (feed with its bag size).",
    "money_performance": "Running costs per bird-month, egg numbers, ages, empty days and deaths.",
}


def fr(x):
    return x if isinstance(x, Fraction) else Fraction(str(x))


def dec(x):
    x = fr(x)
    out = (Decimal(x.numerator) / Decimal(x.denominator)).normalize()
    text = format(out, "f")
    assert Fraction(text) == x, f"{x} has no exact decimal"
    return text


def triple(value):
    """(good, typical, bad); a single value repeats."""
    if isinstance(value, (tuple, list)):
        assert len(value) == 3
        return tuple(fr(v) for v in value)
    return (fr(value),) * 3


def row(item, kind, detail, value):
    """One value: its low, typical and high ends from (good, typical, bad)."""
    good, typical, bad = triple(value)
    if mt.BAD_END[item] == "high":
        low, high = good, bad
    else:
        low, high = bad, good
    assert low <= typical <= high, (item, kind, detail, value)
    return (item, kind, detail, dec(low), dec(typical), dec(high))


def no_source_row(item, kind, detail):
    return (item, kind, detail, mt.NO_SOURCE, mt.NO_SOURCE, mt.NO_SOURCE)


# ---------------------------------------------------------------- spec parts

def split_cost(total):
    """A cost per bird-month split into feed (70 percent), labour, health
    and water and power (the items of ADR-017 (6))."""
    t = triple(total)
    return ([x * Fraction(70, 100) for x in t], [x * Fraction(15, 100) for x in t],
            [x * Fraction(5, 100) for x in t], [x * Fraction(10, 100) for x in t])


def cost_rows(kind, phase, total, kg, bag_kg=50):
    feed, labour, health, power = split_cost(total)
    bag_price = [f * bag_kg / fr(kg) for f in feed]
    prices = [row("feed_bag_price", kind, phase, bag_price), row("feed_bag_kg", kind, phase, bag_kg)]
    perf = [row("feed_kg_month", kind, phase, kg), row("labour_month", kind, phase, labour),
            row("health_month", kind, phase, health), row("power_water_month", kind, phase, power)]
    return prices, perf


def floor_area(kind, birds, start):
    """The engine's house floor for `birds` of one type at a flock start."""
    answers = dict(water_source="piped", power="mains", flock_start=start, warmth="warm",
                   ground="flat_dry", experience="first_time")
    out = fit_engine._layout(fit_tables.TableSet(), {kind: birds}, answers)
    return Fraction(str(out["types"][kind]["floor_area_m2"]))


def setup_rows(kind, totals, birds, area, per_m2):
    """House cost per m2 fixed, equipment per bird solved so each case's
    setup total is exact; places cost nothing (a fixture's setup is a plain
    total). Returns the rows and checks the sum."""
    t = triple(totals)
    equip = [(x - fr(per_m2) * area) / birds for x in t]
    assert all(e >= 0 for e in equip), "house cost too high for the setup"
    return [row("house_cost_m2", kind, "-", per_m2), row("equipment_bird", kind, "-", equip)]


def layer_rows(kind, s):
    """Rows for a layers or kienyeji type from a spec dict (see the fixtures)."""
    rows = {"money_prices": [], "money_performance": [], "money_setup": []}
    p, f = rows["money_prices"], rows["money_performance"]
    p.append(row("chick_price", kind, "-", s["chick"]))
    if "young" in s:
        p.append(row("young_bird_price", kind, "-", s["young"]))
        f.append(row("arrival_weeks", kind, "young_birds", s.get("arrival_young", 8)))
    if "ready" in s:
        p.append(row("ready_bird_price", kind, "-", s["ready"]))
        f.append(row("arrival_weeks", kind, "ready_to_lay", s["arrival_ready"]))
        f.append(row("ready_lag_weeks", kind, "-", s.get("lag", 0)))
    egg_price = triple(s.get("egg_price", 20))
    if "eggs" in s:
        eggs = triple(s["eggs"])
    else:  # from the laying net per hen-month
        lay = triple(s["laying_cost"])
        net = triple(s["laying_net"])
        eggs = tuple((n + c) / e for n, c, e in zip(net, lay, egg_price))
    p.append(row("egg_price", kind, "-", egg_price))
    p.append(row("spent_hen_price", kind, "-", s["spent_price"]))
    f.append(row("eggs_month", kind, "-", eggs))
    for phase, key, kg in (("rearing", "rearing_cost", 4), ("laying", "laying_cost", 5)):
        pr, pf = cost_rows(kind, phase, s[key], s.get(key.split("_")[0] + "_kg", kg))
        p += pr
        f += pf
    f.append(row("first_egg_weeks", kind, "-", s["first_egg"]))
    f.append(row("spent_weeks", kind, "-", s["spent_weeks"]))
    f.append(row("empty_days", kind, "-", s["empty"]))
    f.append(row("rearing_death_pct", kind, "-", s.get("rearing_death", 0)))
    f.append(row("laying_death_pct", kind, "-", s.get("laying_death", 0)))
    return rows


def broiler_rows(s):
    kind = "broilers"
    rows = {"money_prices": [], "money_performance": [], "money_setup": []}
    p, f = rows["money_prices"], rows["money_performance"]
    p.append(row("chick_price", kind, "-", s["chick"]))
    p.append(row("market_bird_price", kind, "-", s["market_price"]))
    for phase, key, kg in (("growing", "growing_cost", 5), ("standing", "standing_cost", 1)):
        pr, pf = cost_rows(kind, phase, s[key], s.get(key.split("_")[0] + "_kg", kg))
        p += pr
        f += pf
    f.append(row("market_weeks", kind, "-", s["market_weeks"]))
    f.append(row("batches_year", kind, "-", s["batches"]))
    f.append(row("batch_death_pct", kind, "-", s.get("batch_deaths", 0)))
    return rows


def setup_for(kind, birds, start, totals, per_m2):
    return {"money_setup": setup_rows(kind, totals, birds, floor_area(kind, birds, start), per_m2)}


def merge(*parts):
    out = {"money_setup": [], "money_prices": [], "money_performance": []}
    for part in parts:
        for name, rows in part.items():
            out[name] += rows
    return out


def dedupe(rows):
    """Drop a value listed twice (two parts that both add the shared rows)."""
    out = {}
    for name, items in rows.items():
        seen, kept = set(), []
        for r in items:
            if r[:3] not in seen:
                seen.add(r[:3])
                kept.append(r)
        out[name] = kept
    return out


def places_free():
    return {"money_setup": [row("place_cost_m2", "all", "-", 0)]}


# ---------------------------------------------------------------- writing

def source_row(table_row, month, borrowed=False, no_source=False, confidence="low"):
    item, kind, detail = table_row[:3]
    vid = mt.value_id(item, kind, detail)
    bag = ""
    if item == "feed_bag_price":
        bag = table_row_bag.get((kind, detail), "")
    return [vid, mt.NO_SOURCE if no_source else SOURCE, "low" if borrowed else confidence,
            "excerpt", "no", month, "yes" if borrowed else "no", bag]


table_row_bag = {}


def write_set(directory, rows, month="2026-12", months=None, no_source=(), borrowed=(),
              version="1"):
    """Write the three tables, their source records and approvals into
    `directory`. `months` maps a value id or an item name to a month
    last checked; `no_source` and `borrowed` hold value ids (or item names
    for borrowed ones, applied to every row with that item and type
    'kienyeji')."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    months = months or {}
    bag_of = {}
    for r in rows["money_prices"]:
        if r[0] == "feed_bag_kg":
            bag_of[(r[1], r[2])] = r[4]
    table_row_bag.clear()
    table_row_bag.update(bag_of)
    for name in mt.TABLES:
        out = [r for r in rows[name]]
        out = [no_source_row(*r[:3]) if mt.value_id(*r[:3]) in no_source else r for r in out]
        lines = [f"# Made-up {name} table (CON-004: made-up values only). UNCHECKED: not for production use.",
                 f"# {HEADERS[name]}",
                 "# One table per kind of number (ADR-003); each row is one value with low, typical and high ends.",
                 f"# The money count reads the end each case needs (money_tables.BAD_END). Source records: {name}.sources.csv; approval: {name}.approval.csv.",
                 "table,version,checked", f"{name},{version},no",
                 "item,type,detail,low,typical,high,use"]
        lines += [",".join(r) + ",typical" for r in out]
        body = ("\n".join(lines) + "\n").encode()
        (directory / f"{name}.csv").write_bytes(body)
        src = ["# Made-up source record for the " + name + " table: one row per value (ADR-003 (2)). Every source is made up.",
               "value_id,source,confidence,page_or_excerpt,seller,month_checked,borrowed,bag_kg"]
        for r in out:
            vid = mt.value_id(*r[:3])
            is_ns = r[3] == mt.NO_SOURCE
            when = months.get(vid, months.get(r[0], month))
            line = source_row(r, when, borrowed=(vid in borrowed), no_source=is_ns)
            src.append(",".join(line))
        (directory / f"{name}.sources.csv").write_text("\n".join(src) + "\n")
        approval = ["# Made-up approval for the " + name + " table (not komy's real approval): it names the table's fingerprint.",
                    "table,version,fingerprint,approved_by,approved_on,status",
                    f"{name},{version},{hashlib.sha256(body).hexdigest()},{APPROVER},{APPROVED_ON},made up and unchecked"]
        (directory / f"{name}.approval.csv").write_text("\n".join(approval) + "\n")
    return directory


# ------------------------------------------------------------ the base set

def base_rows():
    """The committed made-up set (money version 1): all three bird types,
    every flock start, all values made up. Kienyeji borrows the layer
    cycle values, marked borrowed and low (ADR-017 (4), Q-161)."""
    layers = dict(
        chick=(120, 125, 130), young=(455, 470, 485), arrival_young=8,
        ready=(760, 780, 800), arrival_ready=18, lag=0,
        eggs=(22.5, 22, 21.5), egg_price=(17.5, 17.5, 17), spent_price=(370, 355, 340),
        rearing_cost=(188, 190, 192), laying_cost=(207, 210, 213),
        first_egg=(18, 19, 20), spent_weeks=(80, 76, 72), empty=(7, 10, 14),
        rearing_death=(6, 7, 8), laying_death=(9, 10, 11))
    kienyeji = dict(
        chick=(145, 150, 155), young=(490, 500, 510), arrival_young=8,
        ready=(860, 880, 900), arrival_ready=22, lag=0,
        eggs=(12, 11.5, 11), egg_price=(21, 20.5, 20), spent_price=(950, 920, 890),
        rearing_cost=(158, 160, 162), laying_cost=(138, 140, 142),
        first_egg=22, spent_weeks=layers["spent_weeks"], empty=layers["empty"],
        rearing_death=layers["rearing_death"], laying_death=layers["laying_death"])
    broilers = dict(
        chick=(100, 105, 110), market_price=(580, 560, 540), growing_cost=(198, 200, 202),
        standing_cost=(9, 10, 11), market_weeks=(5, 5.5, 6), batches=(5.2, 5, 4.8),
        batch_deaths=(4, 5, 6))
    setup = dict(
        money_setup=[
            row("house_cost_m2", "layers", "-", (2550, 2600, 2650)),
            row("house_cost_m2", "broilers", "-", (2100, 2200, 2300)),
            row("house_cost_m2", "kienyeji", "-", (2500, 2600, 2700)),
            row("place_cost_m2", "all", "-", (3300, 3500, 3700)),
            row("equipment_bird", "layers", "-", (170, 180, 190)),
            row("equipment_bird", "broilers", "-", (70, 80, 90)),
            row("equipment_bird", "kienyeji", "-", (140, 150, 160))])
    return merge(setup, layer_rows("layers", layers), broiler_rows(broilers),
                 layer_rows("kienyeji", kienyeji))


BASE_BORROWED = tuple(mt.value_id(item, "kienyeji", "-")
                      for item in ("spent_weeks", "empty_days", "rearing_death_pct", "laying_death_pct"))


def write_base(directory):
    return write_set(directory, base_rows(), borrowed=BASE_BORROWED)
