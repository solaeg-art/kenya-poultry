"""The picture request (TASK-050, ADR-022 (2) and (6), ADR-020 (4)).

A request holds only the number of houses of each type, each bird type and
its number, the part names in the farmer's language and the county, inside
the fixed instructions below. Nothing else of the plan is read: no house
length, width or height, budget, land, link, address, other answer, money
figure or Claude's text.

The fixed instructions are TASK-047's recorded texts byte for byte (claude30,
evidence/I002-TASK-047/instructions.md). Any change reruns SPIKE-012. The part
names come from the wording list's `picture.part.*` entries.

The house count is the engine's own house rule, always for day-old chicks
(komy, 2026-12-22), so the flock-start answer never shows in a request.
"""
from apps.planner import fields, fit_engine, picture_money, wording
from apps.planner.fit_tables import TableSet

SIZE = "1536x1024"
QUALITY = "medium"
COUNT = 1
OUTPUT_FORMAT = "jpeg"
OUTPUT_COMPRESSION = 40
# The only fields a request carries (ADR-022 (1); no `user`, no
# `safety_identifier`, no file).
REQUEST_FIELDS = ("model", "prompt", "n", "size", "quality", "complexity",
                  "output_format", "output_compression")

LANGS = ("en", "sw")

# The subject heads.
FARM = "s1"
CUTAWAY = "s2"
INSIDE = "s3"
HEADS = {
    FARM: (
        "Make one photo-like, labelled 3D view of a whole small poultry farm, seen from above and "
        "to one side, standing on plain open ground. Each house has a wooden frame, an iron-sheet "
        "roof, mesh walls and a block dwarf wall. Birds are inside, with feeders and drinkers, and "
        "the floor is not crowded. Also show a feed store, a water point, a manure shed and a clean "
        "entry with a footbath."),
    CUTAWAY: (
        "Make one photo-like, labelled 3D cutaway view of one poultry house with part of the roof "
        "and one wall cut away. The house has a wooden frame, an iron-sheet roof, mesh walls and a "
        "block dwarf wall. Birds are inside, with feeders and drinkers, and the floor is not "
        "crowded."),
    INSIDE: (
        "Make one photo-like, labelled 3D view from inside one poultry house, looking along the "
        "house. The house has a wooden frame, an iron-sheet roof, mesh walls and a block dwarf "
        "wall. Birds are on the floor with feeders and drinkers, and the floor is not crowded."),
}

# rule.frame, rule.numbers, rule.labels and rule.new, in the order sent.
RULES = (
    "Show the timber frame only at the corners, the door, the eave and the ridge, with mesh panels "
    "between, and no row of evenly spaced posts or rafters.",
    "No numbers, no measurements, labels are part names only. Any figure in this request is for "
    "you to read and must not be written in the picture.",
    "Write each label exactly as quoted in the list below, spelled as quoted, once each, and no "
    "other text anywhere in the picture.",
    "Draw everything new; copy nothing from any picture, logo or reference.",
)

FARM_TYPE = "{title} type: {houses} with {birds} birds. Labels for this type: {labels}."
BIRD_LINE = "Bird type: {kind}, {birds} birds. "
HOUSE_TYPE = "Labels for the {kind} house: {labels}."
PLACES = "Labels for the farm's places: {labels}."
COUNTY = "The farm is in {county} County, Kenya."

PLACE_PARTS = ("feed_store", "water_point", "manure_shed", "clean_entry")


def farm_parts(kind):
    return (f"house_{kind}", "feeders", "drinkers", kind)


def house_parts(kind):
    return (f"house_{kind}", "roof", "mesh", "dwarf", "feeders", "drinkers", kind)


def labels(parts, lang):
    return ", ".join(f'"{wording.text("picture.part." + part, lang)}"' for part in parts)


def farm_type_line(kind, houses, birds, lang):
    words = "1 house" if houses == 1 else f"{houses} houses"
    return FARM_TYPE.format(title=kind.capitalize(), houses=words, birds=birds,
                            labels=labels(farm_parts(kind), lang))


def house_type_block(kind, lang):
    return HOUSE_TYPE.format(kind=kind, labels=labels(house_parts(kind), lang))


def places_line(lang):
    return PLACES.format(labels=labels(PLACE_PARTS, lang))


def farm_prompt(types, county, lang):
    """Picture 1. `types` is (type, houses, birds) in the order layers,
    broilers, kienyeji."""
    lines = [HEADS[FARM], *RULES]
    lines += [farm_type_line(kind, houses, birds, lang) for kind, houses, birds in types]
    lines += [places_line(lang), COUNTY.format(county=county)]
    return "\n".join(lines)


def house_prompt(subject, kind, birds, county, lang):
    """Pictures 2 and 3: one house of one type, as a cutaway or from inside."""
    return "\n".join([
        HEADS[subject], *RULES,
        BIRD_LINE.format(kind=kind, birds=birds) + house_type_block(kind, lang),
        COUNTY.format(county=county),
    ])


def houses_for(kind, birds, tables):
    """The number of houses of a type, as for day-old chicks."""
    houses, _, _ = fit_engine._per_type(tables, kind, birds, fit_engine.BROILER_START)
    return len(houses)


def _request(prompt):
    return {
        "model": picture_money.model_alias(),
        "prompt": prompt,
        "n": COUNT,
        "size": SIZE,
        "quality": QUALITY,
        "complexity": picture_money.complexity(),
        "output_format": OUTPUT_FORMAT,
        "output_compression": OUTPUT_COMPRESSION,
    }


def build(birds, county, lang, tables=None):
    """The 3 requests of one plan, in picture order: the whole farm; then a
    cutaway of the first two types' houses or, for one type, a cutaway and an
    inside view. `birds` maps a type to the birds the plan is laid out for.
    Anything outside the fixed lists is refused, so no other text can reach a
    request."""
    if lang not in LANGS:
        raise ValueError("unknown language")
    if county not in fields.COUNTIES:
        raise ValueError("unknown county")
    if set(birds) - set(fit_engine.TYPES):
        raise ValueError("unknown bird type")
    if any(type(n) is not int or n < 0 for n in birds.values()):
        raise ValueError("bird numbers are whole numbers")
    kinds = [kind for kind in fit_engine.TYPES if birds.get(kind, 0) > 0]
    if not kinds:
        raise ValueError("no birds in the plan")
    tables = tables or TableSet()
    farm = farm_prompt([(k, houses_for(k, birds[k], tables), birds[k]) for k in kinds], county, lang)
    pairs = ([(CUTAWAY, kinds[0]), (INSIDE, kinds[0])] if len(kinds) == 1
             else [(CUTAWAY, kind) for kind in kinds[:2]])
    return [_request(farm)] + [
        _request(house_prompt(subject, kind, birds[kind], county, lang)) for subject, kind in pairs]


def for_plan(plan, lang, tables=None):
    """The 3 requests of a stored plan (step 1 or step 2 outputs). Only the
    bird types and numbers and the county are read."""
    outputs = plan.outputs.get("base", plan.outputs)
    return build(outputs["birds"], outputs["county"], lang, tables)
