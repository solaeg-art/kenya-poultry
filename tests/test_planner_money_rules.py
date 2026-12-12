"""T-037 (I-002 TASK-018): rules of the count (ADR-017 (3), (4), (6), (10))
that the requirements' fixtures do not reach: deaths, young birds, a running
cost held only for the whole farm, and cases that fall out of order at run
time. Pure arithmetic on made-up tables in a temporary folder."""
from datetime import date
from fractions import Fraction

import pytest

from apps.planner import money_count as mc
from apps.planner import money_lines as lines
from tests import planner_money_fixtures as fx
from tests import planner_money_tables as pmt

M = Fraction(365, 12)
CASES = ("good", "typical", "bad")
TODAY = date(2026, 12, 12)


def count(money, kinds, **kw):
    return mc.count(fx.plan_input(kinds, **kw), money, today=TODAY)


def test_deaths_come_off_evenly_and_sales_count_the_survivors(tmp_path):
    spec = dict(fx.BASE_LAYER, rearing_death=10, laying_death=12)
    money = fx.tables(tmp_path, fx.layers_rows(spec, fx.SETUP_SETUP, "day_old_chicks"))
    plan = count(money, {"layers": "day_old_chicks"})
    for case, price, first_egg in zip(CASES, (350, 330, 310), (126, 133, 140)):
        tc = plan.cases[case].types["layers"]
        sale = [a for k, i, d, a in tc.flows.once if i == "hens"][0]
        assert sale == 1000 * Fraction(90, 100) * Fraction(88, 100) * price    # 792 hens survive
        rearing = {"good": 150, "typical": 155, "bad": 160}[case]
        income, cost = tc.flows.window(Fraction(0), Fraction(first_egg), skip=("birds_bought",))
        # the rearing days: the birds fall evenly from 1,000 to 900, so 950 on average
        assert sum(cost.values()) == Fraction(950) * Fraction(first_egg) / M * rearing
        assert income == {}


def test_young_birds_arrive_at_their_age_and_lay_a_first_egg_age_later(tmp_path):
    spec = dict(fx.BASE_LAYER, young=(400, 450, 500), arrival_young=8, rearing_death=7)
    money = fx.tables(tmp_path, fx.layers_rows(spec, fx.SETUP_SETUP, "young_birds"))
    plan = count(money, {"layers": "young_birds"})
    for case, young, egg_w, spent_w in zip(CASES, (400, 450, 500), (18, 19, 20), (80, 76, 72)):
        flock = plan.cases[case].types["layers"].flocks[0]
        assert flock["first_egg"] == (egg_w - 8) * 7           # counted from the table's arrival age
        assert flock["sale"] == (spent_w - 8) * 7              # the spent age is the birds' age
        bought = [a for k, i, d, a in plan.cases[case].types["layers"].flows.once if i == "birds_bought"]
        assert bought == [1000 * young]
        # only the rest of the rearing is exposed to deaths: 7 percent x 77 / 133 days (typical)
    typical = plan.cases["typical"].types["layers"]
    alive = 1000 * (1 - Fraction(7, 100) * Fraction(77, 133))
    sale = [a for k, i, d, a in typical.flows.once if i == "hens"][0]
    assert sale == alive * 330   # no laying-year deaths in this spec
    # later flocks are reared from day-old chicks whatever the first flock's start
    assert typical.flocks[1]["first_egg"] - typical.flocks[1]["arrival"] == 19 * 7


def test_a_running_cost_held_only_for_the_whole_farm_is_its_own_shared_line(tmp_path):
    rows = fx.mixed_rows()
    rows["money_performance"].append(pmt.row("shared_run_month", "all", "-", (10000, 12000, 14000)))
    money = fx.tables(tmp_path, rows)
    kinds = {"layers": "day_old_chicks", "broilers": "day_old_chicks"}
    plan = count(money, kinds)
    plain = count(fx.tables(tmp_path / "plain", fx.mixed_rows()), kinds)
    for case, shared in zip(CASES, (10000, 12000, 14000)):
        assert plan.cases[case].shared_month == shared
        # counted in full in the whole-plan monthly series, and not in either type's own series
        assert plan.cases[case].whole[0]["net"] == plain.cases[case].whole[0]["net"] - shared
        assert plan.cases[case].series["layers"][0]["net"] == plain.cases[case].series["layers"][0]["net"]
        assert plan.cases[case].cycle["total"]["profit"] == plain.cases[case].cycle["total"]["profit"] - shared
        assert plan.cases[case].cycle["layers"]["profit"] == plain.cases[case].cycle["layers"]["profit"]
        assert plan.cases[case].need["shared"] == shared * Fraction(max(
            plan.cases[case].types[k].first_sale_day for k in kinds)) / M
    assert plan.labels["layers"].endswith("(before shared costs)")
    assert plan.labels["broilers"].endswith("(before shared costs)")
    assert not plain.labels["layers"].endswith("(before shared costs)")
    assert "running:shared" in plan.figures and "running:shared" not in plain.figures
    assert plan.figures["running:shared"].values == {"good": 10000, "typical": 12000, "bad": 14000}


def test_cases_that_fall_out_of_order_show_the_no_figure_line_in_place_of_the_payback_line(tmp_path):
    plan = count(fx.tables(tmp_path, fx.breaking_rows()), {"layers": "day_old_chicks"})
    assert [plan.cases[c].payback for c in CASES] == [None, 36, 34]
    assert plan.in_order is False
    assert plan.payback_line == {"text": lines.NO_FIGURE, "setup_loss": None, "dips": [], "r": None}
    assert "drop below again" not in plan.payback_line["text"]      # no dip sentence, no setup-loss line
    # each first-year case keeps its own line, worked from its own figures
    assert plan.first_year_lines == {"good": lines.SETUP_LOSS_STRONG, "typical": lines.NOT_YET_BACK,
                                     "bad": lines.NOT_YET_BACK}


def test_the_count_is_not_wired_to_any_page_or_setting():
    import pathlib
    root = pathlib.Path(mc.__file__).resolve().parent
    for name in ("money_count.py", "money_fit.py", "money_lines.py", "money_tables.py"):
        text = (root / name).read_text()
        assert "django" not in text.lower() and "settings" not in text
    for name in ("views.py", "urls.py", "jobs.py", "plans.py", "limits.py"):
        text = (root / name).read_text()
        assert "money_count" not in text and "money_fit" not in text


def test_a_young_flock_start_is_not_a_flock_start_for_broilers():
    assert mc.norm_start("broilers", "ready_to_lay") == "day_old_chicks"
    assert mc.norm_start("layers", "not_sure") == "day_old_chicks"
    with pytest.raises(ValueError):
        mc.norm_start("layers", "tomorrow")
