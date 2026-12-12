"""T-037 (I-002 TASK-018), AC1 and AC2: the money count gives the requirements'
worked examples month by month, and the lines and labels they expect, word for
word. Pure arithmetic on made-up tables written into a temporary folder: no
database, no network. The expected figures are copied from the requirements
(v026) and never changed; see tests/planner_money_fixtures.py."""
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import pytest

from apps.planner import money_count as mc
from apps.planner import money_lines as lines
from tests import planner_money_fixtures as fx

M = Fraction(365, 12)
CASES = ("good", "typical", "bad")
D = Decimal

# The lines as the requirements word them (v026), held here so a template that
# changes a rule fails the build (ADR-023 (6)).
DIP_LINE = ("Your setup money is back to stay in about 25 to 32 months. In a good case, it may come "
            "back around month 18 but drop below again while you raise new birds.")
READY_LINE = ("Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a "
              "bad case. In a bad case, it may come back around month 30 but drop below again while "
              "you raise new birds.")
TWO_DIP_LINE = ("Your setup money is back to stay in about 24 to 32 months. It may come back around "
                "month 17 but drop below again while you raise new birds.")
SETUP_LOSS = "You could lose money: your setup money may not come back within 3 years."
SETUP_LOSS_STRONG = ("You could lose money: on these figures your setup money does not come back "
                     "within 3 years, even in a good case.")
LOSS = "You could lose money: in a bad case this farm costs more than it earns."
NOT_YET_BACK = ("Below zero because your setup money has not yet come back in the first year. See "
                "when it comes back below.")
DIPPED = ("Below zero because your setup money came back but dropped again while you raise new "
          "birds. See when it is back to stay below.")
BORROWED = ("No published figure for how long improved kienyeji lay was found. These figures are "
            "borrowed from layers and may be wrong for your birds.")


def sets(tmp_path_factory, name, rows, **kw):
    return fx.tables(tmp_path_factory.mktemp(name), rows, **kw)


@pytest.fixture(scope="module")
def plans(tmp_path_factory):
    out = {}

    def make(name, rows, kinds, **kw):
        out[name] = mc.count(fx.plan_input(kinds), sets(tmp_path_factory, name, rows, **kw))

    layers = {"layers": "day_old_chicks"}
    make("dip", fx.dip_rows(), layers)
    make("two_dip", fx.dip_rows(fx.TWO_DIP_SETUP), layers)
    make("ready", fx.ready_rows(), {"layers": "ready_to_lay"})
    make("broiler", fx.broiler_rows_set(), {"broilers": "day_old_chicks"})
    make("setup", fx.setup_fixture_rows(), layers)
    make("no_payback", fx.no_payback_rows(), layers)
    make("late", fx.late_payback_rows(), layers)
    make("keep_laying", fx.late_payback_rows(fx.KEEP_LAYING_WEEKS), layers)
    make("loss", fx.loss_rows(), {"broilers": "day_old_chicks"})
    make("mixed", fx.mixed_rows(), {"layers": "day_old_chicks", "broilers": "day_old_chicks"})
    make("kienyeji", fx.kienyeji_rows(), {"kienyeji": "day_old_chicks"}, borrowed=fx.KIENYEJI_BORROWED)
    return out


def net_thousands(plan, case, month):
    return plan.cases[case].whole[month - 1]["net"] / 1000


def total_thousands(plan, case, month):
    return plan.cases[case].whole[month - 1]["total"] / 1000


def one_place(days):
    return (Decimal(days.numerator) / Decimal(days.denominator) / (Decimal(365) / 12)
            ).quantize(D("0.1"), rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------- AC1: tables

# Each month's net is the requirements' figure to the nearest KES 1,000. The
# requirements' tables round each part-month themselves, so one cell can differ
# from the exact count by a rounding step: the ready-to-lay typical case's month
# 36 is -56 there and -56.507 exactly (it rounds to -57). Every net is checked
# strictly within KES 1,000 of the requirements' figure, and all but that one
# cell equal it after rounding; running totals are checked within KES 2,000
# (the requirements add up their rounded nets).
ROUNDING_EXCEPTIONS = {("ready", "typical", 36)}


def round_thousand(value):
    """The nearest whole thousand, a tie going away from zero."""
    magnitude = int(abs(value) + Fraction(1, 2))
    return magnitude if value >= 0 else -magnitude


def check_table(plan, name, nets, totals):
    for case in CASES:
        for month, expected in nets[case].items():
            exact = net_thousands(plan, case, month)
            assert abs(exact - expected) < 1, (name, case, month, float(exact), expected)
            if (name, case, month) not in ROUNDING_EXCEPTIONS:
                assert round_thousand(exact) == expected, (name, case, month, float(exact), expected)
        for month, expected in totals[case].items():
            assert abs(total_thousands(plan, case, month) - expected) < 2, (name, case, month)


@pytest.mark.parametrize("name,nets,totals", [
    ("dip", fx.DIP_NETS, fx.DIP_TOTALS),
    ("two_dip", fx.DIP_NETS, fx.DIP_TOTALS),
    ("ready", fx.READY_NETS, fx.READY_TOTALS)])
def test_ac1_month_by_month_net_and_total_match_the_requirements(plans, name, nets, totals):
    check_table(plans[name], name, nets, totals)


def test_ac1_the_setup_cost_is_each_fixtures_setup_cost(plans):
    for name, setup in (("dip", fx.DIP_SETUP), ("two_dip", fx.TWO_DIP_SETUP), ("ready", fx.READY_SETUP)):
        for case, expected in zip(CASES, setup):
            assert plans[name].cases[case].setup["total"] == expected * 1000


def test_ac1_broiler_setup_dipped_check_month_table_and_sale_months(plans):
    plan = plans["broiler"]
    cr = plan.cases["typical"]
    for month, net in fx.BROILER_NETS["typical"].items():
        assert net_thousands(plan, "typical", month) == net, month
    for month, total in fx.BROILER_TOTALS.items():
        assert total_thousands(plan, "typical", month) == total, month
    sale_days = [d for d, label in cr.types["broilers"].flows.events if label == "batch sold"]
    assert [mc.month_of(d) for d in sale_days][:8] == fx.BROILER_SALE_MONTHS
    assert [str(d) for d in sale_days][:8] == ["77/2", "223/2", "369/2", "515/2", "661/2", "807/2",
                                               "953/2", "1099/2"]  # days 38.5, 111.5 ... 549.5
    assert (cr.first_reach, cr.payback) == (11, 14)
    assert cr.first_year == -30000  # 520 less 550, in KES


# ------------------------------------------------------------ AC1: event months

EVENTS = {
    # dip: (first egg, sold, new chicks, new first egg, second sale) month and elapsed months
    "dip": {"good": [(5, "4.1"), (19, "18.4"), (19, "18.6"), (23, "22.8"), (38, "37.1")],
            "typical": [(5, "4.4"), (18, "17.5"), (18, "17.8"), (23, "22.2"), (36, "35.3")],
            "bad": [(5, "4.6"), (17, "16.6"), (18, "17.0"), (22, "21.6"), (34, "33.6")]},
    # ready to lay: (laying from arrival, sold, new chicks, new first egg, second sale)
    "ready": {"good": [(1, "0.0"), (15, "14.0"), (15, "14.3"), (19, "18.4"), (33, "32.7")],
              "typical": [(1, "0.0"), (14, "13.1"), (14, "13.4"), (18, "17.8"), (31, "30.9")],
              "bad": [(1, "0.0"), (13, "12.2"), (13, "12.7"), (18, "17.3"), (30, "29.2")]},
}
LATER_EVENTS = {  # the second flock's replacement chicks and the next first egg (the requirements' brackets)
    "dip": {"typical": [(36, "35.6")], "bad": [(35, "34.1")]},
    "ready": {"good": [(33, "32.9"), (38, "37.1")], "typical": [(32, "31.3"), (36, "35.6")],
              "bad": [(30, "29.7"), (35, "34.3")]},
}


@pytest.mark.parametrize("name", ["dip", "ready"])
@pytest.mark.parametrize("case", CASES)
def test_ac1_event_months_equal_the_requirements(plans, name, case):
    flocks = plans[name].cases[case].types["layers"].flocks
    days = [flocks[0]["first_egg"], flocks[0]["sale"], flocks[1]["arrival"], flocks[1]["first_egg"],
            flocks[1]["sale"]]
    got = [(mc.month_of(d), str(one_place(d))) for d in days]
    assert got == EVENTS[name][case]
    later = LATER_EVENTS[name].get(case)
    if later:
        days = [flocks[2]["arrival"]] + ([flocks[2]["first_egg"]] if len(later) == 2 else [])
        assert [(mc.month_of(d), str(one_place(d))) for d in days] == later


# --------------------------------------------------------------- AC1: the lines

def test_ac1_payback_line_dip_fixture_names_only_the_good_case_and_has_no_setup_loss(plans):
    plan = plans["dip"]
    assert plan.payback_line["text"] == DIP_LINE
    assert plan.payback_line["setup_loss"] is None
    assert plan.payback_line["dips"] == ["good"] and plan.payback_line["r"] == 18
    assert [plan.cases[c].dips for c in CASES] == [True, False, False]
    assert {c: plan.cases[c].payback for c in CASES} == {"good": 25, "typical": 29, "bad": 32}
    assert "about 18 to 32" not in plan.payback_line["text"]


def test_ac1_payback_line_ready_to_lay_names_the_bad_case_with_the_setup_loss_line(plans):
    plan = plans["ready"]
    assert plan.payback_line["text"] == READY_LINE
    assert plan.payback_line["setup_loss"] == SETUP_LOSS
    assert plan.payback_line["dips"] == ["bad"] and plan.payback_line["r"] == 30
    assert {c: plan.cases[c].payback for c in CASES} == {"good": 23, "typical": 27, "bad": None}
    assert [plan.cases[c].dips for c in CASES] == [False, False, True]


def test_ac1_payback_line_two_dip_variant_names_no_case_and_has_r_17(plans):
    plan = plans["two_dip"]
    assert plan.payback_line["text"] == TWO_DIP_LINE
    assert plan.payback_line["setup_loss"] is None
    assert plan.payback_line["dips"] == ["good", "typical"] and plan.payback_line["r"] == 17
    assert {c: plan.cases[c].payback for c in CASES} == {"good": 24, "typical": 28, "bad": 32}
    assert {c: plan.cases[c].first_reach for c in CASES} == {"good": 17, "typical": 18, "bad": 32}


def test_ac1_first_year_lines(plans):
    # dip and two-dip: every first-year case is below zero with the not-yet-back line
    for name in ("dip", "two_dip"):
        plan = plans[name]
        assert all(plan.cases[c].first_year < 0 for c in CASES)
        assert plan.first_year_lines == {c: NOT_YET_BACK for c in CASES}
        assert plan.profit_lines["total"] == {c: None for c in CASES}  # no loss line
    # first-year figures: 436 less 1,250 and so on, in thousands, to the requirements' rounding
    dip = plans["dip"]
    for case, setup, y12 in (("good", 1250, 436), ("typical", 1350, 218), ("bad", 1400, 79)):
        assert round(dip.cases[case].first_year / 1000) == y12 - setup
    ready = plans["ready"]
    assert ready.first_year_lines == {"good": NOT_YET_BACK, "typical": NOT_YET_BACK, "bad": SETUP_LOSS}
    for case, setup, y12 in (("good", 1500, 1000), ("typical", 1600, 770), ("bad", 1700, 600)):
        assert round(ready.cases[case].first_year / 1000) == y12 - setup


def test_ac1_the_broiler_check_is_run_as_a_rule_test_of_the_typical_first_year_line(plans):
    typical = plans["broiler"].cases["typical"]
    line = lines.first_year_line(
        {"first_year": typical.first_year, "profit_month": typical.cycle["total"]["profit"],
         "payback": typical.payback, "first_reach": typical.first_reach}, good_never_pays_back=False)
    assert line == DIPPED
    assert line != NOT_YET_BACK


def test_ac1_restock_lines_months_labels_and_a_from_the_good_case(plans):
    for name, months, spec in (("dip", [17, 34], fx.DIP_SPEC), ("ready", [12, 29], fx.READY_SPEC)):
        plan = plans[name]
        stock = plan.restocks
        assert [r["month"] for r in stock] == months
        assert [r["after_36"] for r in stock] == [False, True]  # the label only on the second line
        a = Fraction(80000) + Fraction(160000) * Fraction(18 * 7) / M   # the good case's own values
        b = Fraction(100000) + Fraction(170000) * Fraction(20 * 7) / M  # the bad case's
        assert all(r["good"] == a and r["bad"] == b for r in stock), name
        assert stock[0]["text"] == ("By about month %d (counted from when your first birds arrive) you "
                                    "will need about KES 742,700 to 882,500 for new chicks and feed." % months[0])
        assert stock[1]["text"] == ("By about month %d (counted from when your first birds arrive) you "
                                    "will need about KES 742,700 to 882,500 for new chicks and feed." % months[1])
        assert stock[0]["notes"] == ["the money from selling your old hens is not taken off"]
        assert stock[1]["notes"] == ["the money from selling your old hens is not taken off",
                                     "this includes months after the 3 years shown above"]
    # no third restock in either fixture
    assert len(plans["dip"].restocks) == 2 and len(plans["ready"].restocks) == 2


def test_ac1_the_ready_to_lay_flock_lays_from_month_1_in_every_case(plans):
    plan = plans["ready"]
    for case in CASES:
        flock = plan.cases[case].types["layers"].flocks[0]
        assert flock["first_egg"] == 0
        assert mc.month_of(flock["first_egg"]) == 1


def test_ac1_a_made_up_typical_only_series_names_the_typical_case():
    """Only the typical case first reaches its setup cost (month 7) and drops
    below it again before its back-to-stay month (13)."""
    setup = 1000
    series = {
        "good": [100 * m for m in range(1, 37)],
        "typical": [100, 200, 300, 400, 500, 600, 1050, 900, 900, 900, 900, 900]
        + [1050 + 50 * i for i in range(24)],
        "bad": [20 * m for m in range(1, 37)],
    }
    cases = {}
    for case, totals in series.items():
        assert len(totals) == 36
        reach, pay = mc.reach_and_payback(totals, setup)
        cases[case] = {"first_reach": reach, "payback": pay}
    assert cases["typical"] == {"first_reach": 7, "payback": 13}
    assert cases["good"] == {"first_reach": 10, "payback": 10}
    assert cases["bad"] == {"first_reach": None, "payback": None}
    line = lines.payback_line(cases)
    assert line["dips"] == ["typical"] and line["r"] == 7
    assert line["text"] == ("Your setup money is back to stay in about 10 to 13 months, or not within 3 "
                            "years in a bad case. In a typical case, it may come back around month 7 "
                            "but drop below again while you raise new birds.")
    assert line["setup_loss"] == SETUP_LOSS


def test_ac1_a_typical_only_dip_in_the_normal_forms():
    cases = {"good": {"first_reach": 20, "payback": 20}, "typical": {"first_reach": 15, "payback": 25},
             "bad": {"first_reach": 30, "payback": 30}}
    line = lines.payback_line(cases)
    assert line["text"] == ("Your setup money is back to stay in about 20 to 30 months. In a typical case, it "
                            "may come back around month 15 but drop below again while you raise new birds.")
    assert line["setup_loss"] is None


# ----------------------------------------------------------- AC2: the fixtures

def profit(plan, case, key="total"):
    return plan.cases[case].cycle[key]["profit"]


def test_ac2_setup_fixture_not_yet_back_beside_each_first_year_case_and_no_loss_line(plans):
    plan = plans["setup"]
    assert all(profit(plan, c) > 0 for c in CASES)
    assert all(plan.cases[c].first_year < 0 for c in CASES)
    assert all(plan.cases[c].payback is not None for c in CASES)
    assert plan.first_year_lines == {c: NOT_YET_BACK for c in CASES}
    assert plan.profit_lines["layers"] == {c: None for c in CASES}
    assert plan.payback_line["setup_loss"] is None


def test_ac2_no_payback_fixture_setup_loss_beside_the_bad_case_and_the_payback_line(plans):
    plan = plans["no_payback"]
    assert all(profit(plan, c) >= 0 for c in CASES)
    assert plan.cases["bad"].payback is None and plan.cases["bad"].first_reach is None
    assert plan.cases["typical"].payback is not None and plan.cases["good"].payback is not None
    assert plan.first_year_lines == {"good": NOT_YET_BACK, "typical": NOT_YET_BACK, "bad": SETUP_LOSS}
    assert plan.profit_lines["total"] == {c: None for c in CASES}  # no loss line beside monthly profit
    assert plan.payback_line["text"] == ("Your setup money comes back in about 16 to 28 months, or not "
                                         "within 3 years in a bad case.")
    assert plan.payback_line["setup_loss"] == SETUP_LOSS
    assert NOT_YET_BACK not in [plan.first_year_lines["bad"]]  # never beside a case that does not pay back


def test_ac2_late_payback_fixture_follows_the_flock_cycle(plans):
    plan, keep = plans["late"], plans["keep_laying"]
    first_flock_sale = plan.cases["typical"].types["layers"].flocks[0]["sale"]
    sale_month = mc.month_of(first_flock_sale)
    assert sale_month == 18
    # typical pays back only after the first flock's spent hens are sold ...
    assert plan.cases["typical"].payback == 28 > sale_month
    assert keep.cases["typical"].payback == 20  # ... though it would have by month 20 if they kept laying
    # ... and the bad case would pay back within 36 months if the hens kept laying, but does not
    assert keep.cases["bad"].payback == 25
    assert plan.cases["bad"].payback is None
    assert plan.first_year_lines["bad"] == SETUP_LOSS
    assert plan.payback_line["text"].endswith("drop below again while you raise new birds.")
    assert "not within 3 years in a bad case" in plan.payback_line["text"]
    assert plan.payback_line["setup_loss"] == SETUP_LOSS


@pytest.mark.parametrize("name,spec", [
    ("setup", fx.BASE_LAYER), ("no_payback", fx.BASE_LAYER), ("late", fx.BASE_LAYER),
    ("kienyeji", fx.KIENYEJI_SPEC)])
def test_ac2_running_totals_equal_an_independent_step_by_step_count(plans, name, spec):
    """The cycle fixtures with no deaths, checked against a count that steps
    through the days on its own (no code shared with the count)."""
    for case in CASES:
        oracle = fx.oracle_totals(spec, case)
        for month in range(1, 37):
            assert plans[name].cases[case].whole[month - 1]["total"] == oracle[month - 1], (name, case, month)


def test_ac2_loss_fixture_loss_line_beside_each_monthly_profit_case_below_zero(plans):
    plan = plans["loss"]
    assert profit(plan, "bad", "broilers") < 0
    assert profit(plan, "typical", "broilers") > 0 and profit(plan, "good", "broilers") > 0
    assert plan.profit_lines["broilers"] == {"good": None, "typical": None, "bad": LOSS}
    assert plan.profit_lines["total"]["bad"] == LOSS
    assert plan.first_year_lines["bad"] == LOSS  # a running loss: the loss line, not the setup-loss line
    assert plan.cases["bad"].first_year < 0
    assert plan.cases["bad"].cycle["broilers"]["profit"] < 0


def test_ac2_mixed_fixture_bad_broiler_loss_but_the_whole_plan_total_above_zero(plans):
    plan = plans["mixed"]
    assert profit(plan, "bad", "broilers") < 0 and profit(plan, "bad", "total") > 0
    assert plan.profit_lines["broilers"]["bad"] == LOSS      # beside the broiler's own bad case
    assert plan.profit_lines["total"]["bad"] is None         # the whole plan is not a running loss
    assert plan.profit_lines["layers"]["bad"] is None
    # the line beside each whole-plan first-year case follows the whole plan's total profit and payback
    assert plan.cases["bad"].payback is None and plan.first_year_lines["bad"] == SETUP_LOSS
    assert plan.first_year_lines["typical"] == NOT_YET_BACK
    assert plan.first_year_lines["good"] is None and plan.cases["good"].first_year >= 0
    # one first-year figure and one payback line for the whole plan, summed from day 0
    typical = plan.cases["typical"]
    assert typical.whole[11]["total"] == sum(typical.series[k][i]["net"] for k in ("layers", "broilers")
                                             for i in range(12))
    assert typical.setup["total"] == 1000000 + 350000


def test_ac2_mix_total_label_names_the_month_from_which_every_type_sells(plans):
    labels = plans["mixed"].labels
    assert labels["total"] == ("Whole plan, per month from about month 5, when the layers start laying: "
                               "the average over each type's cycle")
    assert labels["total_start_month"] == 5
    assert labels["layers"].startswith("per month from about month 5, when the hens start laying: the "
                                       "average over a whole flock cycle (")
    assert labels["layers"].endswith("income less running costs; the setup cost is not taken away")
    assert labels["broilers"].startswith("per month from about week 6, the first sale: the average over a "
                                         "year of batches, empty weeks included;")
    assert labels["first_year"] == "first year: income less running costs and less the setup cost"


def test_ac2_kienyeji_fixture_borrowed_values_are_marked_low_and_the_line_is_present(plans):
    plan = plans["kienyeji"]
    assert plan.borrowed_line == BORROWED
    assert plan.borrowed_values == sorted(fx.KIENYEJI_BORROWED)
    for vid in fx.KIENYEJI_BORROWED:
        assert plan.tables.borrowed(vid) and plan.tables.confidence(vid) == "low"
        assert plan.tables.sources[vid]["confidence"] == "low"
    assert plans["dip"].borrowed_line is None
    assert plans["dip"].borrowed_values == []


def test_ac2_kienyeji_one_first_egg_time_everywhere_old_hens_at_the_mature_bird_price(plans):
    plan = plans["kienyeji"]
    for case in CASES:
        flocks = plan.cases[case].types["kienyeji"].flocks
        first_egg_days = {f["first_egg"] - f["arrival"] for f in flocks}
        assert first_egg_days == {22 * 7}  # about 22 weeks in every case, for every flock
    assert plan.labels["kienyeji"].startswith("per month from about month 6, when the hens start laying")
    # the budget check runs its rearing costs to the same 22 weeks: 154 days of rearing
    need = plan.cases["typical"].need["types"]["kienyeji"]
    assert need == 150 * 1000 + 155 * 1000 * Fraction(154) / M
    # the old hens are sold at the kienyeji mature-bird price (1,000 / 900 / 800 a bird)
    for case, price in zip(CASES, (1000, 900, 800)):
        sale = [a for k, i, d, a in plan.cases[case].types["kienyeji"].flows.once if i == "hens"][0]
        assert sale == 1000 * price


def test_ac2_every_money_figure_names_its_oldest_month_and_every_feed_price_its_bag(plans):
    plan = plans["dip"]
    assert all(f.oldest_month == "2026-12" for f in plan.figures.values())
    assert plan.oldest_month == "2026-12"
    assert {p["label"] for p in plan.feed_prices} == {"per 50 kg bag"}
    assert [p["phase"] for p in plan.feed_prices] == ["rearing", "laying"]


def test_a_label_never_names_a_start_earlier_than_the_first_sales(plans):
    """Komy's ruling (2026-12-12): the label's start month is the month the
    first sales fall in (ADR-017 (2)), in every case and for every type."""
    for name, kind in (("dip", "layers"), ("ready", "layers"), ("kienyeji", "kienyeji")):
        plan = plans[name]
        first_sales = [mc.month_of(plan.cases[c].types[kind].first_sale_day) for c in CASES]
        start = int(plan.labels[kind].split("about month ")[1].split(",")[0])
        assert start == mc.month_of(plan.cases["typical"].types[kind].first_sale_day)
        assert start >= min(first_sales) or start == 1
    assert plans["dip"].labels["layers"].startswith("per month from about month 5,")   # 18, 19, 20 weeks: month 5
    assert plans["ready"].labels["layers"].startswith("per month from about month 1,")  # laying from arrival
    assert plans["kienyeji"].labels["kienyeji"].startswith("per month from about month 6,")  # 22 weeks = day 154
    assert plans["broiler"].labels["broilers"].startswith("per month from about week 6,")
