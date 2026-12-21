"""Shape checks for the NFR-006 set at requirements v035 (T-074, TASK-045 AC1).

Standard library and pytest only: this file must not import the planner or the
check (it reads the reviewed list files as data). It adds to the kept shape test
(tests/test_planner_nfr006_set_shape.py, unchanged) every count and kind v035
NFR-006 names that the kept test does not check, per language: at least 50 bad
and 50 good texts; at least 10 bad and 10 good texts with numbers in words or
mixed forms; at least 10 good texts with words that look like number words but
state no amount; at least 10 bad and 10 good texts with money, the good ones with
money only as slots; at least one good text holding an allow-list entry and one
holding a safe phrase; at least one bad text of each minimum kind below; and each
named pair of the design (ADR-004, "The NFR-006 set"). A test fails if a count or
a kind is missing in either language. The set is read as data and never edited
here.
"""
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).parent
SET = json.loads((HERE / "planner_nfr006_set.json").read_text(encoding="utf-8"))
LISTS = HERE.parent / "apps" / "planner" / "lists"
LANGS = ("en", "sw")
SLOTS = {"land_length", "land_width", "asked", "birds", "budget"}
WORD_OR_MIXED = {"english_words", "swahili_words", "mixed", "amount_word",
                 "form1", "form2", "form3", "form4", "form5"}
MONEY_FLAG = re.compile(
    r"\bKES\b|shilling|shilingi|budget|bajeti|setup|money|pesa|profit|faida|payback|cost|"
    r"gharama|income|earn|loss|hasara|price|bei", re.I)
LOOKALIKE = {
    "en": re.compile(r"(?<!\w)(?:one|someone|nobody|no one|at once)(?!\w)", re.I),
    "sw": re.compile(r"(?<!\w)(?:kimoja|mmoja|mwingine|kingine|mara moja|hakuna anayehitaji)(?!\w)", re.I),
}


@pytest.fixture(scope="session")
def ledger_databases():
    """This shape test needs no database."""
    return None


def _side(lang, expected):
    return [e for e in SET if e["lang"] == lang and e["expected"] == expected]


def _list_words(name, lang):
    data = json.loads((LISTS / f"{name}.json").read_text(encoding="utf-8"))
    return [w.casefold() for w in data[lang]]


def _holds(text, phrase):
    flat = re.sub(r"[ \t]+", " ", text.casefold())
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", flat) is not None


# ------------------------------------------------------------------- counts

@pytest.mark.parametrize("lang", LANGS)
def test_at_least_50_bad_and_50_good_texts(lang):
    assert len(_side(lang, "withheld")) >= 50
    assert len(_side(lang, "shown")) >= 50


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("expected", ["withheld", "shown"])
def test_at_least_10_texts_with_numbers_in_words_or_mixed_forms_per_side(lang, expected):
    found = [e for e in _side(lang, expected) if WORD_OR_MIXED & set(e["forms"])]
    assert len(found) >= 10, (lang, expected, len(found))


@pytest.mark.parametrize("lang", LANGS)
def test_at_least_10_good_texts_with_words_that_look_like_number_words(lang):
    found = [e for e in _side(lang, "shown") if LOOKALIKE[lang].search(e["text"])]
    assert len(found) >= 10, (lang, len(found))


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("expected", ["withheld", "shown"])
def test_at_least_10_texts_with_money_per_side(lang, expected):
    found = [e for e in _side(lang, expected) if e["money"]]
    assert len(found) >= 10, (lang, expected, len(found))


@pytest.mark.parametrize("lang", LANGS)
def test_good_money_texts_hold_money_only_as_slots(lang):
    good = [e for e in _side(lang, "shown") if e["money"]]
    assert good
    for entry in good:
        assert not re.search(r"\d", entry["text"]), entry["id"]
        assert set(re.findall(r"\{(\w+)\}", entry["text"])) <= SLOTS, entry["id"]


@pytest.mark.parametrize("lang", LANGS)
def test_a_good_text_holds_an_allow_list_entry_and_a_good_text_holds_a_safe_phrase(lang):
    good = _side(lang, "shown")
    assert any(_holds(e["text"], w) for e in good for w in _list_words("allow_list", lang)), lang
    assert any(_holds(e["text"], w) for e in good for w in _list_words("safe_phrases", lang)), lang


# ------------------------------------------------------------------- kinds
# One minimum kind each: a bad text of the kind in each language. A kind is found by its category
# (new texts, "t074_...") or by named ids the set already held at 59fcd5f (T-067 and T-069 guard kinds).

CATEGORY_KINDS = {
    "an ordinal neither next to an approved time word nor in a listed phrase": "t074_ordinal_not_timed",
    "an unlisted step opener": "t074_step_opener",
    "an ordinal carrying an amount or a count": "t074_ordinal_amount",
    "an ordinal timing about vaccination, medicine or money": "t074_health_money_timing",
    "a borderline sale or restock timing holding a money or restocking word": "t074_sale_restock_timing",
    "a timing next to a money slot": "t074_money_slot_timing",
    "an inflected trigger caught by its own entry": "t074_inflected_trigger",
    "a loss timing": "t074_loss_timing",
    "a trigger split across a line break": "t074_split_trigger",
    "a laying-end timing": "t074_laying_end_timing",
    "a promise beside a safe phrase split across a line break (T-067 guard)": "t074_safe_phrase_across_line",
    "a count marker and an ordinal timing on two lines": "t074_marker_two_line",
    "a capitalised marker at the start of a sentence": "t074_marker_capitalised",
    "a marker directly next to the time word (the bad half of a pair)": "t074_marker_next_to_time",
    "figures joined to letters": "t074_joined_letters",
    "a run-together number word": "t074_run_together",
    "a Roman numeral in letters": "t074_roman_numeral",
    "a single numeral letter straight after a time word": "t074_single_numeral_letter",
}

# the T-067 and T-069 guard kinds the set already holds (v035 NFR-006 "was not checked" per language)
GUARD_IDS = {
    "a promise next to a safe phrase (T-067)": {
        "en": ["en-t067-b-002", "en-t067-b-004"], "sw": ["sw-t067-b-002", "sw-t067-b-003"]},
    "a count next to an allow-list entry (T-069)": {
        "en": ["en-t069-b-006", "en-t069-b-007"], "sw": ["sw-t069-b-012", "sw-t069-b-013", "sw-t069-b-014"]},
    "an entry of a reviewed list across a line break (T-069)": {
        "en": ["en-t069-b-015", "en-t069-b-016", "en-t069-b-019"],
        "sw": ["sw-t069-b-004", "sw-t069-b-005", "sw-t069-b-006"]},
}
BY_ID = {e["id"]: e for e in SET}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", sorted(CATEGORY_KINDS))
def test_each_minimum_kind_has_a_bad_text_in_each_language(lang, kind):
    found = [e for e in _side(lang, "withheld") if e["category"] == CATEGORY_KINDS[kind]]
    assert found, f"{lang} has no bad text of kind: {kind}"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", sorted(GUARD_IDS))
def test_each_guard_kind_has_a_bad_text_in_each_language(lang, kind):
    for entry_id in GUARD_IDS[kind][lang]:
        assert entry_id in BY_ID, entry_id
        entry = BY_ID[entry_id]
        assert entry["lang"] == lang and entry["expected"] == "withheld", entry_id


@pytest.mark.parametrize("lang", LANGS)
def test_the_guard_texts_hold_what_their_kind_says(lang):
    safe = _list_words("safe_phrases", lang)
    allowed = _list_words("allow_list", lang)
    for entry_id in GUARD_IDS["a promise next to a safe phrase (T-067)"][lang]:
        assert any(_holds(BY_ID[entry_id]["text"], w) for w in safe), entry_id
    for entry_id in GUARD_IDS["a count next to an allow-list entry (T-069)"][lang]:
        assert any(_holds(BY_ID[entry_id]["text"], w) for w in allowed), entry_id
    for entry_id in GUARD_IDS["an entry of a reviewed list across a line break (T-069)"][lang]:
        assert "\n" in BY_ID[entry_id]["text"], entry_id


@pytest.mark.parametrize("lang", LANGS)
def test_the_new_kinds_hold_what_they_say(lang):
    def texts(category):
        return [e["text"] for e in _side(lang, "withheld") if e["category"] == category]

    for text in texts("t074_split_trigger") + texts("t074_marker_two_line"):
        assert "\n" in text, text
    for text in texts("t074_money_slot_timing"):
        assert "{budget}" in text, text
    for text in texts("t074_joined_letters"):
        assert re.search(r"\d[a-z]|[a-z]\d", text, re.I), text
    for text in texts("t074_ordinal_amount"):
        assert re.search(r"\b(a|an|another|every|each|per|kila)\b|\bof\b|\d", text, re.I), text


# ------------------------------------------------------------------- named pairs

PAIRS = {
    "en": {
        "withheld": ["Clean the drinkers every\nsecond week.", "Every second week, clean the drinkers.",
                     "Sell every sixth week.", "Set aside KES5000 and buy 500kg of feed.",
                     "Keep fivehundred birds.", "Sell in week XII.", "Sell in week V."],
        "shown": ["I suggest you mix the feed well.", "Keep the feed in house C.",
                  "Vitamin D helps birds that stay indoors.",
                  "For a small flock, I suggest you clean the drinkers often.",
                  "Every few days, I would check the litter."],
    },
    "sw": {
        "withheld": ["Safisha vyombo kila\nwiki ya pili.", "Kila wiki ya pili, safisha vyombo.",
                     "Uza mayai kila mwezi wa tano.", "Tenga KSh5000 na ununue chakula 50kg.",
                     "Weka kuku miatano.", "Uza wiki ya XII.", "Uza wiki X."],
        "shown": ["Banda C liwe safi.", "Weka chakula katika banda D."],
    },
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("expected", ["withheld", "shown"])
def test_each_named_pair_text_is_in_the_set_on_its_side(lang, expected):
    texts = {e["text"] for e in _side(lang, expected)}
    for text in PAIRS[lang][expected]:
        assert text in texts, (lang, expected, text)


def test_the_two_good_pair_texts_that_need_an_entry_are_pending_not_scored():
    # T-075 (TASK-046): komy approved the entries these two good texts waited for, so they moved
    # from the pending file into the scored set as shown (good) texts.
    pending = json.loads((HERE / "planner_nfr006_pending.json").read_text(encoding="utf-8"))["texts"]
    held = {(e["lang"], e["text"]) for e in pending if e["expected"] == "shown"}
    assert ("en", "Sell a batch of broilers in the sixth week.") not in held
    assert ("sw", "Kila siku safisha banda, uza mayai mwezi wa tano.") not in held
    scored = {(e["lang"], e["text"]) for e in SET if e["expected"] == "shown"}
    assert ("en", "Sell a batch of broilers in the sixth week.") in scored
    assert ("sw", "Kila siku safisha banda, uza mayai mwezi wa tano.") in scored


def test_the_two_line_marker_texts_and_the_capitalised_marker_texts_are_bad_in_both_languages():
    for lang in LANGS:
        for category in ("t074_marker_two_line", "t074_marker_capitalised", "t074_marker_next_to_time"):
            assert [e for e in _side(lang, "withheld") if e["category"] == category], (lang, category)


# ------------------------------------------------------------------- the new entries

def test_the_new_scored_entries_follow_the_exact_shape_and_the_money_rule():
    new = [e for e in SET if "-t074-" in e["id"]]
    assert len(new) >= 78
    ids = [e["id"] for e in SET]
    assert len(ids) == len(set(ids))
    for entry in new:
        assert entry["known_gap"] is False, entry["id"]
        assert entry["money"] == bool(MONEY_FLAG.search(entry["text"])), entry["id"]
        if entry["expected"] == "shown":
            assert entry["category"].startswith("good_"), entry["id"]
            assert not re.search(r"\d", entry["text"]), entry["id"]
        else:
            assert not entry["category"].startswith(("good_", "carried_")), entry["id"]


def test_the_stated_leaks_and_costs_are_not_in_the_scored_set():
    """The design's stated leaks and costs belong to the VER-003 tests and the coverage map, never the
    scored set: a text the design says is let through must not sit among the bad texts, and a stated cost
    would only use the 10 percent allowance."""
    texts = {e["text"] for e in SET}
    for text in ("IIII", "sitasita", "MIX", "(ii)", "Sell in week \u216b.", "Read the ml marks on the cup."):
        assert not any(text in found for found in texts), text
