"""FR-001's twelve allowed inputs: one source for the form, the submit
handling and the field-list test (AC1).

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

# The budget bands, lowest first, so a band index can be compared with the
# ranges table's lowest band that fits the smallest house.
BUDGET_BANDS = ["under_200k", "k200k_to_500k", "over_500k"]

# The budget choices the form offers (FR-001 v014): "under KES 200,000" is
# off the form. The engine keeps its three-band order list above, byte for
# byte; this separate list is only what a farmer can pick (ADR-016 (1)).
OFFERED_BUDGET_BANDS = ["k200k_to_500k", "over_500k"]

FIELDS = [
    {"name": LENGTH, "kind": "number", "step": "any"},
    {"name": WIDTH, "kind": "number", "step": "any"},
    {"name": UNIT, "kind": "choice", "choices": ["metres", "feet"]},
    {"name": COUNTY, "kind": "choice", "choices": COUNTIES},
    {"name": BUDGET_BAND, "kind": "choice", "choices": OFFERED_BUDGET_BANDS},
    {"name": LAYERS, "kind": "number", "step": "1"},
    {"name": WATER_SOURCE, "kind": "choice",
     "choices": ["piped", "borehole", "rain_tank", "none"]},
    {"name": POWER, "kind": "choice", "choices": ["mains", "solar", "none"]},
    {"name": FLOCK_START, "kind": "choice",
     "choices": ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"]},
    {"name": WARMTH, "kind": "choice",
     "choices": ["hot", "warm", "cool_highland", "not_sure"]},
    {"name": GROUND, "kind": "choice",
     "choices": ["flat_dry", "sloping", "wet_after_rain", "not_sure"]},
    {"name": EXPERIENCE, "kind": "choice",
     "choices": ["first_time", "few_home_chickens", "kept_layers"]},
]

FIELD_NAMES = [f["name"] for f in FIELDS]

# The hidden field that carries the fresh 256-bit form token (design flow
# 1). It is not one of the twelve inputs the farmer fills in.
TOKEN_FIELD = "form_token"
