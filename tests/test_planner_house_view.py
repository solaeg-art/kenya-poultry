"""T-045 (I-002 TASK-025, SPIKE-010): the labelled 3D-style house drawing.
AC1 (every label and drawn height read back from the SVG, fixture (i) in both
languages), AC2 (size and outside-resource scan), AC3 (Chromium rendering at
360 pixels: no two text labels overlap, none clipped, no leader end inside
another label; screenshots kept), AC6 (the drawing is reached from no page or
address). Made-up sizes only (CON-004). Pure code and files: no database, no
network. The browser test needs Node with Playwright and its Chromium (already
installed in the build image; no new dependency) and is skipped without them."""
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from apps.planner import house_view, wording
from tests import planner_house_view_fixtures as fx

SVG = "{http://www.w3.org/2000/svg}"
ROOT = Path(__file__).resolve().parent.parent
SAMPLES = fx.samples()
BY_NAME = {s["name"]: s for s in SAMPLES}
EIGHT = [s for s in SAMPLES if not s["fixture_i"]]
FIXTURE_I = [s for s in SAMPLES if s["fixture_i"]]
FIXTURE_II = fx.fixture_ii_samples()
ITEMS = ("eave_height_m", "ridge_height_m", "dwarfwall_height_m", "door_width_m", "door_height_m",
         "footbath_length_m", "footbath_width_m")
PARTS = ("roof", "ridge", "frame", "mesh_walls", "dwarf_wall", "mesh_door", "footbath")
NO_STRUCTURE = ("beam", "post", "foundation", "footing", "strength", "spacing", "rafter", "truss",
                "concrete", "stilt", "posts", "joist")


def parse(sample):
    return ET.fromstring(sample["svg"])


def expected_size(metres, unit):
    """The farmer's unit, worked here on its own from the stored value."""
    if unit == "feet":
        exact = Fraction(metres) / Fraction(3048, 10000)
        tenths = (exact * 10 + Fraction(1, 2)).__floor__()
        return f"{Decimal(tenths) / 10:.1f} ft"
    return f"{(Fraction(metres) * 10 + Fraction(1, 2)).__floor__() / 10:.1f} m"      # one decimal (ADR-017 (12))


def text_of(element):
    return "".join(element.itertext())


def lines_of(element):
    return [t.text for t in element.iter(f"{SVG}tspan")]


def labels(root, kind):
    return [e for e in root.iter(f"{SVG}text") if e.get("class", "").startswith(f"label {kind}")]


def points(poly):
    return [tuple(map(float, p.split(","))) for p in poly.get("points").split()]


def by_class(root, tag, css):
    return [e for e in root.iter(f"{SVG}{tag}") if e.get("class") == css]


# ---------------------------------------------------------------- AC1

def test_ac1_there_are_eight_samples_and_two_fixture_i_samples():
    assert len(EIGHT) == 8 and len(FIXTURE_I) == 2
    assert {(s["design"], s["lang"], s["unit"]) for s in EIGHT} == {
        (d, l, u) for d in ("smallest", "largest") for l in ("en", "sw") for u in ("metres", "feet")}
    smallest, largest = BY_NAME["smallest-en-metres"], BY_NAME["largest-en-metres"]
    assert (smallest["house"]["length_m"], smallest["house"]["width_m"]) == (2, 3)
    assert (largest["house"]["length_m"], largest["house"]["width_m"]) == (25, 4)


@pytest.mark.parametrize("sample", EIGHT, ids=lambda s: s["name"])
def test_ac1_every_part_is_named_and_every_size_label_equals_the_stored_value(sample):
    root = parse(sample)
    lang, unit = sample["lang"], sample["unit"]
    names = {e.get("data-part"): lines_of(e) for e in labels(root, "part")}
    assert sorted(names) == sorted(PARTS)
    for part in PARTS:
        key = house_view.PART_KEYS[part]
        assert " ".join(names[part]) == wording.text(key, lang)
    sizes = {e.get("data-item"): e for e in labels(root, "size")}
    assert sorted(sizes) == sorted(ITEMS)            # all seven, on every sample
    for item in ITEMS:
        stored = sample["parts"][item]
        shown = lines_of(sizes[item])
        assert shown[-1] == expected_size(stored, unit), item
        assert sizes[item].get("data-value") == shown[-1]
        assert " ".join(shown[:-1]) == wording.text(house_view.SIZE_KEYS[item], lang)
    # a leader line for every label: seven names and seven sizes
    assert len(by_class(root, "line", "ld")) == 14


@pytest.mark.parametrize("sample", EIGHT, ids=lambda s: s["name"])
def test_ac1_every_drawn_height_is_its_stored_value_at_the_one_scale(sample):
    root = parse(sample)
    scale = float(root.get("data-scale"))
    drawn = {g.get("data-item"): float(g.get("data-drawn")) for g in by_class(root, "g", "dimension")}
    assert sorted(drawn) == sorted(ITEMS)
    for item in ITEMS:
        assert drawn[item] == pytest.approx(float(sample["parts"][item]) * scale, abs=0.02), item
    # the picture itself: the eave upright and the ridge, read from the drawn geometry
    frame = by_class(root, "line", "fr")
    upright = next(f for f in frame if f.get("x1") == f.get("x2"))        # a corner upright
    drawn_eave = abs(float(upright.get("y2")) - float(upright.get("y1")))
    assert drawn_eave == pytest.approx(float(sample["parts"]["eave_height_m"]) * scale, abs=0.1)
    ridge = frame[0]                                    # the ridge line is drawn first
    # the ridge starts above the left corner: height = (corner - ridge) / scale - W/4 (isometric)
    width = float(sample["house"]["width_m"])
    height = (corner_bottom_of_left(frame) - float(ridge.get("y1"))) / scale - width / 4
    assert height == pytest.approx(float(sample["parts"]["ridge_height_m"]), abs=0.05)


def corner_bottom_of_left(frame):
    """The ground end of the left-most corner upright."""
    left = min((f for f in frame if f.get("x1") == f.get("x2")), key=lambda f: float(f.get("x1")))
    return float(left.get("y1"))


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s["name"])
def test_ac1_no_structural_word_or_figure_anywhere(sample):
    words = re.findall(r"[a-z]+", " ".join(text_of(e) for e in parse(sample).iter(f"{SVG}text")).lower())
    assert not set(words) & set(NO_STRUCTURE), set(words) & set(NO_STRUCTURE)
    # the only numbers are the seven size labels (the fixture's six), and the real length in a shortened note
    numbers = re.findall(r"\d+(?:\.\d+)?", " ".join(text_of(e) for e in parse(sample).iter(f"{SVG}text")))
    assert len(numbers) == (6 if sample["fixture_i"] else 7) + (1 if sample["design"] == "largest" else 0)


def test_ac1_the_drawing_has_no_input_for_a_structural_size_or_a_table():
    import inspect

    source = inspect.getsource(house_view)
    assert "TableSet" not in source and "house_sizes" not in source
    assert tuple(inspect.signature(house_view.render).parameters) == (
        "house_parts", "length_m", "width_m", "lang", "unit", "fallback", "uid")   # uid: keyword-only, added by TASK-029
    stored = dict(fx.stored("layers", 20)[0])
    with pytest.raises(ValueError):
        house_view.render({**stored, "post_spacing_m": 2}, 2, 3, "en", "metres")      # an item outside the seven
    for item in ("dwarfwall_height_m", "door_height_m"):   # TASK-029: any part with no source is drawn by (3a)
        house_view.render({**stored, item: "no source"}, 2, 3, "en", "metres")
    house_view.render({**stored, "eave_height_m": "no source"}, 2, 3, "en", "metres")     # TASK-029: the eave is drawn (ADR-011 (7)(ii))


@pytest.mark.parametrize("sample", FIXTURE_I, ids=lambda s: s["name"])
def test_ac1_fixture_i_a_no_source_ridge_is_drawn_dashed_and_marked_not_to_scale(sample):
    root = parse(sample)
    lang = sample["lang"]
    assert sample["parts"]["ridge_height_m"] == "no source"
    width, eave = float(sample["house"]["width_m"]), float(sample["parts"]["eave_height_m"])
    placeholder = max(0.75 * width, eave + 0.25 * width)             # ADR-011 (3a): 2.95 m at 3 m wide
    assert placeholder == pytest.approx(2.95)
    scale = float(root.get("data-scale"))
    # the ridge and the roof: dashed outline, no fill
    dashed = [p for p in root.iter(f"{SVG}polygon") if p.get("class") == "dash"]
    assert len(dashed) == 2 and all(p.get("fill") == "none" for p in dashed)   # the roof and the gable edge
    assert len(by_class(root, "line", "dash")) == 1                             # the ridge line
    # TASK-034: the restyle's roof tone is the roof class (and its shading); the no-source roof has neither
    filled = [p for p in root.iter(f"{SVG}polygon") if {"roof", "sh"} & set(p.get("class", "").split())]
    assert not filled                                                           # no roof fill
    # the ridge's drawn height equals the placeholder
    frame = by_class(root, "line", "fr")
    ridge = by_class(root, "line", "dash")[0]
    drawn = (corner_bottom_of_left(frame) - float(ridge.get("y1"))) / scale - width / 4
    assert drawn == pytest.approx(placeholder, abs=0.05)
    # no dimension line and no number for it; the other six keep theirs
    assert sorted(g.get("data-item") for g in by_class(root, "g", "dimension")) == sorted(
        i for i in ITEMS if i != "ridge_height_m")
    assert sorted(e.get("data-item") for e in labels(root, "size")) == sorted(
        i for i in ITEMS if i != "ridge_height_m")
    for e in labels(root, "size"):
        stored = sample["parts"][e.get("data-item")]
        assert lines_of(e)[-1] == expected_size(stored, "metres")
    # the roof and the ridge are labelled with the part name and the not-to-scale line
    note = wording.text("drawing.part_not_to_scale", lang)
    named = {e.get("data-part"): lines_of(e) for e in labels(root, "part")}
    for part in ("roof", "ridge"):
        shown = named[part]
        assert shown[0].split()[0] == wording.text(house_view.PART_KEYS[part], lang).split()[0]
        assert " ".join(shown).endswith(note)
        assert not re.search(r"\d", " ".join(shown))
    # every other part is named plainly (no note)
    for part in ("frame", "mesh_walls", "dwarf_wall", "mesh_door", "footbath"):
        assert " ".join(named[part]) == wording.text(house_view.PART_KEYS[part], lang)


def test_ac1_a_normal_house_has_no_dashed_part_and_no_note():
    root = parse(BY_NAME["smallest-en-metres"])
    assert not by_class(root, "line", "dash") and not [p for p in root.iter(f"{SVG}polygon") if p.get("class") == "dash"]
    assert wording.text("drawing.part_not_to_scale", "en") not in text_of(root)


def test_ac1_feet_have_one_decimal_and_metres_match_the_stored_value():
    root = parse(BY_NAME["smallest-en-feet"])
    values = {e.get("data-item"): e.get("data-value") for e in labels(root, "size")}
    assert values["eave_height_m"] == "7.2 ft" and values["ridge_height_m"] == "9.8 ft"
    root = parse(BY_NAME["smallest-sw-metres"])
    values = {e.get("data-item"): e.get("data-value") for e in labels(root, "size")}
    assert values["eave_height_m"] == "2.2 m" and values["ridge_height_m"] == "3.0 m"


def test_the_wording_entries_are_there_in_both_languages_and_made_up():
    keys = list(house_view.PART_KEYS.values()) + list(house_view.SIZE_KEYS.values()) + [
        house_view.NOT_TO_SCALE_KEY, house_view.TITLE_KEY, house_view.LIST_HEADING_KEY, house_view.SHORTENED_KEY]
    assert len(keys) == len(set(keys)) == 18
    for key in keys:
        for lang in ("en", "sw"):
            assert wording.text(key, lang).strip(), (key, lang)
    assert wording.text("drawing.part_not_to_scale", "en") == "No reliable published figure was found. Not to scale."
    assert wording.DATA["approval"]["status"] == "unapproved"


def test_the_fallback_has_fewer_labels_and_a_callout_list():
    for sample in fx.fallback_samples():
        root = parse(sample)
        assert not by_class(root, "line", "ld") and not by_class(root, "g", "dimension")
        assert len([e for e in root.iter(f"{SVG}circle") if e.get("class") == "mk"]) == 7
        assert len(labels(root, "part")) == 7 and len(labels(root, "size")) == 7
        assert wording.text("drawing.callout_heading", sample["lang"]) in text_of(root)


# ---------------------------------------------------------------- AC2

@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s["name"])
def test_ac2_each_sample_is_at_most_300_kb_and_loads_nothing_outside(sample):
    svg = sample["svg"]
    assert len(svg.encode("utf-8")) <= 300 * 1024
    assert "<image" not in svg and "@import" not in svg and "@font-face" not in svg and "<script" not in svg
    assert not re.search(r"(href|src)\s*=", svg)
    # TASK-034: every url(...) points to a pattern (or the soft-shadow filter and shading gradient) defined in this same svg
    defined = set(re.findall(r'<(?:pattern|filter|linearGradient) id="([^"]+)"', svg))
    assert {"hv-roof", "hv-mesh", "hv-meshd", "hv-door", "hv-block", "hv-blockd", "hv-soft", "hv-shade"} == defined
    assert re.findall(r"url\(#([^)]*)\)", svg) and svg.count("url(") == len(re.findall(r"url\(#([^)]*)\)", svg))
    assert set(re.findall(r"url\(#([^)]*)\)", svg)) <= defined
    assert re.findall(r"https?://[^\"' <>]+", svg) == ["http://www.w3.org/2000/svg"]   # the namespace, no fetch
    assert "font-family" not in svg and "sans-serif" in svg                            # a generic stack, no file


# ---------------------------------------------------------------- AC3

MEASURE_JS = r"""
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , listFile, outFile, shotsDir] = process.argv;
const items = JSON.parse(fs.readFileSync(listFile, 'utf8'));

// the text boxes, overlaps, clipped labels and leader ends inside a label of one svg element
function analyse(svg) {
  const box = svg.getBoundingClientRect();
  const rect = (e) => { const b = e.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
  // TASK-034: the symbols' labels and the fixed textures and symbol lines are extra texts: they are measured for overlap and
  // clipping with every other text, and counted apart so the counts of the labels of the exact drawing stay as they were
  const texts = [...svg.querySelectorAll('text')].map((e) => ({ id: e.getAttribute('data-item') || e.getAttribute('data-part') || e.getAttribute('data-side') || e.getAttribute('data-group') || e.getAttribute('data-symbol') || e.getAttribute('data-fixed') || e.textContent, extra: e.hasAttribute('data-symbol') || e.hasAttribute('data-fixed'), ...rect(e) }));
  const leaders = [...svg.querySelectorAll('line.ld')].map((e) => {
    const m = e.getScreenCTM();
    const p = (x, y) => ({ x: m.a * x + m.c * y + m.e, y: m.b * x + m.d * y + m.f });
    return [p(+e.getAttribute('x1'), +e.getAttribute('y1')), p(+e.getAttribute('x2'), +e.getAttribute('y2'))];
  });
  const eps = 0.5, hit = (b, p) => p.x > b.l + eps && p.x < b.r - eps && p.y > b.t + eps && p.y < b.b - eps;
  const overlaps = [], clipped = [], leaderInText = [];
  texts.forEach((a, i) => {
    if (a.l < box.left - 0.01 || a.t < box.top - 0.01 || a.r > box.right + 0.01 || a.b > box.bottom + 0.01) clipped.push(a.id);
    texts.slice(i + 1).forEach((b) => {
      if (a.l < b.r - eps && b.l < a.r - eps && a.t < b.b - eps && b.t < a.b - eps) overlaps.push([a.id, b.id]);
    });
  });
  leaders.forEach((ends, k) => ends.forEach((p) => texts.forEach((t) => { if (hit(t, p)) leaderInText.push([k, t.id]); })));
  return { width: box.width, height: box.height, texts: texts.filter((t) => !t.extra).length, extraTexts: texts.filter((t) => t.extra).length,
           leaders: leaders.length, overlaps, clipped, leaderInText };
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, deviceScaleFactor: 2 });
  const report = [];
  fs.mkdirSync(shotsDir, { recursive: true });
  for (const item of items) {
    const page = await ctx.newPage();
    if (item.link) {          // TASK-030: a whole plan page with the private link and the keep section: no sideways scroll
      await page.setContent(item.link);
      const measured = await page.evaluate(() => {
        const a = document.querySelector('a.private'), box = a.getBoundingClientRect();
        return { scrollWidth: document.documentElement.scrollWidth, linkRight: box.right, linkHeight: box.height, lineHeight: parseFloat(getComputedStyle(a).lineHeight),
                 linkText: a.textContent, keep: !!document.querySelector('section.keep') };
      });
      report.push({ name: item.name, kind: 'link', ...measured });
      await page.close();
      continue;
    }
    if (item.html) {          // a whole step 2 page: its drawing block at 360 px, then printed
      await page.setContent(item.html);
      const screen = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth }));
      const svgs = await page.$$eval('.drawing svg', (els) => els.map((e) => e.getAttribute('class')));
      const parts = [];
      for (const handle of await page.$$('.drawing svg')) parts.push(await handle.evaluate(analyse));
      await page.screenshot({ path: path.join(shotsDir, item.name + '.png'), fullPage: true });
      await page.emulateMedia({ media: 'print' });
      const printed = await page.evaluate(() => {
        const cs = (e) => getComputedStyle(e);
        const text = document.querySelector('.drawing svg text');
        return { page: cs(document.body).backgroundColor, ink: cs(document.querySelector('.drawing .build-from')).color,
                 svgInk: cs(text).fill, dim: cs(document.querySelector('.drawing svg .dim')).stroke,
                 dashCount: document.querySelectorAll('.drawing svg .dash').length,
                 dashed: [...document.querySelectorAll('.drawing svg .dash')].every((e) => cs(e).strokeDasharray !== 'none') };
      });
      fs.mkdirSync(path.join(shotsDir, 'pdf'), { recursive: true });
      await page.pdf({ path: path.join(shotsDir, 'pdf', item.name + '.pdf'), format: 'A4', margin: { top: '1cm', bottom: '1cm', left: '1cm', right: '1cm' } });
      report.push({ name: item.name, kind: 'page', scrollWidth: screen.scrollWidth, svgs, parts, printed,
                    top: item.top, pdf: path.join(shotsDir, 'pdf', item.name + '.pdf') });
      await page.close();
      continue;
    }
    await page.setContent('<!doctype html><meta name="viewport" content="width=360"><body style="margin:0">' + item.svg);
    const r = await (await page.$('svg')).evaluate(analyse);
    await page.screenshot({ path: path.join(shotsDir, item.name + '.png'), fullPage: true });
    report.push({ name: item.name, ...r });
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(outFile, JSON.stringify(report));
})();
"""


def browser_check(samples, work, pages=(), links=()):
    """Render each sample at 360 pixels wide (device scale factor 2) in
    Chromium through Playwright, keep a PNG screenshot of each in `work`/shots
    and return the report: per sample the text boxes, overlaps, clipped
    labels and leader ends inside a label. Each page of `pages` ((name,
    html, top lines) triples, a step 2 page) is measured the same way for every drawing in
    it (with the top lines it must carry), checked for sideways scroll at 360 pixels, and printed to a PDF in
    `work`/shots/pdf (TASK-029, ADR-011 (5)). Each of `links` ((name, html) pairs, a step 1 or a step 2
    plan page with its private link) is measured at 360 pixels for sideways scroll (TASK-030)."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    listing = [{"name": s["name"], "svg": s["svg"]} for s in samples] + [
        {"name": name, "html": html, "top": top} for name, html, top in pages] + [
        {"name": name, "link": html} for name, html in links]
    (work / "list.json").write_text(json.dumps(listing))
    (work / "measure.js").write_text(MEASURE_JS)
    run = subprocess.run(["node", str(work / "measure.js"), str(work / "list.json"), str(work / "report.json"),
                          str(work / "shots")], capture_output=True, text=True, timeout=300)
    if run.returncode:
        raise RuntimeError(run.stderr[-2000:])
    return json.loads((work / "report.json").read_text())


LINK_TOKEN = "0123456789abcdef" * 4


def _plan_pages_with_link():
    """TASK-030: a step 1 and a step 2 plan page per language, laid out by the views' own helpers
    with the real private link (a long unbroken address) and the "What we keep" section, for the
    sideways-scroll check at 360 pixels. No database: the arrangement is fixed to the standard one."""
    from types import SimpleNamespace
    from unittest import mock

    from django.template import loader

    from apps.core import clock
    from apps.planner import plans, views
    from apps.planner.models import Arrangement
    from tests import planner_task029_fixtures as t29

    out = []
    clock.reset()
    s2 = t29.outputs(t29.FITTING["three_types"])
    plan = SimpleNamespace(last_visit=clock.now())
    with mock.patch.object(plans, "arrangement_value", lambda: Arrangement.STANDARD):
        for lang in ("en", "sw"):
            link = {"link_line": wording.text("plan_link_line", lang),
                    "private_path": f"/planner/{lang}/p/{LINK_TOKEN}/",
                    "private_text": f"testserver.example.invalid/planner/{lang}/p/{LINK_TOKEN}/"}
            keep = views._keep_context(lang, plan, LINK_TOKEN)
            two = {**t29.drawing_context(s2, lang), **link, **keep}
            out.append((f"link-step2-{lang}", loader.render_to_string(views.STEP2_TEMPLATE, two)))
            one = {"lang": lang, "page_title": wording.text("page_title", lang),
                   "heading": wording.text("plan_title", lang), "other_lang": "en" if lang == "sw" else "sw",
                   "other_link_text": wording.text("link_to_" + ("en" if lang == "sw" else "sw"), lang),
                   "warning": wording.text("warning", lang),
                   "confirm_action": f"/planner/{lang}/confirm/", "token": LINK_TOKEN,
                   "confirm_note": wording.text("step2.confirm_note", lang),
                   "confirm_label": wording.text("step2.confirm_button", lang),
                   **views._step1_sections(lang, s2["base"]), **link, **keep}
            out.append((f"link-step1-{lang}", loader.render_to_string(views.PLAN_TEMPLATE, one)))
    return out


@pytest.fixture(scope="module")
def browser_report(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("no Node here")
    from tests import planner_task029_fixtures as t29

    pages = []
    from apps.planner.fit_tables import NO_SOURCE
    from tests import planner_house_parts_fixtures as hp
    from tests.planner_plan_fixtures import BASE

    wide = {**BASE, "length": "80", "width": "40"}
    cases = [("short_single_metres", t29.LAND_SHORT["short_single_metres"], None),
             ("three_types", t29.FITTING["three_types"], None)]
    for tag, rows, house_width, values in (    # ADR-011 (7) fixtures (i) and (ii): shown and printed
            ("fixture_i", hp.rows_of(**{"layers|3|ridge_height_m": NO_SOURCE}), None, BASE),
            ("fixture_ii_3m", hp.fixture_two("3", "3.0"), ("layers", "3"), wide),
            ("fixture_ii_9m", hp.fixture_two("9", "4.0"), ("layers", "9"), wide)):
        cases.append((tag, values, hp.version(tmp_path_factory.mktemp(tag), rows, house_width=house_width)))
    for name, values, directory in cases:
        s2 = t29.outputs(values, directory)
        for lang in ("en", "sw"):
            pages.append((f"page-{name}-{lang}", t29.partial_page(s2, lang),
                          t29.top_lines(s2, lang) if s2["base"]["case"] == 3 else []))
    try:
        return browser_check(SAMPLES + FIXTURE_II + fx.site_plan_samples() + fx.fallback_samples() + fx.type_samples(),
                             tmp_path_factory.mktemp("house_view"), pages, _plan_pages_with_link())
    except RuntimeError as error:
        if "Cannot find module" in str(error) or "Executable doesn't exist" in str(error):
            pytest.skip("Playwright or its Chromium is not installed here")
        raise


def test_ac3_no_two_labels_overlap_none_clipped_at_360_pixels_and_a_screenshot_of_each(browser_report):
    """One test, so a missing browser is exactly one skip (T-045 F-2). TASK-029 folds its browser
    checks in here (it adds no skipped test): the fixture (ii) views and the site plans at 360
    pixels (no overlap, none clipped), and four step 2 pages with their drawing block (no sideways
    scroll at 360 pixels, every drawing the page's width and free of overlaps, then printed: black
    on white, dashed parts dashed, and, where `pdftotext` is here, the drawing's fixed texts and
    the top line on one page that carries no other section)."""
    svgs = [e for e in browser_report if e.get("kind") not in ("page", "link")]
    pages = [e for e in browser_report if e.get("kind") == "page"]
    links = [e for e in browser_report if e.get("kind") == "link"]
    assert len(svgs) == 12 + 4 + 14 + 12 and len(pages) == 10      # TASK-034: and the smallest and largest house of each type, both languages
    # TASK-030: the long private link wraps at 360 pixels on step 1 and step 2 pages, both
    # languages: no sideways scroll, the link ends inside the page, and it wraps (its box is taller than one line)
    assert sorted(e["name"] for e in links) == ["link-step1-en", "link-step1-sw", "link-step2-en", "link-step2-sw"]
    for entry in links:
        assert entry["scrollWidth"] <= 360 and entry["linkRight"] <= 360, entry["name"]
        assert entry["linkHeight"] > 1.5 * entry["lineHeight"] and entry["keep"] is True, entry["name"]
        assert entry["linkText"].endswith(f"/planner/{entry['name'][-2:]}/p/{LINK_TOKEN}/"), entry["name"]
    for entry in svgs:
        assert entry["width"] == pytest.approx(360), entry["name"]
        assert entry["overlaps"] == [], entry["name"]
        assert entry["clipped"] == [], entry["name"]
        assert entry["leaderInText"] == [], entry["name"]
        assert entry["texts"] >= 7, entry["name"]
        assert entry["height"] > 100, entry["name"]          # a screenshot was taken of it
    seven = {e["name"]: e for e in browser_report}
    assert seven["smallest-en-metres"]["texts"] == 14 and seven["smallest-en-metres"]["leaders"] == 14
    assert seven["largest-en-metres"]["texts"] == 15          # the shortened-length note
    assert seven["fixture-i-en"]["texts"] == 13
    # fixture (ii): six size labels and the eave named, with the not-to-scale line
    assert seven["fixture-ii-3m-en"]["leaders"] == 14 - 1 + 1 and seven["fixture-ii-9m-sw"]["texts"] >= 14
    for entry in pages:
        assert entry["scrollWidth"] <= 360, entry["name"]
        assert entry["svgs"][0] == "site-plan" and all(c.startswith("house-view") for c in entry["svgs"][1:])
        for part in entry["parts"]:
            assert part["width"] == pytest.approx(360), entry["name"]
            assert part["overlaps"] == [] and part["clipped"] == [] and part["leaderInText"] == [], entry["name"]
        printed = entry["printed"]
        assert printed["page"] in ("rgba(0, 0, 0, 0)", "rgb(255, 255, 255)"), entry["name"]
        assert printed["ink"] == "rgb(0, 0, 0)" and printed["svgInk"] == "rgb(0, 0, 0)", entry["name"]
        assert printed["dim"] == "rgb(0, 0, 0)" and printed["dashed"] is True, entry["name"]
        if "fixture" in entry["name"]:           # a no-source page has dashed parts, and they print dashed (not vacuous)
            assert printed["dashCount"] > 0, entry["name"]
        else:
            assert printed["dashCount"] == 0, entry["name"]
        pdf = Path(entry["pdf"])
        assert pdf.exists() and pdf.stat().st_size > 1000
        if shutil.which("pdftotext"):
            drawn = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
            lang = "sw" if entry["name"].endswith("-sw") else "en"
            by_page = [re.sub(r"\s+", " ", p) for p in drawn.split("\f")]
            mine = [p for p in by_page if wording.text("drawing.build_from", lang) in p]
            assert len(mine) == 1, entry["name"]
            for key in ("warning", "structure_note", "county_note"):
                assert re.sub(r"\s+", " ", wording.text(key, lang)) in mine[0], (entry["name"], key)
            if "short_single" in entry["name"]:            # a land-short case 3 plan: the drawing line on it
                assert wording.text("drawing.land_short", lang) in mine[0], entry["name"]
            if "fixture" in entry["name"]:           # the not-to-scale line prints on the drawing page; the
                assert wording.text("drawing.part_not_to_scale", lang).split(".")[0].split()[0] in mine[0], entry["name"]
                everything = re.sub(r"\s+", " ", drawn)      # no-figure line prints in the materials list
                assert wording.text("no_figure", lang) in everything, entry["name"]
            assert wording.text("step2.materials_heading", lang) not in mine[0], entry["name"]
            assert wording.text("step2.setup_heading", lang) not in mine[0], entry["name"]
            if "short_single" in entry["name"]:            # case 3: the top line is on this page too
                assert any(line in mine[0] for line in [re.sub(r"\s+", " ", w) for w in entry.get("top", [])]), \
                    entry["name"]


# ---------------------------------------------------------------- the shortened-length note (F-1)

def render_length(length, lang="en", unit="metres"):
    parts, house = fx.stored("broilers", 5000)
    return house_view.render(parts, length, house["width_m"], lang, unit)


def test_a_house_drawn_shorter_than_its_stored_length_carries_the_note_and_only_then():
    cap = Decimal(4) * house_view.MAX_LENGTH_RATIO                    # a 4 m wide house: 6 m
    assert cap == 6
    for lang in ("en", "sw"):
        for unit, real in (("metres", "25.0 m"), ("feet", "82.0 ft")):
            root = ET.fromstring(render_length(Decimal(25), lang, unit))
            notes = [e for e in root.iter(f"{SVG}text") if e.get("data-note") == "shortened"]
            assert len(notes) == 1 and root.get("data-length-shortened") == "yes"
            expected = wording.text("drawing.length_shortened", lang).replace("[length]", real)
            assert " ".join(lines_of(notes[0])) == expected
            assert float(root.get("data-drawn-length-m")) == 6
    en = wording.text("drawing.length_shortened", "en")
    assert en == "Length shortened to fit (real length [length])"
    for length in (Decimal(6), Decimal("5.5"), Decimal(2)):          # at or under the cap: drawn in full, no note
        root = ET.fromstring(render_length(length))
        assert not [e for e in root.iter(f"{SVG}text") if e.get("data-note")]
        assert root.get("data-length-shortened") == "no" and float(root.get("data-drawn-length-m")) == float(length)
    root = ET.fromstring(render_length(Decimal("6.5")))               # just over the cap: the note
    assert root.get("data-length-shortened") == "yes"
    assert len([e for e in root.iter(f"{SVG}text") if e.get("data-note")]) == 1


def test_the_samples_carry_the_note_exactly_when_the_drawn_length_is_less_than_the_stored_length():
    for sample in SAMPLES:
        root = parse(sample)
        drawn, stored = float(root.get("data-drawn-length-m")), float(sample["house"]["length_m"])
        has_note = bool([e for e in root.iter(f"{SVG}text") if e.get("data-note") == "shortened"])
        assert has_note == (drawn < stored) == (sample["design"] == "largest"), sample["name"]


# ---------------------------------------------------------------- AC6

def test_ac6_the_drawing_is_reached_from_no_page_or_address():
    """No address names it and the resolver lists no route to it. (TASK-029 wires the view into
    the step 2 page, so the old scan that no module or template names it is gone; the new test
    that the step 2 page is the only place it is reached from is in tests/test_planner_task029.py.)"""
    from django.urls import get_resolver

    here = Path(__file__).resolve()
    names = []

    def walk(patterns, prefix=""):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                walk(p.url_patterns, prefix + str(p.pattern))
            else:
                names.append(prefix + str(p.pattern))
                callback = getattr(p, "callback", None)
                assert "house_view" not in getattr(callback, "__module__", ""), p

    walk(get_resolver().url_patterns)
    assert names and not [n for n in names if re.search(r"house[_/-]?view|drawing", n)]
    assert here.name == "test_planner_house_view.py"
