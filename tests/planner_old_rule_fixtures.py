"""The OLD form's made-up fixtures, kept for the old rule engine's own tests
(tests/test_planner_rules.py) until TASK-023 deletes the old engine, tables
and rules (CON-004: made-up data only). The new form's fixtures, the ones
the pages and the kept tests use, are in tests/planner_plan_fixtures.py
(rewritten by TASK-019 / T-038). Copied unchanged from that file at the base.

Made-up planner fixtures for TASK-006's tests (CON-004: made-up data
only; no real name, phone, plan text or personal data anywhere).

The inputs are the twelve fixed fields; the budget band always fits the
smallest house of the made-up ranges table (band index 1 or above), so
every fixture passes T-016's nine refusals. AC1's set includes FR-002's
example: 10 m by 6 m, Nakuru, KES 200,000 to 500,000, 300 layers,
borehole, solar, birds ready to lay, warm, flat and dry, first time.
"""
from copy import deepcopy

# FR-002's example.
BASE = {
    "length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
    "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
    "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
    "ground": "flat_dry", "experience": "first_time",
}


def _fixture(name, **changes):
    return {"name": name, "values": {**BASE, **changes}}


def _vary(name, **changes):
    return {"name": name, "values": {**_VARY_BASE, **changes}}


# AC1: at least ten made-up input sets per language, including FR-002's
# example and komy's 10 m by 20 m land. The rules fit the birds to the
# land, the budget band and the house the land holds (house table), so a
# fixture whose target exceeds them (no_power_house) gets the most that
# fits and the reason.
AC1_FIXTURES = [
    _fixture("fr002_example"),
    _fixture("wide_house", length="12", width="8", layers="400",
             budget_band="over_500k", water_source="piped", power="mains",
             flock_start="day_old_chicks", warmth="cool_highland",
             ground="sloping", experience="kept_layers", county="Kisumu"),
    _fixture("small_flock", length="10", width="6", layers="200",
             water_source="rain_tank", power="none", flock_start="young_birds",
             warmth="hot", ground="wet_after_rain", experience="few_home_chickens",
             county="Nyeri"),
    _fixture("big_house", length="15", width="10", layers="600",
             budget_band="over_500k", county="Machakos"),
    _fixture("chicks_first", length="10", width="10", layers="250",
             water_source="piped", power="mains", flock_start="day_old_chicks",
             warmth="hot", county="Kakamega"),
    _fixture("tiny_run", length="10", width="6", layers="100",
             water_source="rain_tank", warmth="cool_highland", ground="sloping",
             experience="kept_layers", county="Bomet"),
    _fixture("no_power_house", length="20", width="12", layers="900",
             budget_band="over_500k", power="none", warmth="hot",
             experience="few_home_chickens", county="Embu"),
    _fixture("not_sure_everything", length="9", width="7", layers="300",
             water_source="piped", flock_start="not_sure", warmth="not_sure",
             ground="not_sure", county="Meru"),
    _fixture("sloping_young", length="10", width="6", layers="150",
             water_source="rain_tank", flock_start="young_birds",
             ground="sloping", experience="kept_layers", county="Kitui"),
    _fixture("cool_highlands", length="11", width="6", layers="300",
             warmth="cool_highland", county="Nyandarua"),
    _fixture("wet_ground_chicks", length="13", width="8", layers="450",
             budget_band="over_500k", water_source="piped", power="none",
             flock_start="day_old_chicks", ground="wet_after_rain",
             experience="few_home_chickens", county="Siaya"),
    _fixture("little_house", length="8", width="5", layers="80",
             water_source="rain_tank", warmth="hot", county="Vihiga"),
    _fixture("feet_answer", length="33", width="20", unit="feet", layers="250"),
    # komy's inspection example: a 10 m by 20 m piece of land (entered as
    # 20 m long by 10 m wide, the land's long side carries the house)
    _fixture("komy_land_10_by_20", length="20", width="10", layers="300"),
]

# The base the AC3 variations change one answer of at a time.
_VARY_BASE = BASE

# AC3: one fixture per choice of flock start, warmth, ground and
# experience, including each "not sure" and day-old chicks with power
# "none".
AC3_FIXTURES = [
    _vary("flock_start_day_old_chicks", flock_start="day_old_chicks"),
    _vary("flock_start_young_birds", flock_start="young_birds"),
    _vary("flock_start_ready_to_lay", flock_start="ready_to_lay"),
    _vary("flock_start_not_sure", flock_start="not_sure"),
    _vary("warmth_hot", warmth="hot"),
    _vary("warmth_cool_highland", warmth="cool_highland"),
    _vary("warmth_not_sure", warmth="not_sure"),
    _vary("ground_flat_dry", ground="flat_dry"),
    _vary("ground_sloping", ground="sloping"),
    _vary("ground_wet_after_rain", ground="wet_after_rain"),
    _vary("ground_not_sure", ground="not_sure"),
    _vary("experience_first_time", experience="first_time"),
    _vary("experience_few_home_chickens", experience="few_home_chickens"),
    _vary("experience_kept_layers", experience="kept_layers"),
    _vary("day_old_chicks_no_power", flock_start="day_old_chicks", power="none"),
]

# AC2: too-many-layers (land and budget separately), water "none" and
# power "none", at least two fixtures per case per language.
AC2_FIXTURES = [
    _fixture("too_many_for_the_land", layers="500"),           # the land holds 133
    _fixture("too_many_for_the_land_b", length="8", width="6",
             layers="300"),                                    # the land holds 80 (8 x 6)
    _fixture("too_many_for_the_budget", length="20", width="12",
             budget_band="k200k_to_500k", layers="500"),       # budget allows 400
    _fixture("too_many_for_the_budget_b", length="20", width="12",
             budget_band="k200k_to_500k", layers="600"),       # budget allows 400
    _fixture("water_none_a", water_source="none"),
    _fixture("water_none_b", length="12", width="8", layers="400",
             budget_band="over_500k", water_source="none", power="mains",
             warmth="hot", experience="kept_layers", county="Kitui"),
    _fixture("power_none_a", power="none"),
    _fixture("power_none_b", length="12", width="8", layers="400",
             budget_band="over_500k", power="none",
             flock_start="young_birds", warmth="cool_highland",
             ground="sloping", county="Narok"),
]


def case_by_name(name, fixtures=None):
    for case in (fixtures or AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES):
        if case["name"] == name:
            return deepcopy(case["values"])
    raise KeyError(name)
