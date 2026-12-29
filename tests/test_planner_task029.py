"""T-050 (I-002 TASK-029, SLICE-010): step 2 shows our exact labelled drawing, a scaled site plan and
a 3D-style view of each house design, shown on the page and printed; the old drawing code is gone.

AC1 (VER-034): every label and drawn length on the confirmed page equals the stored outputs; one view
per type; the fixed texts; ADR-011 (7)'s no-source fixtures (i) and (ii) through Confirm, in both
languages, and the joint drawing-and-materials fixture; changing a stored value changes the drawing
and nothing else. AC2 (VER-031): the drawing line on a land-short far-too-small plan only. AC3
(VER-010): the drawing at most 300 KB, the page without it at most 100 KB, nothing outside. AC4: the
print rules (the browser print check is folded into tests/test_planner_house_view.py). AC5 (VER-219):
the page is the only place the drawing is reached from; step 1 draws nothing. Made-up data only
(CON-004); no network, no key."""
import html
import re
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import house_view, materials, plans, site_plan, standin, step1, step2_wording, views, wording
from apps.planner.fit_tables import NO_SOURCE, TableSet
from apps.planner.models import OutcomeCount, Plan, Step2Count
from tests import planner_house_parts_fixtures as hp
from tests import planner_task029_fixtures as t29
from tests.planner_plan_fixtures import BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

SVG = "{http://www.w3.org/2000/svg}"
LANGS = ("en", "sw")
ROOT = Path(__file__).resolve().parent.parent
FOOT = Fraction(3048, 10000)
NO_FIGURE = {lang: wording.text("no_figure", lang) for lang in LANGS}
ITEMS = ("eave_height_m", "ridge_height_m", "dwarfwall_height_m", "door_width_m", "door_height_m",
         "footbath_length_m", "footbath_width_m")


def _to_head(django_db_blocker):
    from django.core.management import call_command
    with django_db_blocker.unblock():
        for alias in ("default", "planner"):
            call_command("migrate", database=alias, verbosity=0, interactive=False)


@pytest.fixture(scope="module", autouse=True)
def at_head(django_db_setup, django_db_blocker, request):
    """As tests/test_planner_task027.py: both databases at the head."""
    _to_head(django_db_blocker)
    request.addfinalizer(lambda: _to_head(django_db_blocker))


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    clock.reset()
    _wipe()
    yield
    clock.reset()
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()
    Step2Count.objects.all().delete()


# ------------------------------------------------------------- helpers

def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _confirmed(lang, values, **sent):
    token = _token(lang)
    assert Client(**sent).post(f"/planner/{lang}/submit/", {**values, "form_token": token}).status_code == 200
    response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    return token, response.content.decode()


def _open(lang, token):
    response = Client().post(f"/planner/{lang}/open/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def _row(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.get(token_hash=plans.token_hash(token))


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _block(page):
    """The drawing block's markup and the svgs in it, parsed."""
    start = page.index('<section class="drawing">')
    end = page.index("</section>", start) + len("</section>")
    block = page[start:end]
    svgs = re.findall(r"<svg .*?</svg>", block, re.S)
    return block, svgs, [ET.fromstring(s) for s in svgs]


def _without_block(page):
    start = page.index('<section class="drawing">')
    return page[:start] + page[page.index("</section>", start) + len("</section>"):]


def expected(metres, unit):
    value = Fraction(str(metres))
    if unit == "feet":
        value = value / FOOT
    tenths = (value * 10 + Fraction(1, 2)).__floor__()
    return f"{tenths // 10}.{tenths % 10} {'ft' if unit == 'feet' else 'm'}"


def _labels(root, kind):
    return [e for e in root.iter(f"{SVG}text") if e.get("class", "").startswith(f"label {kind}")]


PAGES = {**t29.FITTING, **t29.LAND_SHORT, **t29.MONEY_ONLY_SHORT, **t29.LARGE_FLOCK, **t29.LARGEST_MIX}
CASES = [(name, lang) for name in PAGES for lang in LANGS]


# ---------------------------------------------------------------- AC1: the block and its labels

@pytest.mark.parametrize("name, lang", CASES)
def test_the_drawing_block_sits_between_the_roadmap_and_the_materials_list_with_its_fixed_texts(name, lang):
    token, page = _confirmed(lang, PAGES[name])
    row = _row(token)
    s2, base = row.outputs, row.outputs["base"]
    assert s2["shape"] == 3 and page.count('<section class="drawing">') == 1
    block, svgs, roots = _block(page)
    text = _plain(block)
    plain = _plain(page)
    assert (plain.index(step2_wording.text("roadmap.heading", lang)) < plain.index(wording.text("drawing.heading", lang))
            < plain.index(wording.text("step2.materials_heading", lang)))
    for key in ("drawing.heading", "drawing.build_from", "warning", "structure_note", "county_note"):
        assert wording.text(key, lang) in text, key
    land_short = base["case"] == 3 and base["land_more"] is not None
    assert (wording.text("drawing.land_short", lang) in text) is land_short
    assert text.count(wording.text("drawing.land_short", lang)) == (1 if land_short else 0)
    # the site plan first, then one view for each bird type's house design, in the type order
    assert roots[0].get("class") == "site-plan" and len(roots) == 1 + len(s2["kinds"])
    assert [r.get("class") for r in roots[1:]] == ["house-view"] * len(s2["kinds"])
    titles = re.findall(r"<h3>([^<]*)</h3>", block)
    assert titles == [wording.text("drawing.house_design", lang).replace("[type]", wording.text("type_" + k, lang))
                      for k in s2["kinds"]]


@pytest.mark.parametrize("name, lang", CASES)
def test_the_page_draws_exactly_what_the_stored_outputs_hold(name, lang):
    token, page = _confirmed(lang, PAGES[name])
    s2 = _row(token).outputs
    base, design = s2["base"], s2["design"]
    unit = base["unit"]
    block, svgs, roots = _block(page)
    assert svgs[0] == site_plan.render(design, unit, base["land_length"], base["land_width"], lang)
    for kind, svg, root in zip(s2["kinds"], svgs[1:], roots[1:]):
        laid = design["types"][kind]
        house = max(laid["houses"], key=lambda h: Fraction(h["length_m"]))
        assert svg == house_view.render(laid["house_parts"], house["length_m"], house["width_m"], lang, unit, uid=kind)
        scale = float(root.get("data-scale"))
        parts = laid["house_parts"]
        sizes = {e.get("data-item"): e.get("data-value") for e in _labels(root, "size")}
        drawn = {g.get("data-item"): float(g.get("data-drawn")) for g in root.iter(f"{SVG}g")
                 if g.get("class") == "dimension"}
        for item in ITEMS:
            if parts[item] == NO_SOURCE:
                assert item not in sizes and item not in drawn
            else:
                assert sizes[item] == expected(parts[item], unit), (kind, item)
                assert drawn[item] == pytest.approx(float(parts[item]) * scale, abs=0.02), (kind, item)
    # the stored part sizes are the house-parts table's values at the version the plan records
    tables = TableSet()
    for kind in s2["kinds"]:
        width = tables.text("house_sizes", kind, "width_m")
        for item in ITEMS:
            assert Fraction(design["types"][kind]["house_parts"][item]) == tables.number("house_parts", kind, width, item)
    read = {v["table"]: v["version"] for v in tables.versions()}
    assert {t["table"]: t["version"] for t in s2["tables_used"]}["house_parts"] == read["house_parts"]


def test_the_house_view_of_a_type_is_its_longest_house_and_the_site_plan_has_every_house():
    token, page = _confirmed("en", t29.LARGE_FLOCK["large_flock"])
    s2 = _row(token).outputs
    _, svgs, roots = _block(page)
    laid = s2["design"]["types"]["layers"]
    assert len(laid["houses"]) == 14 and len(roots) == 2                     # one view for the one design
    longest = max(Fraction(h["length_m"]) for h in laid["houses"])
    assert float(roots[1].get("data-drawn-length-m")) <= float(longest)
    assert roots[0].get("data-houses") == "14"


@pytest.mark.parametrize("lang", LANGS)
def test_three_views_on_one_page_repeat_no_id_and_the_drawings_rules_reach_nothing_else(lang):
    token, page = _confirmed(lang, t29.FITTING["three_types"])
    _, svgs, roots = _block(page)
    assert len(roots) == 4
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids)) and len([i for i in ids if i.startswith("hv-mesh-")]) == 3
    # every rule of every drawing's style is scoped to its own svg, so the page's `p.note`
    # paragraphs and other text are not restyled
    for root in roots:
        style = root.find(f"{SVG}style").text
        for rule in [r for r in style.split("}") if r]:
            assert all(sel.startswith(("svg.house-view ", "svg.site-plan ")) for sel in rule.split("{")[0].split(","))
    page_css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    assert "svg.site{" not in page_css and re.search(r"\.drawing svg\{", page_css)
    notes = re.findall(r'<p class="note[^"]*">', page)
    assert notes and all('class="note' in n for n in notes)


# ---------------------------------------------------------------- AC1: changing a stored value

def test_changing_one_stored_house_part_changes_that_view_and_nothing_else_on_the_drawing():
    token, page = _confirmed("en", t29.FITTING["three_types"])
    row = _row(token)
    changed = {**row.outputs, "design": {**row.outputs["design"], "types": {
        k: {**v, "house_parts": dict(v["house_parts"])} for k, v in row.outputs["design"]["types"].items()}}}
    changed["design"]["types"]["broilers"]["house_parts"]["eave_height_m"] = "2.3"        # stored 2.4, ridge 3.2
    with policy.system_scope("planner test: a changed stored value"):
        Plan.objects.filter(pk=row.pk).update(outputs=changed)
    after = _open("en", token)
    _, old_svgs, old_roots = _block(page)
    _, new_svgs, new_roots = _block(after)
    assert [a == b for a, b in zip(old_svgs, new_svgs)] == [True, True, False, True]      # site, layers, (broilers), kienyeji
    old, new = old_roots[2], new_roots[2]
    eave = lambda root: [e for e in _labels(root, "size") if e.get("data-item") == "eave_height_m"][0]  # noqa: E731
    assert eave(old).get("data-value") == "2.4 m" and eave(new).get("data-value") == "2.3 m"
    scale = float(new.get("data-scale"))
    drawn = lambda root: [g for g in root.iter(f"{SVG}g") if g.get("data-item") == "eave_height_m"][0].get("data-drawn")  # noqa: E731
    assert float(drawn(new)) == pytest.approx(2.3 * scale, abs=0.02)
    # outside the drawing block the page is the same
    assert _without_block(page) == _without_block(after)


# ---------------------------------------------------------------- AC2: the drawing line

@pytest.mark.parametrize("lang", LANGS)
def test_the_drawing_line_is_on_a_land_short_plan_in_metres_and_feet_single_and_mix_and_not_otherwise(lang):
    line = wording.text("drawing.land_short", lang)
    for name, values in t29.LAND_SHORT.items():
        token, page = _confirmed(lang, values)
        s2 = _row(token).outputs
        assert s2["base"]["case"] == 3 and s2["base"]["land_more"] is not None, name
        block, svgs, roots = _block(page)
        assert line in _plain(block), name
        assert roots[0].get("data-overrun") == "yes" and roots[0].get("data-unit") == values.get("unit", "metres")
        assert line not in _plain(_without_block(page))
    for name, values in {**t29.MONEY_ONLY_SHORT, **t29.FITTING}.items():
        token, page = _confirmed(lang, values, REMOTE_ADDR=f"192.0.2.{[*t29.MONEY_ONLY_SHORT, *t29.FITTING].index(name) // 5 + 1}")
        s2 = _row(token).outputs
        assert s2["base"]["land_more"] is None, name
        assert line not in _plain(page), name
        assert _block(page)[2][0].get("data-overrun") == "no"
    assert wording.text("drawing.land_short", "en") == "This drawing is for the birds you asked for. It does not fit your land."


# ---------------------------------------------------------------- AC3: weight, nothing outside

@pytest.mark.parametrize("name", ["largest_mix", "large_flock", "short_land_and_money", "short_mix_feet", "three_types"])
@pytest.mark.parametrize("lang", LANGS)
def test_the_drawing_is_at_most_300_kb_the_page_without_it_at_most_100_kb_and_nothing_is_loaded_from_outside(name, lang):
    token, page = _confirmed(lang, PAGES[name])
    block, svgs, _ = _block(page)
    drawing = sum(len(s.encode("utf-8")) for s in svgs)
    rest = len(_without_block(page).encode("utf-8"))
    assert drawing <= 300 * 1024 and rest <= 100 * 1024, (name, lang, drawing, rest)
    for svg in svgs:
        assert "<image" not in svg and "@import" not in svg and "@font-face" not in svg and "<script" not in svg
        assert not re.search(r"(href|src)\s*=", svg) and "font-family" not in svg
        assert re.findall(r"https?://[^\"' <>]+", svg) == ["http://www.w3.org/2000/svg"]
    assert all(a.startswith("/planner/pic/") for a in re.findall(r'<img\b[^>]*?\bsrc="([^"]*)"', page)) and len(re.findall(r"<img\b", page)) == len(re.findall(r'<img\b[^>]*?\bsrc="', page))
    assert not re.search(r"<script|<link\b|<iframe|@import|@font-face|(?:src|href|action)=[\"'](?:[a-z]+:)?//", page)


# ---------------------------------------------------------------- AC1: no structural detail, no Ghana

@pytest.mark.parametrize("lang", LANGS)
def test_the_drawing_block_names_no_structural_figure_and_nothing_from_ghana(lang):
    structure = re.compile(r"\b(beams?|posts?|foundations?|footings?|rafters?|trusses|spacing|stilts?|joists?|"
                           r"roof strength)\b", re.I)
    for name in ("fr002_example", "three_types", "large_flock", "short_mix_metres"):
        _, page = _confirmed(lang, PAGES[name])
        block = _plain(_block(page)[0])
        assert not structure.search(block), name
        assert not re.search(r"ghana|cedi|ghs", block, re.I)


# ---------------------------------------------------------------- AC1: fixtures (i) and (ii), and the joint fixture

def _ridge_needs():
    return [item for item, parts in materials.NEEDS.items() if "ridge_height_m" in parts]


@pytest.mark.parametrize("lang", LANGS)
def test_fixture_i_a_confirmed_300_layer_plan_with_the_ridge_no_source_shows_the_dashed_ridge_and_the_no_figure_materials(
        lang, tmp_path, monkeypatch):
    """The joint fixture (design v020 note for the slicer, ADR-003 (9)): the drawing and the materials
    list on a no-source part, on one page."""
    directory = hp.version(tmp_path, hp.rows_of(**{"layers|3|ridge_height_m": NO_SOURCE}))
    monkeypatch.setattr(step1, "TableSet", lambda: TableSet(directory))
    monkeypatch.setattr(views, "TableSet", lambda: TableSet(directory))
    token, page = _confirmed(lang, {**BASE})
    s2 = _row(token).outputs
    assert s2["design"]["types"]["layers"]["house_parts"]["ridge_height_m"] == NO_SOURCE
    assert s2["base"]["unit"] == "metres" and int(s2["design"]["types"]["layers"]["birds"]) == 300
    block, svgs, roots = _block(page)
    view = roots[1]
    assert view.get("data-not-to-scale") == "ridge"
    assert [e for e in view.iter(f"{SVG}line") if e.get("class") == "dash"]                  # the dashed ridge
    assert not [g for g in view.iter(f"{SVG}g") if g.get("data-item") == "ridge_height_m"]    # no dimension, no number
    named = {e.get("data-part"): " ".join(t.text for t in e.iter(f"{SVG}tspan")) for e in _labels(view, "part")}
    note = wording.text("drawing.part_not_to_scale", lang)
    assert named["ridge"].endswith(note) and named["roof"].endswith(note)
    plain = _plain(page)
    quantities = {i["key"]: i["quantity"] for i in s2["materials"][0]["items"]}
    for item in materials.ITEMS:
        label = wording.text("step2.mat_" + item, lang)
        if item in _ridge_needs():
            assert quantities[item] is None and f"{label}: {NO_FIGURE[lang]}" in plain, item
            assert not re.search(re.escape(label) + r": \d", plain), item
        else:
            assert isinstance(quantities[item], int) and f"{label}: {quantities[item]}" in plain, item
    assert plain.index(wording.text("drawing.heading", lang)) < plain.index(f"{wording.text('step2.mat_roof_sheets', lang)}: {NO_FIGURE[lang]}")


@pytest.mark.parametrize("width, ridge, placeholder", [("3", "3.0", 2.15), ("9", "4.0", 3.55)])
@pytest.mark.parametrize("lang", LANGS)
def test_fixture_ii_layers_at_3_m_and_9_m_with_the_eave_no_source_are_drawn_dashed_on_the_page(
        lang, width, ridge, placeholder, tmp_path, monkeypatch):
    directory = hp.version(tmp_path, hp.fixture_two(width, ridge), house_width=("layers", width))
    monkeypatch.setattr(step1, "TableSet", lambda: TableSet(directory))
    monkeypatch.setattr(views, "TableSet", lambda: TableSet(directory))
    token, page = _confirmed(lang, {**BASE, "length": "80", "width": "40"})
    s2 = _row(token).outputs
    parts = s2["design"]["types"]["layers"]["house_parts"]
    assert parts["eave_height_m"] == NO_SOURCE and Fraction(parts["ridge_height_m"]) == Fraction(ridge)
    view = _block(page)[2][1]
    assert view.get("data-not-to-scale") == "eave"
    assert float(view.get("data-eave-drawn")) == pytest.approx(placeholder * float(view.get("data-scale")), abs=0.02)
    assert not [g for g in view.iter(f"{SVG}g") if g.get("data-item") == "eave_height_m"]
    assert [e for e in view.iter(f"{SVG}polygon") if e.get("class") == "dash"]
    shown = _plain(page)
    quantities = {i["key"]: i["quantity"] for i in s2["materials"][0]["items"]}
    for item in materials.ITEMS:                              # the eave is also a materials input
        label = wording.text("step2.mat_" + item, lang)
        assert (quantities[item] is None) == ("eave_height_m" in materials.NEEDS[item]), item
        if quantities[item] is None:
            assert f"{label}: {NO_FIGURE[lang]}" in shown


def test_a_no_source_dwarf_wall_is_drawn_dashed_and_labelled_not_to_scale_on_the_page_with_no_error(tmp_path, monkeypatch):
    directory = hp.version(tmp_path, hp.rows_of(**{"layers|3|dwarfwall_height_m": NO_SOURCE}))
    monkeypatch.setattr(step1, "TableSet", lambda: TableSet(directory))
    monkeypatch.setattr(views, "TableSet", lambda: TableSet(directory))
    for lang in LANGS:
        token, page = _confirmed(lang, {**BASE})
        block, svgs, roots = _block(page)
        assert len(roots) == 2 and roots[1].get("data-not-to-scale") == "dwarf_wall"
        assert [e for e in roots[1].iter(f"{SVG}polygon") if e.get("class") == "dash"]
        assert wording.text("drawing.part_not_to_scale", lang) in _plain(block)


def test_a_site_plan_that_cannot_be_drawn_drops_the_drawing_block_and_the_rest_of_step_2_is_shown(monkeypatch):
    token, page = _confirmed("en", BASE)

    def refuse(*args, **kwargs):
        raise ValueError("the stored footprint does not match the stored positions")
    monkeypatch.setattr(views.site_plan, "render", refuse)
    for lang in LANGS:
        shown = _open(lang, token)
        assert 'class="drawing"' not in shown and "<svg" not in shown
        assert wording.text("step2.materials_heading", lang) in _plain(shown)
        assert wording.text("step2.setup_heading", lang) in _plain(shown)


def test_a_sloping_ground_plan_draws_and_lists_the_drain_strip_and_the_stored_footprint_includes_it():
    token, page = _confirmed("en", {**BASE, "ground": "sloping"})
    s2 = _row(token).outputs
    design = s2["design"]
    assert Fraction(design["drain_strip_m"]) > 0
    _, svgs, roots = _block(page)
    strips = [r for r in roots[0].iter(f"{SVG}rect") if r.get("class") == "strip"]
    assert len(strips) == 1 and float(strips[0].get("data-width-m")) == float(design["drain_strip_m"])
    assert wording.text("drawing.drain_strip", "en") + ": " + expected(design["drain_strip_m"], "metres") in _plain(svgs[0])
    # fit_engine._layout: run = band_x + band_depth + strip, so the stored footprint holds the strip
    run = max(Fraction(i["x_m"]) + Fraction(i["width_m"]) for i in design["places"]) + Fraction(design["drain_strip_m"])
    cross = max(Fraction(i["y_m"]) + Fraction(i["length_m"]) for i in design["houses"] + design["places"])
    assert (Fraction(design["footprint_longer_m"]), Fraction(design["footprint_shorter_m"])) == (max(run, cross), min(run, cross))


# ---------------------------------------------------------------- plans stored before this task

def test_a_plan_stored_at_shape_2_shows_everything_it_showed_and_no_drawing_block_and_no_error():
    token, page = _confirmed("en", BASE)
    row = _row(token)
    old = {k: v for k, v in row.outputs.items()}
    old["shape"] = 2
    old["design"] = {"types": old["design"]["types"], "places": old["design"]["places"]}      # the shape 2 layout
    with policy.system_scope("planner test: a shape 2 row"):
        Plan.objects.filter(pk=row.pk).update(outputs=old)
    for lang in LANGS:
        shown = _open(lang, token)
        assert 'class="drawing"' not in shown and "<svg" not in shown
        assert wording.text("step2.materials_heading", lang) in _plain(shown)
        assert step2_wording.text("roadmap.heading", lang) in _plain(shown)


# ---------------------------------------------------------------- AC4: the print rules

def test_the_print_rules_put_the_drawing_on_its_own_page_in_black_on_white_and_the_shared_partials_are_untouched():
    template = (ROOT / "templates" / "planner" / "step2.html").read_text(encoding="utf-8")
    printed = template[template.rindex("@media print{"):template.index("</style>")]
    assert ".drawing{break-before:page;break-after:page;break-inside:avoid}" in printed
    assert ".drawing .print-top{position:static;width:auto;height:auto;overflow:visible}" in printed
    assert "grid-template-columns:1fr;" in printed and "grid-template-columns:1fr 1fr" not in printed   # TASK-034: one column, the full content width
    assert "stroke:#000" in printed and "fill:#000" in printed
    assert ".drawing svg{display:block;width:100%;height:auto" in template and "max-width:360px" not in template   # TASK-034: the whole content width, which fits a 360 pixel phone
    assert ".print-top{position:absolute;left:-9999px" in template and "display:none" not in template.split("@media print{")[-1]
    for name in ("_front_link.html", "_marker.html", "_tab.html"):
        assert (ROOT / "templates" / "planner" / name).exists()


# ---------------------------------------------------------------- AC5: where the drawing is reached from

def test_the_step_2_page_is_the_only_place_the_drawing_is_reached_from_and_step_1_draws_nothing():
    names = {"house_view": set(), "site_plan": set()}
    for folder in ("apps", "templates", "config"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in (".py", ".html", ".txt", ".json") and path.name not in ("house_view.py", "site_plan.py"):
                text = path.read_text(encoding="utf-8", errors="ignore")
                for module in names:
                    if module in text:
                        names[module].add(str(path.relative_to(ROOT)))
    assert names == {"house_view": {"apps/planner/views.py"}, "site_plan": {"apps/planner/views.py"}}
    assert "house_view" in (ROOT / "apps" / "planner" / "site_plan.py").read_text()    # one module draws a house
    start = Client().post("/planner/en/submit/", {**BASE, "form_token": _token("en")}).content.decode()
    assert "<svg" not in start and "svg.site" not in start
    assert "<svg" not in (ROOT / "templates" / "planner" / "plan.html").read_text() and "svg.site{" not in (
        ROOT / "templates" / "planner" / "plan.html").read_text()
