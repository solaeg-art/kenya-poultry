"""TASK-015 (T-033): the form's two budget bands and decimal sizes (AC1),
FR-009's twenty fixtures in both languages (AC2), the validator and the
unchanged engine over the 32 combinations (AC3) and the disagreement
cases (AC5). Made-up copy, tables and values only (CON-004); the stand-in
answers, no outside call.
"""
import html
import re
from decimal import Decimal

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.core.models import Alert
from apps.planner import driftcheck, engine, fields, limits, limitsgate, plans, refusals, standin, tables, validator, wording
from apps.planner.models import InvalidInputCount, LimitsCount, Plan
from tests.planner_limits_helpers import change_table, clean_overrides, use_copy  # noqa: F401

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
VALID = {
    "length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
    "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
    "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
    "ground": "flat_dry", "experience": "first_time",
}


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch, clean_overrides):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()


def _paragraphs(page_html):
    main = re.search(r"<main>(.*?)</main>", page_html, re.S).group(1)
    return [html.unescape(text) for text in re.findall(r"<p>(.*?)</p>", main, re.S)]


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def post(lang, values, token=True):
    """One submit; the page's paragraphs and the response."""
    data = dict(values)
    if token:
        data["form_token"] = _token(lang)
    response = Client().post(f"/planner/{lang}/submit/", data)
    assert response.status_code == 200
    return _paragraphs(response.content.decode()), response


def line(key, lang, **slots):
    return wording.refusal_text(key, lang).format(**slots)


def heading(lang):
    return wording.refusal_text("fr009_heading", lang)


def invalid_count():
    row = InvalidInputCount.objects.filter(day=clock.today_eat()).first()
    return row.count if row else 0


def disagree_count():
    row = LimitsCount.objects.filter(day=clock.today_eat()).first()
    return row.disagree if row else 0


def plan_rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def disagreement_alerts():
    return Alert.objects.filter(kind="refusal disagreement").count()


# ------------------------------------------------------------------ AC1

class _Form:
    """The form's inputs and selects, read from the page."""

    def __init__(self, page):
        self.inputs = re.findall(r"<input ([^>]*)>", page)
        self.selects = {
            name: [(html.unescape(v), html.unescape(label))
                   for v, label in re.findall(r'<option value="([^"]*)">([^<]*)</option>', body)]
            for name, body in re.findall(r'<select id="[^"]*" name="([^"]*)">(.*?)</select>', page, re.S)
        }


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_the_form_offers_two_budget_bands_and_decimal_sizes(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    form = _Form(page)
    names = re.findall(r'<(?:input|select) [^>]*name="([^"]*)"', page)
    assert sorted(n for n in names if n != "form_token") == sorted(fields.FIELD_NAMES)
    budget = form.selects["budget_band"]
    assert [value for value, _ in budget] == ["k200k_to_500k", "over_500k"]
    assert [label for _, label in budget] == [
        wording.text("choice_k200k_to_500k", lang), wording.text("choice_over_500k", lang)]
    assert "under_200k" not in page and "Under KES" not in page and "Chini ya KES" not in page
    assert wording.text("choice_k200k_to_500k", "en") == "KES 200,000 to 500,000"
    assert wording.text("choice_over_500k", "en").lower() == "over kes 500,000"
    # decimals: step "any" on length and width only; layers stay whole
    numbers = {re.search(r'name="([^"]*)"', i).group(1): re.search(r'step="([^"]*)"', i).group(1)
               for i in form.inputs if 'type="number"' in i}
    assert numbers == {"length": "any", "width": "any", "layers": "1"}
    # no free text, name, phone, location or bird-type field
    assert not [i for i in form.inputs if re.search(r'type="(text|tel|email|search|url)"', i)]
    assert "<textarea" not in page
    # every fixed-choice field with exactly its choices
    for field in fields.FIELDS:
        if field["kind"] == "choice":
            assert [value for value, _ in form.selects[field["name"]]] == field["choices"], field["name"]
    assert set(form.selects) == {f["name"] for f in fields.FIELDS if f["kind"] == "choice"}


def test_ac1_the_removed_labels_are_gone_from_the_wording_list():
    assert "choice_under_200k" not in wording.ENTRIES
    assert "message_inputs_do_not_fit" not in wording.ENTRIES
    assert fields.BUDGET_BANDS == ["under_200k", "k200k_to_500k", "over_500k"]  # the engine's list, unchanged
    assert fields.OFFERED_BUDGET_BANDS == ["k200k_to_500k", "over_500k"]


# ------------------------------------------------------------------ AC2

def _m(low, high):
    return {"low": low, "high": high}


# (number, change, typed numbers that must not appear, expected lines as
# (key, slots)); metres unless the change says feet. Numbers are the made-up
# tables': length 3 to 30, width 2 to 12, layers 20 to 5000, land 8 by 4
# (flat, dry or not sure) or 9 by 4 (sloping, wet), feet rounded as FR-009
# says (a smallest value up, a largest value down, both land sides up).
FIXTURES = {
    1: ({"length": "1.37"}, ["1.37"], [("fr009_length_metres", _m("3", "30"))]),
    2: ({"length": "31.42"}, ["31.42"], [("fr009_length_metres", _m("3", "30"))]),
    3: ({"length": "2.73"}, ["2.73"], [("fr009_length_metres", _m("3", "30"))]),
    4: ({"width": "1.11"}, ["1.11"], [("fr009_width_metres", _m("2", "12"))]),
    5: ({"width": "13.58"}, ["13.58"], [("fr009_width_metres", _m("2", "12"))]),
    6: ({"width": "1.83"}, ["1.83"], [("fr009_width_metres", _m("2", "12"))]),
    7: ({"layers": "13"}, ["13"], [("fr009_layers", _m("20", "5000"))]),
    8: ({"layers": "6137"}, ["6137"], [("fr009_layers", _m("20", "5000"))]),
    9: ({"layers": "150.5"}, ["150.5"], [("fr009_layers", _m("20", "5000"))]),
    10: ({"length": ""}, [], [("fr009_length_metres", _m("3", "30"))]),
    11: ({"width": "abc"}, ["abc"], [("fr009_width_metres", _m("2", "12"))]),
    12: ({"layers": "many"}, ["many"], [("fr009_layers", _m("20", "5000"))]),
    13: ({"unit": "feet", "length": "8.7", "width": "20"}, ["8.7"],
         [("fr009_length_feet", _m("9.9", "98.4"))]),
    14: ({"length": "3", "width": "6"}, [], [("fr009_land_metres", {"longer": "8", "shorter": "4"})]),
    15: ({"unit": "feet", "length": "10", "width": "20"}, [],
         [("fr009_land_feet", {"longer": "26.3", "shorter": "13.2"})]),
    16: ({"length": "3", "width": "6", "ground": "sloping"}, [],
         [("fr009_land_metres", {"longer": "9", "shorter": "4"})]),
    17: ({"length": "2.73", "layers": "150.5"}, ["2.73", "150.5"],
         [("fr009_length_metres", _m("3", "30")), ("fr009_layers", _m("20", "5000"))]),
    18: ({"budget_band": "under_200k"}, [], [("fr009_budget_choice", {})]),
    19: ({"budget_band": "under_200k", "layers": "150.5"}, ["150.5"],
         [("fr009_budget_choice", {}), ("fr009_layers", _m("20", "5000"))]),
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("number", sorted(FIXTURES))
def test_ac2_fixtures_one_to_nineteen(number, lang):
    change, typed, expected = FIXTURES[number]
    before = invalid_count()
    paragraphs, response = post(lang, {**VALID, **change})
    assert paragraphs == [heading(lang)] + [line(key, lang, **slots) for key, slots in expected], number
    for value in typed:
        assert value not in response.content.decode(), (number, value)
    assert plan_rows() == 0 and standin.count() == 0
    assert invalid_count() == before + 1
    assert disagree_count() == 0 and disagreement_alerts() == 0


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_fixture_twenty_a_raised_lowest_band(lang):
    """Made-up rules and a matching copy that raise the lowest band."""
    change_table("house_ranges", "lowest_budget_band,band,1,", "lowest_budget_band,band,2,")
    use_copy(("lowest_band,band,k200k_to_500k,", "lowest_band,band,over_500k,"))
    assert driftcheck.run().ok  # the pair is consistent: the checks pass
    paragraphs, _ = post(lang, VALID)
    band = {"en": "over KES 500,000", "sw": "zaidi ya KES 500,000"}[lang]
    assert paragraphs == [heading(lang), line("fr009_budget_band", lang, band=band)]
    assert plan_rows() == 0 and standin.count() == 0
    assert disagree_count() == 0 and disagreement_alerts() == 0


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_each_shown_limit_passes_and_the_smallest_land_makes_a_plan(lang):
    """A value at each limit a line shows passes that line's check, and
    the smallest land shown, with the same ground, makes a plan."""
    for ground, (longer, shorter) in {"flat_dry": ("8", "4"), "sloping": ("9", "4"),
                                      "wet_after_rain": ("9", "4"), "not_sure": ("8", "4")}.items():
        paragraphs, _ = post(lang, {**VALID, "length": "3", "width": "6", "ground": ground})
        assert paragraphs == [heading(lang), line("fr009_land_metres", lang, longer=longer, shorter=shorter)]
        _, response = post(lang, {**VALID, "length": longer, "width": shorter, "ground": ground})
        assert wording.text("plan_title", lang) in response.content.decode()
    assert plan_rows() == 4
    for ground, (longer, shorter) in {"flat_dry": ("26.3", "13.2"), "sloping": ("29.6", "13.2")}.items():
        paragraphs, _ = post(lang, {**VALID, "unit": "feet", "length": "10", "width": "20", "ground": ground})
        assert paragraphs == [heading(lang), line("fr009_land_feet", lang, longer=longer, shorter=shorter)]
        _, response = post(lang, {**VALID, "unit": "feet", "length": longer, "width": shorter, "ground": ground})
        assert wording.text("plan_title", lang) in response.content.decode()
    assert plan_rows() == 6


# ------------------------------------------------------------------ AC3

def _oracle(values):
    """The answers the unchanged engine refuses, by its own asks, written
    here apart from the code under test: one answer at a time with every
    other answer at a value the engine accepts, the land by a run of the
    rules."""
    unit = values["unit"]
    fit = {"length": "9.9" if unit == "feet" else "3", "width": "6.6" if unit == "feet" else "2",
           "layers": "20", "budget_band": "k200k_to_500k"}
    refused = set()
    for answer, field in (("length", "length"), ("width", "width"), ("layers", "layers")):
        if engine.inputs_out_of_range({**values, **fit, field: values[field]}):
            refused.add(answer)
    if values["budget_band"] in fields.OFFERED_BUDGET_BANDS and engine.inputs_out_of_range(
            {**values, **fit, "budget_band": values["budget_band"]}):
        refused.add("budget_band")
    if not {"length", "width"} & refused:
        probe = {**values, "layers": fit["layers"], "budget_band": fit["budget_band"]}
        try:
            engine.rule_plan(probe)
        except engine.RuleOutOfRange:
            refused.add("land")
    return refused


def _shapes(unit):
    if unit == "feet":
        lengths, widths = ["9.8", "9.9", "49", "98.4", "98.5"], ["6.5", "6.6", "20", "39.3", "39.4"]
        lands = [("26.3", "13.2"), ("26.2", "13.2"), ("26.3", "13.1"), ("29.6", "13.2"), ("29.5", "13.2"),
                 ("13.2", "26.3"), ("20", "10"), ("30", "15")]
        base = {"length": "50", "width": "25"}
    else:
        lengths, widths = ["2.999", "3", "15", "30", "30.001"], ["1.999", "2", "6", "12", "12.001"]
        lands = [("8", "4"), ("7.999", "4"), ("8", "3.999"), ("9", "4"), ("8.999", "4"),
                 ("4", "8"), ("3", "6"), ("6", "3"), ("20", "4"), ("4", "20")]
        base = {"length": "15", "width": "6"}
    odd = ["NaN", "Infinity", "-Infinity", "1e2", "3e0"]  # not numbers, or exponent forms
    layers = ["19", "20", "300", "5000", "5001", "300.5", "", "abc"] + odd
    lengths, widths = lengths + odd, widths + odd
    cases = [{"length": v} for v in lengths] + [{"width": v} for v in widths] + [{"layers": v} for v in layers]
    cases += [{"length": a, "width": b} for a, b in lands]
    return base, cases


GROUNDS = ["flat_dry", "sloping", "wet_after_rain", "not_sure"]
BUDGETS = ["k200k_to_500k", "over_500k", "under_200k", "bogus_band"]


@pytest.mark.parametrize("unit", ["metres", "feet"])
@pytest.mark.parametrize("ground", GROUNDS)
@pytest.mark.parametrize("budget", BUDGETS)
def test_ac3_the_validator_and_the_page_follow_the_engine_answer_by_answer(unit, ground, budget, monkeypatch):
    """The 32 combinations of unit, ground and budget value. For an offered
    band the validator's list equals the answers the engine refuses and is
    empty exactly when the engine makes a plan; for an off-list value the
    page shows the budget-choice line plus exactly the engine-refused
    answers. No disagreement is counted or alerted."""
    base, cases = _shapes(unit)
    calls = {"plan": 0, "out": 0, "slot": 0}
    real_plan, real_out, real_try = engine.rule_plan, engine.inputs_out_of_range, limits.try_acquire

    def counted_plan(values):
        calls["plan"] += 1
        return real_plan(values)

    def counted_out(values):
        calls["out"] += 1
        return real_out(values)

    def counted_try():
        calls["slot"] += 1
        return real_try()

    monkeypatch.setattr(engine, "rule_plan", counted_plan)
    monkeypatch.setattr(engine, "inputs_out_of_range", counted_out)
    monkeypatch.setattr(limits, "try_acquire", counted_try)
    offered = budget in fields.OFFERED_BUDGET_BANDS
    submits = plans_made = 0
    for change in cases:
        values = {**VALID, **base, "unit": unit, "ground": ground, "budget_band": budget, **change}
        expected = _oracle(values)
        listed = {entry["answer"] for entry in validator.refused(values)}
        if offered:
            assert listed == expected, (values, listed, expected)
        before = dict(calls)
        for lang in LANGS:
            slots_before = calls["slot"]
            paragraphs, _ = post(lang, values)
            submits += 1
            made = paragraphs[0] != heading(lang) and paragraphs[0] != wording.refusal_text(
                "fr009_form_unreadable", lang) and not paragraphs[0].startswith(
                wording.text("message_not_planned", lang)[:20])
            if offered and not expected:
                assert made, (values, paragraphs)
                plans_made += 1
                assert calls["slot"] == slots_before + 1
            else:
                assert not made, (values, paragraphs)
                keys = [p for p in paragraphs[1:]]
                want = int(not offered) + len(expected)
                assert len(keys) == want, (values, paragraphs, expected)
                assert calls["slot"] == slots_before, "a refused submit takes no concurrency slot"
        assert (calls["plan"] - before["plan"]) <= 2 * 3, (values, calls)
    assert disagree_count() == 0 and disagreement_alerts() == 0
    print(f"AC3 {unit}/{ground}/{budget}: submits={submits}, plans made={plans_made}, "
          f"rule_plan runs={calls['plan']}, inputs_out_of_range runs={calls['out']}")


def test_ac3_the_other_520_combinations_get_the_fit_set_and_one_land_too_small_size():
    """Every other fixed-choice answer, varied in turn for every unit and
    ground (ADR-016 (8)(iii)), is submitted: the fit set (the smallest land
    with fit values, in the language alternating from one combination to the
    next) makes a plan, and one land-too-small size gets exactly the land
    line, with no disagreement counted. Count and time are printed."""
    import time

    started = time.monotonic()
    count = plans_made = 0
    for unit in ("metres", "feet"):
        small = {"length": "10", "width": "20"} if unit == "feet" else {"length": "3", "width": "6"}
        for ground in GROUNDS:
            longer, shorter = {
                ("metres", "flat_dry"): ("8", "4"), ("metres", "not_sure"): ("8", "4"),
                ("metres", "sloping"): ("9", "4"), ("metres", "wet_after_rain"): ("9", "4"),
                ("feet", "flat_dry"): ("26.3", "13.2"), ("feet", "not_sure"): ("26.3", "13.2"),
                ("feet", "sloping"): ("29.6", "13.2"), ("feet", "wet_after_rain"): ("29.6", "13.2"),
            }[(unit, ground)]
            for name in driftcheck.OTHER_FIELDS:
                for value in driftcheck._choices(name):
                    lang = LANGS[count % 2]
                    count += 1
                    fit = {**VALID, "unit": unit, "ground": ground, name: value,
                           "length": longer, "width": shorter}
                    _, response = post(lang, fit)
                    assert wording.text("plan_title", lang) in response.content.decode(), fit
                    plans_made += 1
                    values = {**fit, **small}
                    assert _oracle(values) == {"land"}
                    paragraphs, _ = post(lang, values)
                    land_key = "fr009_land_feet" if unit == "feet" else "fr009_land_metres"
                    assert paragraphs == [heading(lang), line(land_key, lang, longer=longer, shorter=shorter)], values
    assert count == 2 * 4 * 65 and plans_made == 520
    assert disagree_count() == 0 and disagreement_alerts() == 0
    print(f"AC3 520 combinations: {count} fit-set plans and {count} land-too-small submits in "
          f"{time.monotonic() - started:.1f} seconds")


def test_ac3_a_land_of_20_by_4_metres_depends_on_the_order_entered():
    paragraphs, _ = post("en", {**VALID, "length": "4", "width": "20"})
    assert paragraphs == [heading("en"), line("fr009_width_metres", "en", low="2", high="12")]
    _, response = post("en", {**VALID, "length": "20", "width": "4"})
    assert wording.text("plan_title", "en") in response.content.decode()
    assert plan_rows() == 1
    paragraphs, _ = post("en", {**VALID, "length": "3", "width": "6"})
    assert paragraphs == [heading("en"), line("fr009_land_metres", "en", longer="8", shorter="4")]


def test_ac3_combined_refusals_in_both_languages():
    values = {**VALID, "length": "2.5", "width": "13", "layers": "10", "budget_band": "under_200k"}
    for lang in LANGS:
        paragraphs, _ = post(lang, values)
        assert paragraphs == [
            heading(lang), line("fr009_budget_choice", lang),
            line("fr009_length_metres", lang, low="3", high="30"),
            line("fr009_width_metres", lang, low="2", high="12"),
            line("fr009_layers", lang, low="20", high="5000")]
    # land judged with the layers and the budget refused too (the land
    # outcome reads neither): all four lines come together
    values = {**VALID, "length": "3", "width": "6", "layers": "10", "budget_band": "under_200k"}
    paragraphs, _ = post("en", values)
    assert paragraphs == [
        heading("en"), line("fr009_budget_choice", "en"),
        line("fr009_land_metres", "en", longer="8", shorter="4"),
        line("fr009_layers", "en", low="20", high="5000")]
    assert disagree_count() == 0


def test_ac3_a_refused_or_unreadable_submit_claims_no_token_and_takes_no_slot(monkeypatch):
    taken = []
    monkeypatch.setattr(limits, "try_acquire", lambda: taken.append(1) or None)
    monkeypatch.setattr(plans, "claim", lambda *a, **k: taken.append("claim"))
    post("en", {**VALID, "length": "1"})
    post("en", {**VALID, "unit": "cubits"})
    post("en", VALID, token=False)
    assert taken == []


# ------------------------------------------------------------------ AC5

def _land_looser():
    use_copy(("land,flat_dry,8,4", "land,flat_dry,7,4"))


def test_ac5_a_copy_looser_on_land_names_the_land_with_the_engines_range():
    _land_looser()
    before = invalid_count()
    paragraphs, _ = post("en", {**VALID, "length": "7.5", "width": "4.5"})
    assert paragraphs == [heading("en"), line("fr009_land_metres", "en", longer="8", shorter="4")]
    assert invalid_count() == before + 1
    assert disagree_count() == 1 and disagreement_alerts() == 1
    assert plan_rows() == 0 and standin.count() == 0
    post("sw", {**VALID, "length": "7.5", "width": "4.5"})  # a second day-mate: counted, not alerted again
    assert disagree_count() == 2 and disagreement_alerts() == 1


def test_ac5_a_copy_with_a_wider_length_range_names_the_length_with_the_recomputed_range():
    use_copy(("length,metres,3,30", "length,metres,2,30"))
    paragraphs, _ = post("en", {**VALID, "length": "2.5"})
    assert paragraphs == [heading("en"), line("fr009_length_metres", "en", low="3", high="30")]
    assert disagree_count() == 1 and disagreement_alerts() == 1


def test_ac5_a_wider_width_range_in_feet_names_only_the_width():
    use_copy(("width,metres,2,12", "width,metres,1.5,12"))
    paragraphs, _ = post("en", {**VALID, "unit": "feet", "length": "40", "width": "5.5"})
    assert paragraphs == [heading("en"), line("fr009_width_feet", "en", low="6.6", high="39.3")]
    assert disagree_count() == 1


def test_ac5_when_neither_the_copy_nor_the_recomputation_is_accepted_the_no_range_line_names_the_answer(
        monkeypatch):
    use_copy(("length,metres,3,30", "length,metres,2,30"))
    broken = driftcheck.recompute()
    broken.length = (Decimal("2"), Decimal("30"))
    monkeypatch.setattr(driftcheck, "recompute", lambda: broken)
    paragraphs, _ = post("sw", {**VALID, "length": "2.5"})
    assert paragraphs == [heading("sw"), wording.refusal_text("fr009_length_no_range", "sw")]
    assert disagree_count() == 1 and disagreement_alerts() == 1
    assert invalid_count() == 1 and plan_rows() == 0


def test_ac5_a_stricter_copy_lets_the_engine_plan_and_counts_a_disagreement():
    use_copy(("width,metres,2,12", "width,metres,6,12"))
    paragraphs, _ = post("en", {**VALID, "length": "10", "width": "5"})
    assert paragraphs[0] != heading("en")
    assert plan_rows() == 1 and standin.count() == 1
    assert disagree_count() == 1 and disagreement_alerts() == 1
    assert invalid_count() == 0


def test_ac5_a_copy_stricter_on_layers_and_looser_on_width_names_only_the_width():
    use_copy(("layers,whole_birds,20,5000", "layers,whole_birds,30,5000"),
             ("width,metres,2,12", "width,metres,1.5,12"))
    paragraphs, _ = post("en", {**VALID, "layers": "25", "width": "1.7", "length": "10"})
    assert paragraphs == [heading("en"), line("fr009_width_metres", "en", low="2", high="12")]
    assert disagree_count() == 1 and disagreement_alerts() == 1


def test_ac5_an_off_list_budget_is_refused_even_when_copy_and_engine_would_plan():
    change_table("house_ranges", "lowest_budget_band,band,1,", "lowest_budget_band,band,0,")
    use_copy()
    paragraphs, _ = post("en", {**VALID, "budget_band": "under_200k"})
    assert paragraphs == [heading("en"), line("fr009_budget_choice", "en")]
    assert plan_rows() == 0 and standin.count() == 0
    assert invalid_count() == 1 and disagree_count() == 1 and disagreement_alerts() == 1


def test_ac5_a_table_gap_in_the_single_run_gives_the_neutral_message_and_counts_nothing():
    rows = tables.load_table("budget_birds").rows
    assert rows
    change_table("budget_birds", "k200k_to_500k,400\n", "")
    paragraphs, _ = post("en", VALID)
    assert paragraphs == [wording.text("message_not_planned", "en")]
    assert plan_rows() == 0 and standin.count() == 0
    assert invalid_count() == 0 and disagree_count() == 0 and disagreement_alerts() == 0


def test_ac5_a_table_gap_in_the_land_ask_gives_the_neutral_message_and_counts_nothing():
    change_table("placement", "flat_dry,manure_shed,far,top\n", "")
    paragraphs, _ = post("en", {**VALID, "layers": "10"})  # the ranges refuse: the land ask runs
    assert paragraphs == [wording.text("message_not_planned", "en")]
    assert plan_rows() == 0 and standin.count() == 0
    assert invalid_count() == 0 and disagree_count() == 0


@pytest.mark.parametrize("change,token", [
    ({}, False), ({"unit": "cubits"}, True), ({"county": "Atlantis"}, True),
    ({"ground": "swamp"}, True), ({"power": "diesel"}, True)])
def test_ac5_a_form_that_could_not_be_read_counts_one_invalid_input_and_records_no_plan(change, token):
    paragraphs, _ = post("en", {**VALID, **change}, token=token)
    assert paragraphs == [wording.refusal_text("fr009_form_unreadable", "en")]
    assert invalid_count() == 1 and disagree_count() == 0
    assert plan_rows() == 0 and standin.count() == 0


def test_ac5_the_alert_goes_to_komys_made_up_channels_once_per_eat_day():
    from django.core import mail

    _land_looser()
    post("en", {**VALID, "length": "7.5", "width": "4.5"})
    post("en", {**VALID, "length": "7.5", "width": "4.5"})
    assert disagreement_alerts() == 1
    assert [m.subject for m in mail.outbox if "refusal disagreement" in m.subject] == [
        "[platform alert] refusal disagreement"]
    alert = Alert.objects.get(kind="refusal disagreement")
    assert alert.dedupe_key == f"refusal disagreement:{clock.today_eat().isoformat()}"
    clock.advance(days=1)
    post("en", {**VALID, "length": "7.5", "width": "4.5"})
    assert disagreement_alerts() == 2
    assert limitsgate.ALERT_WINDOW_HOURS == 24
