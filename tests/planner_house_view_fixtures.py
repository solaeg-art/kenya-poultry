"""Made-up fixtures for T-045 (I-002 TASK-025): the eight samples of the house
drawing (smallest and largest design, English and Swahili, metres and feet)
and ADR-011 (7)'s fixture (i) (a test-only made-up house-parts version with
the layers ridge "no source", in both languages). Every size is made up
(CON-004) and comes from the engine's stored outputs. Nothing here ships."""
import tempfile

from apps.planner import fit_engine, house_view
from apps.planner.fit_tables import NO_SOURCE, TableSet
from tests import planner_house_parts_fixtures as parts_fx

ANSWERS = dict(water_source="piped", power="mains", flock_start="day_old_chicks",
               warmth="warm", ground="flat_dry", experience="first_time")
# The smallest design is the layers house for the fewest birds a plan may hold
# (20 birds: 2 m by 3 m, the narrowest width in the house table). The largest is
# the broilers house at the table's longest length (25 m by 4 m, 715 birds, the
# widest width, from a 5,000-bird plan).
DESIGNS = {"smallest": ("layers", 20), "largest": ("broilers", 5000)}
LANGS = ("en", "sw")
UNITS = ("metres", "feet")


def stored(kind, birds, tables=None):
    """The type's engine output (its `house_parts` and its first house)."""
    result = fit_engine.plan("metres", 400, 300, {kind: birds}, tables=tables, **ANSWERS)
    one = result["types"][kind]
    return one["house_parts"], one["houses"][0]


def ridge_no_source_tables(root=None):
    """ADR-011 (7)'s fixture (i): a test-only made-up house-parts version with
    the layers ridge height recorded "no source"."""
    root = root or tempfile.mkdtemp()
    rows = parts_fx.rows_of(**{"layers|3|ridge_height_m": NO_SOURCE})
    return TableSet(parts_fx.version(root, rows))


def samples():
    """Every sample: dicts with name, svg, lang, unit, parts, house, fixture_i."""
    out = []
    for design, (kind, birds) in DESIGNS.items():
        parts, house = stored(kind, birds)
        for lang in LANGS:
            for unit in UNITS:
                out.append({"name": f"{design}-{lang}-{unit}", "design": design, "lang": lang, "unit": unit,
                            "parts": parts, "house": house, "fixture_i": False,
                            "svg": house_view.render(parts, house["length_m"], house["width_m"], lang, unit)})
    parts, house = stored("layers", 20, ridge_no_source_tables())
    for lang in LANGS:
        out.append({"name": f"fixture-i-{lang}", "design": "smallest", "lang": lang, "unit": "metres",
                    "parts": parts, "house": house, "fixture_i": True,
                    "svg": house_view.render(parts, house["length_m"], house["width_m"], lang, "metres")})
    return out


def fallback_samples():
    """The fallback form (fewer labels, a callout list) of the smallest design, both languages."""
    parts, house = stored(*DESIGNS["smallest"])
    return [{"name": f"fallback-{lang}", "lang": lang, "unit": "metres", "parts": parts, "house": house,
             "svg": house_view.render(parts, house["length_m"], house["width_m"], lang, "metres", fallback=True)}
            for lang in LANGS]


# ADR-011 (7)(ii): a test-only made-up house table version giving layers a
# width of 3 m or 9 m, with the eave recorded "no source" (the dwarf wall 0.5,
# the door 2.0, the ridge 3.0 at 3 m and 4.0 at 9 m). The eave is drawn at its
# fixed placeholder: 2.15 m at 3 m (the default 1.5 raised), 3.55 m at 9 m
# (the default 4.5 lowered).
FIXTURE_II = {"3": ("3.0", "2.15"), "9": ("4.0", "3.55")}


def eave_no_source_tables(width, root=None):
    root = root or tempfile.mkdtemp()
    ridge, _ = FIXTURE_II[width]
    return TableSet(parts_fx.version(root, parts_fx.fixture_two(width, ridge), house_width=("layers", width)))


def fixture_ii_samples():
    """The fixture (ii) samples: width 3 m and 9 m, English and Swahili, metres."""
    out = []
    for width in FIXTURE_II:
        parts, house = stored("layers", 100, eave_no_source_tables(width))
        for lang in LANGS:
            out.append({"name": f"fixture-ii-{width}m-{lang}", "design": "smallest", "lang": lang,
                        "unit": "metres", "parts": parts, "house": house, "fixture_ii": width,
                        "svg": house_view.render(parts, house["length_m"], house["width_m"], lang, "metres")})
    return out


def site_plan_samples():
    """The site plan of made-up confirmed plans (a fitting mix, a land-short far-too-small plan, the
    large flock), English and Swahili, for the 360-pixel browser check (TASK-029)."""
    from apps.planner import site_plan
    from tests import planner_task029_fixtures as t29

    out = []
    for name, values in {**t29.LAND_SHORT, **t29.LARGE_FLOCK, "three_types": t29.FITTING["three_types"]}.items():
        s2 = t29.outputs(values)
        for lang in LANGS:
            out.append({"name": f"site-{name}-{lang}", "lang": lang,
                        "svg": site_plan.render(s2["design"], s2["base"]["unit"], s2["base"]["land_length"],
                                                s2["base"]["land_width"], lang)})
    return out


TYPES = ("layers", "broilers", "kienyeji")


def type_samples():
    """TASK-034 (ADR-011 (7) (x), AC3): the smallest (20 birds) and the largest (5,000 birds) house of each
    of the three types, English and Swahili, metres; every part sized from the committed made-up tables."""
    out = []
    for kind in TYPES:
        for design, birds in (("smallest", 20), ("largest", 5000)):
            parts, house = stored(kind, birds)
            for lang in LANGS:
                out.append({"name": f"type-{kind}-{design}-{lang}", "design": design, "lang": lang, "unit": "metres",
                            "type": kind, "parts": parts, "house": house,
                            "svg": house_view.render(parts, house["length_m"], house["width_m"], lang, "metres")})
    return out
