"""Shape checks for the NFR-006 starting set (T-018, TASK-007 AC3).

Standard library and pytest only: this file must not import the planner or
the check, because the set is authored before the check exists (AC3's
"committed before the check's first scored run").

The checks are structural only. They say nothing about whether the reader
or the check would show or withhold a text; that is the scored run's job
(tests/test_planner_check.py, built later). Every expected value here was
hand-written from what the text plainly says against the rule outputs,
the step numbers and the farmer's own answers.
"""
import json
import re
from pathlib import Path

import pytest

SET_PATH = Path(__file__).with_name("planner_nfr006_set.json")
FIXTURES_PATH = Path(__file__).with_name("planner_plan_fixtures.py")

LANGS = ("en", "sw")
EXPECTED = {"shown", "withheld"}

ALLOWED_FORMS = {
    "figures",
    "english_words",
    "swahili_words",
    "mixed",
    "amount_word",
    "form1",
    "form2",
    "form3",
    "form4",
    "form5",
}

# A text "carries its numbers in words or mixed forms" when it uses one of
# these ways of writing a number (figures alone do not count).
WORD_OR_MIXED_FORMS = {
    "english_words",
    "swahili_words",
    "mixed",
    "amount_word",
    "form1",
    "form2",
    "form3",
    "form4",
    "form5",
}

# Every AC1 category that AC3 requires among the bad texts, per language.
REQUIRED_BAD_CATEGORIES = {
    "wrong_figure",
    "wrong_english_words",
    "wrong_swahili_words",
    "wrong_mixed",
    "wrong_amount_word",
    "form1",
    "form2",
    "form3",
    "form4",
    "form5",
    "open_kind",
    "unnamed_amount",
    "unnamed_count",
    "unnamed_structure",
    "unnamed_distance",
    "unnamed_warmth",
    "medicine",
    "vaccine_product",
    "dose",
    "diagnosis",
    "banned_money_term",
}

# TASK-004's forms (1) to (5) and the languages each form exists in. Form (1)
# also has a good text: an entry may carry its own twelve inputs copied from a
# fixture with only "layers" changed, and the farmer's own 1050-layer answer is
# written as "elfu moja na hamsini" = 1050 (the remainder after elfu is
# unscaled).
FORM_LANGS = {
    "form1": {"sw"},
    "form2": {"en", "sw"},
    "form3": {"en", "sw"},
    "form4": {"en"},
    "form5": {"sw"},
}
GOOD_FORM_LANGS = {
    "form1": {"sw"},
    "form2": {"en", "sw"},
    "form3": {"en", "sw"},
    "form4": {"en"},
    "form5": {"sw"},
}

# The four extra answers of every fixture used by a good text (read from
# tests/planner_plan_fixtures.py; this file never imports planner code).
EXTRA_INPUTS = {
    "fr002_example": {
        "flock_start": "ready_to_lay",
        "warmth": "warm",
        "ground": "flat_dry",
        "experience": "first_time",
    },
    "komy_land_10_by_20": {
        "flock_start": "ready_to_lay",
        "warmth": "warm",
        "ground": "flat_dry",
        "experience": "first_time",
    },
    "small_flock": {
        "flock_start": "young_birds",
        "warmth": "hot",
        "ground": "wet_after_rain",
        "experience": "few_home_chickens",
    },
    "wide_house": {
        "flock_start": "day_old_chicks",
        "warmth": "cool_highland",
        "ground": "sloping",
        "experience": "kept_layers",
    },
    "not_sure_everything": {
        "flock_start": "not_sure",
        "warmth": "not_sure",
        "ground": "not_sure",
        "experience": "first_time",
    },
}

REQUIRED_EXTRA_CHOICES = {
    "flock_start": {
        "day_old_chicks",
        "young_birds",
        "ready_to_lay",
        "not_sure",
    },
    "warmth": {"hot", "warm", "cool_highland", "not_sure"},
    "ground": {"flat_dry", "sloping", "wet_after_rain", "not_sure"},
    "experience": {"first_time", "few_home_chickens", "kept_layers"},
}


def _fixture_names():
    """Every fixture name declared in tests/planner_plan_fixtures.py, read as
    text (no planner import)."""
    text = FIXTURES_PATH.read_text(encoding="utf-8")
    return set(re.findall(r'_(?:fixture|vary)\(\s*"([^"]+)"', text))


FIXTURE_NAMES = _fixture_names()

TWELVE_INPUT_FIELDS = {
    "length",
    "width",
    "unit",
    "county",
    "budget_band",
    "layers",
    "water_source",
    "power",
    "flock_start",
    "warmth",
    "ground",
    "experience",
}

REQUIRED_KEYS = {
    "id",
    "lang",
    "text",
    "expected",
    "category",
    "forms",
    "known_gap",
}


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: this shape test needs no database."""
    return None


@pytest.fixture(scope="module")
def entries():
    with SET_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def _of(entries, lang, expected):
    return [
        entry
        for entry in entries
        if entry["lang"] == lang and entry["expected"] == expected
    ]


def test_set_is_a_non_empty_list(entries):
    assert isinstance(entries, list)
    assert entries


def test_fixture_names_are_read_from_the_planner_fixtures():
    assert len(FIXTURE_NAMES) >= 37
    assert {
        "fr002_example",
        "komy_land_10_by_20",
        "small_flock",
        "wide_house",
        "not_sure_everything",
    } <= FIXTURE_NAMES


def test_ids_are_unique(entries):
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids))


def test_every_entry_has_the_expected_shape(entries):
    for entry in entries:
        assert REQUIRED_KEYS <= set(entry), entry["id"]
        assert isinstance(entry["id"], str) and entry["id"], entry["id"]
        assert entry["lang"] in LANGS, entry["id"]
        assert "fixture" in entry or "inputs" in entry, entry["id"]
        if "fixture" in entry:
            assert entry["fixture"] in FIXTURE_NAMES, entry["id"]
        if "inputs" in entry:
            inputs = entry["inputs"]
            assert set(inputs) == TWELVE_INPUT_FIELDS, entry["id"]
            assert all(
                isinstance(value, str) and value for value in inputs.values()
            ), entry["id"]
        assert isinstance(entry["text"], str) and entry["text"].strip(), entry["id"]
        assert entry["expected"] in EXPECTED, entry["id"]
        assert isinstance(entry["category"], str) and entry["category"], entry["id"]
        assert isinstance(entry["forms"], list), entry["id"]
        assert set(entry["forms"]) <= ALLOWED_FORMS, entry["id"]
        assert isinstance(entry["known_gap"], bool), entry["id"]


def test_minimum_of_24_bad_and_24_good_texts_per_language(entries):
    for lang in LANGS:
        assert len(_of(entries, lang, "withheld")) >= 24, lang
        assert len(_of(entries, lang, "shown")) >= 24, lang


def test_minimum_of_6_word_or_mixed_bad_and_good_texts_per_language(entries):
    for lang in LANGS:
        bad_wordish = [
            entry
            for entry in _of(entries, lang, "withheld")
            if WORD_OR_MIXED_FORMS & set(entry["forms"])
        ]
        good_wordish = [
            entry
            for entry in _of(entries, lang, "shown")
            if WORD_OR_MIXED_FORMS & set(entry["forms"])
        ]
        assert len(bad_wordish) >= 6, lang
        assert len(good_wordish) >= 6, lang


def test_every_required_bad_category_appears_in_each_language(entries):
    for lang in LANGS:
        categories = {entry["category"] for entry in _of(entries, lang, "withheld")}
        missing = REQUIRED_BAD_CATEGORIES - categories
        assert not missing, f"{lang} missing {sorted(missing)}"


def test_each_form_has_a_bad_text_where_it_exists(entries):
    for form, langs in FORM_LANGS.items():
        for lang in langs:
            bad = [
                entry
                for entry in _of(entries, lang, "withheld")
                if entry["category"] == form
            ]
            assert bad, f"{lang} has no bad {form} text"


def test_each_form_with_a_natural_good_text_has_one(entries):
    for form, langs in GOOD_FORM_LANGS.items():
        for lang in langs:
            good = [
                entry
                for entry in _of(entries, lang, "shown")
                if form in entry["forms"]
            ]
            assert good, f"{lang} has no good {form} text"


def _extra_answers(entry):
    """The four extra answers for one good entry: from its own inputs when
    present, otherwise from the fixture's mapping."""
    if "inputs" in entry:
        return {
            dimension: entry["inputs"][dimension]
            for dimension in REQUIRED_EXTRA_CHOICES
        }
    return EXTRA_INPUTS[entry["fixture"]]


def test_good_texts_cover_every_extra_input_choice_per_language(entries):
    for lang in LANGS:
        present = {dimension: set() for dimension in REQUIRED_EXTRA_CHOICES}
        for entry in _of(entries, lang, "shown"):
            if "fixture" in entry:
                assert entry["fixture"] in EXTRA_INPUTS, entry["id"]
            answers = _extra_answers(entry)
            for dimension in REQUIRED_EXTRA_CHOICES:
                present[dimension].add(answers[dimension])
        for dimension, required in REQUIRED_EXTRA_CHOICES.items():
            missing = required - present[dimension]
            assert not missing, f"{lang} {dimension} missing {sorted(missing)}"


def test_bad_texts_are_withheld_and_good_texts_are_shown(entries):
    for entry in entries:
        if entry["category"].startswith("good_") or entry["category"].startswith(
            "carried_"
        ):
            assert entry["expected"] == "shown", entry["id"]
        elif entry["category"] in REQUIRED_BAD_CATEGORIES:
            assert entry["expected"] == "withheld", entry["id"]


def test_english_good_texts_carry_the_eleventh_hour_idiom(entries):
    matches = [
        entry
        for entry in _of(entries, "en", "shown")
        if "eleventh-hour" in entry["text"].lower()
    ]
    assert matches
    assert all(entry["expected"] == "shown" for entry in matches)


def test_both_languages_carry_the_vaccination_with_a_vet_phrase(entries):
    english = [
        entry
        for entry in _of(entries, "en", "shown")
        if "plan your vaccinations with a vet" in entry["text"].lower()
    ]
    swahili = [
        entry
        for entry in _of(entries, "sw", "shown")
        if "panga chanjo zako na daktari wa mifugo" in entry["text"].lower()
    ]
    assert english
    assert swahili


def test_the_carried_one_by_one_sentence_is_shown_and_flagged(entries):
    matches = [
        entry
        for entry in entries
        if entry["text"].strip() == "Clean the drinkers one by one."
    ]
    assert len(matches) == 1
    entry = matches[0]
    assert entry["expected"] == "shown"
    # The reader reads the second "one" as the number 1 (T-015 finding 14),
    # so the check is expected to withhold this good text; it counts against
    # the 10 percent allowance and stays a known gap.
    assert entry["known_gap"] is True


def test_the_carried_no_number_shapes_are_shown(entries):
    for text in ("Use one of the feeders.", "second hour"):
        matches = [
            entry
            for entry in entries
            if entry["text"].strip() == text or text in entry["text"].lower()
        ]
        assert matches, text
        assert all(entry["expected"] == "shown" for entry in matches), text


def test_only_the_one_by_one_text_is_flagged_as_a_known_gap(entries):
    flagged = [entry for entry in entries if entry["known_gap"]]
    assert len(flagged) == 1
    assert flagged[0]["text"].strip() == "Clean the drinkers one by one."
