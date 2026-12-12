"""TASK-006 (T-017): the made-up rule tables, the general loader, the
wording list's plan entries and the rule engine (AC6's engine half and
the data the other criteria are checked against). Synthetic data only
(CON-004). The plan-page tests are in tests/test_planner_plan.py; the
fixtures of the old form are in tests/planner_old_rule_fixtures.py (the new
form's are in tests/planner_plan_fixtures.py).

The build's automatic run keeps the planner switch at its default, off
(Q-103 A); these tests call the loader and the engine directly, so they
need the switch neither on nor off.
"""
import re
from pathlib import Path

import pytest
from decimal import Decimal

from apps.planner import engine, fields, sketch, tables, wording
from apps.planner.plans import _SLOTS
from tests.planner_old_rule_fixtures import BASE

# Every number slot the plan's texts carry (ADR-004), plus the two page
# slots that are not rule outputs (the reason and the step line's own
# words), for the wording-format check below.
# TASK-019: step 1's slots (plans._SLOTS) and the page's own slots (the
# money warning's month, a type's name, the range and the "about more"
# numbers) replace the old plan's.
FULL_SLOTS = {
    **{slot: "1" for slot in _SLOTS},
    "warmth_method": "way",
    "reason": "why",
    "day": "1",
    "action": "do something",
    "month": "March 2026",
    "name": "Layers",
    "low": "1",
    "high": "1",
    "more": "about KES 1 to 2 more",
    "amount": "1",
    "unit": "m",
    "area": "1",
    "area_unit": "m",
    # the old plan's slots, kept for the old entries until TASK-023
    **{slot: "1" for slot in ("house_length", "house_width", "feed_kg", "water_l", "storage_l",
                              "brooder_m2", "warmth_weeks", "young_feed_g", "vent_opening_m",
                              "target", "land_length", "land_width", "birds")},
}


@pytest.fixture
def clean_standin():
    from apps.planner import standin

    standin.reset()
    yield
    standin.reset()


# --------------------------------------------------- the rule tables

def test_every_rule_table_is_made_up_unchecked_and_fingerprinted():
    """ADR-003, CON-004: one comma-separated table per kind of number,
    versioned, fingerprinted, marked unchecked, and made up on every
    copy of this slice."""
    expected_names = {
        "house_ranges", "house", "bird_density", "budget_birds",
        "feed_water", "water_storage", "sketch_sizes", "placement",
        "ventilation", "steps", "brooding", "warmth_method",
    }
    assert set(tables.names()) == expected_names, sorted(tables.names())
    for name in sorted(tables.names()):
        table = tables.load_table(name)
        assert table.name == name, name
        assert table.checked is False, name
        assert table.version == "1", name
        assert len(table.fingerprint) == 64, name
        raw = tables._paths()[name].read_text(encoding="utf-8")
        assert "UNCHECKED" in raw, name
        assert "made-up" in raw, name
        assert "," in raw, name


def test_every_table_has_its_approximate_label():
    for name in sorted(tables.names()):
        for lang in ("en", "sw"):
            label = wording.text("label_" + name, lang)
            assert label.strip(), (name, lang)
            if lang == "en":
                assert "approximate" in label, (name, lang)


def test_budget_table_label_is_the_exact_agreed_text():
    assert wording.text("label_budget_birds", "en") == "approximate; check costs locally"


def test_the_warning_is_still_komys_q057_text_word_for_word():
    from tests.test_planner_form import Q057

    assert wording.ENTRIES["warning"]["en"] == Q057


def test_every_wording_entry_formats_with_the_plan_slots():
    """No wording entry carries a slot the platform cannot fill (a typo
    would show a farmer an unfilled slot)."""
    for key, entry in wording.ENTRIES.items():
        for lang in ("en", "sw"):
            entry[lang].format(**FULL_SLOTS)


# --------------------------------------------------- the rule engine

def _case(name):
    from tests.planner_old_rule_fixtures import case_by_name

    return case_by_name(name)


def test_engine_refuses_an_out_of_range_input_before_any_request(clean_standin):
    """AC6, engine half: out-of-range inputs are refused before any
    request to the stand-in."""
    from apps.planner import standin

    with pytest.raises(engine.RuleOutOfRange):
        engine.rule_plan({**BASE, "layers": "6000"})
    with pytest.raises(engine.RuleOutOfRange):
        engine.rule_plan({**BASE, "length": "31"})
    assert standin.count() == 0


def test_engine_fails_on_a_table_gap_and_passes_complete_tables(clean_standin):
    """AC6: a made-up table with a gap (an input combination in range
    with no row) fails; the complete tables pass."""
    from apps.planner import standin

    raw = tables._paths()["budget_birds"].read_text(encoding="utf-8")
    gapped = "\n".join(
        line for line in raw.splitlines() if not line.startswith("k200k_to_500k,")
    ) + "\n"
    try:
        tables.set_override("budget_birds", gapped)
        with pytest.raises(engine.RuleTableGap):
            engine.rule_plan(BASE)
        assert standin.count() == 0
    finally:
        tables.set_override("budget_birds", None)
    # the same for an empty step outline (finding 1): a missing flock
    # start must fail the build, never plan silently without steps
    raw_steps = tables._paths()["steps"].read_text(encoding="utf-8")
    gapped_steps = "\n".join(
        line for line in raw_steps.splitlines() if not line.startswith("not_sure,")
    ) + "\n"
    try:
        tables.set_override("steps", gapped_steps)
        with pytest.raises(engine.RuleTableGap):
            engine.rule_plan({**BASE, "flock_start": "not_sure"})
        assert standin.count() == 0
    finally:
        tables.set_override("steps", None)
    outputs = engine.rule_plan(BASE)
    # FR-002's 10 m by 6 m land holds a 5 m by 4 m house after the places
    # beside it and the far strip: 133 birds at the made-up space per bird
    assert outputs["birds"] == 133
    assert standin.count() == 0


def test_engine_plans_for_the_most_that_fits_and_says_why():
    land = engine.rule_plan(_case("too_many_for_the_land"))
    budget = engine.rule_plan(_case("too_many_for_the_budget"))
    assert land["birds"] == 133 and land["limit"] == "land" and land["adjusted"]
    assert budget["birds"] == 400 and budget["limit"] == "budget" and budget["adjusted"]


def test_engine_stores_water_storage_only_for_water_none():
    with_water = engine.rule_plan(_case("water_none_a"))
    without = engine.rule_plan(BASE)
    assert with_water["storage_l"] == Decimal("99.75")  # 0.25 l x 133 birds x 3 days
    assert without["storage_l"] is None
    names_with = {row["table"] for row in with_water["tables_used"]}
    names_without = {row["table"] for row in without["tables_used"]}
    assert names_with == names_without | {"water_storage"}


def test_engine_names_only_the_warmth_way_the_rules_allow():
    none = engine.rule_plan(_case("power_none_a"))
    mains = engine.rule_plan(BASE)
    assert none["warmth_method"] == "deep_bedding"
    assert mains["warmth_method"] == "lamp"


def test_experience_changes_no_number():
    outputs = [
        engine.rule_plan({**BASE, "experience": experience})
        for experience in ("first_time", "few_home_chickens", "kept_layers")
    ]
    for other in outputs[1:]:
        assert other == outputs[0]


def test_the_engine_needs_no_power_for_nothing_else():
    """With power "none" the warmth way is the no-power one and no other
    rule output changes with the power answer."""
    a = engine.rule_plan(_case("power_none_a"))
    b = engine.rule_plan(_case("fr002_example"))
    assert a["birds"] == b["birds"] and a["feed_kg"] == b["feed_kg"]


def test_the_standin_returns_slot_only_text(clean_standin):
    """ADR-004: the stand-in's text carries named number slots and no
    number of its own (step 1's two sections, TASK-019)."""
    from apps.planner import standin

    for lang in ("en", "sw"):
        text = standin.record(BASE, lang)
        assert "[space]" in text and "[money]" in text, lang
        assert "{birds}" in text and "{budget}" in text, lang
        assert not any(ch.isdigit() for ch in text), text
    assert standin.count() == 2


# --------------------------------------- shipped-table completeness (AC6)

def _choices(name):
    return next(f["choices"] for f in fields.FIELDS if f["name"] == name)


def test_every_shipped_table_holds_a_row_for_every_reachable_choice():
    """AC6, build half (finding 1): the build fails when any shipped
    made-up table has an in-range input combination with no row, and
    passes on the complete tables. Every lookup here raises (or the
    non-empty assertions fail) when a shipped row is missing, so a
    table that loses a row turns the build red instead of sending a
    farmer a silent wrong answer."""
    feed_water = tables.load_table("feed_water")
    brooding = tables.load_table("brooding")
    steps = tables.load_table("steps")
    warmth_method = tables.load_table("warmth_method")
    ventilation = tables.load_table("ventilation")
    budget = tables.load_table("budget_birds")
    water_storage = tables.load_table("water_storage")
    sketch_sizes = tables.load_table("sketch_sizes")
    placement = tables.load_table("placement")
    density = tables.load_table("bird_density")
    for flock_start in _choices("flock_start"):
        feed_water.row("flock_start", flock_start)
        brooding.row("flock_start", flock_start)
        flock_steps = steps.rows_for("flock_start", flock_start)
        assert flock_steps, f"steps.csv: no row for {flock_start}"
        assert sorted(int(row["step_no"]) for row in flock_steps) == [1, 2, 3, 4]
    for power in _choices("power"):
        warmth_method.row("power", power)
    for warm in _choices("warmth"):
        ventilation.row("warmth", warm)
    for band in fields.BUDGET_BANDS:
        budget.row("band", band)
    # the only source this table is asked about
    water_storage.row("water_source", "none")
    for element in engine.ELEMENTS:
        sketch_sizes.row("element", element)
    for ground in _choices("ground"):
        rows = placement.rows_for("ground", ground)
        assert {row["element"] for row in rows} == set(engine.ELEMENTS), ground
        assert all(row["side"] for row in rows), ground
        assert all(row["row"] in ("top", "bottom") for row in rows), ground
    assert density.rows and Decimal(density.rows[0]["birds_per_m2"]) > 0
    house = tables.load_table("house")
    house_rule = {row["kind"]: row["value"] for row in house.rows}
    assert Decimal(house_rule["space_per_bird"]) > 0, house_rule
    assert Decimal(house_rule["house_width"]) > 0, house_rule
    ranges = tables.load()
    for kind in ("length", "width", "layers", "smallest_house", "lowest_budget_band"):
        assert kind in ranges.rows, kind


# ------------------------------------------------- the checker lists

def test_every_table_belongs_to_exactly_one_checker_list():
    """ADR-003's fixed mapping in code (finding 2): every shipped table
    is named by exactly one of LP-P1 (livestock officer or vet) or LP-P2
    (fundi or quantity surveyor); the budget-to-birds table is LP-P2."""
    for name in tables.names():
        assert tables.checker_list(name) in ("LP-P1", "LP-P2"), name
    assert tables.checker_list("budget_birds") == "LP-P2"
    named = tables.LP_P1_TABLES | tables.LP_P2_TABLES
    assert named == set(tables.names()), named ^ set(tables.names())
    assert not tables.LP_P1_TABLES & tables.LP_P2_TABLES


# ------------------------------------------------------- the sketch

_RECT = re.compile(
    r'<rect class="([^"]+)" x="(-?[\d.]+)" y="(-?[\d.]+)" '
    r'width="([\d.]+)" height="([\d.]+)"/>')


def _rects(markup):
    """Every drawn rectangle of the sketch: class -> (x, y, w, h), in
    drawing units."""
    return {css: tuple(Decimal(value) for value in values)
            for css, *values in _RECT.findall(markup)}


def _rule_outputs(values):
    """One plan's rule outputs and the sizes/placements behind them."""
    outputs = engine.rule_plan(values)
    sizes = {row["element"]: row for row in tables.load_table("sketch_sizes").rows}
    return outputs, sizes


def test_the_sketch_is_drawn_to_one_scale():
    """The drawing's one scale (review pass 2, finding 2): every drawn
    length — land, house, each place — is its rule size times the same
    sketch.SCALE units per metre."""
    elements = [
        {"element": element, "side": "beside", "row": "bottom",
         "length_m": Decimal("0.75"), "width_m": Decimal("0.5")}
        for element in engine.ELEMENTS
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


def test_the_drawing_changes_when_the_rule_sizes_change():
    """The rule sizes drive the drawing: a bigger table length makes a
    bigger box, at the same one scale."""
    def feed_rect(length):
        elements = [
            {"element": "feed_store", "side": "beside", "row": "bottom",
             "length_m": Decimal(length), "width_m": Decimal("0.5")},
            {"element": "water_point", "side": "beside", "row": "bottom",
             "length_m": Decimal("0.5"), "width_m": Decimal("0.5")},
            {"element": "manure_shed", "side": "far", "row": "top",
             "length_m": Decimal("0.75"), "width_m": Decimal("0.5")},
            {"element": "clean_entry", "side": "entry", "row": "top",
             "length_m": Decimal("0.5"), "width_m": Decimal("0.5")},
        ]
        markup = sketch.render(
            elements, Decimal("10"), Decimal("6"), Decimal("7.5"), Decimal("5.5"), "en")
        return _rects(markup)["el el-feed_store"]

    small = feed_rect("0.75")
    big = feed_rect("1.5")
    assert big[2] > small[2] and big[3] == small[3]


def test_every_element_lies_inside_the_land_at_its_rule_size():
    """The land-vs-house fix: the farmer's length and width are the LAND
    (FR-001), and the house and all four places fit inside the land
    outline — here for the FR-002 example's 10 m by 6 m land, komy's
    10 m by 20 m example, and every ground choice, with every place at
    its sketch_sizes rule size."""
    from tests.planner_old_rule_fixtures import case_by_name

    scale = Decimal(sketch.SCALE)
    cases = ["fr002_example", "komy_land_10_by_20", "little_house",
             "too_many_for_the_land", "wide_house"]
    grounds = _choices("ground")
    for name in cases + [f"ground_{ground}" for ground in grounds]:
        values = case_by_name(name)
        outputs, sizes = _rule_outputs(values)
        markup = sketch.render(
            outputs["sketch"], outputs["land_length"], outputs["land_width"],
            outputs["house_length"], outputs["house_width"], "en")
        rects = _rects(markup)
        land = rects["land"]
        inside = [
            rects["house"],
            *(rects[f"el el-{element}"] for element in engine.ELEMENTS),
        ]
        for rect in inside:
            assert rect[0] >= land[0] and rect[1] >= land[1], (name, rect)
            assert rect[0] + rect[2] <= land[0] + land[2], (name, rect)
            assert rect[1] + rect[3] <= land[1] + land[3], (name, rect)
        for element in outputs["sketch"]:
            drawn = rects[f"el el-{element['element']}"]
            assert drawn[2:] == (element["length_m"] * scale,
                                 element["width_m"] * scale), (name, element)


def test_the_engine_sizes_the_house_from_the_rules_within_the_land():
    """The house size comes from the rule tables (house table): its area
    is the birds that fit times the made-up space per bird, at the rule
    width, inside the land with room left for the four places."""
    from tests.planner_old_rule_fixtures import BASE, case_by_name

    house_rule = {row["kind"]: row["value"] for row in tables.load_table("house").rows}
    space_per_bird = Decimal(house_rule["space_per_bird"])
    for values in (BASE, case_by_name("komy_land_10_by_20"),
                   case_by_name("no_power_house"), case_by_name("little_house")):
        outputs = engine.rule_plan(values)
        house_area = (outputs["house_length"] * outputs["house_width"])
        wanted = Decimal(outputs["birds"]) * space_per_bird
        # the drawn house carries the birds' rule space: never more than
        # it, and within one drawing centimetre of it (both dimensions
        # round down to the centimetre)
        assert house_area <= wanted, values
        assert ((outputs["house_length"] + Decimal("0.01"))
                * (outputs["house_width"] + Decimal("0.01"))) >= wanted, values
        # the house fits the land with the places beside it and the far strip
        beside = sum(Decimal(item["length_m"]) for item in outputs["sketch"]
                     if item["row"] == "bottom")
        far = max(Decimal(item["width_m"]) for item in outputs["sketch"]
                  if item["row"] == "top")
        long_side = max(outputs["land_length"], outputs["land_width"])
        short_side = min(outputs["land_length"], outputs["land_width"])
        assert outputs["house_length"] <= long_side - beside, values
        assert outputs["house_width"] <= short_side - far, values


def test_engine_sizes_the_house_smaller_when_the_land_cannot_hold_the_flock():
    """A flock the land cannot house is adjusted: the birds are the most
    whose rule-sized house fits inside the land, and the reason is the
    land."""
    outputs = engine.rule_plan(_case("no_power_house"))
    # a 20 m by 12 m land keeps a 15 m by 6 m room for the house after the
    # places: 600 layers at the made-up space per bird
    assert outputs["birds"] == 600
    assert outputs["adjusted"] and outputs["limit"] == "land"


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
        plans.fill(wording.text("water_storage_line", "en"), outputs, "en")
    with pytest.raises(ValueError):
        plans.fill(wording.text("standin_money", "en"), {"birds_total": 1}, "en")


# ---------------------------------------------- the drawing's looks

_SVG_TAG = re.compile(r"<svg\b[^>]*>")
_TEXT = re.compile(
    r'<text class="lbl" x="(-?[\d.]+)" y="(-?[\d.]+)" '
    r'text-anchor="(\w+)">([^<]*)</text>')
_GROUP = re.compile(r'<g transform="translate\((-?[\d.]+),(-?[\d.]+)\)">')
_VIEWBOX = re.compile(r'viewBox="0 0 ([\d.]+) ([\d.]+)"')
_FONT = Decimal(11)


def _drawing_cases():
    """The sketch markup of every plan size the tests know, per language."""
    from tests.planner_old_rule_fixtures import AC1_FIXTURES, case_by_name

    names = [case["name"] for case in AC1_FIXTURES]
    names += ["komy_land_10_by_20", "no_power_house", "little_house"]
    names += [f"ground_{ground}" for ground in _choices("ground")]
    for name in dict.fromkeys(names):
        values = case_by_name(name)
        outputs = engine.rule_plan(values)
        for lang in ("en", "sw"):
            yield (name, lang), sketch.render(
                outputs["sketch"], outputs["land_length"], outputs["land_width"],
                outputs["house_length"], outputs["house_width"], lang)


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
