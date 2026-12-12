"""TASK-019 (T-038) AC2, VER-009: FR-009 v026. A submit whose answers are
missing or cannot be used gets the approved heading line and exactly one
approved line per such answer, in fixed order, with no number the farmer
typed repeated, no plan row, no request to the AI stand-in and one
invalid-input count. Length, width and budget are never refused for their
size. Synthetic data only (CON-004).
"""
import html
import re

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import standin, wording
from apps.planner.models import InvalidInputCount, Plan
from tests.planner_plan_fixtures import BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")

HEADING_EN = "Some answers are missing or cannot be read, so the planner makes no plan:"
# The lines requirements v026 FR-009 proposes, word for word.
LAYERS_EN = "Layers: type a whole number from 20 to 5,000."
LENGTH_EN = "Length: type a number greater than 0."


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _invalid_count():
    row = InvalidInputCount.objects.filter(day=clock.today_eat()).first()
    return row.count if row else 0


def _rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def _paragraphs(page):
    main = re.search(r"<main>(.*?)</main>", page, re.S).group(1)
    return [html.unescape(text) for text in re.findall(r"<p>(.*?)</p>", main, re.S)]


def _submit(lang, **changes):
    values = {**BASE, **changes}
    return Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token(lang)})


def _name(code, lang):
    return wording.refusal_text("fr009_name_" + code, lang)


def _line(code, lang, unreadable=False):
    """The approved line of one failing answer, composed from the list;
    `unreadable` for a number that cannot be read or is above the storage
    bound (ADR-016 (2))."""
    if unreadable:
        return wording.refusal_text("fr009_unreadable", lang).format(name=_name(code, lang))
    if code in ("length", "width", "budget"):
        return wording.refusal_text("fr009_number", lang).format(name=_name(code, lang))
    if code == "bird_types":
        return wording.refusal_text("fr009_types", lang)
    if code in ("layers", "broilers", "kienyeji"):
        return wording.refusal_text("fr009_count", lang).format(
            name=_name(code, lang), low="20", high="5,000")
    if code == "budget_band":
        return wording.refusal_text("fr009_budget_band", lang)
    return wording.refusal_text("fr009_choice", lang).format(name=_name(code, lang))


KIENYEJI = {"type_kienyeji": "on", "kienyeji": "10", "flock_start_kienyeji": "day_old_chicks"}

# FR-009's fixtures (1) to (13): (changes to the base answers, the answers
# named, in the fixed order).
FIXTURES = {
    "1_length_empty": ({"length": ""}, ["length"]),
    "2_width_not_a_number": ({"width": "wide"}, ["width!"]),
    "3_budget_zero": ({"budget": "0"}, ["budget"]),
    "4_budget_negative": ({"budget": "-5"}, ["budget"]),
    "5_no_bird_type": ({"type_layers": "", "layers": ""}, ["bird_types"]),
    "6_layers_chosen_number_empty": ({"layers": ""}, ["layers"]),
    "7_broilers_not_whole": ({"type_broilers": "on", "broilers": "12.5"}, ["broilers"]),
    "8_kienyeji_zero": ({**KIENYEJI, "kienyeji": "0"}, ["kienyeji"]),
    "9_budget_band_from_an_old_form": ({"budget_band": "k200k_to_500k"}, ["budget_band"]),
    "10_width_empty_and_layers_not_whole": ({"width": "", "layers": "150.5"}, ["width", "layers"]),
    "11_layers_19": ({"layers": "19"}, ["layers"]),
    "12_broilers_5001": ({"type_broilers": "on", "broilers": "5001"}, ["broilers"]),
    "13_kienyeji_10_and_broilers_6000": (
        {**KIENYEJI, "type_broilers": "on", "broilers": "6000"}, ["broilers", "kienyeji"]),
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_each_fixture_gets_the_heading_and_one_line_per_failing_answer(lang, name):
    changes, answers = FIXTURES[name]
    before = _invalid_count()
    response = _submit(lang, **changes)
    assert response.status_code == 200
    page = response.content.decode()
    expected = [wording.refusal_text("fr009_heading", lang)] + [
        _line(a.rstrip("!"), lang, a.endswith("!")) for a in answers]
    assert _paragraphs(page) == expected, (lang, name)
    # no result, no plan row, no request to the AI, one invalid-input count
    assert wording.text("plan_title", lang) not in page
    assert _rows() == 0
    assert standin.count() == 0 and standin.requests() == []
    assert _invalid_count() == before + 1


def test_the_english_lines_are_the_requirements_proposed_wording():
    assert wording.refusal_text("fr009_heading", "en") == HEADING_EN
    assert _line("layers", "en") == LAYERS_EN
    assert _line("length", "en") == LENGTH_EN
    page = _submit("en", layers="19", length="").content.decode()
    assert _paragraphs(page) == [HEADING_EN, LENGTH_EN, LAYERS_EN]


@pytest.mark.parametrize("lang", LANGS)
def test_the_old_form_in_full_names_each_answer_once_in_the_fixed_order(lang):
    """A whole answer set of the old form (budget band, layers only) names
    the missing budget, the band as a choice not on the list and the
    missing bird type; the kept cookie-free test posts this shape."""
    old = {"length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
           "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
           "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
           "ground": "flat_dry", "experience": "first_time"}
    response = Client().post(f"/planner/{lang}/submit/", {**old, "form_token": _token(lang)})
    assert _paragraphs(response.content.decode()) == [
        wording.refusal_text("fr009_heading", lang),
        _line("budget", lang), _line("budget_band", lang), _line("bird_types", lang)]
    assert _rows() == 0 and standin.count() == 0


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("field,answer", [
    ("unit", "unit"), ("county", "county"), ("water_source", "water_source"),
    ("power", "power"), ("flock_start_layers", "flock_start_layers"),
    ("warmth", "warmth"), ("ground", "ground"), ("experience", "experience")])
@pytest.mark.parametrize("bad", ["", "not_a_choice"])
def test_a_fixed_choice_that_is_missing_or_not_listed_is_named(lang, field, answer, bad):
    response = _submit(lang, **{field: bad})
    assert _paragraphs(response.content.decode()) == [
        wording.refusal_text("fr009_heading", lang), _line(answer, lang)]
    assert _rows() == 0 and standin.count() == 0


def test_a_flock_start_is_asked_only_for_the_layer_or_kienyeji_type_chosen():
    # broilers only: no flock start posted, none needed
    changes = {"type_layers": "", "layers": "", "flock_start_layers": "",
               "type_broilers": "on", "broilers": "100"}
    assert wording.text("plan_title", "en") in _submit("en", **changes).content.decode()
    # kienyeji chosen with no start: named
    page = _submit("en", type_kienyeji="on", kienyeji="100").content.decode()
    assert _paragraphs(page) == [HEADING_EN, _line("flock_start_kienyeji", "en")]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("birds,named", [("19", True), ("5001", True), ("20", False), ("5000", False)])
def test_bird_numbers_19_and_5001_are_named_with_the_range_20_and_5000_are_accepted(
        lang, kind, birds, named):
    changes = {"length": "5000", "width": "5000", "budget": "50000000",
               "type_layers": "", "layers": "", "flock_start_layers": "",
               "type_" + kind: "on", kind: birds}
    if kind != "broilers":
        changes["flock_start_" + kind] = "day_old_chicks"
    page = _submit(lang, **changes).content.decode()
    if named:
        assert _paragraphs(page) == [wording.refusal_text("fr009_heading", lang), _line(kind, lang)]
        assert "20" in _line(kind, lang) and "5,000" in _line(kind, lang)
        assert _rows() == 0 and standin.count() == 0
    else:
        assert wording.text("plan_title", lang) in page and _rows() == 1


@pytest.mark.parametrize("lang", LANGS)
def test_the_kept_logs_test_number_9999999_is_named_with_20_to_5000(lang):
    page = _submit(lang, layers="9999999").content.decode()
    assert _paragraphs(page) == [wording.refusal_text("fr009_heading", lang), _line("layers", lang)]
    assert "9999999" not in page and _rows() == 0 and standin.count() == 0


@pytest.mark.parametrize("lang", LANGS)
def test_no_number_the_farmer_typed_is_repeated_in_a_refusal(lang):
    """Numbers chosen so that no fixed line can contain them."""
    typed = {"length": "7.31", "width": "-4321", "budget": "91827364.5", "layers": "88.25",
             "type_broilers": "on", "broilers": "70707"}
    page = _submit(lang, **typed).content.decode()
    main = re.search(r"<main>(.*?)</main>", page, re.S).group(1)
    for value in typed.values():
        assert value not in main, value
    # length 7.31 and budget 91827364.5 are plain numbers above zero, so
    # they are not named; width, layers and broilers are
    assert _paragraphs(page) == [
        wording.refusal_text("fr009_heading", lang),
        _line("width", lang), _line("layers", lang), _line("broilers", lang)]


# --------------------------- no length, width or budget is refused for size

SWEEP = ["0.000001", "0.001", "0.5", "3", "12.5", "40", "5000", "1000000",
         "999999999999", "1000000000000"]


@pytest.mark.parametrize("value", SWEEP)
def test_the_sweep_refuses_no_value_above_zero_for_its_size(value):
    from apps.planner import validate

    for field in ("length", "width", "budget"):
        answers, failing = validate.read({**BASE, field: value}, 20, 5000)
        assert failing == [], (field, value)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("field", ["length", "width", "budget"])
@pytest.mark.parametrize("value", ["0.000001", "0.001", "12.5", "1000000", "1000000000000"])
def test_the_sweep_gives_a_result_through_the_form(lang, field, value):
    response = _submit(lang, **{field: value})
    page = response.content.decode()
    assert wording.text("plan_title", lang) in page, (field, value)
    assert wording.refusal_text("fr009_heading", lang) not in page


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("field", ["length", "width", "budget"])
def test_a_number_above_the_storage_bound_is_named_as_unreadable(lang, field):
    page = _submit(lang, **{field: "1000000000001"}).content.decode()
    assert _paragraphs(page) == [
        wording.refusal_text("fr009_heading", lang), _line(field, lang, unreadable=True)]
    assert "greater than 0" not in page and "kubwa kuliko 0" not in page
    assert _rows() == 0 and standin.count() == 0


def test_the_unreadable_line_is_true_advice_and_the_low_line_is_kept_for_zero_and_below():
    for value in ("", "0", "-5"):
        page = _submit("en", length=value).content.decode()
        assert _paragraphs(page)[1] == LENGTH_EN, value
    for value in ("wide", "1,000", "1e3", "1000000000001"):
        page = _submit("en", length=value).content.decode()
        line = _paragraphs(page)[1]
        assert line == _line("length", "en", unreadable=True), value
        assert "greater than 0" not in line and "cannot be read as a number" in line


@pytest.mark.parametrize("value", ["1e3", "1,000", "+5", "5.", "0x10", "NaN", "Infinity", " ", "٣"])
def test_a_number_that_is_not_plainly_typed_is_not_read(value):
    from apps.planner import validate

    _, failing = validate.read({**BASE, "length": value}, 20, 5000)
    assert failing == ["length"], value


def test_a_refusal_stores_only_the_one_count():
    """Nothing is stored for a refusal except the day's invalid-input count
    (ADR-016 (4)): no plan row, no outcome count, no stand-in request."""
    from apps.planner import limits

    before = limits.totals()
    _submit("en", layers="19")
    assert limits.totals() == before
    assert _rows() == 0 and standin.count() == 0
