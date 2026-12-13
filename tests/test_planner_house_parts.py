"""T-046 (I-002 TASK-033): the made-up house-parts table, its build and load
refusals, and the part sizes the engine stores with each house design.
AC1 (the table and its records, the versions on every output), AC2 (stored
part sizes), AC3 (incomplete and extra-item versions refused), AC4 (height
order and placeholder room), AC6 (step 1 pages unchanged). Pure arithmetic
and files: no database, no network."""
import datetime as dt
import hashlib
from decimal import Decimal

import pytest

from apps.planner import fit_engine, fit_tables
from apps.planner.fit_tables import NO_SOURCE, PART_ITEMS, TableRefused, TableSet
from apps.planner.tables import parse
from tests import planner_house_parts_fixtures as fx
from tests import planner_step1_evidence as ev
from tests.planner_fit_fixtures import BASE, LAND_FIXTURES

D = Decimal
NAME = "house_parts"


def raw(suffix=".csv"):
    return (fit_tables.TABLE_DIR / f"{NAME}{suffix}").read_bytes()


def run(tables=None, birds=None, **changed):
    return fit_engine.plan("metres", 200, 100, birds or {"layers": 100, "broilers": 100, "kienyeji": 100},
                           tables=tables, **{**BASE, **changed})


def committed_value(kind, item):
    """The value read straight from the committed file, the `use` end."""
    for row in parse(raw()).rows:
        if (row["type"], row["item"]) == (kind, item):
            return row[row["use"]]
    raise KeyError((kind, item))


def house_widths():
    return {r["type"]: r[r["use"]] for r in parse((fit_tables.TABLE_DIR / "house_sizes.csv").read_bytes()).rows
            if r["item"] == "width_m"}


# ---------------------------------------------------------------- AC1

def test_ac1_the_table_names_itself_and_holds_exactly_the_seven_items_per_type_and_width():
    table = parse(raw())
    assert (table.name, table.version, table.checked) == (NAME, "1", False)
    assert table.header == ["type", "width_m", "item", "low", "typical", "high", "use"]
    assert len(PART_ITEMS) == 7
    widths = house_widths()
    assert sorted(widths) == ["broilers", "kienyeji", "layers"]
    held = {}
    for row in table.rows:
        held.setdefault((row["type"], row["width_m"]), []).append(row["item"])
        assert row["use"] in ("low", "typical", "high")
        assert row["low"] != "" and row["typical"] != "" and row["high"] != ""
    assert held == {(kind, width): list(PART_ITEMS) for kind, width in widths.items()}
    text = raw().decode()
    assert "CON-004" in text and "UNCHECKED" in text


def test_ac1_one_made_up_source_row_per_value_and_an_approval_naming_the_fingerprint():
    table = parse(raw())
    ids = [f"{r['type']}|{r['width_m']}|{r['item']}" for r in table.rows]
    assert [s["value_id"] for s in fit_tables.source_rows(NAME)] == ids
    assert {s["source"] for s in fit_tables.source_rows(NAME)} == {"made-up-T036"}
    (approval,) = fit_tables.approval_rows(NAME)
    assert approval["fingerprint"] == hashlib.sha256(raw()).hexdigest() == table.fingerprint
    assert approval["version"] == "1" and approval["approved_by"] == "made-up approver"
    assert "made up" in approval["status"] and "unchecked" in approval["status"]


def test_ac1_the_committed_version_passes_the_build_check_and_loads():
    assert fit_tables.house_parts_problems() == []
    fit_tables.check_house_parts()
    assert TableSet().text(NAME, "layers", "3", "eave_height_m") == committed_value("layers", "eave_height_m")


def test_ac1_every_engine_output_names_the_house_parts_version_and_fingerprint():
    outputs = [run()] + [
        fit_engine.plan(f[1], f[2], f[3], f[4], **{**BASE, **f[5]}) for f in LAND_FIXTURES]
    outputs.append(fit_engine.plan("metres", 5, 4, {"layers": 100}, **BASE))
    for result in outputs:
        (used,) = [v for v in result["versions"] if v["table"] == NAME]
        assert used == {"table": NAME, "version": "1", "fingerprint": hashlib.sha256(raw()).hexdigest(),
                        "checked": False}


# ---------------------------------------------------------------- AC2

@pytest.mark.parametrize("kind", fit_engine.TYPES)
def test_ac2_each_house_stores_its_overall_size_and_the_seven_part_sizes(kind):
    result = run(birds={kind: 1000})
    houses = result["types"][kind]["houses"]
    assert len(houses) > 1  # more than one house shares the one design
    for house in houses:
        assert house["width_m"] == D(house_widths()[kind]) and house["length_m"] > 0
        assert "parts" not in house
    parts = result["types"][kind]["house_parts"]
    assert list(parts) == list(PART_ITEMS)  # no other part item
    for item in PART_ITEMS:
        assert parts[item] == D(committed_value(kind, item))


def test_ac2_changing_one_table_value_changes_that_stored_value_and_nothing_else(tmp_path):
    base = run()
    changed = run(TableSet(fx.version(tmp_path, fx.rows_of(**{"broilers|4|door_width_m": "1.2"}))))
    assert changed["types"]["broilers"]["house_parts"]["door_width_m"] == D("1.2")
    changed["types"]["broilers"]["house_parts"]["door_width_m"] = D(1)
    changed["versions"] = base["versions"] = [v for v in base["versions"] if v["table"] != NAME]
    assert changed == base


def test_ac2_a_no_source_value_is_stored_as_no_source_never_a_number(tmp_path):
    rows = fx.rows_of(**{"layers|3|ridge_height_m": NO_SOURCE})
    result = run(TableSet(fx.version(tmp_path, rows)))
    assert result["types"]["layers"]["house_parts"]["ridge_height_m"] == "no source"
    assert result["types"]["layers"]["house_parts"]["eave_height_m"] == D("2.2")
    assert result["types"]["broilers"]["house_parts"]["ridge_height_m"] == D("3.2")


def test_ac2_the_value_stored_is_the_end_the_use_column_names(tmp_path):
    rows = fx.rows_of(**{"layers|3|door_width_m": ("0.8", "0.9", "1.1", "high")})
    result = run(TableSet(fx.version(tmp_path, rows)))
    assert result["types"]["layers"]["house_parts"]["door_width_m"] == D("1.1")


# ---------------------------------------------------------------- AC3

@pytest.mark.parametrize("name", ["BAD_ITEM", "MISSING_ROW"])
def test_ac3_an_incomplete_or_extra_item_version_fails_the_build_and_refuses_to_load(tmp_path, name):
    reason, rows = getattr(fx, name)
    directory = fx.version(tmp_path, rows)
    assert any(reason in r for r in fit_tables.house_parts_problems(directory))
    with pytest.raises(TableRefused) as refused:
        fit_tables.check_house_parts(directory)
    message = str(refused.value)
    assert "house_parts" in message and "version 1" in message and reason in message
    with pytest.raises(TableRefused, match="house_parts version 1 refused"):
        run(TableSet(directory))  # no plan is made from it


def test_ac3_the_committed_tables_are_unharmed_by_the_refused_versions(tmp_path):
    fx.version(tmp_path, fx.BAD_ITEM[1])
    assert fit_tables.house_parts_problems() == []


# ---------------------------------------------------------------- AC4

@pytest.mark.parametrize("name", ["DOOR_ABOVE_EAVE", "DOOR_EQUALS_EAVE", "RIDGE_BELOW_EAVE", "NO_ROOM"])
def test_ac4_an_out_of_order_or_no_room_version_fails_the_build_and_refuses_to_load(tmp_path, name):
    reason, rows = getattr(fx, name)
    directory = fx.version(tmp_path, rows)
    assert any(reason in r for r in fit_tables.house_parts_problems(directory))
    with pytest.raises(TableRefused) as refused:
        fit_tables.check_house_parts(directory)
    assert "house_parts" in str(refused.value) and "version 1" in str(refused.value)
    assert reason in str(refused.value)
    with pytest.raises(TableRefused):
        run(TableSet(directory))


@pytest.mark.parametrize("width, ridge", [("3", "3.0"), ("9", "4.0")])
def test_ac4_the_fixture_ii_versions_with_the_eave_no_source_pass(tmp_path, width, ridge):
    directory = fx.version(tmp_path, fx.fixture_two(width, ridge), house_width=("layers", width))
    assert fit_tables.house_parts_problems(directory) == []
    result = run(TableSet(directory), birds={"layers": 100})
    parts = result["types"]["layers"]["house_parts"]
    assert parts["eave_height_m"] == "no source" and parts["ridge_height_m"] == D(ridge)
    assert all(h["width_m"] == D(width) for h in result["types"]["layers"]["houses"])


def test_ac4_the_check_reads_the_end_each_use_column_names(tmp_path):
    # the typical door top is fine, the end `use` names (high) is above the eave
    rows = fx.rows_of(**{"layers|3|door_height_m": ("1.8", "1.8", "2.5", "high")})
    assert any("door top (2.5) is not below the eave (2.2)" in r
               for r in fit_tables.house_parts_problems(fx.version(tmp_path / "a", rows)))
    # the typical door top is above the eave, the end `use` names (low) is fine
    rows = fx.rows_of(**{"layers|3|door_height_m": ("1.8", "2.5", "2.5", "low")})
    assert fit_tables.house_parts_problems(fx.version(tmp_path / "b", rows)) == []


def test_ac4_the_ridge_placeholder_default_is_the_larger_of_three_quarters_of_the_width_and_the_eave_plus_a_quarter(tmp_path):
    from fractions import Fraction as F
    # layers at 3 m, ridge "no source" under a low eave: 0.75 W = 2.25 beats eave + 0.25 W = 1.25
    low = {"dwarfwall_height_m": F(1, 2), "door_height_m": F(4, 5), "eave_height_m": F(1),
           "ridge_height_m": None}
    drawn, reasons = fit_tables.placeholders(F(3), low)
    assert reasons == [] and drawn["ridge_height_m"] == F(9, 4)
    # a high eave: eave + 0.25 W = 3.45 beats 2.25
    high = dict(low, eave_height_m=F(27, 10), door_height_m=F(2))
    assert fit_tables.placeholders(F(3), high)[0]["ridge_height_m"] == F(345, 100)
    # the same through a made-up version: a ridge with no source loads and passes the build check
    rows = fx.rows_of(**{"layers|3|ridge_height_m": NO_SOURCE})
    assert fit_tables.house_parts_problems(fx.version(tmp_path, rows)) == []


def test_ac4_a_value_that_is_neither_a_number_nor_no_source_is_refused(tmp_path):
    rows = fx.rows_of(**{"layers|3|door_width_m": "wide"})
    assert any("door_width_m: ends must be numbers" in r
               for r in fit_tables.house_parts_problems(fx.version(tmp_path, rows)))


# ---------------------------------------------------------------- AC6

def test_ac6_the_step1_pages_equal_the_recording_made_at_base_sha():
    pages = ev.document(dt.date(2027, 1, 11))
    assert pages.count("```") // 2 == fx.BASE_PAGES
    assert hashlib.sha256(pages.encode()).hexdigest() == fx.BASE_PAGES_SHA256
    assert not [i for i in PART_ITEMS if i in pages]
