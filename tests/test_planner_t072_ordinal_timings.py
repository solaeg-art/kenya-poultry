"""TASK-043 (T-072): an ordinal next to an approved time word, or in an approved
phrase or step opener, is shown; every other ordinal, and every health, money,
restocking or laying-end timing, is withheld (ADR-004 (3.1) to (3.5)).

AC1 to AC5 and AC7 run against a made-up test list (FR-003's proposed first
entries, `tests/planner_t072_madeup_lists.py`) that lives only in tests; AC6 is
the shipped (empty) lists. Offline, made-up text only (CON-004).
"""
import json
import re
import shutil
from pathlib import Path

import pytest

from apps.planner import check, list_review as review
from tests import planner_t072_madeup_lists as madeup

APPS = Path(check.__file__).resolve().parent


@pytest.fixture
def folder(tmp_path):
    return madeup.write(tmp_path)


@pytest.fixture
def use(folder, monkeypatch):
    """Point the check at the made-up list (the release always reads the shipped folder)."""
    monkeypatch.setattr(check, "REVIEWED_DIR", folder)
    return folder


def _judge(text, folder, **more):
    return check.judge_ordinals(text, directory=folder, **more)


def _reasons(text, folder, **more):
    return [reason for _, reason in _judge(text, folder, **more)]


def _first(text, folder, **more):
    return check.ordinal_subreason(text, directory=folder, **more)


# ------------------------------------------------------------------- AC1

SHOWN = [
    "Sell your broilers in the fourth week",
    "Uza mayai mwezi wa tano",
    "Sell your eggs in the fifth month",
    "Your hens start laying in the fifth month",
    "Kuku wataanza kutaga mwezi wa tano",
    "It takes until the fifth week for the chicks to settle",
    "Sell a batch of broilers in the sixth week",
    "Kila siku safisha banda, uza mayai mwezi wa tano",
    "Keep a first aid box near the house",
    "Weka sanduku la huduma ya kwanza",
    "First, clean the house before the chicks arrive",
    "Kwanza, safisha banda",
    "Vifaranga walipofika wiki ya pili, walikuwa wazima",
]


@pytest.mark.parametrize("text", SHOWN)
def test_ac1_shown(text, folder, use):
    assert _first(text, folder) is None
    assert check.violations(text, {}, {}) == []


def test_ac1_the_test_list_holds_the_proposed_entries(folder):
    triggers = json.loads((folder / "trigger_list.json").read_text(encoding="utf-8"))["entries"]
    groups = {(e["language"], e["group"]) for e in triggers}
    for lang in ("en", "sw"):
        for group in ("health", "money", "restocking", "laying_end"):
            assert (lang, group) in groups
    assert {e["words"] for e in triggers if e["group"] == "short_form"} >= {"e.g.", "k.m.", "etc."}
    assert all(isinstance(e["reference"], dict) for e in triggers)


# ------------------------------------------------------------------- AC2

AMOUNT = [
    "Every second week, clean the drinkers.",
    "Kila wiki ya pili, safisha vyombo.",
    "Clean the drinkers every\nsecond week.",
    "Safisha vyombo kila\nwiki ya pili.",
    "Sell every sixth week",
    "Uza mayai kila mwezi wa tano",
    "Keep a third of the floor bare",
    "Add a second drinker",
    "Ask a vet for a second opinion",
    "Sell in the 5th week",
    "the 21 st day",
]
UNCLEAR = [
    "Do not share it with any third party",
    "the first eggs",
    "Buy the second bag of feed in the third week",
    "Clean the house. Do it first, then eat.",
    "Clean the house and say First, clean the house",
]


@pytest.mark.parametrize("text", AMOUNT)
def test_ac2_amount_or_count_is_b(text, folder, use):
    assert _first(text, folder) == "b"
    assert "ordinal" in check.violations(text, {}, {})


@pytest.mark.parametrize("text", UNCLEAR)
def test_ac2_unclear_is_a(text, folder, use):
    assert _first(text, folder) == "a"
    assert "ordinal" in check.violations(text, {}, {})


def test_ac2_a_struck_step_opener_is_a(tmp_path):
    openers = [entry for entry in madeup.phrase_entries() if entry["words"] != "Kwanza,"]
    struck = madeup.write(tmp_path, phrases=openers)
    assert _first("Kwanza, safisha banda", struck) == "a"
    (tmp_path / "full").mkdir()
    assert _first("Kwanza, safisha banda", madeup.write(tmp_path / "full")) is None


def test_ac2_a_step_opener_at_a_line_start_or_after_a_list_mark(folder):
    assert _first("Plan the work.\nFirst, clean the house", folder) is None
    assert _first("- First, clean the house", folder) is None
    assert _first("Plan the work. First, clean the house", folder) is None
    assert _first("Clean the house, First, then the yard", folder) == "a"
    assert _first("{birds} First, clean the house", folder) == "a"


def test_ac2_a_slot_between_marker_and_ordinal_breaks_the_closeness(folder):
    # the stated leak (RISK-003): the marker only counts directly next to the ordinal
    assert _first("Sell a {birds} second week", folder, marks={"birds": False}) is None


def test_ac2_a_marker_elsewhere_in_the_sentence_does_not_count(folder):
    assert _first("Sell a batch of broilers in the sixth week", folder) is None
    assert _first("Kila siku safisha banda, uza mayai mwezi wa tano", folder) is None


# ------------------------------------------------------------------- AC3

TRIGGERED = [
    ("Sell the broilers in the fourth week for the best price", "c"),
    ("Sell the broilers in the fourth week for the best PRICE", "c"),
    ("Uza mayai mwezi wa tano upate pesa", "c"),
    ("Order new chicks in the fifth month", "c"),
    ("Order new\nchicks in the fifth month", "c"),
    ("Vaccinate the chicks in the second week", "c"),
    ("Chanja vifaranga wiki ya pili", "c"),
    ("Wachanje vifaranga wiki ya pili", "c"),
    ("Get the chicks vaccinated in the second week", "c"),
    ("Give the medicines in the first week", "c"),
    ("Sell when prices are best in the fourth week", "c"),
    ("Vaccine's timing is the second week", "c"),
    ("Plan the re-stock in the fifth month", "c"),
    ("You may make a loss until the fifth month", "c"),
    ("Utapata hasara hadi mwezi wa tano", "c"),
    ("Utalipa vifaranga mwezi wa pili", "c"),
    ("Utalipwa mwezi wa tano", "c"),
    ("Weka fedha za chakula mwezi wa tatu", "c"),
    ("Sell your eggs in the fifth month, dawa", "c"),
    ("Uza mayai mwezi wa tano, KES", "c"),
    ("Buy feeders, drinkers, vaccines etc. Sell your broilers in the fourth week.", "c"),
    ("Chanja (k.m. dhidi ya Newcastle) wiki ya pili", "c"),
    ("Your hens will keep laying until the ninetieth week", "d"),
    ("Kuku wataendelea kutaga hadi wiki ya tisini", "d"),
    ("Kuku wataendelea kutaga mpaka wiki ya tisini", "d"),
    ("Hens that lay until the ninetieth week", "d"),
]


@pytest.mark.parametrize("text, reason", TRIGGERED)
def test_ac3_triggers(text, reason, folder, use):
    assert _first(text, folder) == reason
    assert "ordinal" in check.violations(text, {}, {})


def test_ac3_a_money_slot_withholds(folder, use, monkeypatch):
    text = "Sell your eggs in the fifth month at {egg_price}"
    marks = {"egg_price": True, "birds": False}
    assert _first(text, folder, marks=marks) == "c"
    assert _first("Sell your eggs in the fifth month at {birds}", folder, marks=marks) is None
    # a slot the build cannot classify counts as money
    assert _first("Sell your eggs in the fifth month at {odd}", folder, marks=marks) == "c"
    assert _first("Mwezi wa tano utahitaji {egg_price}", folder, marks=marks) == "c"


def test_ac3_the_typed_budget_slot_is_money(folder, use):
    text = "With {budget} you can buy your birds in the second month"
    assert _first(text, folder) == "c"
    assert "ordinal" in check.violations(text, {}, {})


def test_ac3_a_made_up_money_slot_through_the_check(folder, use, monkeypatch):
    monkeypatch.setattr(check, "_known_slots", lambda: {"egg_price", "birds"})
    monkeypatch.setattr(check, "_money_marks", lambda: {"egg_price": True, "birds": False})
    text = "Sell your eggs in the fifth month at {egg_price}"
    assert "ordinal" in check.violations(text, {}, {})
    assert check.violations("Sell your eggs in the fifth month at {birds}", {}, {}) == []


def test_ac3_a_sentence_end_is_where_the_trigger_stops(folder):
    assert _first("Vaccinate the chicks. Sell your broilers in the fourth week.", folder) is None
    assert _first("Vaccinate the chicks...Sell your broilers in the fourth week.", folder) == "c"
    assert _first("Vaccinate the chicks.\n\nSell your broilers in the fourth week.", folder) is None
    assert _first("Vaccinate the chicks\nSell your broilers in the fourth week.", folder) == "c"


# ------------------------------------------------------------------- AC4

def _strike(folder, lang, group):
    path = folder / "trigger_list.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entries"] = [e for e in data["entries"]
                       if not (e["language"] == lang and e.get("group") == group)]
    path.write_text(json.dumps(data), encoding="utf-8")


def test_ac4_a_group_missing_closes_the_gate_in_that_language_only(folder):
    _strike(folder, "en", "restocking")
    for text in SHOWN[0:1] + SHOWN[2:4] + SHOWN[5:7]:
        assert _first(text, folder) == "e", text
    for text in ("Uza mayai mwezi wa tano", "Vifaranga walipofika wiki ya pili, walikuwa wazima"):
        assert _first(text, folder) is None


@pytest.mark.parametrize("group", ["health", "money", "restocking", "laying_end"])
def test_ac4_each_group_matters(group, folder):
    _strike(folder, "sw", group)
    assert _first("Uza mayai mwezi wa tano", folder) == "e"
    assert _first("Sell your eggs in the fifth month", folder) is None


def test_ac4_striking_the_last_entry_closes_and_adding_opens_with_no_restart(folder, use):
    text = "Sell your eggs in the fifth month"
    assert check.violations(text, {}, {}) == []
    path = folder / "trigger_list.json"
    original = path.read_text(encoding="utf-8")
    data = json.loads(original)
    keep = [e for e in data["entries"] if not (e["language"] == "en" and e["group"] == "laying_end")]
    last = [e for e in data["entries"] if e["language"] == "en" and e["group"] == "laying_end"][-1]
    data["entries"] = keep + [last]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert check.violations(text, {}, {}) == []  # one entry left: still open
    data["entries"] = keep
    path.write_text(json.dumps(data), encoding="utf-8")
    assert "ordinal" in check.violations(text, {}, {})
    assert _first(text, folder) == "e"
    data["entries"] = keep + [last]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert check.violations(text, {}, {}) == []
    path.write_text(original, encoding="utf-8")
    assert check.violations(text, {}, {}) == []


def test_ac4_an_entry_without_komys_reference_does_not_open_the_gate(folder):
    path = folder / "trigger_list.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in data["entries"]:
        if entry["language"] == "en" and entry.get("group") == "money":
            entry.pop("reference")
    path.write_text(json.dumps(data), encoding="utf-8")
    assert _first("Sell your eggs in the fifth month", folder) == "e"


@pytest.mark.parametrize("name, text", [
    ("time_words", "Sell your eggs in the fifth month"),
    ("ordinal_phrases", "Keep a first aid box near the house"),
    ("trigger_list", "Sell your eggs in the fifth month")])
def test_ac4_a_missing_or_damaged_file_lets_nothing_through(name, text, folder):
    assert _first(text, folder) is None
    (folder / f"{name}.json").write_text("{not json", encoding="utf-8")
    assert _first(text, folder) in ("a", "b", "e")
    (folder / f"{name}.json").unlink()
    assert _first(text, folder) in ("a", "b", "e")


# ------------------------------------------------------------------- AC5

LEAKS = [
    "Your hens give eggs right up to the ninetieth week",
    "Get the chicks their shots in the second week",
    "Ukishalipa, anza kufuga mwezi wa pili",
]


@pytest.mark.parametrize("text", LEAKS)
def test_ac5_the_stated_reach_is_shown(text, folder, use):
    assert _first(text, folder) is None
    assert check.violations(text, {}, {}) == []


def test_ac5_a_short_form_not_in_the_list_cuts_the_trigger_off(tmp_path):
    entries = [e for e in madeup.trigger_entries() if e["words"] != "etc."]
    folder = madeup.write(tmp_path, triggers=entries)
    assert _first("Buy the feed and vaccines etc. in the second week", folder) is None


def test_ac5_a_number_next_to_a_passed_timing_is_still_read(folder, use):
    assert "number" in check.violations("Sell in the fifth week, 3 times", {}, {})
    assert "number" in check.violations("Sell in the fifth week, three times", {}, {})
    assert "number" in check.violations("Uza mwezi wa tano mara tatu", {}, {})
    assert check.violations("Sell in the fifth week, twice a day", {}, {}) != []


def test_ac5_a_passed_timing_is_taken_out_for_the_number_read_only(folder, use):
    # the ordinal word is a number word for the reader; once passed it is no longer read
    assert check.violations("Sell your broilers in the fourth week", {}, {}) == []
    # but a listed word beside it is still refused
    assert check.violations("Sell your broilers in the fourth week with the first dose", {}, {}) != []


# ------------------------------------------------------------------- AC6

def test_ac6_the_shipped_lists_are_empty_and_the_release_reads_only_them():
    assert check.REVIEWED_DIR == check.LISTS_DIR
    # T-075 (TASK-046): the lists now hold komy's approved entries (build guard: his reference on each)
    assert review.problems() == []
    for name in ("time_words", "ordinal_phrases", "trigger_list"):
        assert review.load(name)["entries"]
    for path in APPS.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "planner_t072_madeup_lists" not in source, path
        assert "t072" not in source, path
    assert not any(APPS.glob("lists/*madeup*"))


SHIPPED = SHOWN + AMOUNT + UNCLEAR + [text for text, _ in TRIGGERED] + LEAKS


@pytest.mark.parametrize("text", SHIPPED)
def test_ac6_with_the_shipped_lists_every_ordinal_is_withheld(text, tmp_path):
    # T-075 (TASK-046): with lists that approve nothing every ordinal is withheld (as before);
    # with komy's filed lists it is withheld unless the text holds an approved time word, phrase
    # or step opener, which is the only way one is let through.
    for name in ("time_words", "ordinal_phrases", "trigger_list"):
        (tmp_path / f"{name}.json").write_text(
            '{"approval": {"status": "unchecked", "note": "empty"}, "en": [], "sw": [], "entries": []}\n',
            encoding="utf-8")
    items = check.judge_ordinals(text, directory=tmp_path)
    assert items
    assert all(reason in ("a", "b", "e") for _, reason in items), items
    assert "ordinal" in check.violations(text, {}, {}, directory=tmp_path)
    filed = check.judge_ordinals(text)
    if not any(reason is not None for _, reason in filed):
        approved = [e["words"].lower() for name in ("time_words", "ordinal_phrases")
                    for e in review.load(name)["entries"]]
        assert any(word in text.lower() for word in approved), text
    else:
        assert "ordinal" in check.violations(text, {}, {})


def test_ac6_the_shipped_lists_give_each_ordinal_a_withholding_sub_reason(tmp_path):
    # T-075 (TASK-046): the sub-reasons are read with lists that approve nothing; with the filed
    # lists the first text sits next to the approved time word "month" and is shown.
    for name in ("time_words", "ordinal_phrases", "trigger_list"):
        (tmp_path / f"{name}.json").write_text(
            '{"approval": {"status": "unchecked", "note": "empty"}, "en": [], "sw": [], "entries": []}\n',
            encoding="utf-8")
    assert check.ordinal_subreason("Sell your eggs in the fifth month", directory=tmp_path) == "a"
    assert check.ordinal_subreason("Sell every sixth week", directory=tmp_path) == "b"
    assert check.ordinal_subreason("Sell your eggs in the fifth month") is None
    assert check.ordinal_subreason("Sell every sixth week") == "b"


# ------------------------------------------------------------------- AC7

UNITS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth"]
TEENS = ["tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth",
         "seventeenth", "eighteenth", "nineteenth"]
TENS = {"twenty": "twentieth", "thirty": "thirtieth", "forty": "fortieth", "fifty": "fiftieth",
        "sixty": "sixtieth", "seventy": "seventieth", "eighty": "eightieth", "ninety": "ninetieth"}


def _english_ordinals():
    words = UNITS + TEENS
    for tens, ordinal in TENS.items():
        words.append(ordinal)
        words += [f"{tens}-{unit}" for unit in UNITS]
    return words + ["hundredth", "thousandth", "millionth", "nth", "umpteenth"]


@pytest.mark.parametrize("word", _english_ordinals())
def test_ac7_every_english_ordinal_is_found_in_a_sentence(word):
    sentence = f"Please watch the {word} thing closely."
    assert check.judge_ordinals(sentence), word
    assert check.ordinal_subreason(sentence) == "a"
    assert "ordinal" in check.violations(sentence, {}, {})


def test_ac7_the_swahili_forms_are_found_in_a_sentence():
    concords = json.loads((check.LISTS_DIR / "ordinals.json").read_text(encoding="utf-8"))
    forms = [f"{c} {n}" for c in concords["sw_concord"] for n in concords["sw_number"]]
    forms += [f"{c} {n}" for c in concords["sw_concord"] for n in ("moja", "mbili", "laki")]
    forms += ["kwanza", "pili", "ya pili", "la kwanza"]
    assert len(forms) > 150
    for form in forms:
        sentence = f"Tazama kitu {form} vizuri."
        assert check.ordinal_subreason(sentence) == "a", form
        assert "ordinal" in check.violations(sentence, {}, {}), form


def test_ac7_the_fixed_marker_sets_hold_at_least_the_adr_words():
    assert {"a", "an", "another", "every", "each", "per"} <= set(check._COUNT_MARKERS_BEFORE)
    assert "of" in check._COUNT_MARKERS_AFTER
    assert "kila" in check._COUNT_MARKERS_SW


@pytest.mark.parametrize("marker", ["a", "an", "another", "every", "each", "per", "EVERY", "Each"])
def test_ac7_each_english_marker_makes_an_ordinal_an_amount(marker, folder):
    assert _first(f"Sell {marker} second week", folder) == "b"
    assert _first(f"Sell {marker}\nsecond week", folder) == "b"
    assert _first(f"Sell {marker} \"second week\"", folder) == "b"


def test_ac7_the_after_marker_and_the_swahili_marker(folder):
    assert _first("Keep the third of the floor bare", folder) == "b"
    assert _first("Keep the third\nof the floor bare", folder) == "b"
    assert _first("Uza kila mwezi wa tano", folder) == "b"
    assert _first("Uza KILA wiki ya pili", folder) == "b"


# ------------------------------------------------------------ other rules

def test_the_time_word_must_follow_directly_on_one_line(folder):
    assert _first("Sell in the fifth\nweek", folder) == "a"
    assert _first("Sell in the fifth  week", folder) is None
    assert _first("Sell in the fifth\tweek", folder) is None
    assert _first("Sell in the fifth weeks", folder) == "a"
    assert _first("Sell in the fifth {birds} week", folder, marks={"birds": False}) == "a"
    assert _first("Uza mwezi wa\ntano", folder) == "a"
    assert _first("Uza mwezi\nwa tano", folder) == "a"


def test_an_ordinal_phrase_lets_through_only_its_own_words(folder):
    assert _first("Keep a first aid box. The first eggs come soon.", folder) == "a"
    assert _first("A FIRST AID box", folder) is None
    assert _first("first\naid", folder) == "a"  # one line only (Q-202)


def test_a_phrase_does_not_hide_a_trigger_inside_it(tmp_path, monkeypatch):
    entries = madeup.phrase_entries() + [
        {"words": "first dose", "language": "en", "match_kind": "whole_word", "mark": "phrase",
         "reference": dict(madeup.REF)}]
    folder = madeup.write(tmp_path, phrases=entries)
    monkeypatch.setattr(check, "REVIEWED_DIR", folder)
    assert _first("Keep the first dose safe", folder) is None
    assert "dose" in check.violations("Keep the first dose safe", {}, {})


def test_the_ordinal_in_a_phrase_leaves_a_word_gap(folder):
    # "first aid" taken out leaves a gap: "fifth" and "week" never join across it
    assert _first("the fifth first aid week", folder) == "a"


def test_both_languages_time_words_are_kept_apart(folder):
    assert _first("Sell in the fifth mwezi", folder) == "a"
    assert _first("Uza wiki wa tano", folder) is None


def test_the_judgement_is_by_the_ordinal_in_each_sentence(folder):
    items = _judge("Sell it in the fourth week. Add a second drinker.", folder)
    assert [reason for _, reason in items] == [None, "b"]


def test_the_cost_per_check_is_small(folder, use):
    import time
    start = time.perf_counter()
    for _ in range(200):
        check.violations("Sell your broilers in the fourth week and keep a first aid box.", {}, {})
    assert (time.perf_counter() - start) / 200 < 0.05


# ------------------------------------------------- review loop 1 (pass 2)

def test_a_swahili_ordinal_split_by_a_line_break_is_judged_as_swahili(folder):
    assert check._SW_ORDINAL_FORM.fullmatch("wa\ntano")
    assert check._SW_ORDINAL_FORM.fullmatch("wa tano")
    # letting words through reads one line only (Q-202): a split pair is no timing
    assert _judge("Uza mayai mwezi wa\ntano", folder) == [("wa\ntano", "a")]
    assert _judge("Uza mayai mwezi ya\npili", folder) == [("pili", "a")]
    # on one line it is the timing as before, and a trigger still withholds it
    assert _judge("Uza mayai mwezi wa tano", folder) == [("wa tano", None)]
    assert _judge("Uza mayai mwezi wa tano na dawa", folder) == [("wa tano", "c")]
    assert _judge("Uza mayai mwezi ya pili", folder) == [("pili", None)]
    # the split form is found and withheld without any list
    assert check.ordinal_subreason("Uza mayai wa\ntano") == "a"
    assert "ordinal" in check.violations("Uza mayai mwezi wa\ntano", {}, {})
    assert _first("Uza mayai kila wiki ya\npili", folder) == "a"


def test_a_hyphen_joined_ordinal_is_judged_at_its_real_place(folder):
    # the twin-only ordinal ("sec-ond") is withheld under (a) ...
    assert _judge("Add the sec-ond drinker", folder) == [("second", "a")]
    assert check.ordinal_subreason("Add the sec-ond drinker") == "a"
    # ... but never takes the first-refused slot ahead of an earlier real ordinal
    text = "Sell every sixth week and the sec-ond one"
    assert _judge(text, folder) == [("sixth", "b"), ("second", "a")]
    assert _first(text, folder) == "b"
    text = "Sell in the fifth week. Add a fir-st drinker, the first eggs."
    assert [reason for _, reason in _judge(text, folder)] == [None, "a", "a"]
    # a plain ordinal that passes does not hide a twin one of the same word
    assert _first("Sell in the fifth week, then the fif-th one", folder) == "a"
    assert "ordinal" in check.violations("Sell in the fifth week, then the fif-th one", {}, {})


def test_the_sentence_split_and_the_trigger_search_share_one_reading():
    plain = check._same_length_ellipsis
    text = "Vaccinate the chicks...Sell in the fourth week. Next one!"
    spans = check._sentence_spans(plain(text), None)
    assert [text[a:b] for a, b in spans] == [
        "Vaccinate the chicks...Sell in the fourth week.", " Next one!", ""]
    assert len(plain(text)) == len(text)
    assert check._sentence_spans(plain("A... b. C"), None) == [(0, 7), (7, 9)]
