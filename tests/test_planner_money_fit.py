"""T-037 (I-002 TASK-018), AC3 (money needed counts the birds bought) and AC5
(the money fit and the combined land-and-money cut). Pure arithmetic on made-up
tables written into a temporary folder: no database, no network."""
from fractions import Fraction
from math import floor

import pytest

from apps.planner import fit_engine, money_count as mc, money_fit as mf, money_lines as lines
from apps.planner.fit_tables import TableSet
from tests import planner_money_fixtures as fx
from tests.planner_fit_fixtures import BASE

M = Fraction(365, 12)
CASES = ("good", "typical", "bad")


# ---------------------------------------------------------------- AC3

@pytest.fixture(scope="module")
def money(tmp_path_factory):
    return fx.tables(tmp_path_factory.mktemp("money"), fx.money_rows())


@pytest.fixture(scope="module")
def without_purchase(tmp_path_factory):
    return fx.tables(tmp_path_factory.mktemp("money_no_purchase"), fx.money_rows(drop_purchase=True))


def plan_a():
    return fx.plan_input({"layers": "ready_to_lay"}, fx.MONEY_BIRDS)


def plan_b():
    return fx.plan_input({"kienyeji": "day_old_chicks"}, fx.MONEY_BIRDS)


def plan_c():
    a, b = plan_a(), plan_b()
    return mc.PlanInput({**a.types, **b.types}, 0)


def cents(value):
    return round(Fraction(value) * 100) / 100


def test_ac3_a_ready_to_lay_plan_counts_the_birds_bought_on_day_0(money):
    need, no_figure = mf.needs(plan_a(), money)
    assert not no_figure
    # setup 1,500 / 1,600 / 1,700 and birds bought 800 / 850 / 900 on day 0, laying from arrival
    assert [need[c] for c in CASES] == [Fraction(2300), Fraction(2450), Fraction(2600)]
    reads, missing = {}, set()
    for case, purchase in zip(CASES, (800, 850, 900)):
        result = mc.CaseResult(case, plan_a(), money, reads, missing, need_only=True)
        flows = result.types["layers"].flows
        assert result.types["layers"].first_sale_day == 0   # the running-cost window is empty
        assert result.need["types"]["layers"] == purchase   # and the purchase is still counted
        assert result.need["setup"] == {"good": 1500, "typical": 1600, "bad": 1700}[case]
        assert [a for k, i, d, a in flows.once if i == "birds_bought"] == [purchase]


def test_ac3_a_ready_to_lay_plan_does_not_fit_a_budget_of_2000(money):
    need, _ = mf.needs(plan_a(), money)
    assert not mf.money_fits(need, 2000)
    more = mf.money_about_more(need, 2000)
    assert (more["good"], more["bad"]) == (300, 600)  # about X more runs from 300 to 600
    assert more["text"] == "about KES 300 to 600 more"
    assert mf.money_fits(need, 2600) and not mf.money_fits(need, Fraction(2599))


def test_ac3_a_day_old_plan_needs_the_setup_the_chicks_and_the_rearing_to_the_first_egg(money):
    need, _ = mf.needs(plan_b(), money)
    days = Fraction(140)   # first egg 140 days after arrival in every case
    assert days / M == Fraction(1680, 365)  # 4.6027 months
    expected = [1000 + 200 + 100 * days / M, 1100 + 220 + 110 * days / M, 1200 + 240 + 120 * days / M]
    assert [need[c] for c in CASES] == expected     # exact, not rounded
    assert [float(cents(need[c])) for c in CASES] == [1660.27, 1826.30, 1992.33]
    assert need["good"] != cents(need["good"])      # nothing was rounded before display
    assert not mf.money_fits(need, 1900)
    more = mf.money_about_more(need, 1900)
    assert more["good"] == 0                       # 1,660.27 is under the budget
    assert more["bad"] == need["bad"] - 1900 and float(cents(more["bad"])) == 92.33
    assert more["text"] == "up to about KES 100 more"


def test_ac3_a_mix_adds_both_plans_with_no_sales_income_taken_off(money):
    need_a, _ = mf.needs(plan_a(), money)
    need_b, _ = mf.needs(plan_b(), money)
    need_c, _ = mf.needs(plan_c(), money)
    assert [need_c[c] for c in CASES] == [need_a[c] + need_b[c] for c in CASES]
    assert [float(cents(need_c[c])) for c in CASES] == [3960.27, 4276.30, 4592.33]
    # money for each type runs to its own first sales: layers (ready) day 0, kienyeji day 140
    result = mc.CaseResult("bad", plan_c(), money, {}, set(), need_only=True)
    assert result.types["layers"].first_sale_day == 0
    assert result.types["kienyeji"].first_sale_day == 140
    assert result.need["types"]["layers"] == 900


def test_ac3_with_the_purchase_left_out_the_build_asserts_does_not_fit_and_fails(money, without_purchase):
    need, _ = mf.needs(plan_a(), money)
    mf.assert_does_not_fit(need, 2000)  # the count that keeps the purchase says "does not fit"
    short, _ = mf.needs(plan_a(), without_purchase)
    assert short["bad"] == 1700 and mf.money_fits(short, 2000)   # leaving the purchase out would "fit"
    with pytest.raises(AssertionError):                           # so the build fails
        mf.assert_does_not_fit(short, 2000)
    # the same for the day-old plan: the chicks (200 / 220 / 240) are part of the need
    need_b, _ = mf.needs(plan_b(), money)
    assert need_b["bad"] - 240 < 1900 < need_b["bad"]


# ---------------------------------------------------------------- AC5

@pytest.fixture(scope="module")
def linear(tmp_path_factory):
    return fx.tables(tmp_path_factory.mktemp("linear"), fx.linear_rows())


def run(linear, land, birds, budget, unit="metres"):
    return mf.plan(unit, land[0], land[1], birds, budget, money=linear,
                   **dict(BASE, flock_start="ready_to_lay"))


def need_of(birds, case_index):
    return sum(n * fx.LINEAR_NEED[k][case_index] for k, n in birds.items())


def largest_share_fitting_both(land, asked, budget, minimums=None):
    """A plain scan, sharing nothing with the cut search: every share k / n,
    from the whole down, each type at floor(share x asked); land asked of the
    land engine on its own (all asked fits), money from the per-bird needs."""
    shares = sorted({Fraction(k, n) for n in asked.values() for k in range(1, n + 1)}, reverse=True)
    for share in shares:
        cut = {k: floor(share * n) for k, n in asked.items()}
        floors = {k: fit_engine.smallest_birds(TableSet(), k) for k in cut}
        if any(cut[k] < floors[k] for k in cut):   # 20 birds and the smallest house (broilers: 64)
            return None
        land_ok = fit_engine.plan("metres", land[0], land[1], cut,
                                  **dict(BASE, flock_start="ready_to_lay"))["case"] == 1
        if land_ok and need_of(cut, 2) <= budget:
            return cut
    return None


BIG = (60, 40)  # land far larger than the houses need


def test_ac5_budget_below_the_low_end_gets_the_birds_the_money_covers_at_the_high_end(linear):
    # 200 layers: need 20,000 / 22,000 / 24,000. A budget of 15,000 covers floor(15,000 / 120) = 125 birds.
    result = run(linear, BIG, {"layers": 200}, 15000)
    assert result["case"] == 2 and result["birds"] == {"layers": 125} and result["share"] == "5/8"
    assert result["money"]["needed_asked"] == {"good": 20000, "typical": 22000, "bad": 24000}
    assert result["money"]["needed_placed"]["bad"] == 15000
    more = result["money"]["about_more"]
    assert (more["good"], more["bad"]) == (5000, 9000)
    assert more["text"] == "about KES 5,000 to 9,000 more"
    assert result["land_about_more"] is None


def test_ac5_a_budget_between_the_low_and_high_ends_is_not_enough(linear):
    result = run(linear, BIG, {"layers": 200}, 22000)
    # 22,000 covers the typical need and the good need, but the money fits only at the bad (high) end:
    assert result["money"]["fits_asked"] is False
    assert result["case"] == 2 and result["birds"] == {"layers": 183} and result["share"] == "183/200"
    more = result["money"]["about_more"]
    assert (more["good"], more["bad"]) == (0, 2000)       # the good end is 0: "up to about KES N more"
    assert more["text"] == "up to about KES 2,000 more"


def test_ac5_a_budget_at_or_above_the_high_end_fits_everything_asked(linear):
    for budget in (24000, 30000):
        result = run(linear, BIG, {"layers": 200}, budget)
        assert result["case"] == 1 and result["birds"] == {"layers": 200} and result["share"] == "1/1"
        assert result["money"]["fits_asked"] is True and result["money"]["about_more"] is None
    result = run(linear, BIG, {"layers": 200}, Fraction(23999))
    assert result["case"] == 2 and result["birds"] == {"layers": 199}


def test_ac5_money_too_small_for_the_smallest_plan_is_case_3_for_the_birds_asked(linear):
    result = run(linear, BIG, {"layers": 200}, 1000)    # 20 birds already need 2,400
    assert result["case"] == 3 and result["birds"] == {"layers": 200} and result["share"] == "1/1"
    assert result["money"]["about_more"]["text"] == "about KES 19,000 to 23,000 more"


def test_ac5_both_land_and_money_limit_the_cut_is_the_largest_share_fitting_both(linear):
    land = (15, 8)   # the land alone fits 180 of 200 layers (the engine's own fixture style)
    assert fit_engine.plan("metres", 15, 8, {"layers": 200}, **dict(BASE, flock_start="ready_to_lay"))["birds"] \
        == {"layers": 180}
    # money alone would allow 183, so the land is the tighter limit; both about-more lines are present
    result = run(linear, land, {"layers": 200}, 22000)
    assert result["case"] == 2 and result["birds"] == {"layers": 180}
    assert result["land_about_more"] == {"kind": "side", "side": "longer", "amount": 2, "unit": "m",
                                         "area": 16, "area_unit": "m2"}
    assert result["money"]["about_more"]["text"] == "up to about KES 2,000 more"
    # money allows 170 of 200 at 20,400; now the money is the tighter limit
    result = run(linear, land, {"layers": 200}, 20400)
    assert result["case"] == 2 and result["birds"] == {"layers": 170} and result["share"] == "17/20"
    assert result["land_about_more"]["amount"] == 2
    assert result["money"]["about_more"]["text"] == "up to about KES 3,600 more"


@pytest.mark.parametrize("land,asked,budget", [
    ((15, 8), {"layers": 200}, 22000), ((15, 8), {"layers": 200}, 20400), ((16, 9), {"layers": 200}, 22000),
    ((14, 8), {"layers": 200}, 18000), ((60, 40), {"layers": 200}, 15000),
    ((60, 40), {"layers": 200, "kienyeji": 100}, 30000), ((60, 40), {"layers": 200, "kienyeji": 100}, 36000),
    ((30, 14), {"layers": 200, "kienyeji": 100}, 36000), ((30, 14), {"layers": 200, "kienyeji": 100}, 26000)])
def test_ac5_the_cut_equals_the_largest_fitting_share_whatever_the_search(linear, land, asked, budget):
    expected = largest_share_fitting_both(land, asked, budget)
    result = run(linear, land, asked, budget)
    if need_of(asked, 2) <= budget and fit_engine.plan(
            "metres", land[0], land[1], asked, **dict(BASE, flock_start="ready_to_lay"))["case"] == 1:
        assert result["case"] == 1 and result["birds"] == asked
    elif expected is None:
        assert result["case"] == 3 and result["birds"] == asked
    else:
        assert result["case"] == 2 and result["birds"] == expected
        assert need_of(result["birds"], 2) <= budget


def test_ac5_a_mix_is_cut_by_the_same_share_rounded_down_on_money(linear):
    # layers 200 (bad need 120 each) and kienyeji 100 (140 each) = 38,000 at the high end; a budget of
    # 30,000 is under even the good-case need of 32,000. The largest k/200 or k/100 share that fits:
    # 157/200 gives 157 layers and 78 kienyeji = 18,840 + 10,920 = 29,760; 158/200 gives 158 and 79 = 30,020.
    result = run(linear, BIG, {"layers": 200, "kienyeji": 100}, 30000)
    assert result["case"] == 2 and result["birds"] == {"layers": 157, "kienyeji": 78}
    assert result["share"] == "157/200"
    assert result["money"]["needed_placed"]["bad"] == 29760
    more = result["money"]["about_more"]
    assert (more["good"], more["bad"]) == (2000, 8000)
    assert more["text"] == "about KES 2,000 to 8,000 more"


def test_ac5_the_money_about_more_is_one_range_good_to_bad_rounded_outward():
    assert lines.about_more_money(Fraction(30050), Fraction(60049)) == "about KES 30,000 to 60,100 more"
    assert lines.about_more_money(Fraction(0), Fraction(923287, 10000)) == "up to about KES 100 more"
    assert lines.about_more_money(Fraction(-50), Fraction(10)) == "up to about KES 100 more"  # never below 0
    assert lines.about_more_money(Fraction(300), Fraction(600)) == "about KES 300 to 600 more"


def test_ac5_a_value_with_no_source_gives_no_money_fit_figure(tmp_path):
    rows = fx.linear_rows()
    money = fx.tables(tmp_path, rows, no_source={"ready_bird_price|layers|-"})
    result = mf.plan("metres", 60, 40, {"layers": 200}, 15000, money=money,
                     **dict(BASE, flock_start="ready_to_lay"))
    assert result["money"]["no_figure"] is True
    assert result["money"]["needed_asked"] is None and result["money"]["about_more"] is None
    # money cannot decide the cut, so only the land does: all 200 fit this land
    assert result["case"] == 1 and result["birds"] == {"layers": 200}


def test_ac5_a_broiler_mix_cut_under_the_smallest_house_is_case_3_and_the_scan_agrees(linear):
    """200 layers and 100 broilers: the largest share the money covers (18,000 at the high end) is
    56 / 100 for the broilers, over the 20-bird floor but under the 64 the smallest broiler house
    holds, so the plan is for the birds asked (case 3). A scan that only applied the 20-bird floor
    would call it case 2; the scan here uses the smallest house too."""
    asked = {"layers": 200, "broilers": 100}
    assert fit_engine.smallest_birds(TableSet(), "broilers") == 64
    assert 20 <= 56 < 64  # the two floors differ here
    assert largest_share_fitting_both(BIG, asked, 18000) is None
    result = run(linear, BIG, asked, 18000)
    assert result["case"] == 3 and result["birds"] == asked
    assert result["money"]["about_more"]["text"] == "about KES 8,000 to 14,000 more"
    # with 20,000 the share 5/8 gives 125 layers and 62 broilers: still under 64; with 21,000, 131 and 65
    assert run(linear, BIG, asked, 20000)["case"] == 3
    ok = run(linear, BIG, asked, 21000)
    assert ok["case"] == 2 and ok["birds"] == largest_share_fitting_both(BIG, asked, 21000)
    assert ok["birds"]["broilers"] >= 64
