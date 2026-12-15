"""T-054 (I-002 TASK-034, the drawing restyle): the checks ADR-011 (7) (iv) to (xiii) add to VER-034, over every
made-up drawing fixture the suite holds (tests/planner_task034_fixtures.py), in English and Swahili. Pure code
and files: no browser, no database, no network (the rendered, measured checks (viii), (ix), (xii), (xiv) are the
stand-alone browser measurements of docs/evidence/TASK-034/, run fresh by the tester). Made-up data only (CON-004).

(iv) geometry equals the Base-sha recordings; (v) the only drawn objects the look adds; (vi) the two fixed lines;
(vii) no bird, feeder or drinker; (viii) the fill in effect after the stylesheet, with its control run; (ix) the five
tones' grey values; (x) timber only on corners, the door frame, the eave and the ridge; (xi) patterns defined once,
no text, one tile size; (xii) the symbols; (xiii) the no-source parts; and the fixture-coverage guard."""
import inspect
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from apps.planner import house_view, site_plan, wording
from tests import planner_house_view_fixtures as hvx
from tests import planner_task029_fixtures as t29
from tests import planner_task034_fixtures as fixtures
from tests import planner_task034_geometry as geometry

SVG = "{http://www.w3.org/2000/svg}"
ROOT = Path(__file__).resolve().parent.parent
BASE = json.loads((ROOT / "tests" / "fixtures" / "task034_base_geometry.json").read_text(encoding="utf-8"))
DRAWINGS = fixtures.drawings()
HOUSES = [d for d in DRAWINGS if d["kind"] == "house-view"]
SITES = [d for d in DRAWINGS if d["kind"] == "site-plan"]
FULL_HOUSES = [d for d in HOUSES if not d["name"].startswith("fallback-")]
FACE_CLASSES = {".roof", ".side", ".end", ".blk", ".blkd", ".door", ".ground", ".fbr", ".water"}
NOT_A_FACE_STYLE = {".ol", ".nm", ".nts", ".note", ".label", ".fr", ".tb", ".ld", ".ln", ".dim", ".ext", ".dash", ".bar", ".mkt", "text"}


def parse(d):
    return ET.fromstring(d["svg"])


def ids(items):
    return [d["name"] for d in items]


def cls(e):
    return set(e.get("class", "").split())


# ---------------------------------------------------------------- the fixture list and its guard (AC3)

def test_the_suite_holds_no_drawing_fixture_the_checks_do_not_take():
    """AC3's closing guard: every plan answer set and every drawing sample any fixture module holds is in the list the
    checks and the browser measurements take; a fixture added without being listed fails here."""
    held = {}
    for module in (t29,):
        for name, value in vars(module).items():
            if isinstance(value, dict) and value and all(isinstance(v, dict) and "length" in v for v in value.values()):
                held.update(value)
    assert held and set(held) <= set(fixtures.ALL_PLANS), set(held) - set(fixtures.ALL_PLANS)
    assert {name for name, _, _ in fixtures.plan_cases()} >= set(held) | {"fixture_i", "fixture_ii_3m", "fixture_ii_9m"}
    samples = {s["name"] for group in (hvx.samples(), hvx.fixture_ii_samples(), hvx.fallback_samples(), hvx.type_samples(),
                                       hvx.site_plan_samples()) for s in group}
    taken = set(ids(DRAWINGS))
    assert samples <= taken
    # every function of the house-view fixture module that returns drawing samples is one of the five listed
    sample_makers = {n for n, f in inspect.getmembers(hvx, inspect.isfunction)
                     if n.endswith("samples") and f.__module__ == hvx.__name__}
    assert sample_makers == {"samples", "fixture_ii_samples", "fallback_samples", "type_samples", "site_plan_samples"}
    # one site plan and each type's view on each page, both languages
    for page in fixtures.pages():
        mine = [d for d in DRAWINGS if d["name"].startswith(page["name"] + "-")]
        assert len(mine) == 1 + len(page["s2"]["kinds"]), page["name"]
    assert {p["lang"] for p in fixtures.pages()} == {"en", "sw"} and len(fixtures.pages()) == 2 * len(fixtures.plan_cases())
    assert t29.SPIKE_013_MIX["spike_013_mix"] == t29.FITTING["three_types"]


# Fixture modules of tests/ and why each is in or out of the guard (review finding 4): a module "can hold a drawing" when
# it makes one (imports a drawing maker) or holds plan answers a test sends through Confirm to a step 2 page.
FIXTURE_MODULES_WITH_DRAWINGS = {"planner_house_view_fixtures", "planner_task029_fixtures", "planner_task034_fixtures"}
FIXTURE_MODULES_WITHOUT = {
    "planner_fit_fixtures": "land, floor and far-too-small inputs of the fit engine's own tests: no test sends them through Confirm",
    "planner_house_parts_fixtures": "test-only house-parts tables: used as tables by the drawing fixtures, never a drawing itself",
    "planner_money_fixtures": "money-count arithmetic: no drawing",
    "planner_plan_fixtures": "the plan answer sets: covered by the name scan below (every name a Confirm-reaching test file uses)",
    "planner_task028_fixtures": "comparison-table helpers: no drawing",
}
# plan names a Confirm-reaching test file mentions that do not reach a step 2 page
NOT_A_STEP2_PAGE = {"flock_start_day_old_chicks": "test_planner_task028 line 771 calls the engine (step1.plan), no page"}


def test_every_fixture_module_that_can_hold_a_drawing_is_taken_by_the_guard():
    modules = {p.stem for p in (ROOT / "tests").glob("planner_*fixtures.py")}
    assert modules == FIXTURE_MODULES_WITH_DRAWINGS | set(FIXTURE_MODULES_WITHOUT)
    makers = re.compile(r"house_view|site_plan|_drawing_block|partial_page|drawing_context")
    drawing = {m for m in modules if makers.search((ROOT / "tests" / f"{m}.py").read_text(encoding="utf-8"))}
    assert drawing == FIXTURE_MODULES_WITH_DRAWINGS, drawing
    # every plan a test that sends plans through Confirm names is one of the plans the checks and the measurements take
    from tests import planner_plan_fixtures as plans
    names = {c["name"] for c in plans.AC1_FIXTURES + plans.AC2_FIXTURES + plans.AC3_FIXTURES}
    taken = {name for name, _, _ in fixtures.plan_cases()}
    for path in sorted((ROOT / "tests").glob("test_planner_*.py")):
        source = path.read_text(encoding="utf-8")
        if "/confirm/" not in source or path.name == "test_planner_task034.py":
            continue
        used = {n for n in names if re.search(r"[\"']" + re.escape(n) + r"[\"']", source)}
        assert used - taken - set(NOT_A_STEP2_PAGE) == set(), (path.name, used - taken)


def test_spike_013s_mixed_plan_has_the_sample_houses():
    """The SPIKE-013 sample's layers house (17.0 m real length, 3.0 m wide, ridge 3.0, eave 2.2, dwarf wall 0.6, door
    0.9 by 1.8, footbath 1.5 by 0.9) is in the made-up mixed plan of three types."""
    s2 = t29.outputs(t29.SPIKE_013_MIX["spike_013_mix"])
    assert sorted(s2["kinds"]) == ["broilers", "kienyeji", "layers"]
    house = s2["design"]["types"]["layers"]["houses"][0]
    assert (house["length_m"], house["width_m"]) == ("17", "3")
    parts = s2["design"]["types"]["layers"]["house_parts"]
    assert [str(parts[k]) for k in ("ridge_height_m", "eave_height_m", "dwarfwall_height_m", "door_width_m", "door_height_m",
                                    "footbath_length_m", "footbath_width_m")] == ["3", "2.2", "0.6", "0.9", "1.8", "1.5", "0.9"]


# ---------------------------------------------------------------- (iv) the look moves no size

@pytest.mark.parametrize("d", DRAWINGS, ids=ids(DRAWINGS))
def test_iv_every_label_dimension_and_drawn_length_equals_the_drawing_at_base_sha(d):
    old, new = BASE[d["name"]], geometry.record(d["svg"])
    tol = 0.03 / min(old["scale"], new["scale"])          # the existing VER-034 tolerance (0.02 drawing units) plus a coordinate's rounding
    assert new["texts"] == old["texts"]                     # every label's words, every size label, unchanged
    assert new["attrs"] == old["attrs"]
    assert new["dimensions"].keys() == old["dimensions"].keys()
    for key, (value, drawn) in old["dimensions"].items():
        assert new["dimensions"][key][0] == value, key      # the dimension's size text
        assert abs(new["dimensions"][key][1] - drawn) <= tol, key
    if d["kind"] == "house-view":
        for key in ("polygons", "lines"):
            assert len(new[key]) == len(old[key]), key
            for want in old[key]:
                assert any(geometry.close(want, got, tol) for got in new[key]), (key, want)
        if "ridge_drawn" in old:
            assert abs(new["ridge_drawn"] - old["ridge_drawn"]) <= tol and abs(new["eave_drawn"] - old["eave_drawn"]) <= tol
    else:
        assert len(new["rects"]) == len(old["rects"])
        for want, got in zip(old["rects"], new["rects"]):
            assert want[:4] == got[:4] and geometry.close(want[4:], got[4:], tol), (want, got)
        assert new["scale_bar"][:2] == old["scale_bar"][:2] and abs(new["scale_bar"][2] - old["scale_bar"][2]) <= tol


# ---------------------------------------------------------------- (v) what the look adds

@pytest.mark.parametrize("d", HOUSES, ids=ids(HOUSES))
def test_v_the_house_view_adds_only_a_ground_shadow_the_two_symbols_and_colour_on_shapes_it_already_draws(d):
    root = parse(d)
    polys = list(root.iter(f"{SVG}polygon"))
    by = lambda name: [p for p in polys if name in cls(p)]          # noqa: E731
    assert len(by("ground")) == 1 and len(by("shadow")) == 1        # the ground and its soft shadow
    base_shapes = [p for p in polys if cls(p) & {"ol", "dash"}]
    pts = lambda p: p.get("points")                                   # noqa: E731
    # shading and the door frame's timber sit on a shape the delivered drawing draws (same corners)
    for extra in by("sh") + by("tb"):
        assert any(pts(extra) == pts(p) for p in base_shapes), extra.get("class")
    assert len(by("sh")) <= 1 and len(by("tb")) <= 1
    assert {c for p in polys for c in cls(p)} <= {"ol", "dash", "face", "ground", "shadow", "sh", "tb", "roof", "side", "end",
                                                   "blk", "blkd", "door", "fbr", "water"}
    symbols = [g for g in root.iter(f"{SVG}g") if g.get("class") == "symbol"]
    assert sorted(g.get("data-symbol") for g in symbols) == ["feed_bags", "water_tank"]
    inside = {id(x) for g in symbols for x in g.iter()}
    # every ellipse and path of the view is part of a symbol (the ground's shadow is a polygon); circles are leader dots or markers
    assert not [e for e in root.iter() if e.tag in (f"{SVG}ellipse", f"{SVG}path") and id(e) not in inside
                and not any(e in p.iter() for p in root.iter(f"{SVG}pattern"))]


@pytest.mark.parametrize("d", SITES, ids=ids(SITES))
def test_v_the_site_plan_adds_only_symbols_inside_the_sized_rectangles(d):
    root = parse(d)
    rects = [r for r in root.iter(f"{SVG}rect") if r.get("class") in ("house", "place")]
    for g in root.iter(f"{SVG}g"):
        if g.get("class") != "symbol":
            continue
        m = re.fullmatch(r"translate\(([-\d.]+) ([-\d.]+)\) scale\(([\d.]+)\)", g.get("transform"))
        tx, ty, k = map(float, m.groups())
        which = "tank" if g.get("data-symbol") == "water_tank" else "bags"
        bx, by, bw, bh = site_plan.SYMBOL_BOX[which]
        box = (tx + bx * k, ty + by * k, tx + (bx + bw) * k, ty + (by + bh) * k)
        host = [r for r in rects if r.get("data-kind") in site_plan.SYMBOL_OF and
                float(r.get("x")) - 0.01 <= box[0] and float(r.get("y")) - 0.01 <= box[1] and
                box[2] <= float(r.get("x")) + float(r.get("width")) + 0.01 and
                box[3] <= float(r.get("y")) + float(r.get("height")) + 0.01]
        assert host, (g.get("data-symbol"), box)
        assert site_plan.SYMBOL_OF[host[0].get("data-kind")] == which
    kinds = [r.get("data-kind") for r in rects if r.get("data-kind") in site_plan.SYMBOL_OF]
    assert len([g for g in root.iter(f"{SVG}g") if g.get("class") == "symbol"]) <= len(kinds)


# ---------------------------------------------------------------- (vi) the two fixed lines

@pytest.mark.parametrize("d", DRAWINGS, ids=ids(DRAWINGS))
def test_vi_the_textures_line_once_and_the_symbol_line_once_beside_each_symbol_in_the_pages_language(d):
    root, lang = parse(d), d["lang"]
    words = lambda e: " ".join(t.strip() for t in e.itertext() if t.strip())       # noqa: E731
    textures = [e for e in root.iter(f"{SVG}text") if e.get("data-fixed") == "textures"]
    assert [words(e) for e in textures] == [wording.text("drawing.textures_material_only", lang)]
    line = wording.text("drawing.symbol_not_to_scale", lang)
    if d["kind"] == "house-view":
        labels = [e for e in root.iter(f"{SVG}text") if e.get("data-symbol")]
        assert sorted(e.get("data-symbol") for e in labels) == ["feed_bags", "water_tank"]
        for e in labels:
            assert words(e).endswith(line) and words(e).count(line) == 1
            assert not re.search(r"\d", words(e))                        # a name and a line, no number
    else:
        lines = [e for e in root.iter(f"{SVG}text") if e.get("data-fixed") == "symbol"]
        symbols = [g for g in root.iter(f"{SVG}g") if g.get("class") == "symbol"]
        assert len(lines) == (1 if symbols else 0)
        assert all(words(e) == line for e in lines)
    assert d["svg"].count(wording.text("drawing.textures_material_only", lang)) <= 2     # wrapped over tspans, never twice


# ---------------------------------------------------------------- (vii) no bird, feeder or drinker

@pytest.mark.parametrize("d", DRAWINGS, ids=ids(DRAWINGS))
def test_vii_no_bird_feeder_or_drinker_is_drawn(d):
    markup = d["svg"].lower()
    assert not re.search(r"bird|feeder|drinker|chick|\bhen\b|\begg|beak|\bwings?\b|\bcomb\b", markup)
    names = {c for e in parse(d).iter() for c in cls(e)} | {e.get("id") or "" for e in parse(d).iter()}
    assert not [n for n in names if re.search(r"bird|feed(er)?$|drink|chick|hen", n)]
    root = parse(d)
    allowed = {f"{SVG}{t}" for t in ("svg", "title", "style", "defs", "pattern", "filter", "feGaussianBlur", "linearGradient", "stop",
                                     "rect", "polygon", "line", "circle", "ellipse", "path", "g", "text", "tspan")}
    assert {e.tag for e in root.iter()} <= allowed


# ---------------------------------------------------------------- (viii) the fill in effect, and the control run

def rules_of(root):
    out = []
    for rule in root.find(f"{SVG}style").text.split("}"):
        if rule.strip():
            selectors, body = rule.split("{", 1)
            decls = dict(item.split(":", 1) for item in body.split(";") if ":" in item)
            out.append(([s.split(" ", 1)[1] for s in selectors.split(",")], decls))
    return out


def fill_in_effect(element, rules):
    """The fill after the stylesheet is applied (a CSS rule beats the presentation attribute) and the selectors that set it."""
    value, setters = element.get("fill"), []
    classes = cls(element)
    for selectors, decls in rules:
        if "fill" in decls and any((s.startswith(".") and s[1:] in classes) or s == element.tag.replace(SVG, "") for s in selectors):
            value = decls["fill"]
            setters.append(selectors)
    return value, setters


def faces(root, kind):
    if kind == "house-view":
        return [e for e in root.iter(f"{SVG}polygon") if e.get("data-face")]
    return [e for e in root.iter(f"{SVG}rect") if e.get("class") in ("land", "house", "place")]


@pytest.mark.parametrize("d", DRAWINGS, ids=ids(DRAWINGS))
def test_viii_every_solid_face_has_its_own_tone_in_effect_and_no_outline_line_or_label_style_sets_a_fill(d):
    root = parse(d)
    rules = rules_of(root)
    for selectors, decls in rules:                       # no outline, line or label style sets a fill (fill none: dimension, extension, leader, (3a))
        if "fill" in decls and set(selectors) & NOT_A_FACE_STYLE:
            assert decls["fill"] == "none" and set(selectors) <= {".fr", ".tb", ".ld", ".ln", ".dim", ".ext", ".dash", ".bar"}, selectors
    for face in faces(root, d["kind"]):
        value, setters = fill_in_effect(face, rules)
        assert value and value not in ("none", "transparent") and not value.startswith("rgba"), (face.get("class"), value)
        assert setters == [], (face.get("class"), setters)           # each face's tone is its own `fill`; no style rule touches a face fill
        assert face.get("fill-opacity") in (None, "1") and "fill-opacity:0" not in face.get("style", "").replace(" ", "")
    # the control: SPIKE-013's `.ol{fill:none}` fault hides every face fill, and this check sees it
    control = rules + [([".ol"], {"fill": "none"}), ([".house"], {"fill": "none"})]
    hidden = [f for f in faces(root, d["kind"]) if fill_in_effect(f, control)[0] == "none"]
    assert d["kind"] == "site-plan" or hidden == [f for f in faces(root, d["kind"]) if "ol" in cls(f)]
    if d["kind"] == "house-view":
        assert hidden, "the control run must fail the check on a house view"


# ---------------------------------------------------------------- (ix) five tones, five grey values

def luma(hex_colour):
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 * 100


def tones(root):
    """The base tone of each pattern (its first rect) and each plain fill, from the drawing itself."""
    out = {}
    for pattern in root.iter(f"{SVG}pattern"):
        out[re.sub(r"-.*$", "", pattern.get("id")[3:])] = pattern.find(f"{SVG}rect").get("fill")
    ground = next(p for p in root.iter(f"{SVG}polygon") if p.get("data-face") == "ground")
    out["ground"] = ground.get("fill")
    return out


def test_ix_the_grey_values_of_the_five_tones_differ_by_at_least_ten():
    """The BASE tones (each pattern's base colour). The packet's (ix) is read on the printed greyscale pixels: that is gated by the
    browser run (docs/evidence/TASK-034/run_task034_checks.py), which reports both values (review finding 3)."""
    t = tones(parse(HOUSES[0]))
    grey = {"roof": luma(t["roof"]), "side wall": luma(t["mesh"]), "end wall": luma(t["meshd"]),
            "dwarf wall lit": luma(t["block"]), "dwarf wall far": luma(t["blockd"]), "ground": luma(t["ground"])}
    names = list(grey)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if {a, b} == {"dwarf wall lit", "dwarf wall far"}:
                continue            # the two faces of one wall
            assert abs(grey[a] - grey[b]) >= 10, (a, b, grey)
    root = parse(HOUSES[0])
    css = root.find(f"{SVG}style").text
    # labels: the default black fill (no style rule sets a label's fill) on a white halo (the browser measurement reads the colours rendered)
    assert "stroke:#fff" in css and "paint-order:stroke" in css and not [r for r in rules_of(root) if "text" in r[0] and "fill" in r[1]]


# ---------------------------------------------------------------- (x) timber only at corners, door frame, eave, ridge

def points_of(p):
    return [tuple(map(float, q.split(","))) for q in p.get("points").split()]


def near(a, b, tol=0.02):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


NORMAL = [d for d in FULL_HOUSES if parse(d).get("data-not-to-scale") == ""]
TYPE_SAMPLES = [d for d in NORMAL if d["name"].startswith("type-")]


def test_x_the_smallest_and_the_largest_house_of_each_type_are_in_the_timber_check():
    assert len(TYPE_SAMPLES) == 3 * 2 * 2
    assert {d["name"].rsplit("-", 1)[0] for d in TYPE_SAMPLES} == {f"type-{k}-{s}" for k in ("layers", "broilers", "kienyeji")
                                                                    for s in ("smallest", "largest")}


@pytest.mark.parametrize("d", NORMAL, ids=ids(NORMAL))
def test_x_every_timber_element_lies_on_a_corner_the_door_frame_the_eave_line_or_the_ridge_line(d):
    root = parse(d)
    polys = list(root.iter(f"{SVG}polygon"))
    side = next(p for p in polys if "side" in cls(p))
    end = next(p for p in polys if "end" in cls(p))
    blk, blkd = next(p for p in polys if "blk" in cls(p)), next(p for p in polys if "blkd" in cls(p))
    roof = next(p for p in polys if "roof" in cls(p) and "ol" in cls(p))
    door = next(p for p in polys if "door" in cls(p))
    s, e, b1, b2, r, dr = (points_of(x) for x in (side, end, blk, blkd, roof, door))
    corners = [b1[0], b1[1], b2[1],            # the three ground corners
               s[3], s[2], e[2],               # the three corner tops, at the eave
               r[3], r[2]]                     # the ridge's two ends
    timber_lines = [l for l in root.iter(f"{SVG}line") if "fr" in cls(l)]
    assert len(timber_lines) == 6               # the ridge, three corner uprights and two eave rails: nothing between
    for l in timber_lines:
        a, b = (float(l.get("x1")), float(l.get("y1"))), (float(l.get("x2")), float(l.get("y2")))
        assert any(near(a, c) for c in corners) and any(near(b, c) for c in corners), l.attrib
    frames = [p for p in polys if "tb" in cls(p)]
    assert len(frames) == 1 and points_of(frames[0]) == dr                 # the door frame, on the door's own corners
    # the timber classes are used by nothing else
    css = root.find(f"{SVG}style").text
    assert css.count("stroke:#7a4516") == 2


# ---------------------------------------------------------------- (xi) textures are not sizes

def test_xi_each_pattern_is_defined_once_per_drawing_holds_no_text_and_has_one_tile_size_everywhere():
    tiles = {}
    for d in DRAWINGS:
        root = parse(d)
        names = [p.get("id") for p in root.iter(f"{SVG}pattern")]
        assert len(names) == len(set(names)), d["name"]
        for pattern in root.iter(f"{SVG}pattern"):
            assert not [e for e in pattern.iter() if e.tag in (f"{SVG}text", f"{SVG}tspan")] and not "".join(pattern.itertext()).strip()
            kind = re.sub(r"-.*$", "", pattern.get("id")[3:]) if pattern.get("id").startswith("hv-") else "roof"
            tiles.setdefault(kind, set()).add((pattern.get("width"), pattern.get("height")))
        if d["kind"] == "house-view":
            assert {n.split("-")[1] for n in names} == {"roof", "mesh", "meshd", "door", "block", "blockd"} or len(names) == 6, d["name"]
        else:
            assert names == ["sp-roof"], d["name"]
    # one tile size for each texture in every house view (smallest and largest) and the site plan, whatever the scale
    assert {k: len(v) for k, v in tiles.items()} == {k: 1 for k in tiles} and set(tiles) == {"roof", "mesh", "meshd", "door", "block", "blockd"}
    assert tiles["roof"] == {(str(house_view.ROOF_TILE), str(house_view.ROOF_TILE))}
    assert tiles["block"] == {tuple(map(str, house_view.BLOCK_TILE))}
    scales = {round(float(parse(d).get("data-scale")), 2) for d in DRAWINGS}
    assert len(scales) > 10                       # many different scales, one tile size


# ---------------------------------------------------------------- (xii) the symbols

SYMBOL_NAMES = {"water_tank", "feed_bags"}


def test_xii_the_symbols_are_the_same_drawing_at_the_same_size_for_every_house_and_carry_no_number_or_dimension():
    seen = {}
    for d in HOUSES:
        root = parse(d)
        for g in root.iter(f"{SVG}g"):
            if g.get("class") == "symbol":
                inner = re.sub(r'(transform|filter)="[^"]*"', "", ET.tostring(g, encoding="unicode"))      # moved and given its view's own soft-shadow id; nothing else differs
                assert not re.search(r"\d+\s*(m|ft)\b", "".join(g.itertext()))
                assert not [x for x in g.iter() if x.tag in (f"{SVG}text", f"{SVG}line")] and not g.get("data-item")
                seen.setdefault(g.get("data-symbol"), set()).add(inner)
                assert re.fullmatch(r"translate\(\d+ [\d.]+\)", g.get("transform")), g.get("transform")   # moved, never scaled
        assert not [g for g in root.iter(f"{SVG}g") if g.get("class") == "dimension" and g.get("data-symbol")]
    assert set(seen) == SYMBOL_NAMES and all(len(v) == 1 for v in seen.values())     # one drawing, one size


@pytest.mark.parametrize("d", HOUSES, ids=ids(HOUSES))
def test_xii_the_symbols_sit_below_a_thin_rule_clear_of_the_house_its_dimension_lines_and_labels(d):
    root = parse(d)
    rule = next(l for l in root.iter(f"{SVG}line") if cls(l) == {"ln"} and l.get("y1") == l.get("y2") and l.get("x1") == "8")
    y = float(rule.get("y1"))
    footer = {id(e) for g in root.iter(f"{SVG}g") if g.get("class") == "symbol" for e in g.iter()}
    for e in root.iter():
        if id(e) in footer or e is rule or e.get("data-symbol") or e.get("data-fixed"):
            continue
        ys = []
        if e.tag == f"{SVG}polygon":
            ys = [p[1] for p in points_of(e)]
        elif e.tag == f"{SVG}line":
            ys = [float(e.get("y1")), float(e.get("y2"))]
        elif e.tag == f"{SVG}circle":
            ys = [float(e.get("cy")) + float(e.get("r"))]
        elif e.tag == f"{SVG}text":
            n = len(list(e.iter(f"{SVG}tspan"))) or 1
            first = 0 if "fallback" in cls(root) else house_view.FIRST        # the fallback's rows give the baseline itself
            ys = [float(e.get("y")) + first + (n - 1) * house_view.LINE + 4]
        assert all(v < y for v in ys), (e.tag, e.get("class"), ys, y)
    symbols = [g for g in root.iter(f"{SVG}g") if g.get("class") == "symbol"]
    assert all(float(re.search(r" ([\d.]+)\)", g.get("transform")).group(1)) > y for g in symbols)


# ---------------------------------------------------------------- (xiii) a part with no source stays plain and dashed

NO_SOURCE_VIEWS = [d for d in FULL_HOUSES if parse(d).get("data-not-to-scale")]


def test_xiii_the_no_source_fixtures_are_in_the_check():
    flags = {parse(d).get("data-not-to-scale") for d in NO_SOURCE_VIEWS}
    assert {"ridge", "eave"} <= flags
    assert {d["name"] for d in NO_SOURCE_VIEWS if d["plan"] is None} >= {f"fixture-i-{l}" for l in ("en", "sw")} | {
        f"fixture-ii-{w}m-{l}" for w in ("3", "9") for l in ("en", "sw")}


@pytest.mark.parametrize("d", NO_SOURCE_VIEWS, ids=ids(NO_SOURCE_VIEWS))
def test_xiii_the_no_source_part_and_every_edge_depending_on_it_have_no_fill_pattern_shading_or_timber_and_are_dashed(d):
    root = parse(d)
    rules = rules_of(root)
    flags = parse(d).get("data-not-to-scale").split()
    polys = list(root.iter(f"{SVG}polygon"))
    dashed = [p for p in polys if "dash" in cls(p)]
    assert dashed
    for p in dashed:
        assert cls(p) == {"dash"} and p.get("fill") == "none"                  # no face class, so no tone, no pattern
        value, _ = fill_in_effect(p, rules)
        assert value == "none"
    face_names = {c[1:] for c in FACE_CLASSES}
    drawn = [(p, fill_in_effect(p, rules)[0]) for p in polys if cls(p) & face_names or "sh" in cls(p)]
    solid_classes = [c for p, _ in drawn for c in cls(p)]
    if "ridge" in flags or "eave" in flags:
        assert "roof" not in solid_classes and "sh" not in solid_classes        # the roof depends on both
        assert "end" in solid_classes or "eave" in flags                        # the mesh end wall stays solid only with a sourced eave
    if "eave" in flags:
        assert not {"side", "end"} & set(solid_classes)                          # the mesh walls and the gable hang from the eave
        assert "blk" in solid_classes and "blkd" in solid_classes                # the dwarf wall is sourced: solid, filled
    lines = list(root.iter(f"{SVG}line"))
    dashes = [l for l in lines if "dash" in cls(l)]
    assert dashes and all(l.get("fill") is None and cls(l) == {"dash"} for l in dashes)
    if "ridge" in flags:
        assert len([l for l in lines if "fr" in cls(l) and l.get("x1") != l.get("x2")]) == 2     # the two eave rails only: no timber ridge
    if "eave" in flags:
        rails = [l for l in dashes if l.get("x1") != l.get("x2")]
        assert len(rails) == 2                                                   # the eave rails
    # no timber style on a dashed edge, and every dashed element carries the (3a) dash rule
    css = root.find(f"{SVG}style").text
    assert re.search(r"\.dash\{fill:none;[^}]*stroke-dasharray:[^}]+\}", css)
    assert re.search(r"\.dash\{[^}]*stroke-dasharray:5 3\}", css)           # the delivered dash pattern (3a), pinned: 5 on, 3 off
    assert re.search(r"\.ext\{[^}]*stroke-dasharray:1\.5 2\}", css)         # the delivered extension-line dash, pinned
    assert not [p for p in dashed if p.get("class") != "dash"]


def test_the_site_plans_footbath_strip_keeps_the_delivered_dash_pattern():
    """The strip's dash pattern (3 on, 2 off) is as delivered at Base-sha; the restyle changed its colour and weight only."""
    css = parse(SITES[0]).find(f"{SVG}style").text
    assert re.search(r"\.strip\{[^}]*stroke-dasharray:3 2\}", css)
