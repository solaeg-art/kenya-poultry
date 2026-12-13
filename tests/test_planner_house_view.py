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
        "house_parts", "length_m", "width_m", "lang", "unit", "fallback")
    stored = dict(fx.stored("layers", 20)[0])
    with pytest.raises(ValueError):
        house_view.render({**stored, "post_spacing_m": 2}, 2, 3, "en", "metres")      # an item outside the seven
    with pytest.raises(ValueError):
        house_view.render({**stored, "eave_height_m": "no source"}, 2, 3, "en", "metres")  # only the ridge may be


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
    filled = [p for p in root.iter(f"{SVG}polygon") if p.get("class") == "ol" and p.get("fill") == "#c98f4f"]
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
    assert re.findall(r"url\(([^)]*)\)", svg) == ["#hv-mesh"] * svg.count("url(")      # only the inline pattern
    assert re.findall(r"https?://[^\"' <>]+", svg) == ["http://www.w3.org/2000/svg"]   # the namespace, no fetch
    assert "font-family" not in svg and "sans-serif" in svg                            # a generic stack, no file


# ---------------------------------------------------------------- AC3

MEASURE_JS = r"""
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , listFile, outFile, shotsDir] = process.argv;
const items = JSON.parse(fs.readFileSync(listFile, 'utf8'));
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, deviceScaleFactor: 2 });
  const report = [];
  for (const item of items) {
    const page = await ctx.newPage();
    await page.setContent('<!doctype html><meta name="viewport" content="width=360"><body style="margin:0">' + item.svg);
    const r = await page.evaluate(() => {
      const svg = document.querySelector('svg');
      const box = svg.getBoundingClientRect();
      const rect = (e) => { const b = e.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
      const texts = [...svg.querySelectorAll('text')].map((e) => ({ id: e.getAttribute('data-item') || e.getAttribute('data-part') || e.textContent, ...rect(e) }));
      const leaders = [...svg.querySelectorAll('line.ld')].map((e) => {
        const b = e.getBoundingClientRect(); const m = e.getScreenCTM();
        const p = (x, y) => ({ x: m.a * x + m.c * y + m.e, y: m.b * x + m.d * y + m.f });
        return [p(+e.getAttribute('x1'), +e.getAttribute('y1')), p(+e.getAttribute('x2'), +e.getAttribute('y2'))];
      });
      return { width: box.width, height: box.height, texts, leaders };
    });
    const eps = 0.5, hit = (b, p) => p.x > b.l + eps && p.x < b.r - eps && p.y > b.t + eps && p.y < b.b - eps;
    const overlaps = [], clipped = [], leaderInText = [];
    r.texts.forEach((a, i) => {
      if (a.l < 0 || a.t < 0 || a.r > r.width + 0.01 || a.b > r.height + 0.01) clipped.push(a.id);
      r.texts.slice(i + 1).forEach((b) => {
        if (a.l < b.r - eps && b.l < a.r - eps && a.t < b.b - eps && b.t < a.b - eps) overlaps.push([a.id, b.id]);
      });
    });
    r.leaders.forEach((ends, k) => ends.forEach((p) => r.texts.forEach((t) => { if (hit(t, p)) leaderInText.push([k, t.id]); })));
    fs.mkdirSync(shotsDir, { recursive: true });
    await page.screenshot({ path: path.join(shotsDir, item.name + '.png'), fullPage: true });
    report.push({ name: item.name, width: r.width, height: r.height, texts: r.texts.length, leaders: r.leaders.length, overlaps, clipped, leaderInText });
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(outFile, JSON.stringify(report));
})();
"""


def browser_check(samples, work):
    """Render each sample at 360 pixels wide (device scale factor 2) in
    Chromium through Playwright, keep a PNG screenshot of each in `work`/shots
    and return the report: per sample the text boxes, overlaps, clipped
    labels and leader ends inside a label."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "list.json").write_text(json.dumps([{"name": s["name"], "svg": s["svg"]} for s in samples]))
    (work / "measure.js").write_text(MEASURE_JS)
    run = subprocess.run(["node", str(work / "measure.js"), str(work / "list.json"), str(work / "report.json"),
                          str(work / "shots")], capture_output=True, text=True, timeout=300)
    if run.returncode:
        raise RuntimeError(run.stderr[-2000:])
    return json.loads((work / "report.json").read_text())


@pytest.fixture(scope="module")
def browser_report(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("no Node here")
    try:
        return browser_check(SAMPLES + fx.fallback_samples(), tmp_path_factory.mktemp("house_view"))
    except RuntimeError as error:
        if "Cannot find module" in str(error) or "Executable doesn't exist" in str(error):
            pytest.skip("Playwright or its Chromium is not installed here")
        raise


def test_ac3_no_two_labels_overlap_none_clipped_at_360_pixels_and_a_screenshot_of_each(browser_report):
    """One test, so a missing browser is exactly one skip (T-045 F-2)."""
    assert len(browser_report) == 12
    for entry in browser_report:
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
    """No module, template or address names it, and the resolver lists no
    route to it."""
    from django.urls import get_resolver

    here = Path(__file__).resolve()
    for folder in ("apps", "templates", "config"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in (".py", ".html", ".txt", ".json") and path.name != "house_view.py":
                assert "house_view" not in path.read_text(encoding="utf-8", errors="ignore"), path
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
