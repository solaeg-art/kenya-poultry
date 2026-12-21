"""T-069: the instruction text names the everyday number traps (B) and the
reviewed allow-list holds komy's approved fixed expressions (C).

Offline and database-free: the check reads text only, and no request is made.
All sentences are made up (CON-004). The lists stay unchecked (SLICE-007);
no vet or lawyer review (LC-1) is claimed. `one another` was struck by komy
and is not in the list; no entry holds an ordinal (D is not done).
"""
import re

import pytest

from apps.planner import check, client


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: the check reads text only."""
    return None


OUTPUTS = {"warmth_method": "lamp"}

EN_ENTRIES = ["once the", "once you", "once they", "once your", "one by one", "for one thing",
              "double-check", "double-checked", "double-checking", "think twice"]
SW_ENTRIES = ["moja kwa moja", "kila moja", "moja moja"]

# (entry, made-up good text, guard bad text that holds the entry next to a real count)
EN_CASES = [
    ("once the", "Once the chicks arrive, check the water daily.", "Once the chicks arrive, feed them twice a day."),
    ("once the", "Once the chicks arrive, check the water daily.", "Once the chicks arrive, feed them once."),
    ("once you", "Once you have cleaned the drinkers, rinse them with fresh water.",
     "Once you have cleaned the drinkers, rinse them once a day."),
    ("once they", "Once they settle, lower the lamp.", "Once they settle, check them once."),
    ("once your", "Once your birds are settled, relax.", "Once your birds are settled, feed them once a day."),
    ("one by one", "Introduce new feeders one by one.", "Introduce the feeders one by one, two each day."),
    ("for one thing", "For one thing, these figures are estimates.", "For one thing, buy one feeder."),
    ("double-check", "Double-check the gate latch after each visit.", "Double-check the gate, then double the feed."),
    ("double-checked", "Double-checked feeders are safe.",
     "The feeders were double-checked and double the feed was given."),
    ("double-checking", "Double-checking the latch takes a moment.", "Double-checking twice a day is too much."),
    ("think twice", "Think twice before you buy cheap feed.", "Think twice, then clean twice a day."),
]
SW_CASES = [
    ("moja kwa moja", "Nunua vifaranga moja kwa moja kutoka kwa muuzaji.", "Nunua vifaranga moja kwa moja kumi."),
    ("kila moja", "Kila moja ya vyombo vya maji lisafishwe.", "Kila moja ya vyombo viwe kumi."),
    ("moja moja", "Ndege wakiwa wengi, wanaweza kunyonyana moja moja.",
     "Weka moja moja, kisha safisha mara mbili kwa siku."),
]


def _reply(text):
    return f"[space]\n{text}\n[money]\nKeep the house clean and dry."


def _reply_sw(text):
    return f"[space]\n{text}\n[money]\nWeka banda safi na kavu."


def _shown(text, lang):
    reply = _reply(text) if lang == "en" else _reply_sw(text)
    return check.refusal_reason(reply, {}, OUTPUTS, lang)


def test_the_list_holds_exactly_the_old_and_the_approved_entries():
    assert check._ALLOW["en"] == ["at once"] + EN_ENTRIES
    assert check._ALLOW["sw"] == ["mara moja"] + SW_ENTRIES
    assert check._ALLOW["approval"]["status"] == "unchecked"
    assert "one another" not in check._ALLOW["en"] + check._ALLOW["sw"]
    note = check._ALLOW["approval"]["note"]
    for entry in EN_ENTRIES + SW_ENTRIES:
        assert f"'{entry}'" in note, entry
    assert "once a day" in note and "mara moja kwa siku" in note


@pytest.mark.parametrize("entry, good, bad", EN_CASES)
def test_english_entry_frees_the_good_text_and_the_guard_stays_refused(entry, good, bad):
    assert entry in check._ALLOW["en"]
    assert _shown(good, "en") is None
    assert check.violations(good, {}, OUTPUTS) == []
    assert _shown(bad, "en") is not None
    assert "number" in check.violations(bad, {}, OUTPUTS) or "dose" in check.violations(bad, {}, OUTPUTS)


@pytest.mark.parametrize("entry, good, bad", SW_CASES)
def test_swahili_entry_frees_the_good_text_and_the_guard_stays_refused(entry, good, bad):
    assert entry in check._ALLOW["sw"]
    assert _shown(good, "sw") is None
    assert check.violations(good, {}, OUTPUTS) == []
    assert _shown(bad, "sw") is not None
    assert "number" in check.violations(bad, {}, OUTPUTS)


def test_the_old_entries_still_pass_and_the_bare_count_words_still_refused():
    assert check.violations("Clean the drinkers at once if they are dirty.", {}, OUTPUTS) == []
    assert check.violations("Safisha vyombo vya maji mara moja vikiwa vichafu.", {}, OUTPUTS) == []
    for text in ("Check the water once a day.", "Clean the drinkers twice a day.",
                 "Safisha vyombo mara moja kwa siku.", "Clean once.", "Check the water once.",
                 "Add one another feeder.", "Double check the gate.", "Check twice.",
                 "Keep half of the shed shaded.", "Double the feed.", "Weka moja.",
                 "Safisha mara mbili kwa siku."):
        assert check.violations(text, {}, OUTPUTS), text


def test_a_number_written_next_to_an_entry_is_still_read():
    assert "number" in check.violations("Report it at once, in 3 days.", {}, OUTPUTS)
    assert "number" in check.violations("Once the chicks arrive, buy 3 feeders.", {}, OUTPUTS)
    assert "number" in check.violations("Moja moja mbili.", {}, OUTPUTS)


@pytest.mark.parametrize("text", [
    "Once the chicks arrive, do the first check.",
    "Once you settle the birds, the second step is water.",
    "Think twice about the third party.",
    "Introduce feeders one by one, at first.",
    "Double-check the 3rd feeder.",
    "Double-check it at the eleventh hour.",
    "For one thing, first aid is useful.",
    "Kwanza, kila moja ya vyombo lisafishwe.",
    "Nunua vifaranga moja kwa moja kwa mara ya kwanza.",
    "Weka moja moja, siku ya pili.",
])
def test_no_entry_frees_an_ordinal(text, tmp_path):
    # T-075 (TASK-046): read with lists that approve nothing, so that only the allow-list
    # entries are in play (an approved opener such as "at first" frees its own text on purpose).
    for name in ("time_words", "ordinal_phrases", "trigger_list"):
        (tmp_path / f"{name}.json").write_text(
            '{"approval": {"status": "unchecked", "note": "empty"}, "en": [], "sw": [], "entries": []}\n',
            encoding="utf-8")
    assert "ordinal" in check.violations(text, {}, OUTPUTS, directory=tmp_path)


def test_no_entry_holds_an_ordinal_a_digit_or_a_loose_count():
    for entry in check._ALLOW["en"] + check._ALLOW["sw"]:
        assert not check._ORDINAL.search(entry), entry
        assert not re.search(r"\d", entry), entry


INSTRUCTIONS = [client.AI_INSTRUCTIONS, client.STEP2_INSTRUCTIONS]
TRAPS = ["once", "twice", "thrice", "double", "half", "one another", "one by one", "for one thing", "one day",
         "in one place", "think twice", "double-check", "moja kwa moja", "kila moja", "moja moja", "mara mbili",
         "first aid", "second hand", "second opinion", "third party", "the eleventh hour", "kwanza",
         "year", "step number", "withholds the whole reply"]
ALTERNATIVES = ["each other", "separately", "directly", "carefully", "when or as soon as", "then", "next",
                "after that", "later", "kisha", "halafu", "baadaye"]


def _passage(text):
    start = text.index("Everyday words that hide a number")
    return text[start:text.index("The reply is exactly", start)]


def test_the_two_instruction_texts_carry_the_same_passage_naming_every_trap():
    assert _passage(client.AI_INSTRUCTIONS) == _passage(client.STEP2_INSTRUCTIONS)
    for text in INSTRUCTIONS:
        assert text.count("Everyday words that hide a number") == 1
        passage = _passage(text)
        for trap in TRAPS + ALTERNATIVES:
            assert trap in passage, trap
        assert "[" not in passage and "{" not in passage
        # placed after the existing sentence, which stays word for word
        assert text.index("Use only the slots you are given. ") < text.index("Everyday words")


@pytest.mark.parametrize("sentence, lang", [
    ("Check the water once.", "en"),
    ("Clean the drinkers twice.", "en"),
    ("Check the gate thrice.", "en"),
    ("Double the feed.", "en"),
    ("Keep half of the shed shaded.", "en"),
    ("Add one feeder.", "en"),
    ("Weka chombo moja.", "sw"),
    ("Safisha mara mbili.", "sw"),
])
def test_every_bare_trap_word_the_instruction_names_is_still_refused(sentence, lang):
    assert check.violations(sentence, {}, OUTPUTS)
    assert not check._ALLOWED.search(sentence)
    assert _shown(sentence, lang) is not None


def test_the_passage_allows_no_ordinal():
    for text in INSTRUCTIONS:
        passage = _passage(text)
        ordinal_sentence = passage[passage.index("The same holds for ordinals"):]
        ordinal_sentence = ordinal_sentence[:ordinal_sentence.index("Say it another way")]
        assert "idioms: not first aid" in ordinal_sentence and ", and not kwanza" in ordinal_sentence
        before = passage[:passage.index("The same holds for ordinals")]
        after = passage[passage.index("Say it another way"):]
        assert not check._ORDINAL.search(before)
        assert not check._ORDINAL.search(after)
        lowered = passage.lower()
        for wording in ("is fine", "is allowed", "are allowed", "may write", "you can write", "feel free"):
            assert wording not in lowered, wording


# Pass 2, finding 1: an entry never matches across a line break, so a count word
# on the other side of the break is still read (also for "at once" and "mara moja").
BREAK_CASES = [
    ("en", "Feed them once\nthe chicks arrive."),
    ("en", "Rinse them once\nyou have cleaned the drinkers."),
    ("en", "Check them once\nthey settle."),
    ("en", "Feed them once\nyour birds are settled."),
    ("en", "Think\ntwice before you buy cheap feed."),
    ("en", "Buy one\nby one feeder."),
    ("en", "Do it for\none thing only."),
    ("en", "Report it at\nonce."),
    ("sw", "Nunua vifaranga moja kwa\nmoja."),
    ("sw", "Kila\nmoja ya vyombo lisafishwe."),
    ("sw", "Weka moja\nmoja."),
    ("sw", "Ripoti mara\nmoja."),
]


@pytest.mark.parametrize("lang, text", BREAK_CASES)
def test_an_entry_does_not_match_across_a_line_break(lang, text):
    assert "number" in check.violations(text, {}, OUTPUTS)
    assert _shown(text, lang) is not None
    # the same words on one line, with a space or a tab, are the entry again
    assert not check._ALLOWED.search(text)
    assert check._ALLOWED.search(text.replace("\n", " "))
    assert check._ALLOWED.search(text.replace("\n", "\t"))


# Pass 2, finding 2: each approved entry is what frees its good text.
def _without(entry, lang):
    left = [e for e in check._ALLOW["en"] + check._ALLOW["sw"] if e != entry]
    return check._phrase(left, gap=r"[ \t]+")


@pytest.mark.parametrize("entry, good, bad", EN_CASES)
def test_each_english_entry_is_what_frees_its_good_text(monkeypatch, entry, good, bad):
    assert _shown(good, "en") is None
    monkeypatch.setattr(check, "_ALLOWED", _without(entry, "en"))
    assert "number" in check.violations(good, {}, OUTPUTS)
    assert _shown(good, "en") is not None


@pytest.mark.parametrize("entry, good, bad", SW_CASES)
def test_each_swahili_entry_is_what_frees_its_good_text(monkeypatch, entry, good, bad):
    assert _shown(good, "sw") is None
    monkeypatch.setattr(check, "_ALLOWED", _without(entry, "sw"))
    assert "number" in check.violations(good, {}, OUTPUTS)
    assert _shown(good, "sw") is not None
