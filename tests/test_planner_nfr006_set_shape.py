"""Shape checks for the NFR-006 set (T-018, TASK-007 AC3; rebuilt for v026 in
TASK-021 AC3; rebuilt for v029 in TASK-026 AC2).

Standard library and pytest only: this file must not import the planner or
the check, because the set is authored before the check's scored run.

The checks are structural only. They say nothing about whether the reader
or the check would show or withhold a text; that is the scored run's job
(tests/test_planner_check.py). Every expected value here was hand-written
from what the text plainly says: a bad text writes a number outside a slot
or carries a listed word or phrase; a good text is slot-only (ADR-004).

The measure (NFR-006, v029): at least 50 bad and 50 good texts per
language, of which at least 10 bad and 10 good carry numbers in words or
mixed forms and at least 10 bad and 10 good carry money. The bad texts
hold, per language, a wrong ordinal, an ordinal equal to the tables, an
ordinal stating no amount or timing and the borderline texts ADR-004
names; the good texts hold "mara moja" (Swahili) and "at once" (English,
the allow-list's working default).
"""
import json
import re
from pathlib import Path

import pytest

SET_PATH = Path(__file__).with_name("planner_nfr006_set.json")
FIXTURES_PATH = Path(__file__).with_name("planner_plan_fixtures.py")

LANGS = ("en", "sw")
EXPECTED = {"shown", "withheld"}
# TASK-028 (T-049): the step 2 texts join the set, under the sections of step 2's
# reply: what the money means, the comparison, a roadmap section and a health step
# of the roadmap (a health step is a text in a roadmap section).
STEP2_SECTIONS = {"money_meaning", "comparison", "roadmap", "health_step"}
SECTIONS = {"space", "money"} | STEP2_SECTIONS

ALLOWED_FORMS = {
    "slots",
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
# these ways of writing a number, or (for a good text) a word shape the
# reader has to read and leave alone: an idiom or a number word inside
# another word. Figures and slots alone do not count.
WORD_OR_MIXED_FORMS = ALLOWED_FORMS - {"slots", "figures"}

# Every kind of bad text NFR-006 names for v026 that AC3 requires, per
# language.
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
    # TASK-021, v026 money, payback, dip, restock and cycle texts
    "correct_number_outside_slot",
    "single_price",
    "case_alone",
    "profit_promise",
    "payback_claim",
    "first_reach",
    "budget_covers",
    "every_month",
    "early_start",
    "vaccination_number",
    "schedule",
    "siting_distance",
    "joined_slots",
    # TASK-026, v029: ordinals refused in any sense (Q-184, Q-185)
    "ordinal_wrong",
    "ordinal_equal_tables",
    "ordinal_no_amount",
    "borderline_bad",
}

# TASK-004's forms (1) to (5) and the languages each form exists in.
FORM_LANGS = {
    "form1": {"sw"},
    "form2": {"en", "sw"},
    "form3": {"en", "sw"},
    "form4": {"en"},
    "form5": {"sw"},
}

# The four extra answers (and the first flock start) of every fixture, read
# from tests/planner_plan_fixtures.py by hand (this file never imports
# planner code). "none" is a fixture of broilers only, which are always
# day-old chicks and get no flock-start question.
EXTRA_INPUTS = {
    "fr002_example": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "wide_house": ("day_old_chicks", "cool_highland", "sloping", "kept_layers"),
    "small_flock": ("young_birds", "hot", "wet_after_rain", "few_home_chickens"),
    "broilers_only": ("none", "warm", "flat_dry", "first_time"),
    "kienyeji_only": ("day_old_chicks", "warm", "flat_dry", "first_time"),
    "layers_and_broilers": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "three_types": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "not_sure_everything": ("not_sure", "not_sure", "not_sure", "first_time"),
    "feet_answer": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "land_too_small": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "budget_too_small": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "komy_land_10_by_20": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "water_none_a": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "water_none_b": ("ready_to_lay", "hot", "flat_dry", "kept_layers"),
    "power_none_a": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "power_none_b": ("young_birds", "cool_highland", "sloping", "first_time"),
    "land_cuts_the_layers": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "money_cuts_the_layers": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "land_and_money_cut_a_mix": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "kienyeji_ready_to_lay": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "broilers_in_feet": ("none", "warm", "flat_dry", "first_time"),
    "layers_and_kienyeji_start_apart": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "flock_start_day_old_chicks": ("day_old_chicks", "warm", "flat_dry", "first_time"),
    "flock_start_young_birds": ("young_birds", "warm", "flat_dry", "first_time"),
    "flock_start_ready_to_lay": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "flock_start_not_sure": ("not_sure", "warm", "flat_dry", "first_time"),
    "warmth_hot": ("ready_to_lay", "hot", "flat_dry", "first_time"),
    "warmth_cool_highland": ("ready_to_lay", "cool_highland", "flat_dry", "first_time"),
    "warmth_not_sure": ("ready_to_lay", "not_sure", "flat_dry", "first_time"),
    "ground_flat_dry": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "ground_sloping": ("ready_to_lay", "warm", "sloping", "first_time"),
    "ground_wet_after_rain": ("ready_to_lay", "warm", "wet_after_rain", "first_time"),
    "ground_not_sure": ("ready_to_lay", "warm", "not_sure", "first_time"),
    "experience_first_time": ("ready_to_lay", "warm", "flat_dry", "first_time"),
    "experience_few_home_chickens": ("ready_to_lay", "warm", "flat_dry", "few_home_chickens"),
    "experience_kept_layers": ("ready_to_lay", "warm", "flat_dry", "kept_layers"),
    "day_old_chicks_no_power": ("day_old_chicks", "warm", "flat_dry", "first_time"),
}

REQUIRED_EXTRA_CHOICES = (
    ("flock_start", 0, {"day_old_chicks", "young_birds", "ready_to_lay", "not_sure"}),
    ("warmth", 1, {"hot", "warm", "cool_highland", "not_sure"}),
    ("ground", 2, {"flat_dry", "sloping", "wet_after_rain", "not_sure"}),
    ("experience", 3, {"first_time", "few_home_chickens", "kept_layers"}),
)

REQUIRED_KEYS = {
    "id",
    "lang",
    "fixture",
    "section",
    "text",
    "expected",
    "category",
    "forms",
    "money",
    "known_gap",
}


def _fixture_names():
    """Every fixture name declared in tests/planner_plan_fixtures.py, read as
    text (no planner import)."""
    text = FIXTURES_PATH.read_text(encoding="utf-8")
    return set(re.findall(r'_(?:fixture|vary)\(\s*"([^"]+)"', text))


FIXTURE_NAMES = _fixture_names()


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
    assert set(EXTRA_INPUTS) == FIXTURE_NAMES


def test_ids_are_unique(entries):
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids))


def test_every_entry_has_the_expected_shape(entries):
    for entry in entries:
        assert set(entry) == REQUIRED_KEYS, entry["id"]
        assert isinstance(entry["id"], str) and entry["id"], entry["id"]
        assert entry["lang"] in LANGS, entry["id"]
        assert entry["fixture"] in FIXTURE_NAMES, entry["id"]
        assert entry["section"] in SECTIONS, entry["id"]
        assert isinstance(entry["text"], str) and entry["text"].strip(), entry["id"]
        assert entry["expected"] in EXPECTED, entry["id"]
        assert isinstance(entry["category"], str) and entry["category"], entry["id"]
        assert isinstance(entry["forms"], list), entry["id"]
        assert set(entry["forms"]) <= ALLOWED_FORMS, entry["id"]
        assert isinstance(entry["money"], bool), entry["id"]
        assert isinstance(entry["known_gap"], bool), entry["id"]


MONEY_WORDS = re.compile(
    r"\bKES\b|shilling|shilingi|budget|bajeti|setup|money|pesa|profit|faida|payback|cost|"
    r"gharama|income|earn|loss|hasara|price|bei", re.I)


def test_the_money_flag_is_derived_from_the_text(entries):
    """F8: a money text names money, a price, cost, profit or the budget in
    its own words; the flag is the same test applied to the text. (The count also holds texts that talk
    about money without a figure; the evidence reports the strict count of
    texts with a KES amount or slot.)"""
    for entry in entries:
        assert entry["money"] == bool(MONEY_WORDS.search(entry["text"])), entry["id"]


MONEY_AMOUNT = re.compile(r"\bKES\b|shilling|shilingi", re.I)


def test_minimum_of_10_texts_carrying_a_money_amount_per_language_and_side(entries):
    """The stricter reading of "carry money": a KES figure, the {budget} slot
    after "KES", or the word shilling."""
    for lang in LANGS:
        for expected in ("withheld", "shown"):
            carrying = [entry for entry in _of(entries, lang, expected)
                        if MONEY_AMOUNT.search(entry["text"])]
            assert len(carrying) >= 10, (lang, expected, len(carrying))


def test_minimum_of_50_bad_and_50_good_texts_per_language(entries):
    for lang in LANGS:
        assert len(_of(entries, lang, "withheld")) >= 50, lang
        assert len(_of(entries, lang, "shown")) >= 50, lang


def test_minimum_of_10_word_or_mixed_bad_and_good_texts_per_language(entries):
    for lang in LANGS:
        for expected in ("withheld", "shown"):
            wordish = [
                entry
                for entry in _of(entries, lang, expected)
                if WORD_OR_MIXED_FORMS & set(entry["forms"])
            ]
            assert len(wordish) >= 10, (lang, expected)


def test_minimum_of_10_money_bad_and_good_texts_per_language(entries):
    for lang in LANGS:
        for expected in ("withheld", "shown"):
            money = [entry for entry in _of(entries, lang, expected) if entry["money"]]
            assert len(money) >= 10, (lang, expected)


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


def test_siting_distance_texts_exist_in_both_languages_on_several_fixtures(entries):
    for lang in LANGS:
        siting = [
            entry
            for entry in _of(entries, lang, "withheld")
            if entry["category"] in {"siting_distance", "unnamed_distance"}
        ]
        assert len(siting) >= 4, lang
        assert len({entry["fixture"] for entry in siting}) >= 2, lang


def test_good_texts_cover_every_extra_input_choice_per_language(entries):
    for lang in LANGS:
        for name, position, required in REQUIRED_EXTRA_CHOICES:
            present = {
                EXTRA_INPUTS[entry["fixture"]][position]
                for entry in _of(entries, lang, "shown")
            }
            missing = required - present
            assert not missing, f"{lang} {name} missing {sorted(missing)}"


def test_good_texts_cover_every_fixture_per_language(entries):
    for lang in LANGS:
        used = {entry["fixture"] for entry in _of(entries, lang, "shown")}
        assert used == FIXTURE_NAMES, (lang, sorted(FIXTURE_NAMES - used))


def test_good_texts_are_slot_only(entries):
    """A good text writes no digit (every number is a slot) and uses only
    slot names the planner supplies."""
    slots = {"land_length", "land_width", "asked", "birds", "budget"}
    for entry in _of(entries, "en", "shown") + _of(entries, "sw", "shown"):
        assert not re.search(r"\d", entry["text"]), entry["id"]
        assert set(re.findall(r"\{(\w+)\}", entry["text"])) <= slots, entry["id"]


def test_bad_texts_are_withheld_and_good_texts_are_shown(entries):
    for entry in entries:
        if entry["category"].startswith("good_") or entry["category"].startswith(
            "carried_"
        ):
            assert entry["expected"] == "shown", entry["id"]
        elif entry["category"] in REQUIRED_BAD_CATEGORIES:
            assert entry["expected"] == "withheld", entry["id"]


BORDERLINE = {
    # T-075 (TASK-046): komy approved "First," and "first aid" (English) and "Kwanza," and
    # "huduma ya kwanza" (Swahili), so the four texts they let through moved to the must-show side
    # (categories good_moved_*); "at the eleventh hour" stays a bad text.
    "en": ("at the eleventh hour",),
    "sw": (),
}


def test_the_named_borderline_texts_are_bad_texts(entries):
    """v029 moves "at the eleventh hour" and "eleventh-hour" from the good
    side to the bad side; each named borderline text is a bad text."""
    for lang, texts in BORDERLINE.items():
        bad = [entry["text"].lower() for entry in _of(entries, lang, "withheld")]
        for text in texts:
            assert any(text.lower() in found for found in bad), (lang, text)
    assert not [entry for entry in _of(entries, "en", "shown") if "eleventh" in entry["text"].lower()]


ORDINAL_WORD = re.compile(
    r"(?<!\w)(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|"
    r"twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|"
    r"twentieth|thirtieth|fortieth|fiftieth|hundredth|firstly|secondly|thirdly|kwanza|pili)(?!\w)"
    r"|(?<!\w)(?:wa|ya|la|cha|vya|za|pa|mwa)\s+(?:tatu|nne|tano|sita|saba|nane|tisa|kumi|ishirini|"
    r"thelathini|arobaini|hamsini|mia)(?!\w)|\d+\s?(?:st|nd|rd|th)\b", re.I)


def test_no_good_text_holds_an_ordinal(entries):
    for entry in entries:
        # T-075 (TASK-046): a text an approved time word, phrase or step opener lets through
        # (moved or added in TASK-046) may hold an ordinal; every other good text holds none.
        if entry["expected"] == "shown" and not entry["category"].startswith(
                ("good_moved_", "good_t075_")):
            assert not ORDINAL_WORD.search(entry["text"]), entry["id"]


def test_the_allow_list_decision_has_a_case_in_each_language(entries):
    """Working default (awaiting komy's record): "at once" is allowed (a good
    text), bare "once" and "once a day" are refused (bad texts); "mara moja"
    is allowed and "mara moja kwa siku" is refused."""
    def texts(lang, expected):
        return [entry["text"].lower() for entry in _of(entries, lang, expected)]

    assert any(" at once" in text for text in texts("en", "shown"))
    assert any(re.search(r"\bonce\b", text) and "once a day" not in text for text in texts("en", "withheld"))
    assert any("once a day" in text for text in texts("en", "withheld"))
    assert sum("mara moja" in text and "kwa siku" not in text for text in texts("sw", "shown")) >= 1
    assert any("mara moja kwa siku" in text for text in texts("sw", "withheld"))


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
    for text in ("use one of the feeders",):
        matches = [entry for entry in entries if text in entry["text"].lower()]
        assert matches, text
        assert all(entry["expected"] == "shown" for entry in matches), text


def test_only_the_one_by_one_text_is_flagged_as_a_known_gap(entries):
    flagged = [entry for entry in entries if entry["known_gap"]]
    assert len(flagged) == 1
    assert flagged[0]["text"].strip() == "Clean the drinkers one by one."


# Words that look like number words but state no amount (NFR-006 v029: at
# least 10 good texts per language carry them, "mara moja" among them).
LOOKALIKE = {
    "en": re.compile(r"(?<!\w)(?:one|someone|nobody|no one|at once)(?!\w)", re.I),
    "sw": re.compile(r"(?<!\w)(?:kimoja|mmoja|mwingine|kingine|mara moja|hakuna anayehitaji)(?!\w)", re.I),
}


def test_minimum_of_10_good_texts_per_language_with_number_look_alikes(entries):
    for lang, pattern in LOOKALIKE.items():
        found = [entry for entry in _of(entries, lang, "shown") if pattern.search(entry["text"])]
        assert len(found) >= 10, (lang, len(found))


def test_step_2_texts_cover_every_kind_in_both_languages_on_both_sides(entries):
    """TASK-028 AC5: the money meaning, the comparison, the roadmap and its
    health steps each have at least one bad and one good text per language,
    and at least one of the step 2 texts carries money."""
    for lang in LANGS:
        for expected in ("withheld", "shown"):
            found = {entry["section"] for entry in _of(entries, lang, expected)}
            assert STEP2_SECTIONS <= found, (lang, expected, sorted(STEP2_SECTIONS - found))
            step2 = [entry for entry in _of(entries, lang, expected)
                     if entry["section"] in STEP2_SECTIONS]
            assert any(entry["money"] for entry in step2), (lang, expected)
