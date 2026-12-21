"""TASK-042 (T-071): the reviewed word lists as data, and the money mark.

AC1 the five files and their entries; AC2 the three build refusals; AC3 the
pins; AC4 the overlap listing; AC5 the money mark. AC6 (no farmer-visible
change) is the rest of the suite staying green and unedited. Offline, made-up
text only (CON-004); the made-up folders and slot lists live in tmp folders.
"""
import json
import shutil

import pytest

from apps.planner import check, list_review as review, plans

LISTS = review.LISTS_DIR

# Reviewed files, pinned: the sha256 of each file's bytes. Changing a list
# without changing its pin fails the build; changing the pin is the reviewed
# step, and the scored NFR-006 run (test_planner_check.py) runs in the same
# build. The first two pins are the ones in test_planner_task026.py and
# test_planner_t067_safe_phrases.py.
PINS = {
    "allow_list": "d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d",
    "safe_phrases": "2620feaee7ecc7bf918998574ee17220432c35187817d2373a4f2bc6d51d9aec",
    "time_words": "19208845c57a24fca21567f15f4e8dbf7d4036e188d59e66dc5ce6905aaa0579",
    "ordinal_phrases": "52f6b3ec6d7cc0f13a30f3cf9cfd24c06114152e195bf3c45ee62450676ed504",
    "trigger_list": "a53a82f65d8d07a276db030242bf953c1324ae28e5bc2b99bd09bf360978b7f7",
}

ALLOW_EN = ["at once", "once the", "once you", "once they", "once your", "one by one",
            "for one thing", "double-check", "double-checked", "double-checking", "think twice"]
ALLOW_SW = ["mara moja", "moja kwa moja", "kila moja", "moja moja"]
SAFE_EN = ["no profit is guaranteed", "no income is guaranteed", "no result is guaranteed",
           "not guaranteed", "no guarantee", "cannot promise you", "can not promise you",
           "do not promise you"]
SAFE_SW = ["hakuna uhakika wa faida", "hakuna dhamana", "hakuna ahadi ya faida"]

REF = {"by": "komy", "date": "2026-12-18",
       "record": "Q-901 (komy 2026-12-18: \"Yes, allow it\"), invented for these checks"}


def _entry(words, lang="en", **more):
    return {"words": words, "language": lang, "match_kind": "whole_word",
            "reference": dict(REF), **more}


@pytest.fixture
def folder(tmp_path):
    """A made-up copy of the five reviewed files, ready to be changed."""
    for name in review.REVIEWED_LISTS:
        shutil.copy(LISTS / f"{name}.json", tmp_path / f"{name}.json")
    return tmp_path


def _edit(folder, name, change):
    path = folder / f"{name}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _add(folder, name, entry):
    def change(data):
        data["entries"].append(entry)
        data[entry["language"]].append(entry["words"])
    _edit(folder, name, change)


# ------------------------------------------------------------------- AC1

def test_ac1_the_shipped_files_pass_every_build_check():
    assert review.problems() == []


@pytest.mark.parametrize("name", review.REVIEWED_LISTS)
def test_ac1_every_entry_holds_its_fields(name):
    data = review.load(name)
    assert set(data) == {"approval", "en", "sw", "entries"}
    for entry in data["entries"]:
        assert entry["words"] and entry["language"] in ("en", "sw")
        assert entry["match_kind"] in ("whole_word", "word_part")
        assert entry["reference"]["record"] and entry["reference"]["date"]
    for lang in ("en", "sw"):
        assert data[lang] == [e["words"] for e in data["entries"] if e["language"] == lang]


def test_ac1_the_allow_list_holds_exactly_the_approved_entries():
    data = review.load("allow_list")
    assert data["en"] == ALLOW_EN and data["sw"] == ALLOW_SW
    assert len(data["entries"]) == 15
    assert "one another" not in data["en"]
    assert check._ALLOW["en"] == ALLOW_EN and check._ALLOW["sw"] == ALLOW_SW
    assert check._ALLOW["approval"]["status"] == "unchecked"
    records = {e["words"]: e["reference"]["record"] for e in data["entries"]}
    for words in ("at once", "mara moja"):
        assert "Q-106" in records[words] and "Q-184" in records[words]
    for words in ALLOW_EN[1:] + ALLOW_SW[1:]:
        assert "T-069 proposal row E" in records[words] and "2026-12-18" in records[words]


def test_ac1_the_safe_phrase_list_holds_exactly_t067s_entries():
    data = review.load("safe_phrases")
    assert data["en"] == SAFE_EN and data["sw"] == SAFE_SW
    assert len(data["entries"]) == 11
    for entry in data["entries"]:
        assert "T-067" in entry["reference"]["record"] and "Q-197" in entry["reference"]["record"]


@pytest.mark.parametrize("name", ["time_words", "ordinal_phrases", "trigger_list"])
def test_ac1_the_three_new_lists_hold_only_entries_komy_approved(name):
    # T-075 (TASK-046): the lists were filed on komy's word; each entry carries his reference
    data = review.load(name)
    assert data["entries"] and review.problems() == []
    assert data["en"] == [e["words"] for e in data["entries"] if e["language"] == "en"]
    assert data["sw"] == [e["words"] for e in data["entries"] if e["language"] == "sw"]
    assert all(e["reference"]["by"] == "komy" for e in data["entries"])
    assert data["approval"]["status"] == "unchecked"


def test_ac1_the_trigger_and_ordinal_phrase_fields_are_checked(folder):
    _add(folder, "trigger_list", _entry("vaccine", group="health"))
    _add(folder, "ordinal_phrases", _entry("in the end", mark="phrase"))
    assert review.problems(folder) == []
    _add(folder, "trigger_list", _entry("price"))
    _add(folder, "ordinal_phrases", _entry("at the end"))
    found = review.problems(folder)
    assert any("trigger_list.json: entry 'price' has no trigger group" in line for line in found)
    assert any("ordinal_phrases.json: entry 'at the end' is not marked" in line for line in found)


# ------------------------------------------------------------------- AC2

@pytest.mark.parametrize("name", review.REVIEWED_LISTS)
def test_ac2_an_entry_without_a_reference_fails_naming_file_and_entry(folder, name):
    entry = _entry("made up words")
    if name == "trigger_list":
        entry["group"] = "money"
    if name == "ordinal_phrases":
        entry["mark"] = "phrase"
    del entry["reference"]
    _add(folder, name, entry)
    assert review.problems(folder) == [f"{name}.json: entry 'made up words' has no approval reference"]


def _bad_reference(folder, **change):
    _add(folder, "allow_list", _entry("made up words", reference={**REF, **change}))
    return review.problems(folder)


def test_ac2_a_reference_that_is_not_an_object_fails(folder):
    _add(folder, "allow_list", _entry("made up words", reference="Q-106"))
    assert review.problems(folder) == ["allow_list.json: entry 'made up words' has no approval reference"]


@pytest.mark.parametrize("by", ["", " ", "Komy", "komy ", "claude", "the building team", None, 7])
def test_ac2_a_reference_not_by_komy_fails(folder, by):
    assert _bad_reference(folder, by=by) == [
        "allow_list.json: entry 'made up words' approval reference: by is not 'komy'"]


def test_ac2_a_reference_without_by_fails(folder):
    reference = {"date": REF["date"], "record": REF["record"]}
    _add(folder, "allow_list", _entry("made up words", reference=reference))
    assert review.problems(folder) == [
        "allow_list.json: entry 'made up words' approval reference: by is not 'komy'"]


@pytest.mark.parametrize("date", ["", " ", "y", "2026-13-01", "2026-02-30", "18-12-2026",
                                  "2026-1-5", "2026/12/18", "2026-12-18T10:00", " 2026-12-18", None, 20261218])
def test_ac2_a_reference_without_a_real_date_fails(folder, date):
    assert _bad_reference(folder, date=date) == [
        "allow_list.json: entry 'made up words' approval reference: date is not a real date (YYYY-MM-DD)"]


@pytest.mark.parametrize("record", ["", " ", "x", "ok", "Q-106", "short one", None, 5])
def test_ac2_a_blank_or_very_short_record_fails(folder, record):
    assert _bad_reference(folder, record=record) == [
        "allow_list.json: entry 'made up words' approval reference: "
        "record is blank or shorter than 12 characters"]


@pytest.mark.parametrize("record", ["TODO", "TODO fill in the record later", "to be decided TBD",
                                    "n/a for now, see later", "xxxxxxxxxxxxxxxx", "placeholder record text",
                                    "made-up reference for a test copy", "a made up record here",
                                    "test record for the entry", "unknown source of approval"])
def test_ac2_a_placeholder_record_fails(folder, record):
    found = _bad_reference(folder, record=record)
    assert found and all(line.startswith("allow_list.json: entry 'made up words' approval reference: record")
                         for line in found)


def test_ac2_every_failing_part_is_named(folder):
    assert _bad_reference(folder, by="claude", date="soon", record="TODO") == [
        "allow_list.json: entry 'made up words' approval reference: by is not 'komy'",
        "allow_list.json: entry 'made up words' approval reference: date is not a real date (YYYY-MM-DD)",
        "allow_list.json: entry 'made up words' approval reference: record is blank or shorter than 12 characters"]


@pytest.mark.parametrize("name", ["allow_list", "safe_phrases"])
def test_ac2_a_word_part_match_kind_fails_in_the_whole_word_lists(folder, name):
    entry = _entry("made up words")
    entry["match_kind"] = "word_part"
    _add(folder, name, entry)
    assert review.problems(folder) == [
        f"{name}.json: entry 'made up words' has match kind word_part; this list takes whole_word only"]


def test_ac2_a_word_part_match_kind_is_allowed_in_the_other_lists(folder):
    entry = _entry("vaccin", group="health")
    entry["match_kind"] = "word_part"
    _add(folder, "trigger_list", entry)
    assert review.problems(folder) == []


@pytest.mark.parametrize("name", review.REVIEWED_LISTS)
def test_ac2_a_file_that_is_not_an_object_fails_named(folder, name):
    (folder / f"{name}.json").write_text("[]", encoding="utf-8")
    assert review.problems(folder) == [f"{name}.json: the file is not a JSON object"]


@pytest.mark.parametrize("name", review.REVIEWED_LISTS)
@pytest.mark.parametrize("entries", ["words", {"a": 1}, None])
def test_ac2_entries_that_are_not_a_list_fail_named(folder, name, entries):
    _edit(folder, name, lambda data: data.update(entries=entries))
    assert f"{name}.json: no entries list" in review.problems(folder)


def test_ac2_a_malformed_time_word_list_does_not_crash_the_ordinal_check(folder):
    _edit(folder, "time_words", lambda data: data.update(entries="words"))
    _add(folder, "ordinal_phrases", _entry("first week", mark="phrase"))
    assert review.problems(folder, offered_time_words=["week"]) == [
        "time_words.json: no entries list",
        "ordinal_phrases.json: entry 'first week' holds a word of the time-word list"]


def test_ac2_the_shipped_references_pass_the_rule():
    for name in review.REVIEWED_LISTS:
        for entry in review.load(name)["entries"]:
            assert review._reference_problems(entry["reference"]) == []


@pytest.mark.parametrize("words,lang", [("first of all", "en"), ("kwanza kabisa", "sw"),
                                        ("twenty-first day", "en"), ("wa tano", "sw")])
def test_ac2_an_allow_list_entry_holding_an_ordinal_fails(folder, words, lang):
    _add(folder, "allow_list", _entry(words, lang))
    assert review.problems(folder) == [f"allow_list.json: entry {words!r} holds an ordinal"]


def test_ac2_an_ordinal_phrase_holding_an_approved_time_word_fails(folder):
    _add(folder, "time_words", _entry("week"))
    _add(folder, "ordinal_phrases", _entry("first week", mark="phrase"))
    _add(folder, "ordinal_phrases", _entry("first of all", mark="step_opener"))
    assert review.problems(folder) == [
        "ordinal_phrases.json: entry 'first week' holds a word of the time-word list"]


def test_ac2_an_ordinal_phrase_holding_an_offered_time_word_fails(folder):
    # T-075 (TASK-046): "month" is now an approved time word, so a word not yet on the list is offered
    _add(folder, "ordinal_phrases", _entry("first fortnight", mark="phrase"))
    assert review.problems(folder) == []
    assert review.problems(folder, offered_time_words=["fortnight"]) == [
        "ordinal_phrases.json: entry 'first fortnight' holds a word of the time-word list"]


def test_ac2_a_list_that_differs_from_its_entries_fails(folder):
    _edit(folder, "allow_list", lambda data: data["en"].append("sneaked in"))
    assert review.problems(folder) == ["allow_list.json: the en list and the entries differ"]


# ------------------------------------------------------------------- AC3

def test_ac3_every_file_matches_its_pin():
    assert review.pin_failures(PINS) == []
    assert review.fingerprint("allow_list") == check.ALLOW_LIST_FINGERPRINT


@pytest.mark.parametrize("name", review.REVIEWED_LISTS)
def test_ac3_one_changed_byte_in_any_file_fails_the_pin(folder, name):
    assert review.pin_failures(PINS, folder) == []
    path = folder / f"{name}.json"
    path.write_bytes(path.read_bytes() + b" ")
    assert review.pin_failures(PINS, folder) == [f"{name}.json: fingerprint differs from its pin"]


@pytest.mark.parametrize("name", review.REVIEWED_LISTS)
def test_ac3_a_struck_entry_fails_the_pin(folder, name):
    _edit(folder, name, lambda data: data["entries"].append(
        _entry("struck words", struck=True, reference={"record": "x", "date": "y"})))
    assert review.pin_failures(PINS, folder) == [f"{name}.json: fingerprint differs from its pin"]


def test_ac3_a_changed_word_fails_the_pin(folder):
    path = folder / "safe_phrases.json"
    path.write_bytes(path.read_bytes().replace(b"no guarantee", b"no guarantee."))
    assert len(review.pin_failures(PINS, folder)) == 1


# ------------------------------------------------------------------- AC4

def test_ac4_first_dose_is_listed_with_dose_from_the_dose_list():
    # T-075 (TASK-046): "dose" is also an approved trigger entry now
    assert review.overlap("first dose", "ordinal_phrases") == {"dose": ["dose", "trigger_list"]}


def test_ac4_an_entry_holding_no_listed_word_is_listed_with_none():
    assert review.overlap("in the end", "ordinal_phrases") == {}


def test_ac4_a_word_held_by_another_reviewed_list_is_listed(folder):
    _add(folder, "time_words", _entry("fortnight"))
    assert review.overlap("every fortnight", "ordinal_phrases", folder) == {
        "fortnight": ["time_words"]}
    assert review.overlap("every fortnight", "time_words", folder) == {}


def test_ac4_a_hyphen_twin_phrase_is_read_as_the_token_path_reads_it(folder):
    # A hyphenated entry: the phrase path finds it in the text or in
    # its joined twin, the way check._seen does.
    _add(folder, "time_words", _entry("half-day"))
    assert review.overlap("a half day", "ordinal_phrases", folder) == {
        "half": ["time_words"], "day": ["time_words"]}
    assert review.overlap("a half-day", "ordinal_phrases", folder) == {
        "half": ["time_words"], "day": ["time_words"]}


def test_ac4_a_word_inside_a_phrase_of_another_list_is_listed():
    found = review.overlap("pay back soon", "allow_list")
    # T-075 (TASK-046): "pay" is also an approved trigger entry now
    assert found["pay"] == ["payback_claim", "trigger_list"] and found["back"] == ["payback_claim"]
    assert "soon" not in found


# ------------------------------------------------------------------- AC5

MONEY_SOURCES = ("money_count", "price_table", "money_table", "typed_budget", "money_month")


def test_ac5_every_real_slot_carries_a_mark_from_its_source():
    slots = review.slot_list()
    assert set(slots) == set(plans._SLOTS) | {"warmth_method"}
    assert review.slot_marks() == {
        "land_length": False, "land_width": False, "asked": False, "birds": False,
        "budget": True, "warmth_method": False}
    assert review.slot_list_problems() == []


@pytest.mark.parametrize("name", ["price", "cost", "income", "profit", "payback", "restock",
                                  "money_still_needed", "profit_month"])
@pytest.mark.parametrize("source", MONEY_SOURCES)
def test_ac5_made_up_money_slots_are_marked_money(name, source):
    slots = {name: {"source": source, "fill": "three_case"}}
    assert review.slot_marks(slots) == {name: True}
    assert review.slot_list_problems(slots) == []


def test_ac5_a_slot_with_a_source_the_build_cannot_classify_is_money():
    slots = {"mystery": {"source": "something_new", "fill": "text"},
             "empty": {"source": None, "fill": "text"}}
    assert review.slot_marks(slots) == {"mystery": True, "empty": True}


def test_ac5_a_new_real_output_key_is_money_until_classified(monkeypatch):
    monkeypatch.setitem(plans._SLOTS, "extra", "extra_total")
    assert review.slot_marks()["extra"] is True
    assert review.slot_list_problems() == ["slot 'extra' has a fill the build does not know"]


@pytest.mark.parametrize("fill", ["single_case", "single_price"])
def test_ac5_a_single_case_or_single_price_slot_fails_the_build(fill):
    slots = {"fine": {"source": "money_count", "fill": "three_case"},
             "lone": {"source": "price_table", "fill": fill}}
    assert review.slot_list_problems(slots) == [f"slot 'lone' fills with a {fill.replace('_', ' ')}"]


def test_ac5_a_two_ended_slot_passes():
    assert review.slot_list_problems({"range": {"source": "money_count", "fill": "two_ended"}}) == []


def test_ac5_the_slot_list_contract_is_unchanged():
    assert plans._SLOTS == {"land_length": "land_length", "land_width": "land_width",
                            "asked": "asked_total", "birds": "birds_total", "budget": "budget"}
