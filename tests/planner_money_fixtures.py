"""The requirements' money fixtures (v026 "The first-year figure and when the
setup money comes back", VER-214) as made-up table specs and expected
tables, for T-037 (I-002 TASK-018). Amounts in the requirements' month
tables are KES thousands, made up; a fixture plan is 1,000 birds, so each
per-bird table value in KES equals the requirements' figure in thousands.

Every expected figure below is copied from the requirements' tables; none
is changed to make a test pass (S2).
"""
from fractions import Fraction

from apps.planner import money_count as mc

from tests import planner_money_tables as pmt

THOUSAND = 1000
N = 1000


def expand(spec):
    """{month: net} from ((first, last, net), ...) with inclusive ranges."""
    out = {}
    for first, last, net in spec:
        for m in range(first, last + 1):
            out[m] = net
    return out


# ------------------------------------------------------------ (i) dip fixture

DIP_SPEC = dict(
    chick=(80, 90, 100), rearing_cost=(160, 165, 170), laying_net=(150, 135, 130),
    laying_cost=(200, 210, 215), spent_price=(370, 350, 334), first_egg=(18, 19, 20),
    spent_weeks=(80, 76, 72), empty=(7, 10, 14))
DIP_SETUP = (1250, 1350, 1400)
TWO_DIP_SETUP = (1100, 1160, 1400)

DIP_NETS = {
    "good": expand([(1, 1, -240), (2, 4, -160), (5, 5, 106), (6, 18, 150), (19, 19, 294),
                    (20, 22, -160), (23, 23, -93), (24, 36, 150)]),
    "typical": expand([(1, 1, -255), (2, 4, -165), (5, 5, 23), (6, 17, 135), (18, 18, 296),
                       (19, 22, -165), (23, 23, 77), (24, 35, 135), (36, 36, 242)]),
    "bad": expand([(1, 1, -270), (2, 4, -170), (5, 5, -51), (6, 16, 130), (17, 17, 408),
                   (18, 18, -265), (19, 21, -170), (22, 22, -60), (23, 33, 130), (34, 34, 412),
                   (35, 35, -260), (36, 36, -170)]),
}
DIP_TOTALS = {
    "good": {1: -240, 4: -720, 5: -614, 12: 436, 17: 1186, 18: 1336, 19: 1630, 20: 1470, 21: 1310,
             22: 1150, 23: 1057, 24: 1207, 25: 1357, 36: 3007},
    "typical": {1: -255, 4: -750, 5: -727, 12: 218, 17: 893, 18: 1189, 22: 529, 23: 606, 28: 1281,
                29: 1416, 35: 2226, 36: 2468},
    "bad": {1: -270, 4: -780, 5: -831, 12: 79, 16: 599, 17: 1007, 18: 742, 21: 232, 22: 172,
            31: 1342, 32: 1472, 33: 1602, 34: 2014, 35: 1754, 36: 1584},
}
# event months, with the elapsed months in the requirements' brackets
DIP_EVENTS = {
    "good": {"first_egg": (5, "4.1"), "sold": (19, "18.4"), "chicks": (19, "18.6"),
             "new_first_egg": (23, "22.8"), "second_sale": (38, "37.1")},
    "typical": {"first_egg": (5, "4.4"), "sold": (18, "17.5"), "chicks": (18, "17.8"),
                "new_first_egg": (23, "22.2"), "second_sale": (36, "35.3"), "second_chicks": (36, "35.6")},
    "bad": {"first_egg": (5, "4.6"), "sold": (17, "16.6"), "chicks": (18, "17.0"),
            "new_first_egg": (22, "21.6"), "second_sale": (34, "33.6"), "second_chicks": (35, "34.1")},
}

# ------------------------------------------------- (ii) ready-to-lay gap fixture

READY_SPEC = dict(
    ready=(800, 850, 900), arrival_ready=19, chick=(80, 90, 100), rearing_cost=(160, 165, 170),
    laying_net=(150, 135, 125), laying_cost=(200, 210, 220), spent_price=(370, 350, 334),
    first_egg=(18, 19, 20), spent_weeks=(80, 76, 72), empty=(7, 10, 14))
READY_SETUP = (1500, 1600, 1700)

READY_NETS = {
    "good": expand([(1, 1, -650), (2, 14, 150), (15, 15, 179), (16, 18, -160), (19, 19, 23),
                    (20, 32, 150), (33, 33, 377), (34, 36, -160)]),
    "typical": expand([(1, 1, -715), (2, 13, 135), (14, 14, 185), (15, 17, -165), (18, 18, -111),
                       (19, 30, 135), (31, 31, 476), (32, 32, -211), (33, 35, -165), (36, 36, -56)]),
    "bad": expand([(1, 1, -775), (2, 12, 125), (13, 13, 200), (14, 17, -170), (18, 18, 48),
                   (19, 29, 125), (30, 30, 209), (31, 34, -170), (35, 35, 39), (36, 36, 125)]),
}
READY_TOTALS = {
    "good": {1: -650, 12: 1000, 14: 1300, 15: 1479, 18: 999, 19: 1022, 22: 1472, 23: 1622,
             32: 2972, 33: 3349, 36: 2869},
    "typical": {1: -715, 12: 770, 13: 905, 14: 1090, 17: 595, 18: 484, 26: 1564, 27: 1699,
                30: 2104, 31: 2580, 32: 2369, 35: 1874, 36: 1818},
    "bad": {1: -775, 12: 600, 13: 800, 17: 120, 18: 168, 29: 1543, 30: 1752, 31: 1582, 32: 1412,
            33: 1242, 34: 1072, 35: 1111, 36: 1236},
}

# ------------------------------------------- (iii) the broiler setup-dipped check

BROILER_SPEC = dict(chick=0, market_price=200, growing_cost=0, standing_cost=40,
                    market_weeks=Fraction(11, 2), batches=5)
BROILER_SETUP = 550
BROILER_NETS = {"typical": expand([
    (1, 1, -40), (2, 2, 160), (3, 3, -40), (4, 4, 160), (5, 6, -40), (7, 7, 160), (8, 8, -40),
    (9, 9, 160), (10, 10, -40), (11, 11, 160), (12, 13, -40), (14, 14, 160), (15, 15, -40),
    (16, 16, 160), (17, 18, -40), (19, 19, 160)])}
BROILER_TOTALS = {1: -40, 2: 120, 3: 80, 4: 240, 6: 160, 7: 320, 8: 280, 9: 440, 10: 400, 11: 560,
                  12: 520, 13: 480, 14: 640, 15: 600, 16: 760, 18: 680, 19: 840}
BROILER_SALE_MONTHS = [2, 4, 7, 9, 11, 14, 16, 19]


# ---------------------------------------------------------------- building

def layers_rows(spec, setup, start, birds=N, per_m2=100):
    return pmt.merge(pmt.layer_rows("layers", spec),
                     pmt.setup_for("layers", birds, start, tuple(x * THOUSAND for x in pmt.triple(setup)), per_m2),
                     pmt.places_free())


def broilers_rows(spec, setup, birds=N, per_m2=100):
    return pmt.merge(pmt.broiler_rows(spec),
                     pmt.setup_for("broilers", birds, "day_old_chicks",
                                   tuple(x * THOUSAND for x in pmt.triple(setup)), per_m2),
                     pmt.places_free())


def dip_rows(setup=DIP_SETUP):
    return layers_rows(DIP_SPEC, setup, "day_old_chicks")


def ready_rows():
    return layers_rows(READY_SPEC, READY_SETUP, "ready_to_lay")


def broiler_rows_set():
    return broilers_rows(BROILER_SPEC, BROILER_SETUP)


def plan_input(kinds_start, birds=N):
    """A PlanInput for {type: flock_start}; each type's floor from the engine."""
    types = {k: mc.TypeInput(birds, start, pmt.floor_area(k, birds, mc.norm_start(k, start)))
             for k, start in kinds_start.items()}
    return mc.PlanInput(types, Fraction(0))


def thousand(value):
    """Exact KES to the requirements' thousands, as a number to one decimal
    place for comparison."""
    return Fraction(value) / THOUSAND


# ------------------------------------------- the fixtures the requirements name
# by their properties only (v026 "How money ranges are built" point 3). Their
# values are made up here to have exactly those properties; each property is
# asserted by a test, and nothing is tuned afterwards.

BASE_LAYER = dict(chick=(100, 110, 120), rearing_cost=(150, 155, 160), laying_net=(140, 120, 100),
                  laying_cost=(200, 205, 210), spent_price=(350, 330, 310), first_egg=(18, 19, 20),
                  spent_weeks=(80, 76, 72), empty=(7, 10, 14))
# profit per month above zero in every case, first-year figure below zero in every case,
# every case back to stay within 36 months
SETUP_SETUP = (400, 500, 600)
# profit zero or more in every case; the bad case never reaches its setup cost; typical and good do
NO_PAYBACK_SETUP = (900, 1000, 1400)
# the typical case pays back only after the first flock's hens are sold (month 18); the bad
# case would pay back (month 25) if the hens kept laying, but not under the flock cycle
LATE_SETUP = (700, 1000, 1100)
KEEP_LAYING_WEEKS = 1000  # a spent age so late that no hen is sold within 36 months

# broilers whose bad batch has 15 per cent deaths at a low sale price: the bad case loses money
LOSS_SPEC = dict(chick=(100, 105, 110), market_price=(620, 560, 480), growing_cost=(200, 210, 220),
                 standing_cost=(10, 11, 12), market_weeks=(5, 5.5, 6), batches=(5, 5, 5),
                 batch_deaths=(2, 5, 15))
LOSS_SETUP = (300, 350, 400)
MIXED_LAYER_SETUP = (900, 1000, 1100)

KIENYEJI_SPEC = dict(chick=(140, 150, 160), rearing_cost=(150, 155, 160), laying_net=(60, 50, 40),
                     laying_cost=(130, 140, 150), spent_price=(1000, 900, 800), first_egg=22,
                     spent_weeks=(80, 76, 72), empty=(7, 10, 14))
KIENYEJI_SETUP = (300, 350, 400)
KIENYEJI_BORROWED = tuple(f"{item}|kienyeji|-" for item in
                          ("spent_weeks", "empty_days", "rearing_death_pct", "laying_death_pct"))


def setup_fixture_rows():
    return layers_rows(BASE_LAYER, SETUP_SETUP, "day_old_chicks")


def no_payback_rows():
    return layers_rows(BASE_LAYER, NO_PAYBACK_SETUP, "day_old_chicks")


def late_payback_rows(spent_weeks=None):
    spec = dict(BASE_LAYER) if spent_weeks is None else dict(BASE_LAYER, spent_weeks=spent_weeks)
    return layers_rows(spec, LATE_SETUP, "day_old_chicks")


def loss_rows():
    return broilers_rows(LOSS_SPEC, LOSS_SETUP)


def mixed_rows():
    return pmt.dedupe(pmt.merge(layers_rows(BASE_LAYER, MIXED_LAYER_SETUP, "day_old_chicks"),
                                broilers_rows(LOSS_SPEC, LOSS_SETUP)))


def kienyeji_rows():
    return pmt.merge(pmt.layer_rows("kienyeji", KIENYEJI_SPEC),
                     pmt.setup_for("kienyeji", N, "day_old_chicks",
                                   tuple(x * THOUSAND for x in KIENYEJI_SETUP), 100),
                     pmt.places_free())


# ------------------------------------------- the money fixtures of VER-214 (6)
# KES, not thousands: (a) ready-to-lay layers and (b) day-old kienyeji (the
# requirements' "day-old plan"; first egg 140 days after arrival in every case),
# 20 birds each, setup cost and the birds bought are the totals the requirements give.

MONEY_BIRDS = 20
MONEY_A = dict(ready=tuple(Fraction(x, MONEY_BIRDS) for x in (800, 850, 900)), arrival_ready=19,
               chick=(4, 4.5, 5), rearing_cost=(8, 8.25, 8.5), laying_net=(7.5, 6.75, 6.25),
               laying_cost=(10, 10.5, 11), spent_price=(18.5, 17.5, 16.7), first_egg=(18, 19, 20),
               spent_weeks=(80, 76, 72), empty=(7, 10, 14))
MONEY_A_SETUP = (1500, 1600, 1700)
MONEY_B = dict(chick=tuple(Fraction(x, MONEY_BIRDS) for x in (200, 220, 240)),
               rearing_cost=tuple(Fraction(x, MONEY_BIRDS) for x in (100, 110, 120)),
               laying_net=(7.5, 6.75, 6.25), laying_cost=(10, 10.5, 11), spent_price=(18.5, 17.5, 16.7),
               first_egg=20, spent_weeks=(80, 76, 72), empty=(7, 10, 14))
MONEY_B_SETUP = (1000, 1100, 1200)
MONEY_NEED_A = (Fraction(2300), Fraction(2450), Fraction(2600))   # good, typical, bad


def money_rows(drop_purchase=False):
    a = dict(MONEY_A)
    if drop_purchase:
        a["ready"] = (0, 0, 0)
    return pmt.merge(
        pmt.layer_rows("layers", a),
        pmt.layer_rows("kienyeji", MONEY_B),
        pmt.setup_for("layers", MONEY_BIRDS, "ready_to_lay", MONEY_A_SETUP, 100),
        pmt.setup_for("kienyeji", MONEY_BIRDS, "day_old_chicks", MONEY_B_SETUP, 100),
        pmt.places_free())


# --------------------------------------------------- an independent oracle

def oracle_totals(spec, case, birds=N, steps_per_day=24):
    """The running total (KES) at the end of months 1 to 36 for a layers
    plan from day-old chicks with no deaths, by stepping through time in
    small steps, flock by flock. It shares no code with the count; the
    tolerance is the step's rounding (a few hundred KES)."""
    idx = {"good": 0, "typical": 1, "bad": 2}[case]
    pick = lambda key: Fraction(str(pmt.triple(spec[key])[idx]))  # noqa: E731
    month = Fraction(365, 12)
    chick, rearing, net = pick("chick"), pick("rearing_cost"), pick("laying_net")
    sale_price = pick("spent_price")
    first_egg, spent, empty = pick("first_egg") * 7, pick("spent_weeks") * 7, pick("empty")
    arrivals, a = [], Fraction(0)
    while a < 36 * month:
        arrivals.append((a, a + first_egg, a + spent))
        a = a + spent + empty
    step = Fraction(1, steps_per_day)
    total, t, out = Fraction(0), Fraction(0), []
    ends = [m * month for m in range(1, 37)]
    one_offs = []
    for arr, egg, sale in arrivals:
        one_offs.append((arr, -birds * chick))
        one_offs.append((sale, birds * sale_price))
    one_offs.sort()
    i = 0
    for end in ends:
        while t < end:
            while i < len(one_offs) and one_offs[i][0] < t + step and one_offs[i][0] >= t:
                total += one_offs[i][1]
                i += 1
            mid = t + step / 2
            for arr, egg, sale in arrivals:
                if arr <= mid < egg:
                    total -= birds * rearing * step / month
                elif egg <= mid < sale:
                    total += birds * net * step / month
            t += step
        out.append(total)
    return out


# ----------------------------------------------- the one breaking table version
# Made up to break the case order: holding the hens loses money in every
# case, so the case that sells its hens earliest (the bad case, spent at 72
# weeks) gets its setup money back first and the good case last.
BREAKING_SPEC = dict(chick=(100, 110, 120), rearing_cost=(150, 155, 160), eggs=9.5, egg_price=20,
                     laying_cost=(200, 205, 210), spent_price=2500, first_egg=(18, 19, 20),
                     spent_weeks=(80, 76, 72), empty=(7, 10, 14))


def breaking_rows():
    return layers_rows(BREAKING_SPEC, (900, 1000, 1100), "day_old_chicks")


def tables(directory, rows, **kw):
    """Write a table set and read it back with the money loader."""
    from apps.planner import money_tables as mt
    pmt.write_set(directory, rows, **kw)
    return mt.MoneyTables(directory)


# --------------------------------------------- the money-limited fixtures (VER-025)
# Money that is exactly linear in the birds: no house or place cost, so the
# setup is the equipment per bird, and the birds are bought ready to lay (laying
# from arrival), so the money needed per bird is the equipment plus the price.
# Per bird, good / typical / bad:   layers 100 / 110 / 120,  kienyeji 120 / 130 / 140.
LINEAR_NEED = {"layers": (100, 110, 120), "kienyeji": (120, 130, 140), "broilers": (60, 70, 80)}
_LINEAR_COMMON = dict(chick=(40, 45, 50), rearing_cost=(160, 165, 170), laying_net=(150, 135, 125),
                      laying_cost=(200, 210, 220), spent_price=(370, 350, 334), first_egg=(18, 19, 20),
                      spent_weeks=(80, 76, 72), empty=(7, 10, 14))


def linear_rows():
    layers = dict(_LINEAR_COMMON, ready=(80, 85, 90), arrival_ready=19)
    kienyeji = dict(_LINEAR_COMMON, ready=(90, 95, 100), arrival_ready=22, first_egg=22)
    free = {"money_setup": [pmt.row("house_cost_m2", "layers", "-", 0),
                            pmt.row("house_cost_m2", "kienyeji", "-", 0),
                            pmt.row("place_cost_m2", "all", "-", 0),
                            pmt.row("equipment_bird", "layers", "-", (20, 25, 30)),
                            pmt.row("equipment_bird", "kienyeji", "-", (30, 35, 40)),
                            pmt.row("house_cost_m2", "broilers", "-", 0),
                            pmt.row("equipment_bird", "broilers", "-", (30, 35, 40))]}
    # broilers: a chick at 30 / 35 / 40 and no running cost, so also linear (60 / 70 / 80 a bird)
    broilers = dict(chick=(30, 35, 40), market_price=(600, 560, 520), growing_cost=0, standing_cost=0,
                    market_weeks=5, batches=5)
    return pmt.merge(free, pmt.layer_rows("layers", layers), pmt.layer_rows("kienyeji", kienyeji),
                     pmt.broiler_rows(broilers))
