"""FR-001's allowed inputs (v026, TASK-019): one source for the form, the
submit handling and the field-list test (AC1).

Only structure lives here: field names, kinds and the ordered choice
values. Every user-visible label and choice text is in the wording list
(apps/planner/wording.json), where the build's banned-word checks do not
read it, as SPIKE-002 and T-015 kept sentence data outside .py files.

Choices are fixed exactly as FR-001 states them. The three questions that
FR-001 gives a "not sure" choice carry it; the others do not.
"""

UNIT = "unit"
LENGTH = "length"
WIDTH = "width"
COUNTY = "county"
BUDGET_BAND = "budget_band"
LAYERS = "layers"
WATER_SOURCE = "water_source"
POWER = "power"
FLOCK_START = "flock_start"
WARMTH = "warmth"
GROUND = "ground"
EXPERIENCE = "experience"

# Kenya's 47 counties (FR-001). The farmer picks the county, never an
# exact location.
COUNTIES = [
    "Mombasa", "Kwale", "Kilifi", "Tana River", "Lamu", "Taita Taveta",
    "Garissa", "Wajir", "Mandera", "Marsabit", "Isiolo", "Meru",
    "Tharaka Nithi", "Embu", "Kitui", "Machakos", "Makueni", "Nyandarua",
    "Nyeri", "Kirinyaga", "Murang'a", "Kiambu", "Turkana", "West Pokot",
    "Samburu", "Trans Nzoia", "Uasin Gishu", "Elgeyo Marakwet", "Nandi",
    "Baringo", "Laikipia", "Nakuru", "Narok", "Kajiado", "Kericho",
    "Bomet", "Kakamega", "Vihiga", "Bungoma", "Busia", "Siaya", "Kisumu",
    "Homa Bay", "Migori", "Kisii", "Nyamira", "Nairobi",
]

# The old form's budget bands (retired with the form, TASK-019; the old
# engine and validator modules still read these names until TASK-023). The
# new form has no band. The bands, lowest first, so a band index can be compared with the
# ranges table's lowest band that fits the smallest house.
BUDGET_BANDS = ["under_200k", "k200k_to_500k", "over_500k"]

# The budget choices the form offers (FR-001 v014): "under KES 200,000" is
# off the form. The engine keeps its three-band order list above, byte for
# byte; this separate list is only what a farmer can pick (ADR-016 (1)).
OFFERED_BUDGET_BANDS = ["k200k_to_500k", "over_500k"]

# FR-001 v026 (TASK-019): the form's fields. `length`, `width` and `budget`
# are typed numbers (no band, no upper or lower limit); each bird type is a
# tick box (`type_<type>`) with its own typed whole number (`<type>`); the
# flock-start question is asked once for each layer or kienyeji type chosen
# (posted as `flock_start_layers` and `flock_start_kienyeji`), never for
# broilers; experience is asked once.
BUDGET = "budget"
BROILERS = "broilers"
KIENYEJI = "kienyeji"
BIRD_TYPES = (LAYERS, BROILERS, KIENYEJI)
# The types that get a flock-start question; broilers always start as chicks.
START_TYPES = (LAYERS, KIENYEJI)
FLOCK_STARTS = ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"]

FIELDS = [
    {"name": UNIT, "kind": "choice", "choices": ["metres", "feet"]},
    {"name": LENGTH, "kind": "number", "step": "any"},
    {"name": WIDTH, "kind": "number", "step": "any"},
    {"name": BUDGET, "kind": "number", "step": "any"},
    {"name": COUNTY, "kind": "choice", "choices": COUNTIES},
    {"name": LAYERS, "kind": "count", "step": "1"},
    {"name": BROILERS, "kind": "count", "step": "1"},
    {"name": KIENYEJI, "kind": "count", "step": "1"},
    {"name": WATER_SOURCE, "kind": "choice",
     "choices": ["piped", "borehole", "rain_tank", "none"]},
    {"name": POWER, "kind": "choice", "choices": ["mains", "solar", "none"]},
    {"name": FLOCK_START, "kind": "choice", "choices": FLOCK_STARTS,
     "per_type": START_TYPES},
    {"name": WARMTH, "kind": "choice",
     "choices": ["hot", "warm", "cool_highland", "not_sure"]},
    {"name": GROUND, "kind": "choice",
     "choices": ["flat_dry", "sloping", "wet_after_rain", "not_sure"]},
    {"name": EXPERIENCE, "kind": "choice",
     "choices": ["first_time", "few_home_chickens", "kept_layers"]},
]

FIELD_NAMES = [f["name"] for f in FIELDS]

# The hidden field that carries the fresh 256-bit form token (design flow
# 1). It is not one of the farmer's inputs.
TOKEN_FIELD = "form_token"


def type_flag(kind):
    """The tick box that chooses a bird type."""
    return f"type_{kind}"


def start_name(kind):
    """The posted name of a type's flock-start question."""
    return f"flock_start_{kind}"


def posted_names():
    """Every name the form posts (the token excluded), in form order."""
    names = [UNIT, LENGTH, WIDTH, BUDGET, COUNTY]
    for kind in BIRD_TYPES:
        names += [type_flag(kind), kind]
    names += [WATER_SOURCE, POWER] + [start_name(kind) for kind in START_TYPES]
    return names + [WARMTH, GROUND, EXPERIENCE]
