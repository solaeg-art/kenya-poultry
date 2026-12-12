"""T-036 (I-002 TASK-017): the new sizing and fit engine, proved by exact
fixtures worked by hand from the made-up tables. AC1 (land-limited, water
none, power none, large flock), AC2 (every offered choice), AC3 (far too
small, 20-bird floor), AC4 (versions on every output). Pure arithmetic: no
database, no network."""
import csv
import hashlib
from decimal import Decimal
from fractions import Fraction
from math import floor

import pytest

from apps.planner import fit_engine, fit_tables
from tests.planner_fit_fixtures import (
    BASE, FLOOR_FIXTURES, LAND_FIXTURES, TOO_SMALL,
)

D = Decimal


def run(unit, length, width, birds, **changed):
    return fit_engine.plan(unit, length, width, birds, **{**BASE, **changed})


def table_rows(name):
    path = fit_tables.TABLE_DIR / f"{name}.csv"
    lines = [x for x in path.read_text().splitlines() if x.strip() and not x.startswith("#")]
    return list(csv.DictReader(lines[2:]))


def number(name, *key):
    """A table value read straight from the file, the `use` end."""
    for row in table_rows(name):
        keys = [v for k, v in row.items() if k not in ("low", "typical", "high", "use")]
        if keys == list(key):
            return row[row["use"]]
    raise KeyError((name, key))


# ---------------------------------------------------------------- AC1

@pytest.mark.parametrize("fixture", LAND_FIXTURES, ids=[f[0] for f in LAND_FIXTURES])
def test_ac1_land_fixture_equals_hand_worked_output(fixture):
    name, unit, length, width, birds, changed, case, placed, share, more, footprint = fixture
    result = run(unit, length, width, birds, **changed)
    assert result["case"] == case
    assert result["birds"] == placed
    assert result["asked"] == birds
    assert result["share"] == share
    assert result["about_more"] == more
    assert (result["footprint_asked_longer_m"], result["footprint_asked_shorter_m"]) == (D(footprint[0]), D(footprint[1]))
    for kind, n in placed.items():
        assert sum(h["birds"] for h in result["types"][kind]["houses"]) == n


def test_ac1_cut_is_the_largest_fitting_share_whatever_the_search():
    """The binary search equals a plain scan down from the whole share."""
    lands = [(20, 10), (15, 8), (16, 12), (13, 12), (18, 14), (17, 15), (25, 9), (18, 12), (22, 13)]
    mixes = [{"layers": 200, "kienyeji": 100}, {"layers": 200, "broilers": 200, "kienyeji": 100},
             {"broilers": 800}, {"layers": 90, "broilers": 70}, {"layers": 400}, {"layers": 300},
             {"broilers": 600}, {"layers": 300, "kienyeji": 25}]
    tables = fit_tables.TableSet()
    for length, width in lands:
        for asked in mixes:
            result = run("metres", length, width, asked)

            def fits(vec):
                vec = {k: n for k, n in vec.items() if n > 0}
                if not vec:
                    return True
                lay = fit_engine._layout(tables, vec, {**BASE})
                return lay["_fp"][0] <= max(length, width) and lay["_fp"][1] <= min(length, width)

            shares = sorted({Fraction(k, n) for n in asked.values() for k in range(1, n + 1)}, reverse=True)
            expected_case, expected = 3, dict(asked)
            if fits(asked):
                expected_case = 1
            else:
                for s in shares:
                    vec = {k: floor(s * n) for k, n in asked.items()}
                    if fits(vec):
                        low = {k: fit_engine.smallest_birds(tables, k) for k in asked}
                        if all(vec[k] >= low[k] for k in asked):
                            expected_case, expected = 2, vec
                        break
            assert (result["case"], result["birds"]) == (expected_case, expected), (length, width, asked)


def test_ac1_water_none_adds_the_storage_the_table_gives():
    piped = run("metres", 80, 40, {"layers": 100})
    none = run("metres", 80, 40, {"layers": 100}, water_source="none")
    assert piped["water_storage_litres"] is None
    assert not [p for p in piped["layout"]["places"] if p["place"] == "water_storage"]
    # 100 layers x 0.3 litre x 4 days (the high ends the table names) = 120 litres: the 1 m by 1 m step
    assert none["water_storage_litres"] == D(120)
    tanks = [p for p in none["layout"]["places"] if p["place"] == "water_storage"]
    assert [(t["length_m"], t["width_m"]) for t in tanks] == [(D(1), D(1))]
    assert none["layout"]["footprint_longer_m"] == D(15) and piped["layout"]["footprint_longer_m"] == D(13)
    # 5,000 layers need 6,000 litres: two tanks of the largest step, 2 m by 2 m
    big = run("metres", 80, 40, {"layers": 5000}, water_source="none")
    assert big["water_storage_litres"] == D(6000)
    assert [(t["length_m"], t["width_m"]) for t in big["layout"]["places"] if t["place"] == "water_storage"] == [(D(2), D(2))] * 2


def test_ac1_power_none_adds_nothing_needing_power_and_changes_no_size():
    mains = run("metres", 30, 20, {"layers": 200})
    none = run("metres", 30, 20, {"layers": 200}, power="none")
    assert mains["types"]["layers"]["warmth_method"] == "electric_brooder_lamp"
    assert mains["types"]["layers"]["warmth_needs_power"] == "yes"
    assert none["types"]["layers"]["warmth_method"] == "deep_bedding_and_cover"
    assert none["types"]["layers"]["warmth_needs_power"] == "no"
    for kind in ("layers", "broilers", "kienyeji"):
        for start in ("day_old_chicks", "young_birds", "ready_to_lay", "not_sure"):
            out = run("metres", 80, 40, {kind: 100}, power="none", flock_start=start)
            assert out["types"][kind]["warmth_needs_power"] == "no"
    assert none["layout"] == mains["layout"]
    assert none["types"]["layers"]["houses"] == mains["types"]["layers"]["houses"]


def test_ac1_large_flock_gets_several_houses_split_evenly():
    result = run("metres", 80, 30, {"layers": 5000})
    houses = result["types"]["layers"]["houses"]
    assert result["case"] == 1
    assert [h["birds"] for h in houses] == [295, 295] + [294] * 15
    assert sum(h["birds"] for h in houses) == 5000
    largest = D(30) * D(3)
    assert all(h["length_m"] * h["width_m"] <= largest for h in houses)
    assert {h["length_m"] for h in houses} == {D("29.5")}
    assert (result["layout"]["footprint_longer_m"], result["layout"]["footprint_shorter_m"]) == (D(73), D("29.5"))
    # other types, and a flock start that needs less floor, split the same way
    assert fit_house_birds("broilers", "day_old_chicks") == [715, 715] + [714] * 5
    assert fit_house_birds("kienyeji", "day_old_chicks") == [200] * 25
    assert fit_house_birds("layers", "ready_to_lay") == [358, 358] + [357] * 12
    assert fit_house_birds("kienyeji", "ready_to_lay") == [239, 239] + [238] * 19


def fit_house_birds(kind, start):
    result = run("metres", 300, 300, {kind: 5000}, flock_start=start)
    houses = result["types"][kind]["houses"]
    assert sum(h["birds"] for h in houses) == 5000
    assert max(h["birds"] for h in houses) - min(h["birds"] for h in houses) <= 1
    assert all(h["length_m"] <= D(number("house_sizes", kind, "largest_length_m")) for h in houses)
    return [h["birds"] for h in houses]


def test_ac1_no_house_is_larger_than_the_largest_size():
    for kind in ("layers", "broilers", "kienyeji"):
        largest = D(number("house_sizes", kind, "largest_length_m"))
        width = D(number("house_sizes", kind, "width_m"))
        for n in (20, 99, 1000, 4999, 5000):
            for start in ("day_old_chicks", "young_birds", "ready_to_lay", "not_sure"):
                out = run("metres", 300, 300, {kind: n}, flock_start=start)
                for h in out["types"][kind]["houses"]:
                    assert h["width_m"] == width and h["length_m"] <= largest


# ---------------------------------------------------------------- AC3

@pytest.mark.parametrize("unit,land", [("metres", (5, 4)), ("feet", (16, 13))])
@pytest.mark.parametrize("fixture", TOO_SMALL, ids=[f[0] for f in TOO_SMALL])
def test_ac3_land_far_too_small_is_case_3_for_the_birds_asked(unit, land, fixture):
    name, birds, footprint, extra_m2, extra_ft2 = fixture
    result = run(unit, land[0], land[1], birds)
    assert result["case"] == 3
    assert result["birds"] == birds == result["asked"]
    assert (result["footprint_asked_longer_m"], result["footprint_asked_shorter_m"]) == (D(str(footprint[0])), D(str(footprint[1])))
    assert (result["layout"]["footprint_longer_m"], result["layout"]["footprint_shorter_m"]) == (D(str(footprint[0])), D(str(footprint[1])))
    assert result["about_more"] == {"kind": "area", "area": extra_m2 if unit == "metres" else extra_ft2,
                                    "area_unit": "m2" if unit == "metres" else "ft2"}


@pytest.mark.parametrize("fixture", FLOOR_FIXTURES, ids=[f[0] for f in FLOOR_FIXTURES])
def test_ac3_floor_fixtures_on_real_land(fixture):
    name, unit, length, width, birds, case, placed = fixture
    result = run(unit, length, width, birds)
    assert result["case"] == case
    assert result["birds"] == placed


def test_ac3_smallest_birds_are_20_or_the_smallest_house():
    result = run("metres", 80, 40, {"layers": 100, "broilers": 100, "kienyeji": 100})
    # layers 4.5 m2 x 4 = 18, kienyeji 6 m2 x 3 = 18 (so 20); broilers 8 m2 x 8 = 64
    assert result["smallest_birds"] == {"layers": 20, "broilers": 64, "kienyeji": 20}


def decide(asked, share):
    """decide_cut with a fit that holds exactly `share` of the asked birds."""
    limit = {k: floor(Fraction(share) * n) for k, n in asked.items()}
    fits = lambda vec: all(vec.get(k, 0) <= limit[k] for k in asked)  # noqa: E731
    minimums = {"layers": 20, "broilers": 64, "kienyeji": 20}
    return fit_engine.decide_cut(asked, fits, {k: minimums[k] for k in asked})


def test_ac1_decide_cut_scans_and_does_not_assume_fit_gets_harder():
    """Only 10 to 20 birds or 301 to 360 fit: the largest fitting share is 0.9, not 0.3."""
    fits = lambda vec: vec["layers"] <= 20 or 301 <= vec["layers"] <= 360  # noqa: E731
    assert fit_engine.decide_cut({"layers": 400}, fits, {"layers": 20}) == (2, Fraction(9, 10), {"layers": 360})


def test_ac3_25_kienyeji_at_60_percent_is_case_3_for_25():
    case, _, birds = decide({"kienyeji": 25}, Fraction(3, 5))
    assert (case, birds) == (3, {"kienyeji": 25})  # 60 percent of 25 is 15, under 20


def test_ac3_200_layers_with_25_kienyeji_at_60_percent_is_case_3():
    case, _, birds = decide({"layers": 200, "kienyeji": 25}, Fraction(3, 5))
    assert (case, birds) == (3, {"layers": 200, "kienyeji": 25})  # layers 120, kienyeji 15


def test_ac3_cut_at_exactly_the_floor_or_the_smallest_house_is_case_2():
    assert decide({"kienyeji": 25}, Fraction(4, 5))[::2] == (2, {"kienyeji": 20})
    assert decide({"broilers": 100}, Fraction(16, 25))[::2] == (2, {"broilers": 64})
    assert decide({"broilers": 100}, Fraction(63, 100))[0] == 3  # 63 broilers, one under the smallest house
    assert decide({"layers": 200, "broilers": 90}, Fraction(13, 20))[0] == 3  # 58 broilers


def test_ac3_no_result_holds_fewer_than_20_birds_of_a_type():
    seen = [run(f[1], f[2], f[3], f[4], **f[5]) for f in LAND_FIXTURES]
    seen += [run(f[1], f[2], f[3], f[4]) for f in FLOOR_FIXTURES]
    for result in seen:
        assert all(n >= 20 for n in result["birds"].values())
        assert all(n >= 20 for n in result["asked"].values())
        for kind, data in result["types"].items():
            assert sum(h["birds"] for h in data["houses"]) == result["birds"][kind]


def test_ac3_birds_outside_20_to_5000_are_refused():
    for bad in (19, 5001, 0, -3, 20.0, "20"):
        with pytest.raises(ValueError):
            run("metres", 30, 20, {"layers": bad})
    for birds in ({}, {"geese": 50}):
        with pytest.raises(ValueError):
            run("metres", 30, 20, birds)
    run("metres", 30, 20, {"layers": 20})
    run("metres", 300, 300, {"layers": 5000})


# ---------------------------------------------------------------- AC2

STARTS = ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"]
WARMTHS = ["hot", "warm", "cool_highland", "not_sure"]
GROUNDS = ["flat_dry", "sloping", "wet_after_rain", "not_sure"]
EXPERIENCES = ["first_time", "few_home_chickens", "kept_layers"]
POWERS = ["mains", "solar", "none"]
# hand-worked for 100 birds: extra floor percent (high end), brooding weeks, house length (m)
START_ROWS = {
    "layers": {"day_old_chicks": (20, 6, "10"), "young_birds": (10, 2, "9.5"),
               "ready_to_lay": (0, 0, "8.5"), "not_sure": (20, 6, "10")},
    "kienyeji": {"day_old_chicks": (20, 6, "10"), "young_birds": (10, 2, "9.5"),
                 "ready_to_lay": (0, 0, "8.5"), "not_sure": (20, 6, "10")},
    "broilers": {"day_old_chicks": (10, 3, "3.5")},
}
# ventilation percent of the floor (high end) per type and warmth
VENT = {"layers": {"hot": 12, "warm": 9, "cool_highland": 6, "not_sure": 12},
        "broilers": {"hot": 16, "warm": 13, "cool_highland": 10, "not_sure": 16},
        "kienyeji": {"hot": 12, "warm": 9, "cool_highland": 6, "not_sure": 12}}
# ground: (place, side, order) rows, drain strip m (high end), note key
GROUND_ROWS = {
    "flat_dry": ([("feed_store", "beside", 1), ("water_point", "beside", 2), ("water_storage", "beside", 3),
                  ("manure_shed", "far", 4), ("clean_entry", "entry", 5)], D(0), "drain_note_flat"),
    "sloping": ([("water_point", "upslope", 1), ("water_storage", "upslope", 2), ("feed_store", "beside", 3),
                 ("clean_entry", "entry", 4), ("manure_shed", "downslope", 5)], D(1), "drain_note_slope"),
    "wet_after_rain": ([("water_point", "upslope", 1), ("water_storage", "upslope", 2), ("feed_store", "beside", 3),
                        ("clean_entry", "entry", 4), ("manure_shed", "downslope", 5)], D(2), "drain_note_wet"),
    "not_sure": ([("water_point", "upslope", 1), ("water_storage", "upslope", 2), ("feed_store", "beside", 3),
                  ("clean_entry", "entry", 4), ("manure_shed", "downslope", 5)], D(2), "drain_note_not_sure"),
}


def answers_for(kind):
    return [(s,) for s in (STARTS if kind != "broilers" else ["day_old_chicks"])]


@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("start", STARTS)
def test_ac2_flock_start_rows(kind, start):
    rows = START_ROWS[kind]
    result = run("metres", 80, 40, {kind: 100}, flock_start=start)
    data = result["types"][kind]
    effective = start if kind != "broilers" else "day_old_chicks"  # broilers are always day-old (Q-141)
    pct, weeks, length = rows[effective]
    assert data["flock_start"] == effective
    assert data["extra_floor_pct"] == D(pct) and data["brooding_weeks"] == D(weeks)
    assert [h["length_m"] for h in data["houses"]] == [D(length)]
    assert D(number("flock_start", kind, effective, "extra_floor_pct")) == D(pct)
    assert D(number("flock_start", kind, effective, "brooding_weeks")) == D(weeks)


@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("warmth", WARMTHS)
def test_ac2_warmth_rows_set_ventilation(kind, warmth):
    data = run("metres", 80, 40, {kind: 100}, warmth=warmth)["types"][kind]
    pct = VENT[kind][warmth]
    assert D(number("ventilation", kind, warmth, "opening_pct_of_floor")) == pct
    assert data["ventilation_opening_pct"] == D(pct)
    # floor area is the houses' length times width; the opening is that percent, rounded up to 0.01 m2
    floor_area = sum(h["length_m"] * h["width_m"] for h in data["houses"])
    assert data["floor_area_m2"] == floor_area
    assert data["ventilation_opening_m2"] == (floor_area * pct / 100).quantize(D("0.01"), rounding="ROUND_UP")


@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("ground", GROUNDS)
def test_ac2_ground_rows_set_placement_and_drainage(kind, ground):
    result = run("metres", 80, 40, {kind: 100}, ground=ground, water_source="none")
    places, strip, note = GROUND_ROWS[ground]
    layout = result["layout"]
    assert [(p["place"], p["side"]) for p in layout["places"]] == [(n, s) for n, s, _ in places]
    assert layout["drain_strip_m"] == strip and layout["drainage_note"] == note
    for name, side_, order in places:
        assert number("placement", ground, name, "side") == side_
        assert number("placement", ground, name, "order") == str(order)
    assert number("drainage", ground, "note_key") == note
    assert D(number("drainage", ground, "drain_strip_m")) == strip


@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("power", POWERS)
@pytest.mark.parametrize("start", STARTS)
def test_ac2_warmth_method_rows_per_power_and_start(kind, power, start):
    result = run("metres", 80, 40, {kind: 100}, power=power, flock_start=start)
    effective = start if kind != "broilers" else "day_old_chicks"
    data = result["types"][kind]
    assert data["warmth_method"] == number("warmth_method", power, effective, "method")
    assert data["warmth_needs_power"] == number("warmth_method", power, effective, "needs_power")
    if power == "none":
        assert data["warmth_needs_power"] == "no"
        if effective in ("day_old_chicks", "not_sure"):
            assert data["warmth_method"] == "deep_bedding_and_cover"  # day-old chicks with power none


@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("experience", EXPERIENCES)
def test_ac2_experience_changes_only_wording_never_a_number(kind, experience):
    reference = run("metres", 16, 12, {kind: 300}, experience="first_time")
    other = run("metres", 16, 12, {kind: 300}, experience=experience)
    assert other["experience_roadmap_key"] == "roadmap_" + experience
    strip = lambda r: {k: v for k, v in r.items() if k != "experience_roadmap_key"}  # noqa: E731
    assert strip(other) == strip(reference)


def test_ac2_every_offered_choice_is_covered():
    from apps.planner import fields
    choices = {f["name"]: f["choices"] for f in fields.FIELDS if f["kind"] == "choice"}
    assert choices["flock_start"] == ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"] == STARTS
    assert choices["warmth"] == WARMTHS and choices["ground"] == GROUNDS
    assert choices["experience"] == EXPERIENCES and choices["power"] == POWERS
    assert choices["water_source"] == ["piped", "borehole", "rain_tank", "none"]


def test_ac2_smoke_every_choice_combination_runs_for_every_type():
    """A smoke test only (nothing about numbers); the exact combination
    fixtures are the next two tests."""
    for kind in ("layers", "broilers", "kienyeji"):
        for start in STARTS:
            for warmth in WARMTHS:
                for ground in GROUNDS:
                    for power in POWERS:
                        run("metres", 80, 40, {kind: 100}, flock_start=start, warmth=warmth,
                            ground=ground, power=power)
    for water in ("piped", "borehole", "rain_tank", "none"):
        out = run("metres", 80, 40, {"layers": 100}, water_source=water)
        assert (out["water_storage_litres"] is not None) == (water == "none")


def test_ac2_combination_fixture_layers_wet_ground_hot_water_none_power_none():
    """100 layers, young birds (10 percent extra floor), hot, wet ground,
    water none, power none. Worked by hand: floor 100 / 4 x 1.1 = 27.5 m2,
    length 27.5 / 3 = 9.17 so 9.5 m; floor of the house 28.5 m2; opening
    12 percent = 3.42 m2; 120 litres so a 1 x 1 m tank; band across (wet
    order: water point, tank, feed store, clean entry, manure shed)
    2+1+1+1+3+1+2+1+3 = 15, widest place 2, drain strip 2: run 3+2+2+2 = 9."""
    r = run("metres", 80, 40, {"layers": 100}, flock_start="young_birds", warmth="hot",
            ground="wet_after_rain", water_source="none", power="none")
    data = r["types"]["layers"]
    assert [(h["birds"], h["length_m"], h["width_m"]) for h in data["houses"]] == [(100, D("9.5"), D(3))]
    assert data["floor_area_m2"] == D("28.5") and data["ventilation_opening_m2"] == D("3.42")
    assert (data["warmth_method"], data["warmth_needs_power"]) == ("extra_bedding", "no")
    assert r["water_storage_litres"] == D(120)
    got = [(p["place"], p["side"], p["x_m"], p["y_m"], p["length_m"], p["width_m"]) for p in r["layout"]["places"]]
    assert got == [("water_point", "upslope", D(5), D(0), D(2), D(2)),
                   ("water_storage", "upslope", D(5), D(3), D(1), D(1)),
                   ("feed_store", "beside", D(5), D(5), D(3), D(2)),
                   ("clean_entry", "entry", D(5), D(9), D(2), D(1)),
                   ("manure_shed", "downslope", D(5), D(12), D(3), D(2))]
    assert r["layout"]["drain_strip_m"] == D(2) and r["layout"]["drainage_note"] == "drain_note_wet"
    assert (r["layout"]["footprint_longer_m"], r["layout"]["footprint_shorter_m"]) == (D(15), D(9))
    assert r["case"] == 1


def test_ac2_combination_fixture_broilers_sloping_cool_water_none_ready_to_lay_answer():
    """600 broilers; the flock-start answer ready to lay is ignored for
    broilers (day-old). Floor 600 x 1.1 / 8 = 82.5 m2, 82.5 / 4 = 20.63 so
    one 21 x 4 m house (84 m2); opening 10 percent = 8.4 m2; 600 x 0.5 x 4 =
    1,200 litres so a 1.5 x 1.5 m tank; band across (sloping order) 2+1+1.5+
    1+4+1+2+1+4 = 17.5, widest place 3, strip 1: run 4+2+3+1 = 10."""
    r = run("metres", 80, 40, {"broilers": 600}, flock_start="ready_to_lay", warmth="cool_highland",
            ground="sloping", water_source="none")
    data = r["types"]["broilers"]
    assert data["flock_start"] == "day_old_chicks"
    assert [(h["birds"], h["length_m"], h["width_m"]) for h in data["houses"]] == [(600, D(21), D(4))]
    assert data["floor_area_m2"] == D(84) and data["ventilation_opening_m2"] == D("8.4")
    assert (data["warmth_method"], data["warmth_needs_power"]) == ("electric_brooder_lamp", "yes")
    assert r["water_storage_litres"] == D(1200)
    tank = [p for p in r["layout"]["places"] if p["place"] == "water_storage"][0]
    assert (tank["length_m"], tank["width_m"]) == (D("1.5"), D("1.5"))
    assert r["layout"]["drain_strip_m"] == D(1)
    assert (r["layout"]["footprint_longer_m"], r["layout"]["footprint_shorter_m"]) == (D(21), D(10))


# ---------------------------------------------------------------- AC4

def check_versions(result, must_include=()):
    names = [v["table"] for v in result["versions"]]
    assert len(names) == len(set(names))
    for v in result["versions"]:
        raw = (fit_tables.TABLE_DIR / f"{v['table']}.csv").read_bytes()
        assert v["fingerprint"] == hashlib.sha256(raw).hexdigest()
        assert v["version"] == "1" and v["checked"] is False
    for name in must_include:
        assert name in names


ALWAYS = ["bird_range", "house_sizes", "density", "flock_start", "ventilation", "warmth_method",
          "places", "placement", "layout", "drainage", "experience"]


def test_ac4_every_output_names_each_table_version_and_fingerprint():
    for f in LAND_FIXTURES:
        result = run(f[1], f[2], f[3], f[4], **f[5])
        check_versions(result, ALWAYS)
        assert ("water_storage" in [v["table"] for v in result["versions"]]) == (f[5].get("water_source") == "none")
    for f in TOO_SMALL:
        check_versions(run("metres", 5, 4, f[1]), ALWAYS)
    for f in FLOOR_FIXTURES:
        check_versions(run(f[1], f[2], f[3], f[4]), ALWAYS)
    check_versions(run("metres", 80, 40, {"layers": 5000}, water_source="none"), ALWAYS + ["water_storage"])
