"""TASK-006 (T-017): the preliminary plan page (AC1 to AC5), the
migration completeness check (finding 1) and the GET-on-submit rule
(finding 3). Synthetic data only (CON-004). The fixtures are in
tests/planner_plan_fixtures.py; the loader, wording and engine unit
tests are in tests/test_planner_rules.py.

Every expected number below is recomputed here from the raw CSV files
with this file's own arithmetic, then compared with the page, so a page
number that comes from anywhere but the tables fails.
"""
import csv
import re
from decimal import Decimal, ROUND_DOWN
from html import unescape
from pathlib import Path

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import engine, plans, tables, wording
from apps.planner.models import Plan
from apps.planner.engine import ELEMENTS
from tests.planner_plan_fixtures import AC1_FIXTURES, AC2_FIXTURES, AC3_FIXTURES, BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("sw", "en")


@pytest.fixture(autouse=True)
def clean_standin():
    from apps.planner import standin

    standin.reset()
    yield
    standin.reset()


@pytest.fixture(autouse=True)
def clean_plans():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


@pytest.fixture(autouse=True)
def clean_overrides():
    yield
    tables.set_override("budget_birds", None)


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    """These tests run with the planner switch on (Q-103 A)."""
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    yield


def _fresh_token(lang="sw"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    found = re.search(r'name="form_token" value="([0-9a-f]{64})"', page)
    assert found, page
    return found.group(1)


def _post(client, lang, values, token):
    return client.post(f"/planner/{lang}/submit/", {**values, "form_token": token})


def _plain(page_html):
    text = re.sub(r"<style.*?</style>", " ", page_html, flags=re.S)
    text = unescape(re.sub(r"<[^>]*>", " ", text))
    return re.sub(r"\s+", " ", text)


def _plan_row():
    """The test's one plan row (each test here creates exactly one)."""
    with policy.system_scope("planner test: reading a plan row"):
        return Plan.objects.get()


# ------------------------------------- expected numbers, from the raw CSVs

_RULES = Path(tables.RULES_DIR)

# Table name -> file stem, for reading the raw CSV files directly.
_FILE_STEM = {
    "bird_density": "density",
    "budget_birds": "budget_birds",
    "feed_water": "feed_water",
    "house": "house",
    "water_storage": "water_storage",
    "sketch_sizes": "sketch_sizes",
    "placement": "placement",
    "ventilation": "ventilation",
    "steps": "steps",
    "brooding": "brooding",
    "warmth_method": "warmth_method",
}


def _raw(name):
    path = _RULES / f"{_FILE_STEM[name]}.csv"
    lines = [
        line for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    rows = list(csv.reader(lines))
    return [dict(zip(rows[2], row)) for row in rows[3:]]


def _expected(values):
    """The rule outputs recomputed from the raw CSV files, independent of
    the loader and the engine."""
    density = Decimal(_raw("bird_density")[0]["birds_per_m2"])
    # the same conversion factor the engine's _in_metres uses
    factor = engine.METRES_PER_FOOT if values["unit"] == "feet" else Decimal(1)
    length = Decimal(values["length"]) * factor
    width = Decimal(values["width"]) * factor
    land_capacity = int((length * width * density).to_integral_value(rounding=ROUND_DOWN))
    budget = {row["band"]: int(row["largest_flock"]) for row in _raw("budget_birds")}
    budget_capacity = budget[values["budget_band"]]
    feed_water = {row["flock_start"]: row for row in _raw("feed_water")}[values["flock_start"]]
    feed_g = Decimal(feed_water["feed_g_per_bird_day"])
    water_l_bird = Decimal(feed_water["water_l_per_bird_day"])
    # the land is the farmer's length and width; the house is sized by
    # the rules (the house table) and the birds are capped by what fits:
    # the house at its rule width along the land's long side, with the
    # beside-row places after it and the far-row places on the far strip,
    # exactly as the engine does
    house_rule = {row["kind"]: row["value"] for row in _raw("house")}
    space_per_bird = Decimal(house_rule["space_per_bird"])
    house_width_rule = Decimal(house_rule["house_width"])
    sizes = {row["element"]: row for row in _raw("sketch_sizes")}
    placement = {row["element"]: row for row in _raw("placement")
                 if row["ground"] == values["ground"]}
    sketch = [
        {"element": element, "side": placement[element]["side"],
         "row": placement[element]["row"],
         "length": Decimal(sizes[element]["length_m"]),
         "width": Decimal(sizes[element]["width_m"])}
        for element in ELEMENTS
    ]
    beside_length = sum(item["length"] for item in sketch if item["row"] == "bottom")
    far_depth = max(item["width"] for item in sketch if item["row"] == "top")
    long_side = length if length >= width else width
    short_side = width if length >= width else length
    house_length_max = long_side - beside_length
    house_width_max = min(house_width_rule, short_side - far_depth)
    fit_capacity = int((house_length_max * house_width_max / space_per_bird)
                       .to_integral_value(rounding=ROUND_DOWN))
    target = int(values["layers"])
    birds = min(target, land_capacity, budget_capacity, fit_capacity)
    limit = None
    if birds < target:
        limit = ("land" if min(land_capacity, fit_capacity) <= budget_capacity
                 else "budget")
    house_area = Decimal(birds) * space_per_bird
    if house_area / house_length_max <= house_width_max:
        # the birds' rule space fits along the room's full length
        house_length, house_width = house_length_max, house_area / house_length_max
    else:
        house_width, house_length = house_width_max, house_area / house_width_max
    house_width = house_width.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    house_length = house_length.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    storage = None
    if values["water_source"] == "none":
        days = int({row["water_source"]: row["storage_days"] for row in _raw("water_storage")}["none"])
        storage = water_l_bird * birds * days
    brooding = {row["flock_start"]: row for row in _raw("brooding")}[values["flock_start"]]
    method = {row["power"]: row["method_key"] for row in _raw("warmth_method")}[values["power"]]
    vent = Decimal({row["warmth"]: row["opening_m"] for row in _raw("ventilation")}[values["warmth"]])
    steps = sorted(int(row["day"]) for row in _raw("steps")
                   if row["flock_start"] == values["flock_start"])
    return {
        "length": length, "width": width, "target": target,
        "birds": birds, "feed_kg": feed_g * birds / 1000,
        "water_l": water_l_bird * birds, "storage": storage,
        "house_length": house_length, "house_width": house_width,
        "limit": limit,
        "brooder": Decimal(brooding["brooder_m2"]),
        "warmth_weeks": int(brooding["warmth_weeks"]),
        "young_feed": int(brooding["young_feed_g"]),
        "method": method, "vent": vent, "sketch": sketch, "steps": steps,
    }


def _allowed_numbers(expected):
    allowed = {
        expected["length"], expected["width"], Decimal(expected["target"]),
        Decimal(expected["birds"]), expected["feed_kg"], expected["water_l"],
        expected["vent"], expected["brooder"], Decimal(expected["warmth_weeks"]),
        Decimal(expected["young_feed"]),
        expected["house_length"], expected["house_width"],
    }
    if expected["storage"] is not None:
        allowed.add(expected["storage"])
    for item in expected["sketch"]:
        allowed.update({item["length"], item["width"]})
    allowed.update(Decimal(day) for day in expected["steps"])
    return allowed


def _page_numbers(page_html):
    text = re.sub(r"<style.*?</style>|<svg.*?</svg>", " ", page_html, flags=re.S)
    text = unescape(re.sub(r"<[^>]*>", " ", text))
    # TASK-008: the private link's 64-character token is not a number
    # (the digit-audit note): long runs of letters and digits are ignored.
    text = re.sub(r"[0-9A-Za-z]{32,}", " ", text)
    return {Decimal(match) for match in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])", text)}


def _run_plan(client, lang, values):
    response = _post(client, lang, values, _fresh_token(lang))
    assert response.status_code == 200
    return response.content.decode()


# ------------------------------------------------------------- AC1

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", AC1_FIXTURES, ids=[case["name"] for case in AC1_FIXTURES])
def test_ac1_plan_page_shows_only_rule_numbers(client, lang, case):
    values = case["values"]
    expected = _expected(values)
    page = _run_plan(client, lang, values)
    text = _plain(page)

    # the deep-litter house, the warning, both notes, and no cage
    assert wording.text("plan_house_heading", lang) in text, case["name"]
    assert wording.text("warning", lang) in text, (lang, case["name"])
    assert wording.text("structure_note", lang) in text, (lang, case["name"])
    assert wording.text("county_note", lang) in text, (lang, case["name"])
    lowered = text.lower()
    assert "cage" not in lowered and "kafasi" not in lowered, case["name"]

    # the land line says the land, the house line says the rule-sized house
    assert wording.text("land_line", lang).format(
        land_length=plans.fmt(expected["length"]),
        land_width=plans.fmt(expected["width"]),
    ) in text, case["name"]
    assert wording.text("standin_house", lang).format(
        house_length=plans.fmt(expected["house_length"]),
        house_width=plans.fmt(expected["house_width"]),
        birds=str(expected["birds"]),
    ) in text, case["name"]

    # the sketch places the four elements with their sizes
    for item in expected["sketch"]:
        assert wording.text("element_" + item["element"], lang) in text, \
            (lang, item["element"])
        assert plans.fmt(item["length"]) in text and plans.fmt(item["width"]) in text, \
            item["element"]

    # feed and water amounts and a step outline
    assert plans.fmt(expected["feed_kg"]) in text, (lang, case["name"])
    assert plans.fmt(expected["water_l"]) in text, (lang, case["name"])
    for day in expected["steps"]:
        assert Decimal(day) in _page_numbers(page), day

    # every number on the page is a rule output, a step number or the
    # farmer's own answer
    extra = _page_numbers(page) - _allowed_numbers(expected)
    assert not extra, (lang, case["name"], extra)

    # the stand-in's filled text carries the rule-sized house and the
    # feed/water
    plan = _plan_row()
    assert plan.state == plan.STATE_PRELIMINARY
    assert plan.attempt == 1 and plan.attempt_started_at is not None
    assert wording.text("standin_house", lang).format(
        house_length=plans.fmt(expected["house_length"]),
        house_width=plans.fmt(expected["house_width"]),
        birds=str(expected["birds"]),
    ) in plan.result
    assert wording.text("standin_feed_water", lang).format(
        feed_kg=plans.fmt(expected["feed_kg"]),
        water_l=plans.fmt(expected["water_l"]),
    ) in plan.result

    # the stored result records the version and fingerprint of every
    # table used
    stored = {row["table"]: row for row in plan.tables_used}
    expected_names = {name for name in tables.names() if name != "water_storage"}
    assert set(stored) == expected_names, (lang, case["name"], sorted(stored))
    for name, row in stored.items():
        table = tables.load_table(name)
        assert row["version"] == table.version and row["fingerprint"] == table.fingerprint, name
        assert row["checked"] == table.checked, name


# ------------------------------------------------------------- AC2

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", AC2_FIXTURES, ids=[case["name"] for case in AC2_FIXTURES])
def test_ac2_the_rule_answers_show(client, lang, case):
    values = case["values"]
    expected = _expected(values)
    page = _run_plan(client, lang, values)
    text = _plain(page)

    if expected["birds"] < expected["target"]:
        # too many layers: the most that fit, with the exact reason shown
        assert wording.text("message_too_many_layers", lang).format(
            target=str(expected["target"]), birds=str(expected["birds"]),
            reason=wording.text("reason_" + expected["limit"], lang),
        ) in text, (lang, case["name"])
        other_reason = "budget" if expected["limit"] == "land" else "land"
        assert wording.text("reason_" + other_reason, lang) not in text, case["name"]
    if expected["storage"] is not None:
        # water "none": the rules' storage amount and the water-first message
        assert wording.text("message_water_first", lang) in text, case["name"]
        assert wording.text("water_storage_line", lang).format(
            storage_l=plans.fmt(expected["storage"]),
        ) in text, (lang, case["name"])
    if values["power"] == "none":
        # power "none": nothing in the plan needs power, and it says so
        assert wording.text("message_no_power", lang).format(
            warmth_method=wording.text("choice_method_" + expected["method"], lang),
        ) in text, (lang, case["name"])
        assert wording.text("choice_method_deep_bedding", lang) in text, case["name"]
        assert wording.text("choice_method_lamp", lang) not in text, case["name"]
    else:
        assert wording.text("choice_method_deep_bedding", lang) not in text, case["name"]
        assert (wording.text("choice_method_lamp", lang) in text) == (
            expected["warmth_weeks"] > 0), case["name"]
    # every number on the page is still a rule output
    extra = _page_numbers(page) - _allowed_numbers(expected)
    assert not extra, (lang, case["name"], extra)


# ------------------------------------------------------------- AC3

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", AC3_FIXTURES, ids=[case["name"] for case in AC3_FIXTURES])
def test_ac3_every_extra_answer_changes_the_plan_only_through_the_rules(client, lang, case):
    values = case["values"]
    expected = _expected(values)
    page = _run_plan(client, lang, values)
    text = _plain(page)
    extra = _page_numbers(page) - _allowed_numbers(expected)
    assert not extra, (lang, case["name"], extra)
    # drainage-check note for sloping and wet ground
    if values["ground"] in ("sloping", "wet_after_rain"):
        assert wording.text("note_drainage_" + values["ground"], lang) in text, case["name"]
    else:
        for ground in ("sloping", "wet_after_rain"):
            assert wording.text("note_drainage_" + ground, lang) not in text, case["name"]
    # no foundation, no raised-floor design, no warmth method the rules
    # do not name
    lowered = text.lower()
    for marker in ("foundation", "raised", "msingi"):
        assert marker not in lowered, (lang, case["name"], marker)
    lamp = wording.text("choice_method_lamp", lang) in text
    deep = wording.text("choice_method_deep_bedding", lang) in text
    if expected["method"] == "deep_bedding":
        # power "none": the no-power way, named in the message
        assert deep and not lamp, case["name"]
    else:
        assert not deep, case["name"]
        # the lamp way shows with the brooding line only
        assert lamp == (expected["warmth_weeks"] > 0), case["name"]


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_changing_only_the_experience_answer_changes_no_number(client, lang):
    pages = [
        _run_plan(client, lang, {**BASE, "experience": experience})
        for experience in ("first_time", "few_home_chickens", "kept_layers")
    ]
    numbers = [_page_numbers(page) for page in pages]
    assert numbers[0] == numbers[1] == numbers[2]


# ------------------------------------------------------------- AC4

@pytest.mark.parametrize("lang", LANGS)
def test_ac4_every_plan_shows_the_county_note_and_no_siting_distance(client, lang):
    for case in AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES:
        page = _run_plan(client, lang, case["values"])
        text = _plain(page)
        assert wording.text("county_note", lang) in text, case["name"]
        lowered = text.lower()
        for marker in ("neighbour", "boundary", "metres from the", "jirani", "mpaka"):
            assert marker not in lowered, (lang, case["name"], marker)


# ------------------------------------------------------------- AC5

def test_ac5_an_unchecked_table_shows_its_label_a_checked_one_shows_none(client):
    page = _run_plan(client, "en", BASE)
    text = _plain(page)
    assert "approximate; check costs locally" in text
    assert wording.text("label_house_ranges", "en") in text

    raw = tables._paths()["budget_birds"].read_text(encoding="utf-8")
    tables.set_override("budget_birds", raw.replace("budget_birds,1,no", "budget_birds,1,yes"))
    try:
        page = _run_plan(client, "en", BASE)
        text = _plain(page)
        assert "approximate; check costs locally" not in text
        assert wording.text("label_house_ranges", "en") in text
    finally:
        tables.set_override("budget_birds", None)


# --------------------------------------------- the plan page's own weight

@pytest.mark.parametrize("lang", LANGS)
def test_the_plan_page_stays_light_and_loads_nothing_outside(client, lang):
    """NFR-001: each plan page is at or under 100 KB, loads no outside
    resource and carries the same-origin referrer policy, as the form
    pages do."""
    page = _run_plan(client, lang, BASE)
    assert len(page.encode("utf-8")) <= 100 * 1024, lang
    lowered = page.lower()
    for marker in ("<img", "<script", "<link", "src=", "http://", "https://"):
        assert marker not in lowered, (lang, marker)
    assert '<meta name="referrer" content="same-origin">' in page, lang


# ---------------------------------------- finding 3: a GET counts nothing

def test_a_get_on_the_submit_address_counts_nothing(client):
    from apps.core import clock
    from apps.planner.models import InvalidInputCount
    from apps.planner import standin

    def count():
        row = InvalidInputCount.objects.filter(day=clock.today_eat()).first()
        return row.count if row else 0

    for method in ("get", "put"):
        before = count()
        response = getattr(client, method)("/planner/sw/submit/")
        assert response.status_code == 200, method
        assert wording.text("message_post_only", "sw") in _plain(response.content.decode())
        with policy.system_scope("planner test: counting plan rows"):
            assert Plan.objects.count() == 0, method
        assert standin.count() == 0, method
        assert count() == before, method


# ------------------------ finding 1: the migrations match the model

def test_plan_migrations_build_exactly_the_plan_models_columns():
    """The plan model sits in the planner module's private registry, so
    makemigrations never sees it (T-016 review pass 2, finding 1). This
    check fails when the hand-written migrations and the model disagree
    about any column: name, type, null, default or unique."""
    from django.db import connections
    from django.db.migrations.loader import MigrationLoader

    loader = MigrationLoader(connections["planner"])
    state_model = loader.project_state().apps.get_model("planner", "plan")
    state_fields = {field.name: field for field in state_model._meta.fields}
    model_fields = {field.name: field for field in Plan._meta.fields}
    assert set(state_fields) == set(model_fields), (
        sorted(state_fields), sorted(model_fields))
    for name, real in model_fields.items():
        built = state_fields[name]
        assert type(built) is type(real), (name, type(built), type(real))
        assert built.null == real.null, name
        assert built.unique == real.unique, name
        assert built.default == real.default, (name, built.default, real.default)
