"""The money count (ADR-017, TASK-018): one month-by-month count per case and
bird type, from which every money figure, line and label is read.

It is reached from no page, view, URL, job or setting. All sums are exact
fractions; nothing is rounded before display (ADR-017 (3)). The inputs are
the planned birds, the flock start and the engine's house floor and places
area (TASK-017), and the money tables (money_tables.py).

Time (ADR-017 (2)): day 0 is the arrival of the first birds, a month is
365/12 days, month m spans days (m-1) x 365/12 to m x 365/12, an event on
day d falls in month floor(d / (365/12)) + 1 (a day on a month's edge falls
in the later month). Weeks are 7 days.

Flows (ADR-017 (3)): running costs and production are daily rates from the
tables (a monthly table value divided by 365/12) integrated exactly over
each phase's days inside each month, so a part-month is split by days;
one-off amounts (birds or chicks bought, spent-hen sale, batch sale) fall
on their own day. Deaths follow the tables: rearing deaths come off evenly
across the rearing days, laying-year deaths evenly across the lay, and
sales count the survivors. The setup cost is paid at day 0 and kept out of
the running total (the first-year figure and the payback take it off).

The cycle (ADR-017 (4), (5)): layers and kienyeji lay from the first egg,
the hens are sold on the day they reach the spent age (counted from the
birds' age on arrival), the house stands empty for the empty days, new
day-old chicks arrive and the new flock lays a first-egg age later; the
cycle repeats. Birds bought ready to lay lay from arrival (the table's lag
is 0). Broilers: the first sale at the weeks to market, then one sale every
365 / (batches a year) days, each batch's chicks and feed in its own days.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import floor

from . import money_lines as lines
from . import money_tables as mt

M = Fraction(365, 12)
MONTHS = 36
HORIZON = MONTHS * M
FAR = 12 * HORIZON  # flows are laid out far past the 36 months; windows pick months
CASES = mt.CASES
TYPE_ORDER = ("layers", "broilers", "kienyeji")
START_KEYS = ("day_old_chicks", "young_birds", "ready_to_lay", "not_sure")
# the phases a figure uses: money needed runs to the first sales (rearing, or a
# broiler's growing and standing days); a restock covers the rearing only
NEED_PHASES = ("-", "rearing", "growing", "standing", "young_birds", "ready_to_lay")
RESTOCK_PHASES = ("-", "rearing")
FEED_ITEMS = ("feed", "labour", "health", "water_power")


def month_of(day):
    """The month that holds day d (ADR-017 (2))."""
    return floor(Fraction(day) / M) + 1


def start_month(day):
    """The month a label names for the first sales (ADR-017 (13), v029):
    counted from the arrival, month 1 is days 1 to 365/12, a first sale on a
    month's edge falls in the earlier month and a day-0 sale is month 1. It
    is not `month_of` (an event on an edge day is placed in the later month)
    and not the restock's elapsed month, which is rounded down."""
    return max(1, -((-Fraction(day)) // M))


def start_week(day):
    """The week a broiler label names for the first sale (ADR-017 (13),
    v029): week 1 is days 1 to 7, a day-0 sale is week 1."""
    return max(1, -((-Fraction(day)) // 7))


def norm_start(kind, start):
    """Broilers are always day-old; 'not sure' is the day-old row."""
    if kind == "broilers" or start == "not_sure":
        return "day_old_chicks"
    if start not in START_KEYS:
        raise ValueError(f"unknown flock start {start}")
    return start


@dataclass(frozen=True)
class TypeInput:
    birds: int
    flock_start: str
    floor_area_m2: Fraction


@dataclass(frozen=True)
class PlanInput:
    types: dict  # type -> TypeInput
    places_area_m2: Fraction


def inputs_from_engine(result, flock_start=None):
    """The count's inputs from a fit_engine result (its placed birds, their
    house floors and the places' area). `flock_start` overrides the start of
    layers and kienyeji (the engine's single flock-start answer is on the
    result's types)."""
    types = {}
    for kind in TYPE_ORDER:
        if kind in result["types"]:
            t = result["types"][kind]
            types[kind] = TypeInput(t["birds"], flock_start or t["flock_start"],
                                    Fraction(str(t["floor_area_m2"])))
    area = sum(Fraction(str(p["length_m"])) * Fraction(str(p["width_m"]))
               for p in result["layout"]["places"])
    return PlanInput(types, area)


# ------------------------------------------------------------ reading

class Reader:
    """Reads values for one case and records which ids each (type, item)
    read, and which of them have no source."""

    def __init__(self, tables, case, reads, missing):
        self.tables, self.case, self.reads, self.missing = tables, case, reads, missing

    def v(self, item, kind, detail="-"):
        raw = self.tables.raw(item, kind, detail, self.case)
        vid = mt.value_id(item, kind, detail)
        self.reads.setdefault((kind, item), set()).add(vid)
        self.reads.setdefault((kind, item, detail), set()).add(vid)
        if raw == mt.NO_SOURCE or self.tables.no_source(item, kind, detail):
            self.missing.add(vid)
            return Fraction(0)
        return Fraction(raw)

    def rates(self, kind, phase):
        """Running cost per bird-month by item for a phase (ADR-017 (3))."""
        v = self.v
        kg, price, bag = (v("feed_kg_month", kind, phase), v("feed_bag_price", kind, phase),
                          v("feed_bag_kg", kind, phase))
        # a bag size with no source reads as 0; the figure is then marked
        # no-figure through `missing`, so the 0 is never shown
        feed = kg * price / bag if bag else Fraction(0)
        return {"feed": feed, "labour": v("labour_month", kind, phase),
                "health": v("health_month", kind, phase),
                "water_power": v("power_water_month", kind, phase)}


# ------------------------------------------------------------ flows

class Flows:
    """Continuous flows (linear in time within a phase) and one-off
    amounts for one type in one case."""

    def __init__(self):
        self.cont = []   # (kind, item, t0, t1, r0, r1): amount per day at t0 and t1
        self.once = []   # (kind, item, day, amount)
        self.events = []  # (day, label)

    def phase(self, kind, item, t0, t1, alive0, alive1, per_bird_month):
        if t1 > t0 and per_bird_month != 0:
            self.cont.append((kind, item, t0, t1, alive0 * per_bird_month / M,
                              alive1 * per_bird_month / M))

    def add_once(self, kind, item, day, amount):
        if amount != 0:
            self.once.append((kind, item, day, amount))

    @staticmethod
    def _integral(flow, a, b):
        _, _, t0, t1, r0, r1 = flow
        lo, hi = max(a, t0), min(b, t1)
        if hi <= lo:
            return Fraction(0)
        slope = (r1 - r0) / (t1 - t0)
        return (2 * r0 + slope * ((lo - t0) + (hi - t0))) / 2 * (hi - lo)

    def window(self, a, b, skip=()):
        """Income and cost by item inside days [a, b)."""
        income, cost = {}, {}
        for flow in self.cont:
            if flow[1] in skip:
                continue
            amount = self._integral(flow, a, b)
            if amount:
                bucket = income if flow[0] == "income" else cost
                bucket[flow[1]] = bucket.get(flow[1], 0) + amount
        for kind, item, day, amount in self.once:
            if item in skip:
                continue
            if a <= day < b:
                bucket = income if kind == "income" else cost
                bucket[item] = bucket.get(item, 0) + amount
        return income, cost

    def cost_until(self, last_day):
        """Every outflow from day 0 up to and including `last_day`:
        one-off purchases on or before it, and running costs over the days
        before it (ADR-017 (14))."""
        total = Fraction(0)
        for flow in self.cont:
            if flow[0] == "cost":
                total += self._integral(flow, Fraction(0), last_day)
        for kind, item, day, amount in self.once:
            if kind == "cost" and day <= last_day:
                total += amount
        return total


class TypeCase:
    """One type's flows, key days and flock list in one case."""

    def __init__(self, kind, start):
        self.kind, self.start = kind, start
        self.flows = Flows()
        self.first_sale_day = None
        self.window = None      # the cycle (a, b) the per-month averages use
        self.flocks = []        # layers/kienyeji: arrival, first_egg, sale, restock cost
        self.market_week_days = None


def _build_layers(kind, tin, rd):
    start = norm_start(kind, tin.flock_start)
    n = tin.birds
    tc = TypeCase(kind, start)
    fl = tc.flows
    fe = rd.v("first_egg_weeks", kind) * 7
    spent = rd.v("spent_weeks", kind) * 7
    empty = rd.v("empty_days", kind)
    rearing_deaths = rd.v("rearing_death_pct", kind) / 100
    laying_deaths = rd.v("laying_death_pct", kind) / 100
    chick = rd.v("chick_price", kind)
    spent_price = rd.v("spent_hen_price", kind)
    eggs = rd.v("eggs_month", kind) * rd.v("egg_price", kind)
    rearing, laying = rd.rates(kind, "rearing"), rd.rates(kind, "laying")
    if start == "day_old_chicks":
        price0, age0, first_egg0 = chick, Fraction(0), fe
    elif start == "young_birds":
        price0 = rd.v("young_bird_price", kind)
        age0 = rd.v("arrival_weeks", kind, "young_birds") * 7
        first_egg0 = fe - age0
    else:
        price0 = rd.v("ready_bird_price", kind)
        age0 = rd.v("arrival_weeks", kind, "ready_to_lay") * 7
        first_egg0 = rd.v("ready_lag_weeks", kind) * 7
    sale0 = spent - age0
    arrival, first_egg, sale = Fraction(0), first_egg0, sale0
    index = 0
    while True:
        if not 0 <= first_egg < sale:
            raise ValueError(f"{kind}: first egg {first_egg} is not before the sale {sale}")
        rear_days = first_egg - arrival
        d_rear = rearing_deaths * rear_days / fe if fe else Fraction(0)
        alive_lay0 = n * (1 - d_rear)
        alive_lay1 = alive_lay0 * (1 - laying_deaths)
        rearing_cost = Fraction(0)
        for item, rate in rearing.items():
            fl.phase("cost", item, arrival, first_egg, Fraction(n), alive_lay0, rate)
            rearing_cost += (n + alive_lay0) / 2 * rear_days * rate / M
        for item, rate in laying.items():
            fl.phase("cost", item, first_egg, sale, alive_lay0, alive_lay1, rate)
        fl.phase("income", "eggs", first_egg, sale, alive_lay0, alive_lay1, eggs)
        fl.add_once("income", "hens", sale, alive_lay1 * spent_price)
        if index == 0:
            fl.add_once("cost", "birds_bought", arrival, n * price0)
            fl.events.append((arrival, "birds bought" if start != "day_old_chicks" else "chicks arrive"))
        else:
            fl.add_once("cost", "chicks", arrival, n * chick)
            fl.events.append((arrival, "new chicks"))
        fl.events.append((first_egg, "first egg" if first_egg > 0 else "laying from arrival"))
        fl.events.append((sale, "hens sold"))
        tc.flocks.append({"index": index, "arrival": arrival, "first_egg": first_egg,
                          "sale": sale, "chicks_cost": n * chick, "rearing_cost": rearing_cost})
        arrival = sale + empty
        if arrival > 3 * HORIZON and len(tc.flocks) >= 2:
            break
        first_egg, sale = arrival + fe, arrival + spent
        index += 1
    tc.first_sale_day = tc.flocks[0]["first_egg"]
    tc.window = (tc.flocks[0]["first_egg"], tc.flocks[1]["first_egg"])
    return tc


def _build_broilers(kind, tin, rd):
    n = tin.birds
    tc = TypeCase(kind, "day_old_chicks")
    fl = tc.flows
    weeks = rd.v("market_weeks", kind) * 7
    batches = rd.v("batches_year", kind)
    deaths = rd.v("batch_death_pct", kind) / 100
    chick, price = rd.v("chick_price", kind), rd.v("market_bird_price", kind)
    growing, standing = rd.rates(kind, "growing"), rd.rates(kind, "standing")
    period = Fraction(365) / batches
    alive_end = n * (1 - deaths)
    for item, rate in standing.items():
        fl.phase("cost", item, Fraction(0), FAR, Fraction(n), Fraction(n), rate)
    k, arrival = 0, Fraction(0)
    while arrival < 3 * HORIZON:
        for item, rate in growing.items():
            fl.phase("cost", item, arrival, arrival + weeks, Fraction(n), alive_end, rate)
        fl.add_once("cost", "birds_bought" if k == 0 else "chicks", arrival, n * chick)
        fl.add_once("income", "birds_sold", arrival + weeks, alive_end * price)
        fl.events.append((arrival, "chicks arrive" if k == 0 else "new batch"))
        fl.events.append((arrival + weeks, "batch sold"))
        k += 1
        arrival = k * period
    tc.first_sale_day = weeks
    tc.window = (weeks, weeks + 365)
    return tc


def _build_shared(rd, tables):
    if not tables.has("shared_run_month", "all"):
        return None
    amount = rd.v("shared_run_month", "all")
    fl = Flows()
    fl.phase("cost", "shared", Fraction(0), FAR, Fraction(1), Fraction(1), amount)
    return fl, amount


def reach_and_payback(totals, setup):
    """From the running total at the end of months 1 to 36 and the setup
    cost: the first-reach month (the earliest month whose total is at or
    above the setup cost) and the payback month (the earliest month from
    which the total is at or above it at the end of every later month
    through month 36), each None when there is none (ADR-017 (6))."""
    first_reach = next((m for m, t in enumerate(totals, 1) if t >= setup), None)
    payback = None
    for m in range(len(totals), 0, -1):
        if totals[m - 1] >= setup:
            payback = m
        else:
            break
    return first_reach, payback


# ------------------------------------------------------------ one case

class CaseResult:
    """Everything the count reads for one case."""

    def __init__(self, case, plan_input, tables, reads, missing, need_only=False):
        rd = Reader(tables, case, reads, missing)
        self.case = case
        self.kinds = [k for k in TYPE_ORDER if k in plan_input.types]
        self.types = {}
        for kind in self.kinds:
            tin = plan_input.types[kind]
            self.types[kind] = (_build_broilers if kind == "broilers" else _build_layers)(kind, tin, rd)
        shared = _build_shared(rd, tables)
        self.shared_month = shared[1] if shared else None
        self.shared_flows = shared[0] if shared else None
        self.setup = self._setup(plan_input, rd)
        if need_only:  # the money fit only needs the money needed (ADR-017 (14))
            self.need = self._need(plan_input)
            return
        self.series = {k: self._monthly(self.types[k].flows) for k in self.kinds}
        if shared:
            self.series["shared"] = self._monthly(self.shared_flows)
        self.whole = self._sum_series()
        self.by_type_total = {k: self._running(self.series[k]) for k in self.series}
        totals = [row["total"] for row in self.whole]
        self.first_reach, self.payback = reach_and_payback(totals, self.setup["total"])
        self.first_year = totals[11] - self.setup["total"]
        self.dips = self.first_reach is not None and (
            self.payback is None or self.first_reach < self.payback)
        self.cycle = self._cycle_averages()
        self.need = self._need(plan_input)

    # setup (ADR-017 (3), (6))
    def _setup(self, plan_input, rd):
        houses = sum((plan_input.types[k].floor_area_m2 * rd.v("house_cost_m2", k)
                      for k in self.kinds), Fraction(0))
        places = plan_input.places_area_m2 * rd.v("place_cost_m2", "all")
        equipment = sum((plan_input.types[k].birds * rd.v("equipment_bird", k)
                         for k in self.kinds), Fraction(0))
        return {"houses": houses, "places": places, "equipment": equipment,
                "total": houses + places + equipment}

    def _monthly(self, flows):
        rows = []
        for m in range(1, MONTHS + 1):
            income, cost = flows.window((m - 1) * M, m * M)
            net = sum(income.values(), Fraction(0)) - sum(cost.values(), Fraction(0))
            rows.append({"income": income, "cost": cost, "net": net})
        return rows

    @staticmethod
    def _running(rows):
        total, out = Fraction(0), []
        for row in rows:
            total += row["net"]
            out.append(total)
        return out

    def _sum_series(self):
        rows, total = [], Fraction(0)
        for i in range(MONTHS):
            income, cost, net = {}, {}, Fraction(0)
            for key, series in self.series.items():
                row = series[i]
                for item, amt in row["income"].items():
                    income[item] = income.get(item, 0) + amt
                for item, amt in row["cost"].items():
                    cost[item] = cost.get(item, 0) + amt
                net += row["net"]
            total += net
            rows.append({"income": income, "cost": cost, "net": net, "total": total})
        return rows

    def month_events(self):
        """month -> labels of events in it, by type."""
        out = {}
        for kind in self.kinds:
            for day, label in self.types[kind].flows.events:
                m = month_of(day)
                if m <= MONTHS:
                    out.setdefault(m, []).append(f"{kind}: {label}")
        return out

    # ADR-017 (6): averages over one whole cycle from the first sales
    def _cycle_averages(self):
        out = {}
        for kind in self.kinds:
            tc = self.types[kind]
            a, b = tc.window
            income, cost = tc.flows.window(a, b, skip=("birds_bought",))
            months = (b - a) / M
            items = {i: c / months for i, c in cost.items()}
            inc = {i: c / months for i, c in income.items()}
            out[kind] = {
                "income": sum(inc.values(), Fraction(0)),
                "income_items": inc,
                "cost_items": items,
                "cost": sum(items.values(), Fraction(0)),
            }
            out[kind]["profit"] = out[kind]["income"] - out[kind]["cost"]
        shared = self.shared_month or Fraction(0)
        total = {"income": sum((o["income"] for o in out.values()), Fraction(0)),
                 "cost": sum((o["cost"] for o in out.values()), Fraction(0)) + shared}
        total["profit"] = total["income"] - total["cost"]
        total["shared"] = shared
        out["total"] = total
        return out

    # ADR-017 (14): money needed up to and including each type's first sales
    def _need(self, plan_input):
        per_type = {k: self.types[k].flows.cost_until(self.types[k].first_sale_day)
                    for k in self.kinds}
        shared = Fraction(0)
        if self.shared_month:
            last = max(self.types[k].first_sale_day for k in self.kinds)
            shared = self.shared_flows.cost_until(last)
        return {"setup": self.setup["total"], "types": per_type, "shared": shared,
                "total": self.setup["total"] + sum(per_type.values(), Fraction(0)) + shared}


# --------------------------------------------------------------- figures

@dataclass
class Figure:
    name: str
    values: dict
    oldest_month: str
    flagged: bool
    no_figure: bool


def kenya_today(now=None):
    """Today's date in Kenya (UTC+3, no daylight saving)."""
    from datetime import datetime, timedelta, timezone
    zone = timezone(timedelta(hours=3))
    return (now or datetime.now(zone)).astimezone(zone).date()


def month_index(text):
    year, month = text.split("-")
    return int(year) * 12 + int(month)


def is_old(month_text, today):
    """More than 6 whole months before the current month (FR-020)."""
    return today.year * 12 + today.month - month_index(month_text) > 6


class MoneyPlan:
    """The whole money result for one plan: three cases, every figure with
    its month and flag, every line and label."""

    def __init__(self, plan_input, tables=None, today=None):
        self.tables = tables or mt.MoneyTables()
        self.input = plan_input
        self.today = today or kenya_today()
        self.reads, self.missing = {}, set()
        self.cases = {c: CaseResult(c, plan_input, self.tables, self.reads, self.missing)
                      for c in CASES}
        self.kinds = self.cases["typical"].kinds
        self.figures = {}
        self._figures()
        self._lines()

    # which value ids a figure uses
    def _ids(self, kinds, items, details=None):
        """The ids read for these types and kinds of value; with `details`,
        only those phases (a value read for another phase is not used)."""
        out = set()
        for key, ids in self.reads.items():
            if key[0] not in kinds or key[1] not in items:
                continue
            if details is None:
                if len(key) == 2:
                    out |= ids
            elif len(key) == 3 and key[2] in details:
                out |= ids
        return out

    def _figure(self, name, values, ids):
        months = sorted(self.tables.month_checked(i) for i in ids)
        oldest = months[0] if months else None
        missing = bool(ids & self.missing)
        self.figures[name] = Figure(
            name, None if missing else values, oldest,
            bool(oldest and is_old(oldest, self.today)), missing)

    def _per_case(self, getter):
        return {c: getter(self.cases[c]) for c in CASES}

    def _figures(self):
        kinds = self.kinds
        every = list(kinds) + ["all"]
        time_deaths = mt.TIME + mt.DEATHS
        run_items = {"feed": ("feed_bag_price", "feed_bag_kg", "feed_kg_month"),
                     "labour": ("labour_month",), "health": ("health_month",),
                     "water_power": ("power_water_month",)}
        item_ids = lambda ks, item: self._ids(ks, run_items[item] + time_deaths)  # noqa: E731
        # setup, item by item and in total
        setup_items = {"houses": ("house_cost_m2",), "places": ("place_cost_m2",),
                       "equipment": ("equipment_bird",)}
        for item, names in setup_items.items():
            self._figure(f"setup:{item}", self._per_case(lambda c, i=item: c.setup[i]),
                         self._ids(every, names))
        self._figure("setup:total", self._per_case(lambda c: c.setup["total"]),
                     self._ids(every, mt.SETUP))
        # per type: running cost item by item, income, profit per month
        for kind in kinds:
            for item in FEED_ITEMS:
                self._figure(f"running:{kind}:{item}",
                             self._per_case(lambda c, k=kind, i=item: c.cycle[k]["cost_items"].get(i, Fraction(0))),
                             item_ids([kind], item))
            self._figure(f"running:{kind}:chicks",
                         self._per_case(lambda c, k=kind: c.cycle[k]["cost_items"].get("chicks", Fraction(0))),
                         self._ids([kind], mt.BUY + mt.TIME + mt.DEATHS))
            self._figure(f"running:{kind}:total", self._per_case(lambda c, k=kind: c.cycle[k]["cost"]),
                         self._ids([kind], mt.RUN + mt.BUY + mt.TIME + mt.DEATHS))
            self._figure(f"income:{kind}", self._per_case(lambda c, k=kind: c.cycle[k]["income"]),
                         self._ids([kind], mt.INCOME + mt.TIME + mt.DEATHS))
            self._figure(f"profit:{kind}", self._per_case(lambda c, k=kind: c.cycle[k]["profit"]),
                         self._ids([kind], mt.RUN + mt.BUY + mt.INCOME + mt.TIME + mt.DEATHS))
        if self.cases["typical"].shared_month is not None:
            self._figure("running:shared", self._per_case(lambda c: c.shared_month),
                         self._ids(["all"], ("shared_run_month",)))
        whole_ids = self._ids(every, mt.SETUP + mt.BUY + mt.INCOME + mt.RUN + mt.TIME + mt.DEATHS)
        no_setup = self._ids(every, mt.BUY + mt.INCOME + mt.RUN + mt.TIME + mt.DEATHS)
        self._figure("running:total", self._per_case(lambda c: c.cycle["total"]["cost"]),
                     self._ids(every, mt.RUN + mt.BUY + mt.TIME + mt.DEATHS))
        self._figure("income:total", self._per_case(lambda c: c.cycle["total"]["income"]),
                     self._ids(every, mt.INCOME + mt.TIME + mt.DEATHS))
        self._figure("profit:total", self._per_case(lambda c: c.cycle["total"]["profit"]), no_setup)
        self._figure("first_year", self._per_case(lambda c: c.first_year), whole_ids)
        self._figure("payback", self._per_case(lambda c: c.payback), whole_ids)
        self._figure("first_reach", self._per_case(lambda c: c.first_reach), whole_ids)
        # money needed (ADR-017 (14))
        need_ids = self._ids(every, mt.SETUP + mt.BUY + mt.RUN + mt.TIME + mt.DEATHS, details=NEED_PHASES)
        self._figure("money_needed", self._per_case(lambda c: c.need["total"]), need_ids)
        # restock lines (ADR-017 (9))
        self.restocks = []
        for kind in kinds:
            if kind == "broilers":
                continue
            ids = self._ids([kind], mt.BUY + mt.RUN + mt.TIME + mt.DEATHS, details=RESTOCK_PHASES)
            n = 1
            while True:
                arrivals = {c: self._flock(c, kind, n)["arrival"] for c in CASES if self._flock(c, kind, n)}
                if len(arrivals) < 3:
                    break
                earliest = min(arrivals.values())
                if earliest / M >= MONTHS:
                    break
                good, bad = self._flock("good", kind, n), self._flock("bad", kind, n)
                low = good["chicks_cost"] + good["rearing_cost"]
                high = bad["chicks_cost"] + bad["rearing_cost"]
                after = any(self._flock(c, kind, n)["first_egg"] / M > MONTHS
                            or self._flock(c, kind, n)["arrival"] / M >= MONTHS for c in CASES)
                x = floor(earliest / M)
                name = f"restock:{kind}:{n}"
                self._figure(name, {"good": low, "bad": high}, ids)
                fig = self.figures[name]
                self.restocks.append({
                    "type": kind, "n": n, "month": x, "good": low, "bad": high,
                    "after_36": after, "figure": name,
                    "oldest_month": fig.oldest_month, "flagged": fig.flagged,
                    "no_figure": fig.no_figure,
                    "text": lines.NO_FIGURE if fig.no_figure else lines.restock_text(x, low, high),
                    "notes": [lines.RESTOCK_SALE_NOTE] + ([lines.RESTOCK_AFTER_NOTE] if after else [])})
                n += 1
        every_ids = self._ids(every, mt.SETUP + mt.BUY + mt.INCOME + mt.RUN + mt.TIME + mt.DEATHS)
        months = sorted(self.tables.month_checked(i) for i in every_ids)
        self.oldest_month = months[0] if months else None
        self.money_warning_flagged = bool(months and is_old(months[0], self.today))

    def _flock(self, case, kind, n):
        flocks = self.cases[case].types[kind].flocks
        return flocks[n] if n < len(flocks) else None

    # ---------------------------------------------------------- lines
    def case_order_ok(self):
        key = lambda m: float("inf") if m is None else m  # noqa: E731
        g, t, b = (key(self.cases[c].payback) for c in ("good", "typical", "bad"))
        return g <= t <= b

    def _lines(self):
        cases = self.cases
        self.in_order = self.case_order_ok()
        pay_fig = self.figures["payback"]
        summary = {c: {"payback": cases[c].payback, "first_reach": cases[c].first_reach}
                   for c in CASES}
        if pay_fig.no_figure:
            self.payback_line = {"text": lines.NO_FIGURE, "setup_loss": None, "dips": [], "r": None}
        elif not self.in_order:
            self.payback_line = lines.payback_none()
        else:
            self.payback_line = lines.payback_line(summary)
        good_never = cases["good"].payback is None
        self.first_year_lines = {}
        fy_fig = self.figures["first_year"]
        for c in CASES:
            if fy_fig.no_figure or self.figures["profit:total"].no_figure:
                self.first_year_lines[c] = None
                continue
            self.first_year_lines[c] = lines.first_year_line(
                {"first_year": cases[c].first_year, "profit_month": cases[c].cycle["total"]["profit"],
                 "payback": cases[c].payback, "first_reach": cases[c].first_reach}, good_never)
        self.profit_lines = {}
        for key in list(self.kinds) + ["total"]:
            fig = self.figures[f"profit:{key}"]
            self.profit_lines[key] = {c: (None if fig.no_figure else
                                          lines.profit_loss_line(cases[c].cycle[key]["profit"]))
                                      for c in CASES}
        self.borrowed_line = lines.BORROWED if "kienyeji" in self.kinds else None
        self.borrowed_values = sorted(i for i in self.tables.value_ids()
                                      if self.tables.borrowed(i) and i.split("|")[1] in self.kinds)
        self.feed_prices = self._feed_prices()
        self.labels = self._labels()

    def _feed_prices(self):
        out = []
        for kind in self.kinds:
            for phase in ("rearing", "laying", "growing", "standing"):
                if self.tables.has("feed_bag_price", kind, phase):
                    vid = mt.value_id("feed_bag_price", kind, phase)
                    kg = self.tables.raw("feed_bag_kg", kind, phase, "typical")
                    out.append({"type": kind, "phase": phase, "value_id": vid,
                                "bag_kg": kg, "label": f"per {Fraction(kg)} kg bag",
                                "month_checked": self.tables.month_checked(vid),
                                "flagged": is_old(self.tables.month_checked(vid), self.today)})
        return out

    def _labels(self):
        typical = self.cases["typical"]
        labels = {}
        shared = typical.shared_month is not None
        starts = {}
        for kind in self.kinds:
            tc = typical.types[kind]
            if kind == "broilers":
                labels[kind] = lines.broiler_label(start_week(tc.first_sale_day))
                starts[kind] = start_month(tc.first_sale_day)
            else:
                f0, f1 = tc.flocks[0], tc.flocks[1]
                cycle = floor((f1["first_egg"] - f0["sale"]) / M + Fraction(1, 2))
                starts[kind] = start_month(tc.first_sale_day)
                labels[kind] = lines.layer_label(starts[kind], cycle)
            if shared:
                labels[kind] += lines.BEFORE_SHARED
        last = max(self.kinds, key=lambda k: (typical.types[k].first_sale_day, -TYPE_ORDER.index(k)))
        labels["total"] = lines.mix_label(starts[last], last)
        labels["total_start_month"] = starts[last]
        labels["first_year"] = lines.FIRST_YEAR_LABEL
        return labels

    def display(self, name):
        """A figure for the page: money to the nearest KES 100 (half up),
        each case on its own; a two-ended range (restock) rounded outward,
        the good end down and the bad end up; months as they are
        (ADR-017 (12)). None for a no-figure."""
        fig = self.figures[name]
        if fig.no_figure:
            return None
        if name in ("payback", "first_reach"):
            return dict(fig.values)
        if set(fig.values) == {"good", "bad"}:
            low, high = lines.outward_100(fig.values["good"], fig.values["bad"])
            return {"good": low, "bad": high}
        return {c: lines.half_up_100(v) for c, v in fig.values.items()}

    # ------------------------------------------------------- printing
    def month_table(self, case=None):
        """A readable month-by-month table (ADR-017 (16)): month, events,
        net and running total for the whole plan, in KES thousands to one
        decimal place when `thousands`, else whole KES."""
        names = [case] if case else list(CASES)
        out = []
        for c in names:
            cr = self.cases[c]
            events = cr.month_events()
            out.append(f"{c} case: setup {_k(cr.setup['total'])}; first reach {cr.first_reach}; "
                       f"back to stay {cr.payback}; first year {_k(cr.first_year)}")
            out.append("month | net | total | events")
            for m in range(1, MONTHS + 1):
                row = cr.whole[m - 1]
                out.append(f"{m:>5} | {_k(row['net']):>9} | {_k(row['total']):>9} | "
                           f"{'; '.join(events.get(m, []))}")
        return "\n".join(out)


def _k(value):
    """KES thousands, one decimal place (printing only)."""
    value = Fraction(value) / 1000
    tenths = floor(abs(value) * 10 + Fraction(1, 2))
    return f"{'-' if value < 0 and tenths else ''}{tenths // 10}.{tenths % 10}"


def count(plan_input, tables=None, today=None):
    return MoneyPlan(plan_input, tables, today)
