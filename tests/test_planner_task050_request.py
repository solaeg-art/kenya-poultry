"""TASK-050 (I-002 SLICE-012): the picture request holds only the allowed fields.

AC1 the recorded requests hold only ADR-022 (2)'s fields and the fixed instructions
(VER-036); AC2 plans that differ only in other answers send byte-identical requests
(VER-216 (5)); AC3 the fixed instructions and part names are TASK-047's recorded ones
byte for byte (S15). The recorded sha256 values and request bodies are copies kept in
tests/data_task050/, each naming its source. Made-up plans, the stand-in only.
"""
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from apps.core import clock
from apps.planner import fields, picture_client, picture_standin, step1, step2, validate, wording
from apps.planner import picture_request as pr

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

DATA = Path(__file__).resolve().parent / "data_task050"
SHA = json.loads((DATA / "recorded_sha256.json").read_text(encoding="utf-8"))
RECORDED = json.loads((DATA / "recorded_requests.json").read_text(encoding="utf-8"))["requests"]
TYPES = ("layers", "broilers", "kienyeji")
LANGS = ("en", "sw")

# TASK-047's made-up fixtures: county and (type, houses, birds) as sent.
FIXTURES = {
    "layers-only": ("Nakuru", [("layers", 1, 1200)]),
    "broilers-only": ("Kiambu", [("broilers", 1, 2000)]),
    "kienyeji-only": ("Machakos", [("kienyeji", 1, 800)]),
    "mix": ("Kisumu", [("layers", 1, 1200), ("broilers", 1, 2000), ("kienyeji", 1, 800)]),
    "large-flock": ("Uasin Gishu", [("layers", 2, 4800)]),
}

ANSWERS = {"unit": "metres", "length": "200", "width": "150", "budget": "99000000",
           "county": "Nakuru", "water_source": "borehole", "power": "mains",
           "flock_start": "day_old_chicks", "warmth": "warm", "ground": "flat_dry",
           "experience": "first_time"}
OTHER = {"length": "310", "width": "270", "budget": "73910000", "water_source": "none",
         "power": "none", "flock_start": "ready_to_lay", "warmth": "cool_highland",
         "ground": "sloping", "experience": "kept_layers"}
PIPED = {"water_source": "piped"}
MIXES = [{"layers": 300}, {"broilers": 500}, {"kienyeji": 200},
         {"layers": 300, "broilers": 500, "kienyeji": 200}]


@pytest.fixture(autouse=True)
def fresh_standin():
    picture_standin.reset()
    yield
    picture_standin.reset()


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def answered(birds, **changes):
    """(posted values, read answers) of one made-up form."""
    values = {**ANSWERS, **changes}
    start = values.pop("flock_start")
    for kind, n in birds.items():
        values[fields.type_flag(kind)] = "on"
        values[kind] = str(n)
        if kind in fields.START_TYPES:
            values[fields.start_name(kind)] = start
    answers, failing = validate.read(values, *step1.bird_range(step1.TableSet()))
    assert not failing, failing
    return values, answers


def plan_of(birds, *, as_asked=True, **changes):
    """A made-up stored step 1 plan; unless told otherwise, laid out for the
    birds asked."""
    values, answers = answered(birds, **changes)
    outputs = step1.build(answers, today=clock.today_eat())
    assert not as_asked or outputs["birds"] == birds, outputs["birds"]
    return SimpleNamespace(inputs=step1.allowed_inputs(values, answers), outputs=outputs)


def sent(plan, lang):
    """The bodies the stand-in records for one plan."""
    picture_standin.reset()
    for request in pr.for_plan(plan, lang):
        assert picture_client.send(request).outcome == picture_client.SUCCESS
    return picture_standin.requests()


# ------------------------------------------------------------------- AC1


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("birds", MIXES + [{"layers": 4800}, {"layers": 300, "kienyeji": 200}])
def test_ac1_a_request_holds_only_the_fixed_fields_and_instructions(birds, lang):
    plan = plan_of(birds, county="Kisumu")
    requests = sent(plan, lang)
    assert len(requests) == 3
    fixed = set(pr.HEADS.values()) | set(pr.RULES) | {pr.places_line(lang), "The farm is in Kisumu County, Kenya."}
    for body in requests:
        assert set(body) == set(pr.REQUEST_FIELDS)
        assert {k: v for k, v in body.items() if k != "prompt"} == {
            "model": "gpt-image-2.6-flare", "n": 1, "size": "1536x1024", "quality": "medium",
            "complexity": "medium", "output_format": "jpeg", "output_compression": 40}
        # every line is a fixed instruction, or a type's line with only its houses and birds
        for line in body["prompt"].split("\n"):
            if line in fixed:
                continue
            allowed = []
            for kind, n in birds.items():
                houses = pr.houses_for(kind, n, step1.TableSet())
                allowed.append(pr.farm_type_line(kind, houses, n, lang))
                allowed.append(f"Bird type: {kind}, {n} birds. " + pr.house_type_block(kind, lang))
            assert line in allowed, line


def test_ac1_the_fr024_example_sends_nakuru_and_nothing_else_of_the_plan():
    # KES 150,000 cuts the plan: the request holds the birds laid out for, not those asked
    plan = plan_of({"layers": 4321}, as_asked=False, budget="150000")
    laid_out = plan.outputs["birds"]["layers"]
    assert laid_out < 4321
    for lang in LANGS:
        requests = sent(plan, lang)
        text = json.dumps(requests)
        assert "Nakuru" in text and f"with {laid_out} birds" in text
        for never in ("150000", "150,000", "4321", "borehole", "first_time", "first time", "mains",
                      "warm", "flat_dry", "day_old", "day-old", "KES", '"user"', "safety_identifier",
                      "http", "@"):
            assert never not in text, never


def test_ac1_a_step_2_plan_sends_the_same_requests_as_its_step_1_plan():
    values, answers = answered({"layers": 300, "broilers": 500})
    first = step1.build(answers, today=clock.today_eat())
    second = step2.build(step1.allowed_inputs(values, answers), today=clock.today_eat())
    assert "base" in second
    for lang in LANGS:
        assert (pr.for_plan(SimpleNamespace(outputs=second), lang)
                == pr.for_plan(SimpleNamespace(outputs=first), lang))


@pytest.mark.parametrize("birds, county, lang", [
    ({"layers": 300}, "Nakuru, plot 7", "en"),
    ({"layers": 300}, "Nakuru", "fr"),
    ({"layers": "300"}, "Nakuru", "en"),
    ({"ducks": 300}, "Nakuru", "en"),
    ({"layers": 0}, "Nakuru", "en"),
])
def test_ac1_the_builder_refuses_anything_outside_the_fixed_lists(birds, county, lang):
    with pytest.raises(ValueError):
        pr.build(birds, county, lang)


def test_ac1_the_connector_refuses_a_request_with_another_field():
    request = pr.build({"layers": 300}, "Nakuru", "en")[0]
    with pytest.raises(ValueError):
        picture_client.send({**request, "user": "made-up"})
    assert picture_standin.requests() == []


# ------------------------------------------------------------------- AC2


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("birds", MIXES + [{"layers": 330}])
def test_ac2_plans_that_differ_only_in_other_answers_send_the_same_bytes(birds, lang):
    plain = sent(plan_of(birds), lang)
    for changes in (OTHER, PIPED, {"water_source": "none"}, {"flock_start": "not_sure"}):
        other = sent(plan_of(birds, **changes), lang)
        assert json.dumps(other).encode() == json.dumps(plain).encode(), changes


def test_ac2_the_house_count_is_the_day_old_one_whatever_the_flock_start():
    # with the made-up tables, 330 layers: 1 house ready to lay, 2 as day-old chicks
    plan = plan_of({"layers": 330}, flock_start="ready_to_lay")
    assert len(plan.outputs["birds"]) == 1
    assert "Layers type: 2 houses with 330 birds." in pr.for_plan(plan, "en")[0]["prompt"]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("birds", MIXES)
def test_ac2_no_part_follows_from_an_answer_and_each_type_names_its_equipment(birds, lang):
    requests = pr.build(birds, "Nakuru", lang)
    text = " ".join(r["prompt"] for r in requests).lower()
    for never in ("tank", "tanki", "lamp", "taa", "light", "solar", "battery", "power",
                  "brooder", "heater", "warm", "joto"):
        assert not re.search(rf"\b{never}\b", text), never
    for kind in birds:
        line = next(x for x in requests[0]["prompt"].split("\n") if x.startswith(kind.capitalize()))
        for part in ("feeders", "drinkers", kind):
            assert f'"{wording.text("picture.part." + part, lang)}"' in line, (kind, part)


def test_ac2_the_three_subjects():
    one = [r["prompt"] for r in pr.build({"broilers": 500}, "Nakuru", "en")]
    assert [p.split("\n")[0] for p in one] == [pr.HEADS["s1"], pr.HEADS["s2"], pr.HEADS["s3"]]
    three = [r["prompt"] for r in pr.build({"kienyeji": 200, "layers": 300, "broilers": 500}, "Nakuru", "en")]
    assert [p.split("\n")[0] for p in three] == [pr.HEADS["s1"], pr.HEADS["s2"], pr.HEADS["s2"]]
    assert "Bird type: layers, 300 birds." in three[1] and "Bird type: broilers, 500 birds." in three[2]
    two = [r["prompt"] for r in pr.build({"broilers": 500, "kienyeji": 200}, "Nakuru", "en")]
    assert "Bird type: broilers" in two[1] and "Bird type: kienyeji" in two[2]


# ------------------------------------------------------------------- AC3


def built_blocks():
    """Every fixed text the builder uses, named as instructions.md names it."""
    blocks = {"s1.head": pr.HEADS["s1"], "s2.head": pr.HEADS["s2"], "s3.head": pr.HEADS["s3"],
              "county": pr.COUNTY}
    blocks.update(zip(("rule.frame", "rule.numbers", "rule.labels", "rule.new"), pr.RULES))
    for lang in LANGS:
        blocks[f"s1.places.{lang}"] = pr.places_line(lang)
        for kind in TYPES:
            blocks[f"s1.type.{kind}.{lang}"] = pr.FARM_TYPE.format(
                title=kind.capitalize(), houses="{houses} houses", birds="{birds}",
                labels=pr.labels(pr.farm_parts(kind), lang))
            blocks[f"s2s3.type.{kind}.{lang}"] = pr.house_type_block(kind, lang)
    return blocks


def test_ac3_every_fixed_text_has_the_recorded_sha256():
    built = built_blocks()
    assert set(built) == set(SHA["blocks"]) and len(built) == 22
    assert {k: sha(v) for k, v in built.items()} == SHA["blocks"]


def test_ac3_every_sent_form_has_the_recorded_sha256():
    built = {f"s1.type.{kind}.{lang}.{houses}": sha(pr.farm_type_line(kind, houses, "<birds>", lang))
             for lang in LANGS for kind in TYPES for houses in (1, 2)}
    assert built == SHA["sent_forms"]


@pytest.mark.parametrize("key", sorted(RECORDED))
def test_ac3_every_recorded_request_is_built_byte_for_byte(key):
    fixture, lang, subject, *kind = key.split(":")
    county, types = FIXTURES[fixture]
    if subject == "s1":
        body = pr._request(pr.farm_prompt(types, county, lang))
    else:
        birds = next(n for k, _, n in types if k == kind[0])
        body = pr._request(pr.house_prompt(subject, kind[0], birds, county, lang))
    assert json.dumps(body).encode() == json.dumps(RECORDED[key]).encode()


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_elements_are_in_every_type_and_subject(lang):
    mixes = [{kind: 500} for kind in TYPES] + [dict.fromkeys(TYPES, 500)]
    for birds in mixes:
        for request in pr.build(birds, "Nakuru", lang):
            prompt = request["prompt"]
            for element in (
                    "No numbers, no measurements, labels are part names only",
                    "timber frame only at the corners, the door, the eave and the ridge",
                    "no row of evenly spaced posts or rafters", "photo-like", "wooden frame",
                    "iron-sheet roof", "mesh walls", "block dwarf wall", "feeders", "drinkers",
                    "the floor is not crowded", "Write each label exactly as quoted", "no other text",
                    "copy nothing from any picture, logo or reference"):
                assert element in prompt, element
            assert "Birds are" in prompt
