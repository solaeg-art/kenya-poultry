"""T-050 (I-002 TASK-029, SLICE-010): the scaled site plan, the house view's "no source" eave
(ADR-011 (7)(ii)), the view drawn safely inside an HTML page, and the removal of the old drawing
code. AC1 (every label and drawn length equals the stored values, one scale, a scale bar, the land
outline labelled; fixture (ii)), AC2 (the overrun drawn past the outline), AC3 (at most 300 KB, no
outside resource), AC5 (the old code is gone). Pure code and files: no database, no network, no
browser (the browser checks are folded into tests/test_planner_house_view.py). Made-up data only
(CON-004)."""
import copy
import inspect
import re
import subprocess
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from apps.planner import house_view, site_plan, wording
from tests import planner_house_view_fixtures as hvx
from tests import planner_task029_fixtures as t29

SVG = "{http://www.w3.org/2000/svg}"
ROOT = Path(__file__).resolve().parent.parent
FOOT = Fraction(3048, 10000)
ALL = {**t29.FITTING, **t29.LAND_SHORT, **t29.MONEY_ONLY_SHORT, **t29.LARGE_FLOCK, **t29.LARGEST_MIX}
OUT = {name: t29.outputs(values) for name, values in ALL.items()}
NO_STRUCTURE = ("beam", "post", "foundation", "footing", "strength", "spacing", "rafter", "truss",
                "concrete", "stilt", "posts", "joist")
ITEMS = ("eave_height_m", "ridge_height_m", "dwarfwall_height_m", "door_width_m", "door_height_m",
         "footbath_length_m", "footbath_width_m")


def expected(metres, unit):
    """One stored size in the farmer's unit, worked here on its own (one decimal)."""
    value = Fraction(str(metres))
    if unit == "feet":
        value = value / FOOT
    tenths = (value * 10 + Fraction(1, 2)).__floor__()
    return f"{Decimal(tenths) / 10:.1f} {'ft' if unit == 'feet' else 'm'}"


def plan(name, lang="en", s2=None):
    s2 = s2 or OUT[name]
    markup = site_plan.render(s2["design"], s2["base"]["unit"], s2["base"]["land_length"],
                              s2["base"]["land_width"], lang)
    return markup, ET.fromstring(markup), s2


def cls(root, tag, css):
    return [e for e in root.iter(f"{SVG}{tag}") if e.get("class") == css]


def num(element, name):
    return float(element.get(name))


CASES = [(name, lang) for name in ALL for lang in ("en", "sw")]


# ---------------------------------------------------------------- AC1: one scale, stored sizes

@pytest.mark.parametrize("name, lang", CASES)
def test_every_house_and_place_is_its_stored_size_at_the_one_scale(name, lang):
    _, root, s2 = plan(name, lang)
    design, scale = s2["design"], float(root.get("data-scale"))
    turned = root.get("data-turned") == "yes"
    houses, places = cls(root, "rect", "house"), cls(root, "rect", "place")
    assert len(houses) == len(design["houses"]) and len(places) == len(design["places"])
    stored = ([("house", h) for h in design["houses"]] + [("place", p) for p in design["places"]])
    for (kind, item), rect in zip(stored, houses + places):
        length, width = float(item["length_m"]), float(item["width_m"])
        assert (num(rect, "data-length-m"), num(rect, "data-width-m")) == (length, width)
        # the layout runs along x with the width and along y with the length; a turned plan swaps them
        drawn_w, drawn_h = (length, width) if turned else (width, length)
        assert num(rect, "width") == pytest.approx(drawn_w * scale, abs=0.02)
        assert num(rect, "height") == pytest.approx(drawn_h * scale, abs=0.02)
        x, y = float(item["x_m"]), float(item["y_m"])
        px, py = (y, x) if turned else (x, y)
        assert num(rect, "x") == pytest.approx(site_plan.LEFT + px * scale, abs=0.02)
        assert num(rect, "y") == pytest.approx(site_plan.TOP + py * scale, abs=0.02)


@pytest.mark.parametrize("name, lang", CASES)
def test_the_legend_names_every_house_and_place_with_its_size_in_the_farmers_unit(name, lang):
    _, root, s2 = plan(name, lang)
    unit, design = s2["base"]["unit"], s2["design"]
    rows = [e for e in root.iter(f"{SVG}text") if e.get("class") == "label legend"]
    total = 0
    for row in rows:
        total += int(row.get("data-count"))
        text = " ".join("".join(t.itertext()) for t in row.iter(f"{SVG}tspan"))
        head, _, size = text.rpartition(": ")
        assert row.get("data-size") == size
        count = int(row.get("data-count"))
        assert head.startswith(f"{count} × ") if count > 1 else not head.startswith("1 ×")
        if " × " in size:                       # a house or a place: length × width, stored sizes
            length, width = size.split(" × ")
            assert any(expected(i["length_m"], unit) == length and expected(i["width_m"], unit) == width
                       for i in design["houses"] + design["places"])
        else:                                         # the drain strip: its stored width
            assert size == expected(design["drain_strip_m"], unit)
    strip = 1 if Fraction(design["drain_strip_m"]) > 0 else 0            # a drain strip is drawn when the ground has one
    assert total == len(design["houses"]) + len(design["places"]) + strip
    names = " ".join("".join(r.itertext()) for r in rows)
    for kind in s2["kinds"]:
        assert wording.text("drawing.house_site", lang).replace("[type]", wording.text("type_" + kind, lang)) in names
    for place in {p["place"] for p in design["places"]}:
        key = site_plan.PLACE_KEYS[place]
        assert wording.text(key, lang) in names


@pytest.mark.parametrize("name, lang", [(n, "en") for n in ALL] + [("three_types", "sw"), ("short_mix_feet", "sw")])
def test_the_land_outline_is_labelled_with_the_farmers_length_and_width_in_his_unit(name, lang):
    _, root, s2 = plan(name, lang)
    base, scale = s2["base"], float(root.get("data-scale"))
    unit = base["unit"]
    per = FOOT if unit == "feet" else Fraction(1)
    length, width = Fraction(base["land_length"]) * per, Fraction(base["land_width"]) * per
    land = cls(root, "rect", "land")[0]
    assert num(land, "width") == pytest.approx(float(max(length, width)) * scale, abs=0.02)   # longer side across the page
    assert num(land, "height") == pytest.approx(float(min(length, width)) * scale, abs=0.02)
    labels = {e.get("data-side"): "".join(e.itertext()) for e in root.iter(f"{SVG}text") if e.get("data-side")}
    across_key, down_key = (("drawing.land_length", "drawing.land_width") if length >= width
                            else ("drawing.land_width", "drawing.land_length"))
    assert labels["across"] == f"{wording.text(across_key, lang)} {expected(max(length, width), unit)}"
    assert labels["down"] == f"{wording.text(down_key, lang)} {expected(min(length, width), unit)}"
    assert expected(Fraction(base["land_length"]) * per, unit) in " ".join(labels.values())
    assert expected(Fraction(base["land_width"]) * per, unit) in " ".join(labels.values())


def test_a_land_typed_with_the_width_longer_than_the_length_is_labelled_the_right_way_round():
    values = {**t29.FITTING["fr002_example"], "length": "20", "width": "40"}
    s2 = t29.outputs(values)
    _, root, _ = plan(None, "en", s2)
    labels = {e.get("data-side"): "".join(e.itertext()) for e in root.iter(f"{SVG}text") if e.get("data-side")}
    assert labels["across"] == "Land width 40.0 m" and labels["down"] == "Land length 20.0 m"


# ---------------------------------------------------------------- AC1, AC2: the footprint and the overrun

def extent(root):
    """The drawn bottom-right of the houses, places and strip, and the land outline's, in drawing units."""
    boxes = [r for r in root.iter(f"{SVG}rect") if r.get("class") in ("house", "place", "strip")]
    land = cls(root, "rect", "land")[0]
    return (max(num(r, "x") + num(r, "width") for r in boxes), max(num(r, "y") + num(r, "height") for r in boxes),
            num(land, "x") + num(land, "width"), num(land, "y") + num(land, "height"))


@pytest.mark.parametrize("name", list(ALL))
def test_a_fitting_plan_lies_inside_the_outline_and_a_land_short_plan_runs_past_it(name):
    _, root, s2 = plan(name)
    right, bottom, land_right, land_bottom = extent(root)
    short = s2["base"]["case"] == 3 and s2["base"]["land_more"] is not None
    if name in t29.LAND_SHORT:
        assert short and root.get("data-overrun") == "yes"
        assert right > land_right + 0.5 or bottom > land_bottom + 0.5        # drawn past the outline
    elif name in t29.MONEY_ONLY_SHORT or s2["base"]["case"] != 3:
        assert not short
        if s2["base"]["land_more"] is None:
            assert root.get("data-overrun") == "no"
            assert right <= land_right + 0.02 and bottom <= land_bottom + 0.02


def test_the_footprints_longer_side_lies_along_the_lands_longer_side_both_ways_round():
    long_land = plan("fr002_example")[1]                    # a 25 m long house across, 7 m run, on 40 m by 20 m land
    assert long_land.get("data-turned") == "yes"
    s2 = OUT["fr002_example"]
    turned = copy.deepcopy(s2["design"])
    # the same layout with its run and across swapped (a tall footprint): the plan is drawn turned
    for item in turned["houses"] + turned["places"]:
        item["x_m"], item["y_m"], item["width_m"], item["length_m"] = item["y_m"], item["x_m"], item["length_m"], item["width_m"]
    run = max(Fraction(i["x_m"]) + Fraction(i["width_m"]) for i in turned["houses"] + turned["places"])
    cross = max(Fraction(i["y_m"]) + Fraction(i["length_m"]) for i in turned["houses"] + turned["places"])
    turned["drain_strip_m"] = "0"
    turned["footprint_longer_m"], turned["footprint_shorter_m"] = (str(max(run, cross)), str(min(run, cross)))
    root = ET.fromstring(site_plan.render(turned, "metres", "40", "20", "en"))
    assert (run > cross) and root.get("data-turned") == "no"


# ---------------------------------------------------------------- AC1: the scale bar

@pytest.mark.parametrize("name", ["fr002_example", "feet_answer", "short_mix_feet", "large_flock", "largest_mix"])
def test_the_scale_bar_is_a_round_length_of_the_farmers_unit_at_the_one_scale_below_the_plan(name):
    _, root, s2 = plan(name)
    unit, scale = s2["base"]["unit"], float(root.get("data-scale"))
    bar = [g for g in root.iter(f"{SVG}g") if g.get("class") == "scale-bar"][0]
    line = bar.find(f"{SVG}line")
    drawn = num(line, "x2") - num(line, "x1")
    label = next(e for e in root.iter(f"{SVG}text") if e.get("class") == "label scale-text")
    number = int("".join(label.itertext()).split()[-2])
    assert re.fullmatch(r"[125]0*", str(number)) and "".join(label.itertext()).endswith("ft" if unit == "feet" else "m")
    per = float(FOOT) if unit == "feet" else 1.0
    assert drawn == pytest.approx(number * per * scale, abs=0.02)
    assert float(bar.get("data-length-m")) == pytest.approx(number * per, abs=1e-6)
    right, bottom, _, land_bottom = extent(root)
    assert num(line, "y1") > max(bottom, land_bottom)                 # below the land and the layout
    assert num(line, "x2") <= 360


# ---------------------------------------------------------------- AC1, AC3: made of the stored values only

@pytest.mark.parametrize("name, lang", CASES)
def test_the_site_plan_is_small_standalone_scoped_and_names_nothing_structural(name, lang):
    markup, root, _ = plan(name, lang)
    assert len(markup.encode()) <= 300 * 1024
    assert root.get("class") == "site-plan" and root.get("viewBox") and root.get("role") == "img"
    assert "<image" not in markup and "@import" not in markup and "@font-face" not in markup
    assert "<script" not in markup and not re.search(r"(href|src)\s*=", markup)
    # TASK-034: the roof texture is an inline pattern of this same svg; every url(...) points to a pattern defined here
    defined = set(re.findall(r'<pattern id="([^"]+)"', markup))
    assert defined == {"sp-roof"} and set(re.findall(r"url\(#([^)]*)\)", markup)) <= defined
    assert markup.count("url(") == len(re.findall(r"url\(#([^)]*)\)", markup))
    assert re.findall(r"https?://[^\"' <>]+", markup) == ["http://www.w3.org/2000/svg"]
    style = root.find(f"{SVG}style").text
    rules = [r for r in style.split("}") if r]
    assert rules and all(sel.startswith("svg.site-plan ") for r in rules for sel in r.split("{")[0].split(","))
    words = re.findall(r"[a-z]+", " ".join(t for e in root.iter(f"{SVG}text") for t in e.itertext()).lower())
    assert not set(words) & set(NO_STRUCTURE)
    assert not re.search(r"ghana|cedi|ghs", markup, re.I)


def test_the_site_plan_reads_no_table_and_has_no_input_for_a_structural_size():
    source = inspect.getsource(site_plan)
    assert "TableSet" not in source and "house_sizes" not in source and "fit_tables" not in source
    assert tuple(inspect.signature(site_plan.render).parameters) == ("design", "unit", "land_length", "land_width", "lang")
    with pytest.raises(ValueError):
        site_plan.render(OUT["fr002_example"]["design"], "yards", "40", "20", "en")
    broken = copy.deepcopy(OUT["fr002_example"]["design"])
    broken["footprint_longer_m"] = "99"                                # positions and footprint must agree
    with pytest.raises(ValueError):
        site_plan.render(broken, "metres", "40", "20", "en")


def test_changing_one_stored_place_size_changes_that_rectangle_its_legend_row_and_nothing_else():
    s2 = OUT["fr002_example"]
    before, _, _ = plan("fr002_example")
    changed = copy.deepcopy(s2["design"])
    entry = next(p for p in changed["places"] if p["place"] == "clean_entry")
    assert Fraction(entry["width_m"]) < max(Fraction(p["width_m"]) for p in changed["places"])    # the footprint is not touched
    entry["width_m"] = str(Fraction(entry["width_m"]) - Fraction(1, 2))
    after = site_plan.render(changed, "metres", "40", "20", "en")
    old_rects = re.findall(r"<rect [^>]*/>", before)
    new_rects = re.findall(r"<rect [^>]*/>", after)
    differing = [(a, b) for a, b in zip(old_rects, new_rects) if a != b]
    assert len(old_rects) == len(new_rects) and len(differing) == 1 and 'data-kind="clean_entry"' in differing[0][0]
    assert "2.0 m × 1.0 m" in before and "2.0 m × 0.5 m" in after
    # the numbered marker on that rectangle follows it; everything else is the same
    bare = lambda m: re.sub(r'<circle class="mk" data-group[^>]*/>|<text class="mkt label marker"[^>]*>\d+</text>|<line class="ln"[^>]*/>', "", m)  # noqa: E731
    assert bare(after.replace("2.0 m × 0.5 m", "2.0 m × 1.0 m").replace(differing[0][1], differing[0][0])) == bare(before)


# ---------------------------------------------------------------- AC1: several houses, one view per design

def test_a_large_flock_has_several_houses_none_larger_than_the_largest_and_all_its_birds():
    s2 = OUT["large_flock"]
    laid = s2["design"]["types"]["layers"]
    assert len(laid["houses"]) == 14 and laid["birds"] == 5000 and sum(h["birds"] for h in laid["houses"]) == 5000
    from apps.planner.fit_tables import TableSet
    tables = TableSet()
    largest, width = tables.number("house_sizes", "layers", "largest_length_m"), tables.number("house_sizes", "layers", "width_m")
    assert all(Fraction(h["length_m"]) <= largest and Fraction(h["width_m"]) == width for h in laid["houses"])
    assert len({h["width_m"] for h in laid["houses"]}) == 1          # houses of a type share one design
    _, root, _ = plan("large_flock")
    assert len(cls(root, "rect", "house")) == 14 and root.get("data-houses") == "14"


@pytest.mark.parametrize("name", ["fr002_example", "broilers_only", "layers_and_broilers", "three_types", "largest_mix"])
def test_each_type_has_one_house_and_a_mix_has_one_per_type_except_where_a_flock_needs_several(name):
    s2 = OUT[name]
    for kind in s2["kinds"]:
        laid = s2["design"]["types"][kind]
        assert sum(h["birds"] for h in laid["houses"]) == laid["birds"]
        if laid["birds"] <= 300:
            assert len(laid["houses"]) == 1


# ---------------------------------------------------------------- the house view: a "no source" eave

FIXTURE_II = hvx.fixture_ii_samples()


def parse(sample):
    return ET.fromstring(sample["svg"])


def lines_of(element):
    return [t.text for t in element.iter(f"{SVG}tspan")]


def labels(root, kind):
    return [e for e in root.iter(f"{SVG}text") if e.get("class", "").startswith(f"label {kind}")]


@pytest.mark.parametrize("sample", FIXTURE_II, ids=lambda s: s["name"])
def test_fixture_ii_a_no_source_eave_is_drawn_dashed_between_the_solid_door_top_and_the_solid_ridge(sample):
    root, lang = parse(sample), sample["lang"]
    width = sample["house"]["width_m"]
    ridge, placeholder = hvx.FIXTURE_II[sample["fixture_ii"]]
    assert sample["parts"]["eave_height_m"] == "no source" and sample["parts"]["ridge_height_m"] == Decimal(ridge)
    assert Decimal(width) == Decimal(sample["fixture_ii"])
    scale = float(root.get("data-scale"))
    # its drawn extent is the placeholder of ADR-011 (3a): 2.15 m at 3 m (the default 1.5 raised),
    # 3.55 m at 9 m (the default 4.5 lowered), never shown as a number
    assert float(root.get("data-eave-drawn")) == pytest.approx(float(placeholder) * scale, abs=0.02)
    assert root.get("data-not-to-scale") == "eave"
    door, dwarf = float(sample["parts"]["door_height_m"]), float(sample["parts"]["dwarfwall_height_m"])
    assert door < float(placeholder) < float(ridge) and (door, dwarf) == (2.0, 0.5)
    # the geometry: the dashed upright runs from the door top to the drawn eave
    uprights = [e for e in root.iter(f"{SVG}line") if e.get("class") == "dash" and e.get("x1") == e.get("x2")]
    solid = [e for e in root.iter(f"{SVG}line") if e.get("class") == "fr" and e.get("x1") == e.get("x2")]
    assert len(uprights) == 3 and len(solid) == 3
    for up, low in zip(uprights, solid):
        assert abs(float(up.get("y2")) - float(up.get("y1"))) == pytest.approx((float(placeholder) - door) * scale, abs=0.1)
        assert abs(float(low.get("y2")) - float(low.get("y1"))) == pytest.approx(door * scale, abs=0.1)
        assert low.get("y2") == up.get("y1")                                   # solid below, dashed above, meeting at the door top
    # every part that hangs from the eave is dashed with no fill; the ridge and the dwarf wall stay solid
    dashed = [p for p in root.iter(f"{SVG}polygon") if p.get("class") == "dash"]
    assert len(dashed) == 4 and all(p.get("fill") == "none" for p in dashed)   # the two mesh-wall faces, the gable and the roof
    ridge_line = [e for e in root.iter(f"{SVG}line") if e.get("class") == "fr" and e.get("x1") != e.get("x2")][0]
    assert ridge_line is not None
    # TASK-034: the restyle's tones are the face classes (a face's fill comes from its class only)
    assert not [p for p in root.iter(f"{SVG}polygon") if {"roof", "sh"} & set(p.get("class", "").split())]   # no roof fill
    walls = [p for p in root.iter(f"{SVG}polygon") if {"blk", "blkd"} & set(p.get("class", "").split())]
    assert walls and all(p.get("fill") not in (None, "none") for p in walls)                 # the dwarf wall: solid, filled
    # no dimension line and no number for the eave; the other six keep their stored labels
    assert sorted(g.get("data-item") for g in root.iter(f"{SVG}g") if g.get("class") == "dimension") == sorted(
        i for i in ITEMS if i != "eave_height_m")
    sizes = {e.get("data-item"): lines_of(e)[-1] for e in labels(root, "size")}
    assert sorted(sizes) == sorted(i for i in ITEMS if i != "eave_height_m") and len(sizes) == 6
    for item, shown in sizes.items():
        assert shown == expected(sample["parts"][item], "metres")
    # the eave, the roof and the mesh walls carry their name and the not-to-scale line; the rest are plain
    note = wording.text("drawing.part_not_to_scale", lang)
    named = {e.get("data-part"): lines_of(e) for e in labels(root, "part")}
    assert sorted(named) == sorted(["eave", "roof", "ridge", "frame", "mesh_walls", "dwarf_wall", "mesh_door", "footbath"])
    assert " ".join(named["eave"]).startswith(wording.text("drawing.part_eave", lang))
    for part in ("eave", "roof", "mesh_walls"):
        assert " ".join(named[part]).endswith(note) and not re.search(r"\d", " ".join(named[part]))
    for part in ("ridge", "frame", "dwarf_wall", "mesh_door", "footbath"):
        assert " ".join(named[part]) == wording.text(house_view.PART_KEYS[part], lang)
    assert len(re.findall(r"\d+\.\d", " ".join(t for e in root.iter(f"{SVG}text") for t in e.itertext()))) == 6 + (
        1 if root.get("data-length-shortened") == "yes" else 0)


def test_fixture_ii_both_widths_and_both_languages_are_there():
    assert [s["name"] for s in FIXTURE_II] == [f"fixture-ii-{w}m-{l}" for w in ("3", "9") for l in ("en", "sw")]


def test_a_no_source_eave_and_a_no_source_ridge_together_are_drawn_and_so_is_any_other_no_source_part():
    parts, house = hvx.stored("layers", 100, hvx.eave_no_source_tables("3"))
    both = {**parts, "ridge_height_m": "no source"}
    root = ET.fromstring(house_view.render(both, house["length_m"], house["width_m"], "en", "metres"))
    assert root.get("data-not-to-scale") == "eave ridge"
    with pytest.raises(ValueError):
        house_view.render({**parts, "post_spacing_m": 2}, house["length_m"], house["width_m"], "en", "metres")


NAME = {"dwarfwall_height_m": ("dwarf_wall", ("mesh_walls",)), "door_height_m": ("mesh_door", ()),
        "door_width_m": ("mesh_door", ()), "footbath_length_m": ("footbath", ()),
        "footbath_width_m": ("footbath", ())}


@pytest.mark.parametrize("lang", ("en", "sw"))
@pytest.mark.parametrize("item", list(NAME))
def test_a_no_source_dwarf_wall_door_or_footbath_is_drawn_dashed_by_the_fixed_placeholder_not_refused(item, lang):
    """ADR-011 (3a) (komy's Q-192): dwarf wall below the door top, door width 0.25 W, footbath width the
    footbath width 0.25 W and length 0.15 W; dashed, no dimension, no number, labelled not to scale."""
    parts, house = hvx.stored("layers", 100)
    root = ET.fromstring(house_view.render({**parts, item: "no source"}, house["length_m"], house["width_m"], lang, "metres"))
    width = float(house["width_m"])
    assert root.get("data-not-to-scale") == {"dwarfwall_height_m": "dwarf_wall", "door_height_m": "door_height",
                                              "door_width_m": "door_width", "footbath_length_m": "footbath_length",
                                              "footbath_width_m": "footbath_width"}[item]
    assert [e for e in root.iter(f"{SVG}polygon") if e.get("class") == "dash" and e.get("fill") == "none"]
    assert item not in {g.get("data-item") for g in root.iter(f"{SVG}g") if g.get("class") == "dimension"}
    assert item not in {e.get("data-item") for e in labels(root, "size")} and len(labels(root, "size")) == 6
    named = {e.get("data-part"): " ".join(lines_of(e)) for e in labels(root, "part")}
    note = wording.text("drawing.part_not_to_scale", lang)
    part, extra = NAME[item]
    for key in (part, *extra):
        assert named[key].endswith(note), key
    # the others keep their stored labels
    for other, shown in {e.get("data-item"): lines_of(e)[-1] for e in labels(root, "size")}.items():
        assert shown == expected(parts[other], "metres")
    if item == "door_width_m":
        assert width / 4 > 0


@pytest.mark.parametrize("door_source", (True, False))
def test_the_placeholder_extents_of_a_no_source_door_and_footbath_follow_adr_011_3a(door_source):
    """(3a): door width 0.25 W; footbath width 0.25 W and length 0.15 W, whatever the door width is."""
    parts, house = hvx.stored("layers", 100)
    width = float(house["width_m"])
    stored_door = float(parts["door_width_m"])
    changed = {**parts, "footbath_width_m": "no source", "footbath_length_m": "no source"}
    if not door_source:
        changed["door_width_m"] = "no source"
    root = ET.fromstring(house_view.render(changed, house["length_m"], house["width_m"], "en", "metres"))
    assert float(root.get("data-footbath-width-m")) == pytest.approx(0.25 * width)
    assert float(root.get("data-footbath-length-m")) == pytest.approx(0.15 * width)
    assert float(root.get("data-door-width-m")) == pytest.approx(stored_door if door_source else 0.25 * width)
    assert stored_door != pytest.approx(0.25 * width)            # so a footbath tied to the door width would fail above
    # the drawn tray: the stored sizes are untouched and a no-source footbath is drawn dashed
    assert root.get("data-not-to-scale") == ("footbath_length footbath_width" if door_source
                                              else "door_width footbath_length footbath_width")
    # a stored footbath keeps its stored extent
    plain = ET.fromstring(house_view.render(parts, house["length_m"], house["width_m"], "en", "metres"))
    assert float(plain.get("data-footbath-width-m")) == float(parts["footbath_width_m"])
    assert float(plain.get("data-footbath-length-m")) == float(parts["footbath_length_m"])


def test_the_fallback_names_a_no_source_eave_without_a_size():
    parts, house = hvx.stored("layers", 100, hvx.eave_no_source_tables("3"))
    root = ET.fromstring(house_view.render(parts, house["length_m"], house["width_m"], "en", "metres", fallback=True))
    texts = " ".join(t for e in root.iter(f"{SVG}text") for t in e.itertext())
    assert wording.text("drawing.part_eave", "en") in texts and wording.text("drawing.size_eave_height", "en") not in texts


# ---------------------------------------------------------------- the view inside an HTML page

def test_the_views_style_is_scoped_to_its_own_svg_and_its_pattern_id_can_be_made_unique():
    assert all(sel.startswith("svg.house-view ") for r in house_view.STYLE.split("}") if r
               for sel in r.split("{")[0].split(","))
    for selector in (".note", "text", ".nm", ".dash", ".ol", ".dim", ".ext", ".ld", ".ln", ".mk", ".mkt", ".fr"):
        assert f"svg.house-view {selector}" in house_view.STYLE
    parts, house = hvx.stored("layers", 20)
    plain = house_view.render(parts, house["length_m"], house["width_m"], "en", "metres")
    one = house_view.render(parts, house["length_m"], house["width_m"], "en", "metres", uid="layers")
    two = house_view.render(parts, house["length_m"], house["width_m"], "en", "metres", uid="broilers")
    assert 'id="hv-mesh"' in plain and 'id="hv-mesh-layers"' in one and 'id="hv-mesh-broilers"' in two
    # TASK-034: the restyle's inline defs (six patterns, the shadow filter, the shading gradient), each id made unique by its uid
    names = ("roof", "mesh", "meshd", "door", "block", "blockd", "soft", "shade")
    ids = re.findall(r'id="([^"]+)"', one + two)
    assert len(ids) == len(set(ids)) == 2 * len(names)
    assert set(ids) == {f"hv-{n}-{u}" for n in names for u in ("layers", "broilers")}
    assert sorted(re.findall(r'id="([^"]+)"', plain)) == sorted(f"hv-{n}" for n in names)
    defined = set(ids)
    assert set(re.findall(r"url\(#([^)]*)\)", one)) <= {i for i in defined if i.endswith("-layers")}
    assert one.count("url(") == len(re.findall(r"url\(#([^)]*)\)", one))
    # only the ids differ: every label, size and drawn length is the same
    assert one.replace("-layers", "") == plain


# ---------------------------------------------------------------- AC5: the old code is gone

def test_the_old_drawing_code_is_gone_and_nothing_imports_it():
    assert not (ROOT / "apps" / "planner" / "sketch.py").exists()
    hits = []
    for folder in ("apps", "templates", "config", "tests"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in (".py", ".html") and path != Path(__file__).resolve():
                for number, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    code = line.split("#")[0]
                    if re.search(r"planner\.sketch|import\s+.*\bsketch\b|from\s+\S*sketch\b|sketch\.render", code):
                        hits.append((str(path.relative_to(ROOT)), number))
    assert hits == []
    git = subprocess.run(["git", "-C", str(ROOT), "ls-files", "apps/planner/sketch.py"], capture_output=True, text=True)
    assert git.stdout.strip() == "" or not (ROOT / "apps/planner/sketch.py").exists()


def test_the_five_old_place_name_lines_are_read_by_the_site_plan():
    keys = ("element_house", "element_feed_store", "element_water_point", "element_manure_shed", "element_clean_entry")
    assert all(k in wording.ENTRIES for k in keys)
    assert {site_plan.PLACE_KEYS[p] for p in ("feed_store", "manure_shed", "water_point", "clean_entry")} == set(keys) - {"element_house"}


NEW_KEYS = ("drawing.part_eave", "drawing.heading", "drawing.build_from", "drawing.land_short",
            "drawing.site_title", "drawing.land_length", "drawing.land_width", "drawing.scale_bar",
            "drawing.house_site", "drawing.water_tank", "drawing.drain_strip", "drawing.house_design")


def test_the_new_wording_lines_are_there_in_both_languages_made_up_and_without_a_slot_the_rules_test_cannot_fill():
    for key in NEW_KEYS:
        for lang in ("en", "sw"):
            line = wording.text(key, lang)
            assert line.strip() and "{" not in line and "}" not in line, (key, lang)
            assert not re.search(r"ghana|cedi|ghs", line, re.I)
    assert wording.text("drawing.build_from", "en") == "This is the drawing to build from"
    assert wording.text("drawing.land_short", "en") == "This drawing is for the birds you asked for. It does not fit your land."
    assert wording.DATA["approval"]["status"] == "unapproved"
    for key in ("drawing.house_site", "drawing.house_design"):
        assert all("[type]" in wording.text(key, lang) for lang in ("en", "sw"))


def test_an_unknown_place_kind_gets_a_readable_name_not_a_key_error():
    design = copy.deepcopy(OUT["fr002_example"]["design"])
    design["places"].append({**design["places"][-1], "place": "guard_post_hut", "y_m": "20"})
    design["footprint_longer_m"] = str(max(Fraction(design["footprint_longer_m"]), Fraction(23)))
    root = ET.fromstring(site_plan.render(design, "metres", "40", "20", "en"))
    rows = " ".join("".join(e.itertext()) for e in root.iter(f"{SVG}text") if e.get("class") == "label legend")
    assert "Guard post hut" in rows
