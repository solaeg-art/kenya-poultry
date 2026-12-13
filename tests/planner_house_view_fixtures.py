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
