"""Made-up planner fixtures (CON-004: made-up data only; no real name,
phone, plan text or personal data anywhere).

The answers are the new form's fields (FR-001 v026, TASK-019): the land
typed in metres or feet, the budget typed in KES, the county, each bird
type chosen by its tick box (`type_<type>`) with its typed whole number,
a flock start for each layer or kienyeji type chosen, and the other
choices. The base set is a valid new-shape answer set that makes a plan:
300 layers bought ready to lay on a 40 by 20 metre piece of land with a
budget that covers the money needed.
"""
from copy import deepcopy

BASE = {
    "unit": "metres", "length": "40", "width": "20", "budget": "2000000",
    "county": "Nakuru", "type_layers": "on", "layers": "300",
    "flock_start_layers": "ready_to_lay", "water_source": "borehole",
    "power": "solar", "warmth": "warm", "ground": "flat_dry",
    "experience": "first_time",
}


def _fixture(name, **changes):
    return {"name": name, "values": {**BASE, **changes}}


def _vary(name, **changes):
    return {"name": name, "values": {**_VARY_BASE, **changes}}


# Made-up answer sets: single types and mixes, metres and feet, each choice
# of the extra answers, including FR-002's example (BASE).
AC1_FIXTURES = [
    _fixture("fr002_example"),
    _fixture("wide_house", length="50", width="30", layers="400", budget="3000000",
             water_source="piped", power="mains", flock_start_layers="day_old_chicks",
             warmth="cool_highland", ground="sloping", experience="kept_layers",
             county="Kisumu"),
    _fixture("small_flock", layers="200", water_source="rain_tank", power="none",
             flock_start_layers="young_birds", warmth="hot", ground="wet_after_rain",
             experience="few_home_chickens", county="Nyeri"),
    _fixture("broilers_only", type_layers="", layers="", flock_start_layers="",
             type_broilers="on", broilers="500", county="Kakamega"),
    _fixture("kienyeji_only", type_layers="", layers="", flock_start_layers="",
             type_kienyeji="on", kienyeji="200", flock_start_kienyeji="day_old_chicks",
             county="Embu"),
    _fixture("layers_and_broilers", type_broilers="on", broilers="300", county="Meru"),
    _fixture("three_types", length="60", width="30", budget="4000000", layers="200",
             type_broilers="on", broilers="200", type_kienyeji="on", kienyeji="100",
             flock_start_kienyeji="young_birds", county="Machakos"),
    _fixture("not_sure_everything", flock_start_layers="not_sure", warmth="not_sure",
             ground="not_sure", water_source="piped", county="Kitui"),
    _fixture("feet_answer", unit="feet", length="130", width="65", county="Bomet"),
    _fixture("land_too_small", length="12", width="8", county="Siaya"),
    _fixture("budget_too_small", budget="150000", county="Vihiga"),
    # komy's inspection example: a 10 m by 20 m piece of land (entered as
    # 20 m long by 10 m wide, the land's long side carries the house)
    _fixture("komy_land_10_by_20", length="20", width="10", layers="300"),
]

# The base the AC3 variations change one answer of at a time.
_VARY_BASE = BASE

# One fixture per choice of flock start, warmth, ground and experience,
# including each "not sure" and day-old chicks with power "none".
AC3_FIXTURES = [
    _vary("flock_start_day_old_chicks", flock_start_layers="day_old_chicks"),
    _vary("flock_start_young_birds", flock_start_layers="young_birds"),
    _vary("flock_start_ready_to_lay", flock_start_layers="ready_to_lay"),
    _vary("flock_start_not_sure", flock_start_layers="not_sure"),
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
    _vary("day_old_chicks_no_power", flock_start_layers="day_old_chicks", power="none"),
]

# Water "none" and power "none", two fixtures each.
AC2_FIXTURES = [
    _fixture("water_none_a", water_source="none"),
    _fixture("water_none_b", length="50", width="30", layers="400", budget="3000000",
             water_source="none", power="mains", warmth="hot",
             experience="kept_layers", county="Kitui"),
    _fixture("power_none_a", power="none"),
    _fixture("power_none_b", length="50", width="30", layers="400", budget="3000000",
             power="none", flock_start_layers="young_birds", warmth="cool_highland",
             ground="sloping", county="Narok"),
    # land and money that fit partly or not at all (step 1's three cases)
    _fixture("land_cuts_the_layers", length="30", width="14", county="Baringo"),
    _fixture("money_cuts_the_layers", budget="250000", county="Laikipia"),
    _fixture("land_and_money_cut_a_mix", length="30", width="20", budget="400000",
             type_broilers="on", broilers="300", county="Kajiado"),
    _fixture("kienyeji_ready_to_lay", type_layers="", layers="", flock_start_layers="",
             type_kienyeji="on", kienyeji="300", flock_start_kienyeji="ready_to_lay",
             county="Nyamira"),
    _fixture("broilers_in_feet", unit="feet", length="130", width="65", type_layers="",
             layers="", flock_start_layers="", type_broilers="on", broilers="800",
             county="Kisii"),
    _fixture("layers_and_kienyeji_start_apart", type_kienyeji="on", kienyeji="200",
             flock_start_kienyeji="day_old_chicks", flock_start_layers="ready_to_lay",
             county="Nandi"),
]


def case_by_name(name, fixtures=None):
    for case in (fixtures or AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES):
        if case["name"] == name:
            return {key: value for key, value in deepcopy(case["values"]).items()
                    if value != ""}
    raise KeyError(name)
