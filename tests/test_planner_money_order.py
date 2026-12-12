"""T-037 (I-002 TASK-018), AC4 (VER-215 build part (1)) and the money table
files: every table version in the build keeps the cases in order, a made-up
version that breaks the order fails the build, and the committed money tables
follow ADR-003 (a source row per value, a made-up approval naming the file's
fingerprint, low / typical / high ends, borrowed values marked low). Pure
arithmetic and files: no database, no network."""
import hashlib
import re

import pytest

from apps.planner import money_fit as mf
from apps.planner import money_tables as mt
from tests import planner_money_fixtures as fx
from tests import planner_money_tables as pmt

SIZES = [20, 50, 100, 300, 1000, 5000]


@pytest.fixture(scope="module")
def versions(tmp_path_factory):
    """Every table version in the build: the committed set and the sets the
    fixtures run on (written in the same format)."""
    out = {"committed": mt.MoneyTables()}
    rows = {
        "dip": fx.dip_rows(), "two_dip": fx.dip_rows(fx.TWO_DIP_SETUP), "ready": fx.ready_rows(),
        "broiler_check": fx.broiler_rows_set(), "setup": fx.setup_fixture_rows(),
        "no_payback": fx.no_payback_rows(), "late_payback": fx.late_payback_rows(),
        "loss": fx.loss_rows(), "mixed": fx.mixed_rows(), "money": fx.money_rows(),
    }
    for name, r in rows.items():
        out[name] = fx.tables(tmp_path_factory.mktemp(name), r)
    out["kienyeji"] = fx.tables(tmp_path_factory.mktemp("kienyeji"), fx.kienyeji_rows(),
                                borrowed=fx.KIENYEJI_BORROWED)
    return out


# ------------------------------------------------------------- AC4: the order

def test_ac4_the_committed_table_version_keeps_the_cases_in_order(versions):
    report = mf.case_order_report(versions["committed"])
    # layers and kienyeji at three flock starts and broilers at one, six sizes each,
    # plus two mixes at three flock starts
    assert len(report) == 48
    assert all(r["ok"] for r in report)
    assert {r["label"] for r in report} == {"layers", "broilers", "kienyeji", "layers_broilers", "three_types"}
    singles = [r for r in report if r["label"] in ("layers", "broilers", "kienyeji")]
    for kind in ("layers", "kienyeji"):
        for start in ("day_old_chicks", "young_birds", "ready_to_lay"):
            assert sorted(r["birds"][kind] for r in singles
                          if r["label"] == kind and r["start"] == start) == SIZES
    assert sorted(r["birds"]["broilers"] for r in singles if r["label"] == "broilers") == SIZES
    mf.assert_case_order(versions["committed"])  # does not raise


def test_ac4_every_fixture_table_version_in_the_build_keeps_the_cases_in_order(versions):
    for name, money in versions.items():
        report = mf.case_order_report(money)
        assert report, name
        for r in report:
            assert r["ok"], (name, r)
        mf.assert_case_order(money)


def test_ac4_a_none_counts_as_later_than_any_month():
    assert mf.in_order(10, 20, None) and mf.in_order(None, None, None) and mf.in_order(10, None, None)
    assert not mf.in_order(None, 20, 30) and not mf.in_order(10, None, 30)
    assert not mf.in_order(25, 20, 30) and not mf.in_order(10, 31, 30)
    assert mf.in_order(20, 20, 20)


def test_ac4_a_made_up_version_that_breaks_the_order_fails_the_build(tmp_path):
    money = fx.tables(tmp_path, fx.breaking_rows())
    assert mt.problems(tmp_path) == []   # a well-formed version, only its cases are out of order
    report = mf.case_order_report(money)
    assert [r["ok"] for r in report] == [False] * 6
    assert all(r["good"] is None and r["typical"] == 36 and r["bad"] == 34 for r in report)
    with pytest.raises(mf.CaseOrderError, match="6 case.s. out of order"):
        mf.assert_case_order(money)


# ----------------------------------------------------- the committed table files

NAMES = list(mt.TABLES)


def raw(name):
    return (mt.TABLE_DIR / f"{name}.csv").read_bytes()


def test_the_committed_set_is_three_tables_with_sources_and_approvals():
    files = sorted(p.name for p in mt.TABLE_DIR.iterdir())
    assert files == sorted(f"{n}.{kind}" for n in NAMES for kind in ("csv", "sources.csv", "approval.csv"))


def test_the_committed_set_is_exactly_what_the_writer_writes(tmp_path):
    pmt.write_base(tmp_path)
    for p in sorted(mt.TABLE_DIR.iterdir()):
        assert p.read_bytes() == (tmp_path / p.name).read_bytes(), p.name


def test_the_committed_set_is_well_formed():
    assert mt.problems() == []


@pytest.mark.parametrize("name", NAMES)
def test_every_value_has_low_typical_and_high_ends_and_one_source_row(name):
    table = mt.MoneyTables().tables[name]
    assert table.name == name and table.version == "1" and table.checked is False
    text = raw(name).decode()
    assert "CON-004" in text and "UNCHECKED" in text
    assert table.header == ["item", "type", "detail", "low", "typical", "high", "use"]
    sources = mt.MoneyTables().sources
    for row in table.rows:
        vid = mt.value_id(row["item"], row["type"], row["detail"])
        low, typical, high = (float(row[e]) for e in mt.ENDS)
        assert low <= typical <= high, vid
        src = sources[vid]
        assert src["source"] == "made-up-T037" and src["seller"] in ("yes", "no")
        assert re.fullmatch(r"\d{4}-\d{2}", src["month_checked"]) and src["confidence"]
        assert src["page_or_excerpt"] and src["borrowed"] in ("yes", "no")
        if row["item"] == "feed_bag_price":   # every feed price names its bag size
            assert src["bag_kg"] and float(src["bag_kg"]) > 0


@pytest.mark.parametrize("name", NAMES)
def test_a_made_up_approval_names_the_fingerprint(name):
    rows = mt._records(mt.TABLE_DIR / f"{name}.approval.csv")
    assert len(rows) == 1
    assert rows[0]["table"] == name and rows[0]["version"] == "1"
    assert rows[0]["fingerprint"] == hashlib.sha256(raw(name)).hexdigest()
    assert "made up" in rows[0]["status"] and "unchecked" in rows[0]["status"]


def test_kienyeji_values_borrowed_from_layers_are_marked_low_and_borrowed():
    money = mt.MoneyTables()
    borrowed = [v for v in money.value_ids() if money.borrowed(v)]
    assert sorted(borrowed) == sorted(pmt.BASE_BORROWED)
    for vid in borrowed:
        assert money.confidence(vid) == "low" and vid.split("|")[1] == "kienyeji"
    # the borrowed cycle values equal the layers' in every case (they are copies)
    for item in ("spent_weeks", "empty_days", "rearing_death_pct", "laying_death_pct"):
        for case in mt.CASES:
            assert money.raw(item, "kienyeji", "-", case) == money.raw(item, "layers", "-", case)
    # kienyeji's own first-egg time is one value of 22 weeks in every case
    assert {money.raw("first_egg_weeks", "kienyeji", "-", c) for c in mt.CASES} == {"22"}


def test_a_borrowed_value_not_marked_low_makes_the_version_malformed(tmp_path):
    rows = fx.kienyeji_rows()
    pmt.write_set(tmp_path, rows, borrowed=fx.KIENYEJI_BORROWED)
    assert mt.problems(tmp_path) == []
    path = tmp_path / "money_performance.sources.csv"
    text = path.read_text().replace("spent_weeks|kienyeji|-,made-up-T037,low", "spent_weeks|kienyeji|-,made-up-T037,high")
    path.write_text(text)
    assert any("borrowed but not marked low" in p for p in mt.problems(tmp_path))


def test_a_changed_table_no_longer_matches_its_approval(tmp_path):
    pmt.write_base(tmp_path)
    path = tmp_path / "money_prices.csv"
    path.write_bytes(path.read_bytes().replace(b"chick_price,layers,-,", b"chick_price,layers,-,1", 1))
    assert any("fingerprint" in p for p in mt.problems(tmp_path))


def test_a_gap_is_never_guessed(tmp_path):
    rows = fx.dip_rows()
    rows["money_prices"] = [r for r in rows["money_prices"] if r[0] != "spent_hen_price"]
    money = fx.tables(tmp_path, rows)
    with pytest.raises(KeyError):
        money.raw("spent_hen_price", "layers", "-", "typical")


@pytest.mark.parametrize("item,kind,detail", [
    ("batches_year", "broilers", "-"), ("feed_bag_kg", "layers", "rearing"),
    ("first_egg_weeks", "layers", "-"), ("spent_weeks", "layers", "-"), ("market_weeks", "broilers", "-")])
def test_a_zero_time_size_or_count_makes_the_version_malformed(tmp_path, item, kind, detail):
    """No silent 0 and no crash: such a version is refused before it is read."""
    rows = pmt.base_rows()
    rows = {name: [(r[0], r[1], r[2], "0", r[4], r[5]) if (r[0], r[1], r[2]) == (item, kind, detail) else r
                   for r in items] for name, items in rows.items()}
    pmt.write_set(tmp_path, rows)
    assert any("must be above zero" in p for p in mt.problems(tmp_path))


def test_a_negative_value_makes_the_version_malformed(tmp_path):
    rows = pmt.base_rows()
    rows["money_prices"] = [(r[0], r[1], r[2], "-1", r[4], r[5]) if r[:3] == ("chick_price", "layers", "-") else r
                            for r in rows["money_prices"]]
    pmt.write_set(tmp_path, rows)
    assert any("negative" in p for p in mt.problems(tmp_path))
