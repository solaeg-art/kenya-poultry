"""The wording list's slot check, the stand-in's slot-only text, the
drawing's one scale and looks, and the slot fill. Synthetic data only
(CON-004). TASK-023 removed the old layers-only rule engine and its made-up
rule tables, and with them this file's engine and table tests (each named
in docs/evidence/TASK-023-evidence.md). The plan-page tests are in
tests/test_planner_plan.py; step 1's tables and engine are tested in
tests/test_planner_fit_tables.py and tests/test_planner_fit_engine.py.

The build's automatic run keeps the planner switch at its default, off
(Q-103 A); these tests call the modules directly, so they need the switch
neither on nor off.
"""
import re
from decimal import Decimal
from pathlib import Path

import pytest

from apps.planner import sketch, wording
from apps.planner.plans import _SLOTS
from tests.planner_plan_fixtures import case_by_name

# The four places the drawing draws beside or away from the house.
ELEMENTS = ("feed_store", "water_point", "manure_shed", "clean_entry")

# Every number slot the plan's texts carry (ADR-004) and the page's own
# slots (the money warning's month, a type's name, the range and the
# "about more" numbers), for the wording-format check below.
FULL_SLOTS = {
    **{slot: "1" for slot in _SLOTS},
    "month": "March 2026",
    "name": "Layers",
    "low": "1",
    "high": "1",
    "more": "about KES 1 to 2 more",
    "amount": "1",
    "unit": "m",
    "area": "1",
    "area_unit": "m",
}


@pytest.fixture
def clean_standin():
    from apps.planner import standin

    standin.reset()
    yield
    standin.reset()


def test_the_warning_is_still_komys_q057_text_word_for_word():
    from tests.test_planner_form import Q057

    assert wording.ENTRIES["warning"]["en"] == Q057


def test_every_wording_entry_formats_with_the_plan_slots():
    """No wording entry carries a slot the platform cannot fill (a typo
    would show a farmer an unfilled slot)."""
    for key, entry in wording.ENTRIES.items():
        for lang in ("en", "sw"):
            entry[lang].format(**FULL_SLOTS)


def test_the_standin_returns_slot_only_text(clean_standin):
    """ADR-004: the stand-in's text carries named number slots and no
    number of its own (step 1's two sections, TASK-019)."""
    from apps.planner import standin

    answers = case_by_name("fr002_example")
    for lang in ("en", "sw"):
        text = standin.record(answers, lang)
        assert "[space]" in text and "[money]" in text, lang
        assert "{birds}" in text and "{budget}" in text, lang
        assert not any(ch.isdigit() for ch in text), text
    assert standin.count() == 2


# ------------------------------------------------------- the sketch

_RECT = re.compile(
    r'<rect class="([^"]+)" x="(-?[\d.]+)" y="(-?[\d.]+)" '
    r'width="([\d.]+)" height="([\d.]+)"/>')


def _rects(markup):
    """Every drawn rectangle of the sketch: class -> (x, y, w, h), in
    drawing units."""
    return {css: tuple(Decimal(value) for value in values)
            for css, *values in _RECT.findall(markup)}


def test_the_sketch_is_drawn_to_one_scale():
    """The drawing's one scale (review pass 2, finding 2): every drawn
    length — land, house, each place — is its size times the same
    sketch.SCALE units per metre."""
    elements = [
        {"element": element, "side": "beside", "row": "bottom",
         "length_m": Decimal("0.75"), "width_m": Decimal("0.5")}
        for element in ELEMENTS
    ]
    markup = sketch.render(
        elements, Decimal("10"), Decimal("6"), Decimal("7.5"), Decimal("5.5"), "en")
    rects = _rects(markup)
    scale = Decimal(sketch.SCALE)
    land = rects["land"]
    assert land[2:] == (Decimal("10") * scale, Decimal("6") * scale)
    house = rects["house"]
    assert house[2:] == (Decimal("7.5") * scale, Decimal("5.5") * scale)
    feed = rects["el el-feed_store"]
    assert feed[2:] == (Decimal("0.75") * scale, Decimal("0.5") * scale)
    # one scale everywhere: the house's drawn width over the feed store's
    # drawn width equals the metres ratio
    assert house[3] / feed[3] == Decimal("5.5") / Decimal("0.5")


def _four_places(feed_length="3"):
    """The four places at the made-up sizes the old rule table held."""
    return [
        {"element": "feed_store", "side": "beside", "row": "bottom",
         "length_m": Decimal(feed_length), "width_m": Decimal("2")},
        {"element": "water_point", "side": "beside", "row": "bottom",
         "length_m": Decimal("2"), "width_m": Decimal("2")},
        {"element": "manure_shed", "side": "far", "row": "top",
         "length_m": Decimal("3"), "width_m": Decimal("2")},
        {"element": "clean_entry", "side": "entry", "row": "top",
         "length_m": Decimal("2"), "width_m": Decimal("1")},
    ]


def test_the_drawing_changes_when_the_sizes_change():
    """The sizes drive the drawing: a bigger length makes a bigger box,
    at the same one scale."""
    def feed_rect(length):
        markup = sketch.render(
            _four_places(length), Decimal("10"), Decimal("6"),
            Decimal("7.5"), Decimal("5.5"), "en")
        return _rects(markup)["el el-feed_store"]

    small = feed_rect("3")
    big = feed_rect("4")
    assert big[2] > small[2] and big[3] == small[3]


def test_every_element_lies_inside_the_land_at_its_size():
    """The house and all four places fit inside the land outline, each
    drawn at its own size, for made-up land and house sizes."""
    scale = Decimal(sketch.SCALE)
    for land_length, land_width, house_length, house_width in _DRAWING_SIZES:
        elements = _four_places()
        markup = sketch.render(
            elements, land_length, land_width, house_length, house_width, "en")
        rects = _rects(markup)
        land = rects["land"]
        inside = [rects["house"], *(rects[f"el el-{e}"] for e in ELEMENTS)]
        for rect in inside:
            assert rect[0] >= land[0] and rect[1] >= land[1], rect
            assert rect[0] + rect[2] <= land[0] + land[2], rect
            assert rect[1] + rect[3] <= land[1] + land[3], rect
        for element in elements:
            drawn = rects[f"el el-{element['element']}"]
            assert drawn[2:] == (element["length_m"] * scale,
                                 element["width_m"] * scale), element


# ------------------------------------------------------ the slot fill

def test_fill_fills_every_text_the_page_uses():
    """Finding 6: step 1's texts fill from the slot numbers, and a
    needed-but-unsupplied slot raises a clear ValueError, never a KeyError
    500."""
    from apps.planner import plans

    outputs = {"land_length": "40", "land_width": "20", "asked_total": 300,
               "birds_total": 300, "budget": "2000000"}
    assert plans.fill(wording.text("standin_space", "en"), outputs, "en")
    assert plans.fill(wording.text("standin_money", "en"), outputs, "en")
    with pytest.raises(ValueError):
        plans.fill(wording.text("standin_space", "en"), {}, "en")
    with pytest.raises(ValueError):
        plans.fill(wording.text("standin_money", "en"), {"birds_total": 1}, "en")


# ---------------------------------------------- the drawing's looks

# Made-up land and house sizes in metres: land length, land width, house
# length, house width (the house along the long side, the places beside).
_DRAWING_SIZES = [
    (Decimal("10"), Decimal("6"), Decimal("5"), Decimal("4")),
    (Decimal("20"), Decimal("12"), Decimal("15"), Decimal("6")),
    (Decimal("10"), Decimal("20"), Decimal("12"), Decimal("6")),
    (Decimal("30"), Decimal("20"), Decimal("20"), Decimal("6")),
]

_SVG_TAG = re.compile(r"<svg\b[^>]*>")
_TEXT = re.compile(
    r'<text class="lbl" x="(-?[\d.]+)" y="(-?[\d.]+)" '
    r'text-anchor="(\w+)">([^<]*)</text>')
_GROUP = re.compile(r'<g transform="translate\((-?[\d.]+),(-?[\d.]+)\)">')
_VIEWBOX = re.compile(r'viewBox="0 0 ([\d.]+) ([\d.]+)"')
_FONT = Decimal(11)


def _drawing_cases():
    """The sketch markup of every made-up size, per language."""
    for index, (land_length, land_width, house_length, house_width) in enumerate(_DRAWING_SIZES):
        for lang in ("en", "sw"):
            yield (index, lang), sketch.render(
                _four_places(), land_length, land_width, house_length, house_width, lang)


def test_the_svg_carries_the_class_every_style_rule_targets():
    """TASK-019: step 1 shows no drawing, so its page carries none of the
    drawing's styles; the old drawing still carries the one class its
    (retired) page styled. A drawing's styles and their test come back with
    the drawing in SLICE-010 (VER-034)."""
    html = (Path(__file__).resolve().parent.parent
            / "templates" / "planner" / "plan.html").read_text()
    for key, markup in _drawing_cases():
        tag = _SVG_TAG.search(markup).group(0)
        assert 'class="site"' in tag, key
    assert "svg.site{" not in html and "<svg" not in html


def test_the_svg_has_no_fixed_size_so_it_fits_a_phone():
    for key, markup in _drawing_cases():
        tag = _SVG_TAG.search(markup).group(0)
        assert not re.search(r'\s(width|height)=', tag), (key, tag)
        assert "viewBox=" in tag, key


def test_no_two_labels_overlap_and_all_lie_inside_the_viewbox():
    """Each label's box is estimated as 0.6 x font size per character
    wide and one font size high; no two boxes overlap and every box
    (labels, the north arrow's N, the scale label) is inside the
    viewBox; the scale bar is a round 5 m below the land."""
    for key, markup in _drawing_cases():
        view_w, view_h = (Decimal(v) for v in _VIEWBOX.search(markup).groups())
        dx, dy = (Decimal(v) for v in _GROUP.search(markup).groups())
        boxes = []
        for x, y, anchor, label in _TEXT.findall(markup):
            width = Decimal("0.6") * _FONT * len(label)
            x, y = Decimal(x) + dx, Decimal(y) + dy
            left = {"middle": x - width / 2, "start": x, "end": x - width}[anchor]
            boxes.append((left, y - _FONT, left + width, y + 2, label))
        assert boxes, key
        for left, top, right, bottom, label in boxes:
            assert left >= 0 and top >= 0, (key, label)
            assert right <= view_w and bottom <= view_h, (key, label)
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                apart = (a[2] <= b[0] or b[2] <= a[0]
                         or a[3] <= b[1] or b[3] <= a[1])
                assert apart, (key, a[4], b[4])
        scale = re.search(r'<line class="scale" x1="0" y1="([\d.]+)" '
                          r'x2="([\d.]+)"', markup)
        assert Decimal(scale.group(2)) == 5 * Decimal(sketch.SCALE), key
        land = _rects(markup)["land"]
        assert Decimal(scale.group(1)) > land[1] + land[3], key
        assert "5 m" in markup, key
