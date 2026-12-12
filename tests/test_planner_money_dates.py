"""T-037 (I-002 TASK-018), AC6 (VER-032 count part): each figure carries the
oldest month among its values, exactly the figures more than 6 whole months
old are flagged on a moved clock, each feed price names its bag size, a figure
needing a no-source value (and every figure derived from it) has no number,
money is shown to KES 100 half up and a two-ended range is rounded outward.
Pure arithmetic on made-up tables in a temporary folder."""
from datetime import date, datetime, timezone
from fractions import Fraction

import pytest

from apps.planner import money_count as mc
from apps.planner import money_lines as lines
from tests import planner_money_fixtures as fx

LAYERS = {"layers": "day_old_chicks"}
# months last checked, by kind of value (a value id or an item name)
MONTHS = {
    "house_cost_m2": "2026-03", "equipment_bird": "2026-03", "place_cost_m2": "2026-03",
    "chick_price": "2026-11", "egg_price": "2026-06", "spent_hen_price": "2026-05",
    "feed_bag_price": "2026-10", "feed_bag_kg": "2026-10",
}
DEFAULT = "2026-09"


@pytest.fixture(scope="module")
def dated(tmp_path_factory):
    return fx.tables(tmp_path_factory.mktemp("dated"), fx.dip_rows(), month=DEFAULT, months=MONTHS)


def plan_at(money, today):
    return mc.count(fx.plan_input(LAYERS), money, today=today)


# ---------------------------------------------------------- the oldest month

def test_ac6_each_figure_carries_the_oldest_month_among_its_values(dated):
    plan = plan_at(dated, date(2026, 12, 12))
    f = plan.figures
    # setup: only the setup values (all checked in 2026-03)
    for name in ("setup:houses", "setup:places", "setup:equipment", "setup:total"):
        assert f[name].oldest_month == "2026-03", name
    # income and profit use the spent-hen price (2026-05, the oldest of its values)
    for name in ("income:layers", "income:total", "profit:layers", "profit:total"):
        assert f[name].oldest_month == "2026-05", name
    # running cost: the feed price (2026-10) and the performance values (2026-09)
    assert f["running:layers:feed"].oldest_month == "2026-09"
    assert f["running:layers:chicks"].oldest_month == "2026-09"
    # a restock line uses chicks, running costs and times, not the spent-hen price or the setup
    for name in ("restock:layers:1", "restock:layers:2"):
        assert f[name].oldest_month == "2026-09"
    # the money needed uses the setup too; the first-year figure and the payback use everything
    assert f["money_needed"].oldest_month == "2026-03"
    for name in ("first_year", "payback", "first_reach"):
        assert f[name].oldest_month == "2026-03"
    # the money warning's month is the oldest in the plan
    assert plan.oldest_month == "2026-03"
    assert [r["oldest_month"] for r in plan.restocks] == ["2026-09", "2026-09"]


def test_ac6_exactly_the_figures_more_than_6_whole_months_old_are_flagged(dated):
    plan = plan_at(dated, date(2026, 12, 12))
    flagged = {name for name, fig in plan.figures.items() if fig.flagged}
    assert flagged == {"setup:houses", "setup:places", "setup:equipment", "setup:total",
                       "income:layers", "income:total", "profit:layers", "profit:total",
                       "first_year", "payback", "first_reach", "money_needed"}
    # 2026-05 is 7 months before December: flagged; 2026-06 is 6: not; 2026-09 is 3: not
    assert mc.is_old("2026-05", date(2026, 12, 1)) and not mc.is_old("2026-06", date(2026, 12, 31))
    assert not plan.figures["restock:layers:1"].flagged and not plan.restocks[0]["flagged"]
    assert plan.money_warning_flagged is True


def test_ac6_a_moved_clock_moves_the_flags(dated):
    # on 2027-03-31 the restock values (2026-09) are 6 months old: still not flagged; on 2027-04-01, 7: flagged
    assert not plan_at(dated, date(2027, 3, 31)).figures["restock:layers:1"].flagged
    assert plan_at(dated, date(2027, 4, 1)).figures["restock:layers:1"].flagged
    assert plan_at(dated, date(2027, 4, 1)).restocks[1]["flagged"]
    # earlier, in 2026-11, only the 2026-03 setup values were more than 6 months old
    early = plan_at(dated, date(2026, 11, 20))
    assert {n for n, f in early.figures.items() if f.flagged} == {
        "setup:houses", "setup:places", "setup:equipment", "setup:total", "first_year", "payback",
        "first_reach", "money_needed"}
    assert not early.figures["income:layers"].flagged   # 2026-05 is 6 whole months before 2026-11


def test_ac6_the_default_clock_is_kenya_time(dated, monkeypatch):
    now = datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc)   # 01:30 on 1 January in Kenya
    assert mc.kenya_today(now) == date(2027, 1, 1)
    monkeypatch.setattr(mc, "kenya_today", lambda now=None: date(2027, 6, 1))
    assert mc.count(fx.plan_input(LAYERS), dated).today == date(2027, 6, 1)


def test_ac6_every_feed_price_names_its_bag_size(dated):
    plan = plan_at(dated, date(2026, 12, 12))
    assert [(p["type"], p["phase"], p["label"], p["bag_kg"]) for p in plan.feed_prices] == [
        ("layers", "rearing", "per 50 kg bag", "50"), ("layers", "laying", "per 50 kg bag", "50")]
    assert all(p["month_checked"] == "2026-10" and not p["flagged"] for p in plan.feed_prices)
    assert dated.sources["feed_bag_price|layers|rearing"]["bag_kg"] == "50"


# ------------------------------------------------------------ no source

ALL_DERIVED_FROM_INCOME = {"income:layers", "income:total", "profit:layers", "profit:total",
                           "first_year", "payback", "first_reach"}


def test_ac6_a_figure_needing_a_no_source_value_has_no_number_and_so_has_every_figure_derived_from_it(
        tmp_path):
    money = fx.tables(tmp_path, fx.dip_rows(), no_source={"egg_price|layers|-"})
    plan = plan_at(money, date(2026, 12, 12))
    nothing = {name for name, fig in plan.figures.items() if fig.no_figure}
    assert nothing == ALL_DERIVED_FROM_INCOME
    for name in nothing:
        assert plan.figures[name].values is None and plan.display(name) is None
    # the figures that do not need it keep their numbers
    for name in ("setup:total", "money_needed", "running:layers:feed", "restock:layers:1"):
        assert not plan.figures[name].no_figure and plan.display(name) is not None
    # the lines: the no-figure line instead of the payback line, nothing beside a number that is not there
    assert plan.payback_line == {"text": lines.NO_FIGURE, "setup_loss": None, "dips": [], "r": None}
    assert plan.first_year_lines == {"good": None, "typical": None, "bad": None}
    assert plan.profit_lines["layers"] == {"good": None, "typical": None, "bad": None}
    assert plan.restocks[0]["text"].startswith("By about month 17")   # the restock line needs no income


def test_ac6_a_no_source_feed_price_blocks_the_costs_that_need_it_and_not_the_income(tmp_path):
    money = fx.tables(tmp_path, fx.dip_rows(), no_source={"feed_bag_price|layers|rearing"})
    plan = plan_at(money, date(2026, 12, 12))
    nothing = {name for name, fig in plan.figures.items() if fig.no_figure}
    assert {"running:layers:feed", "running:layers:total", "running:total", "profit:layers", "first_year",
            "payback", "money_needed", "restock:layers:1", "restock:layers:2"} <= nothing
    assert not nothing & {"income:layers", "income:total", "setup:total", "running:layers:labour"}
    assert plan.restocks[0]["text"] == lines.NO_FIGURE and plan.restocks[0]["no_figure"] is True
    assert plan.payback_line["text"] == lines.NO_FIGURE


def test_ac6_a_no_source_value_never_reads_as_a_number(tmp_path):
    money = fx.tables(tmp_path, fx.dip_rows(), no_source={"egg_price|layers|-"})
    assert money.no_source("egg_price", "layers")
    assert money.raw("egg_price", "layers", "-", "bad") == "no source"
    assert not money.no_source("spent_hen_price", "layers")


# ------------------------------------------------------------- display

def test_ac6_money_is_shown_to_the_nearest_100_half_up():
    half_up = lines.half_up_100
    assert [half_up(x) for x in (0, 49, 50, 99, 100, 149, 150, 249, 250, 251)] == \
        [0, 0, 100, 100, 100, 100, 200, 200, 300, 300]
    assert half_up(Fraction(14999, 100)) == 100 and half_up(Fraction(15001, 100)) == 200
    assert half_up(-149) == -100 and half_up(-150) == -200   # a tie goes away from zero
    assert lines.kes(1250000) == "1,250,000"


def test_ac6_a_two_ended_range_is_rounded_outward():
    out = lines.outward_100
    assert out(742794.5, 882465.75) == (742700, 882500)
    assert out(100, 200) == (100, 200)          # ends already on a hundred stay
    assert out(Fraction(1, 100), Fraction(1, 100)) == (0, 100)
    assert out(0, Fraction(9233, 100)) == (0, 100)


def test_ac6_nothing_is_rounded_before_display(dated):
    plan = plan_at(dated, date(2026, 12, 12))
    exact = plan.figures["first_year"].values["good"]
    assert isinstance(exact, Fraction) and exact.denominator != 1     # an exact fraction, not a rounded money
    assert plan.display("first_year")["good"] == lines.half_up_100(exact) == -814200
    assert plan.display("setup:total") == {"bad": 1400000, "typical": 1350000, "good": 1250000}
    restock = plan.figures["restock:layers:1"].values
    assert restock["good"].denominator != 1
    assert plan.display("restock:layers:1") == {"good": 742700, "bad": 882500}   # outward, not half up
    assert plan.display("payback") == {"bad": 32, "typical": 29, "good": 25}       # months are whole


def test_ac6_the_rounding_is_one_rule_for_every_case_shown(dated):
    plan = plan_at(dated, date(2026, 12, 12))
    shown = plan.display("running:total")
    for case, value in plan.figures["running:total"].values.items():
        assert shown[case] == lines.half_up_100(value) and shown[case] % 100 == 0


def test_ac6_a_value_of_a_phase_the_figure_does_not_use_does_not_date_it(tmp_path):
    """The laying feed price is older than everything else; a restock covers the rearing only, and
    the money needed runs to the first egg, so neither is dated by it. The running feed cost, which
    averages the whole cycle, is."""
    money = fx.tables(tmp_path, fx.dip_rows(), month="2026-11",
                      months={"feed_bag_price|layers|laying": "2026-01"})
    plan = plan_at(money, date(2026, 12, 12))
    assert plan.figures["restock:layers:1"].oldest_month == "2026-11"
    assert not plan.figures["restock:layers:1"].flagged
    assert plan.figures["money_needed"].oldest_month == "2026-11"
    assert plan.figures["running:layers:feed"].oldest_month == "2026-01"
    assert plan.figures["running:layers:feed"].flagged
    assert plan.figures["first_year"].oldest_month == "2026-01"
    assert plan.oldest_month == "2026-01"


def test_ac6_a_no_source_value_of_an_unused_phase_does_not_block_the_figure(tmp_path):
    money = fx.tables(tmp_path, fx.dip_rows(), no_source={"feed_bag_price|layers|laying"})
    plan = plan_at(money, date(2026, 12, 12))
    assert not plan.figures["restock:layers:1"].no_figure and not plan.figures["money_needed"].no_figure
    assert plan.figures["running:layers:feed"].no_figure and plan.figures["first_year"].no_figure
