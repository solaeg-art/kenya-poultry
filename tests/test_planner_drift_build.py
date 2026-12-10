"""TASK-015 (T-033) AC4, build half: the build drift test of ADR-016 (8).
The answer-limits copy is probed against the unchanged engine over the
536 combinations, plus the grid; every drift case the packet lists fails
and every matching case passes. Made-up tables and copies only (CON-004).
"""
import pytest

from apps.planner import driftcheck, fields, tables, validator
from tests.planner_limits_helpers import change_table, clean_overrides, use_copy  # noqa: F401

pytestmark = pytest.mark.usefixtures("clean_overrides")


def test_the_shipped_copy_matches_the_engine_and_the_grid_passes_within_five_minutes():
    """About 22,000 engine runs: the 16,000 of the 536 combinations plus
    the grid, within the 5-minute bound; the counts and time are printed
    for the evidence."""
    result = driftcheck.run(limit=300, grid=True)
    print(f"build drift test: ok={result.ok}, engine runs={result.runs}, seconds={result.seconds:.2f}")
    assert result.ok, result.reason
    assert 20000 <= result.runs <= 24000
    assert result.seconds < 300
    without_grid = driftcheck.run(limit=300)
    print(f"runtime check (no grid): engine runs={without_grid.runs}, seconds={without_grid.seconds:.2f}")
    assert without_grid.ok and 14000 <= without_grid.runs <= 18000


def test_there_are_536_combinations_in_the_probe_set():
    combos = list(driftcheck.combinations())
    assert len(combos) == 16 + 520 == 536
    # ADR-016 counts every value in turn, so the first value of each of the
    # six answers repeats the base combination: 40 repeats in 536
    assert len({(u, g, b or "fit", tuple(sorted(o.items()))) for u, g, b, o in combos}) == 536 - 40
    assert sum(len(driftcheck._choices(name)) for name in driftcheck.OTHER_FIELDS) == 65


def test_the_shipped_copy_is_made_up_unchecked_and_names_the_tables_it_matches():
    copy = validator.load_copy()
    assert copy.checked is False and copy.version == "1" and copy.name == "answer_limits"
    assert set(copy.checked_against) == set(validator.ENGINE_TABLES)
    for name, (version, fingerprint) in copy.checked_against.items():
        loaded = tables.load_table(name)
        assert (loaded.version, loaded.fingerprint) == (version, fingerprint), name
    assert copy.signoff["status"] == "unchecked" and "made-up" in copy.signoff["checker"]
    assert driftcheck.copy_problem(copy) is None and driftcheck.structure_problem() is None
    # the copy lives apart from the folder the engine's loader reads
    assert validator.COPY_FILE.parent != tables.RULES_DIR and validator.COPY_FILE.parent != tables.FILE.parent
    assert validator.COPY_FILE.name not in [p.name for p in tables.RULES_DIR.glob("*.csv")]
    # the numbers of ADR-016 (2), recomputed from the loaded tables
    wanted = driftcheck.recompute()
    assert copy.length == wanted.length == (3, 30) and copy.width == wanted.width == (2, 12)
    assert copy.layers == (20, 5000) and copy.lowest_band == wanted.lowest_band == "k200k_to_500k"
    assert copy.land == wanted.land


COPY_CHANGES = [
    ("length,metres,3,30", "length,metres,4,30"), ("length,metres,3,30", "length,metres,3,29"),
    ("width,metres,2,12", "width,metres,3,12"), ("width,metres,2,12", "width,metres,2,11"),
    ("layers,whole_birds,20,5000", "layers,whole_birds,21,5000"),
    ("layers,whole_birds,20,5000", "layers,whole_birds,20,4999"),
    ("land,flat_dry,8,4", "land,flat_dry,9,4"), ("land,flat_dry,8,4", "land,flat_dry,8,5"),
    ("land,sloping,9,4", "land,sloping,10,4"), ("land,sloping,9,4", "land,sloping,9,5"),
    ("land,wet_after_rain,9,4", "land,wet_after_rain,8,4"), ("land,wet_after_rain,9,4", "land,wet_after_rain,9,3"),
    ("land,not_sure,8,4", "land,not_sure,7,4"), ("land,not_sure,8,4", "land,not_sure,8,3"),
    ("lowest_band,band,k200k_to_500k,", "lowest_band,band,over_500k,"),
]


@pytest.mark.parametrize("old,new", COPY_CHANGES)
def test_a_copy_changed_one_number_at_a_time_fails(old, new):
    use_copy((old, new))
    result = driftcheck.run()
    assert not result.ok and result.reason.startswith("copy: "), (old, new, result)


def test_a_copy_with_no_sign_off_record_fails():
    text = "".join(line for line in validator.COPY_FILE.read_text().splitlines(keepends=True)
                   if not line.startswith("signoff,"))
    validator.set_copy_override(text)
    assert driftcheck.run().reason == "copy: no sign-off record"


def test_an_engine_table_toggled_without_a_new_copy_fails_and_a_matching_new_copy_passes():
    change_table("sketch_sizes", "feed_store,3,2", "feed_store,4,2")
    assert driftcheck.run().reason == "copy: table sketch_sizes changed"
    # the new land sizes: flat and not sure 9 by 4, sloping and wet 10 by 4
    use_copy(("land,flat_dry,8,4", "land,flat_dry,9,4"), ("land,not_sure,8,4", "land,not_sure,9,4"),
             ("land,sloping,9,4", "land,sloping,10,4"), ("land,wet_after_rain,9,4", "land,wet_after_rain,10,4"))
    result = driftcheck.run(grid=True)
    assert result.ok, result.reason


def test_a_table_change_that_alters_no_copy_number_needs_the_copy_unaffected_statement():
    change_table("house", "space_per_bird,m2_per_bird,0.15", "space_per_bird,m2_per_bird,0.2")
    assert driftcheck.run().reason == "copy: table house changed"
    use_copy(unaffected=("house",))  # the copy is kept; its sign-off carries the statement
    assert validator.load_copy().unaffected  # the statement is in the copy's sign-off record
    assert driftcheck.run().ok
    # the statement is for that table version and fingerprint only
    change_table("house", "house_width,metres,6", "house_width,metres,7")
    assert driftcheck.run().reason == "copy: table house changed"


@pytest.mark.parametrize("table,old,new,reason", [
    ("placement", "ground,element,side,row\n", "ground,element,side,row,power\n", "structure: placement columns"),
    ("placement", "flat_dry,manure_shed,far,top\n", "flat_dry,manure_shed,far,top\nhilly,manure_shed,far,top\n",
     "structure: placement keys"),
    ("placement", "sloping,water_point,upslope,top", "sloping,water_point,upslope,middle",
     "structure: placement rows"),
    ("sketch_sizes", "element,length_m,width_m\n", "element,length_m,width_m,warmth\n", "structure: sketch_sizes columns"),
    ("sketch_sizes", "clean_entry,2,1\n", "clean_entry,2,1\nlookout,1,1\n", "structure: sketch_sizes elements"),
    ("house_ranges", "kind,unit,smallest,largest\n", "kind,unit,smallest,largest,county\n",
     "structure: house_ranges columns"),
    ("house_ranges", "lowest_budget_band,band,1,\n", "lowest_budget_band,band,1,\nwarmth_limit,band,1,\n",
     "structure: house_ranges kinds"),
    ("house", "kind,unit,value\n", "kind,unit,value,ground\n", "structure: house columns"),
    ("house", "house_width,metres,6\n", "house_depth,metres,6\n", "structure: house kinds"),
])
def test_a_table_with_another_key_column_or_an_unoffered_value_fails_the_structure_check(
        table, old, new, reason):
    change_table(table, old, new)
    use_copy()  # even a copy kept in step with the new file cannot hide a new key
    assert driftcheck.run().reason == reason


def test_a_copy_for_another_ground_set_fails():
    use_copy(("land,not_sure,8,4\n", ""))
    assert driftcheck.run().reason == "copy: land number"


def test_a_run_stops_at_the_time_limit_with_a_fail():
    ticks = iter(range(0, 10000, 1000))
    result = driftcheck.run(limit=300, clock=lambda: next(ticks))
    assert not result.ok and result.stopped and result.reason == "time limit"


def test_a_table_gap_is_a_failure_of_the_check():
    change_table("budget_birds", "over_500k,2000\n", "")
    assert driftcheck.run().reason == "probe: table gap"


def test_the_engine_files_and_the_ranges_list_are_unchanged():
    """The engine, its loader, its tables and its band list are byte for
    byte what they were at 593bcaf (VER-212 (0))."""
    import hashlib

    from apps.planner import engine

    root = tables.PLANNER_DIR
    pinned = {
        "engine.py": "3fe54e7ab213b236521f33976ae310bc04877a5c2e6f6ef5a329d8cf3232d4fb",
        "tables.py": "188eca6580feee4145fc120bcfd4f04526110cae2ceaec1f5ff2c189fe6a08fc",
        "ranges/houses.csv": "0e6d7153fd3a0cf3021609d2db6660cb69808be07a1910980d978a9dfb6ce195",
        "rules/sketch_sizes.csv": "d2595f5695fd5275a4622834a5537dc967e5dba15effaa10b8ede6288442d15e",
        "rules/placement.csv": "e663cb572f16a94dcf7ae94e5b691adcfcb99c8bf3e51f044080c68f18c60ce3",
        "rules/house.csv": "d2e6ddfbb345c9c687e0854fb529f0e4e9f6733c0bd339fcc615b5ad15f887dd",
    }
    for name, digest in pinned.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
    assert fields.BUDGET_BANDS == ["under_200k", "k200k_to_500k", "over_500k"]
    assert engine.ELEMENTS == ("feed_store", "water_point", "manure_shed", "clean_entry")
