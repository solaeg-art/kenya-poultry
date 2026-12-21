"""TASK-045 (T-074, AC2 and AC3): the pending texts, the v029 marks and the two scored runs.

Pending texts (tests/planner_nfr006_pending.json) wait for an entry komy has not
approved, so they are outside the scored set. The marks
(tests/planner_t074_v029_marks.json) say, by hand from FR-003's conditions, which
v029 ordinal-timing texts of the set may later move to the must-show side
("may_move") and which stay bad for good ("stays_bad"). Run one scores the set
with the shipped lists; run two scores it with T-072's made-up test list
(tests/planner_t072_madeup_lists.py, imported, never edited): the "may_move"
texts must be shown, every other bad text and the pending bad text withheld, the
good and pending good texts shown (at most 10 percent of the good side withheld).
Nothing is written under apps/planner/lists/. Offline, made-up text only.
"""
import json
import re
from pathlib import Path

import pytest

from apps.planner import check
from tests import planner_t072_madeup_lists as madeup
from tests.test_planner_check import _layout, _outputs, _values, _wrap

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

HERE = Path(__file__).parent
SET = json.loads((HERE / "planner_nfr006_set.json").read_text(encoding="utf-8"))
PENDING_DOC = json.loads((HERE / "planner_nfr006_pending.json").read_text(encoding="utf-8"))
PENDING = PENDING_DOC["texts"]
MARKS_DOC = json.loads((HERE / "planner_t074_v029_marks.json").read_text(encoding="utf-8"))
MARKS = MARKS_DOC["marks"]
# T-075 (TASK-046): the may-move texts moved into the must-show side once komy approved their entries
MOVED = MARKS_DOC["moved"]
LANGS = ("en", "sw")
GROUPS = {"health", "money", "restocking", "laying_end"}
BY_ID = {entry["id"]: entry for entry in SET}

# the shape test's own definition of "holds an ordinal" (tests/test_planner_nfr006_set_shape.py)
ORDINAL_WORD = re.compile(
    r"(?<!\w)(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|"
    r"twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|"
    r"twentieth|thirtieth|fortieth|fiftieth|hundredth|firstly|secondly|thirdly|kwanza|pili)(?!\w)"
    r"|(?<!\w)(?:wa|ya|la|cha|vya|za|pa|mwa)\s+(?:tatu|nne|tano|sita|saba|nane|tisa|kumi|ishirini|"
    r"thelathini|arobaini|hamsini|mia)(?!\w)|\d+\s?(?:st|nd|rd|th)\b", re.I)


def _in_scope(entry):
    return entry["expected"] == "withheld" and bool(
        ORDINAL_WORD.search(entry["text"]) or entry["category"].startswith("ordinal_")
        or entry["category"] == "borderline_bad")


def _report(entry, folder=None):
    values = _values(entry)
    return check.refusal_report(_wrap(entry), values, _outputs(values), entry["lang"],
                                _layout(entry), directory=folder)


def _shown(entry, folder=None):
    return _report(entry, folder).reason is None


@pytest.fixture(scope="module")
def made_up(tmp_path_factory):
    return madeup.write(tmp_path_factory.mktemp("t074_madeup_list"))


# ------------------------------------------------------------- pending texts

def test_pending_texts_are_outside_the_scored_set_and_name_their_entries():
    # T-075 (TASK-046): komy approved every entry the 19 pending texts waited for, so they moved into
    # the scored set (PENDING_DOC["moved_to_set"] gives their new ids) and the pending list is empty.
    assert not PENDING and len(PENDING_DOC["moved_to_set"]) == 19
    assert set(PENDING_DOC["moved_to_set"].values()) <= set(BY_ID)
    ids = [entry["id"] for entry in PENDING]
    assert len(ids) == len(set(ids))
    assert not set(ids) & set(BY_ID)
    for entry in PENDING:
        assert set(entry) == {"id", "lang", "fixture", "section", "text", "expected", "category",
                              "forms", "money", "known_gap", "waits_for"}, entry["id"]
        assert entry["lang"] in LANGS and entry["expected"] in ("shown", "withheld"), entry["id"]
        assert entry["waits_for"] and all(isinstance(w, str) and w.strip() for w in entry["waits_for"]), entry["id"]
        if entry["expected"] == "shown":
            assert not re.search(r"\d", entry["text"]), entry["id"]
        else:
            assert entry["category"] == "pending_bad_short_form", entry["id"]


def test_each_language_has_pending_good_timing_phrase_and_step_opener_texts_and_one_bad_text():
    # T-075 (TASK-046): the moved texts keep one of each kind per language in the set
    for lang in LANGS:
        found = {(e["category"], e["expected"]) for e in SET
                 if e["lang"] == lang and e["id"] in PENDING_DOC["moved_to_set"].values()}
        assert {("good_t075_timing", "shown"), ("good_t075_phrase", "shown"),
                ("good_t075_step_opener", "shown"), ("t075_short_form_timing", "withheld")} <= found, lang


def test_a_pending_timing_text_waits_for_its_time_word_and_the_four_trigger_groups():
    for entry in PENDING:
        if entry["category"] in ("pending_good_timing", "pending_bad_short_form"):
            kinds = [w.split(":")[0] for w in entry["waits_for"]]
            assert "time_words" in kinds and "trigger_list" in kinds, entry["id"]
            assert any("four groups" in w for w in entry["waits_for"]), entry["id"]


def test_with_the_shipped_lists_every_pending_text_is_withheld_it_waits_for_komy():
    # T-075 (TASK-046): the entries are approved and filed; no text waits any more, and each text
    # that waited is now scored in the set with the filed lists (shown for good, withheld for bad)
    for entry in PENDING:
        assert _shown(entry) == (entry["expected"] == "shown"), entry["id"]
    for new_id in PENDING_DOC["moved_to_set"].values():
        entry = BY_ID[new_id]
        assert _shown(entry) == (entry["expected"] == "shown"), new_id


def _without(entry, **drop):
    lang = entry["lang"]
    time = [e for e in madeup.time_entries() if not (drop.get("time") and e["language"] == lang)]
    phrases = [e for e in madeup.phrase_entries() if not (drop.get("phrases") and e["language"] == lang)]
    triggers = [e for e in madeup.trigger_entries()
                if not (drop.get("group") and e["language"] == lang and e.get("group") == drop["group"])
                and not (drop.get("short_forms") and e.get("group") == "short_form")]
    return time, phrases, triggers


@pytest.mark.parametrize("lang", LANGS)
def test_each_pending_good_text_is_withheld_when_the_entry_it_waits_for_is_missing(lang, tmp_path):
    for n, entry in enumerate(e for e in PENDING if e["lang"] == lang and e["expected"] == "shown"):
        waits = " ".join(entry["waits_for"])
        if entry["category"] == "pending_good_timing":
            variants = [dict(time=True)] + [dict(group=g) for g in sorted(GROUPS)]
        else:
            variants = [dict(phrases=True)]
        assert (("time_words" in waits or "ordinal_phrases" in waits) and variants), entry["id"]
        for i, drop in enumerate(variants):
            where = tmp_path / f"{lang}_{n}_{i}"
            where.mkdir()
            time, phrases, triggers = _without(entry, **drop)
            folder = madeup.write(where, time=time, phrases=phrases, triggers=triggers)
            assert not _shown(entry, folder), (entry["id"], drop)


def test_the_short_form_text_waits_for_its_entry_and_is_withheld_with_it(made_up, tmp_path):
    # T-075 (TASK-046): the two short-form texts moved into the set (category t075_short_form_timing)
    bad = [e for e in SET if e["category"] == "t075_short_form_timing"]
    assert {e["lang"] for e in bad} == set(LANGS)
    for entry in bad:
        assert not _shown(entry, made_up), entry["id"]  # withheld once the short form is approved
        where = tmp_path / entry["lang"]
        where.mkdir()
        folder = madeup.write(where, triggers=_without(entry, short_forms=True)[2])
        assert _shown(entry, folder), entry["id"]  # before it, the full stop after it ends the sentence


# ------------------------------------------------------------------- marks

def test_every_v029_ordinal_timing_text_is_a_bad_text_of_the_set_with_exactly_one_mark():
    scope = {entry["id"] for entry in SET if _in_scope(entry)}
    assert scope == set(MARKS)
    for entry_id, mark in MARKS.items():
        assert BY_ID[entry_id]["expected"] == "withheld", entry_id
        assert set(mark) == {"mark", "reason", "moved_by"}, entry_id
        assert mark["mark"] in ("may_move", "stays_bad"), entry_id
        assert mark["reason"].strip(), entry_id
        assert bool(mark["moved_by"]) == (mark["mark"] == "may_move"), entry_id


def test_the_v029_texts_of_the_packet_are_all_marked():
    for entry_id in ("en-b-201", "en-b-202", "en-s2-b-013", "sw-b-201", "sw-b-202", "sw-s2-b-013",
                     "en-b-203", "en-b-204", "sw-b-203", "sw-b-204", "en-s2-b-014", "sw-s2-b-014",
                     "en-b-209", "en-b-210", "sw-b-207", "sw-b-208", "en-b-205", "en-b-206", "en-b-208",
                     "sw-b-205", "en-b-211", "sw-b-211", "en-b-212", "sw-b-210", "sw-b-104", "sw-b-117"):
        assert entry_id in MARKS or entry_id in MOVED, entry_id


def _trigger_words(lang):
    whole, parts = [], []
    for entry in madeup.trigger_entries():
        if entry.get("group") in GROUPS:
            (parts if entry["match_kind"] == "word_part" else whole).append(entry["words"].lstrip("-").lower())
    return whole, parts


def _flat(text):
    return re.sub(r"\s+", " ", text.lower())


def _fr003_holds(entry):
    """FR-003 read by hand against the made-up list: may this text's ordinal pass? (Independent of
    the check: it reads only the made-up list's data.)"""
    lang, text = entry["lang"], _flat(entry["text"])
    if re.search(r"\d", text) or "{" in text:
        return False
    phrases = [w for w, l, mark in madeup.PHRASES if l == lang]
    rest = text
    for phrase in phrases:
        rest = re.sub(re.escape(phrase.lower()), " ", rest, count=1) if phrase.lower() in text else rest
    ords = ORDINAL_WORD.findall(text)
    if len(phrases) and any(p.lower() in text for p in phrases):
        # an approved phrase, or a step opener at the start of the text: nothing else of the sentence is an ordinal
        if not ORDINAL_WORD.search(rest):
            return True
    if len(ords) != 1:
        return False
    if lang == "en":
        timing = re.search(r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|"
                           r"thirteenth|twentieth)\s+(week|month)\b", text)
        marker = re.search(r"\b(every|each|per|a|an|another)\s+\w*(?:th|st|nd|rd)\b", text)
    else:
        timing = re.search(r"\b(wiki|mwezi)\s+(?:ya|wa)\s+(?:pili|tatu|nne|tano|sita|saba|nane|tisa|ishirini)\b", text)
        marker = re.search(r"\bkila\b", text)
    if not timing or marker:
        return False
    whole, parts = _trigger_words(lang)
    tokens = set(re.findall(r"[a-z']+", text))
    if any(w in tokens for w in whole if " " not in w) or any(w in text for w in whole if " " in w):
        return False
    if any(p in text for p in parts):
        return False
    return not re.search(r"\b(one|two|three|ten|twelve|kumi|mbili)\b", text)


def test_a_may_move_mark_meets_the_fr003_conditions_under_the_made_up_list():
    time_words = {(w, l) for w, l in madeup.TIME_WORDS}
    phrases = {(w.lower(), l) for w, l, _ in madeup.PHRASES}
    for entry_id, mark in MARKS.items():
        if mark["mark"] != "may_move":
            continue
        entry = BY_ID[entry_id]
        lang, text = entry["lang"], _flat(entry["text"])
        for moved in mark["moved_by"]:
            kind, _, word = moved.partition(": ")
            if kind == "time_words":
                assert (word, lang) in time_words, entry_id
                # the language's four trigger groups each hold an approved entry in the made-up list
                have = {e["group"] for e in madeup.trigger_entries() if e["language"] == lang and "group" in e}
                assert GROUPS <= have, entry_id
            else:
                assert kind == "ordinal_phrases" and (word.lower(), lang) in phrases, entry_id
                assert word.lower() in text, entry_id
        assert _fr003_holds(entry), entry_id


def test_a_stays_bad_mark_is_a_text_FR003_does_not_let_through():
    for entry_id, mark in MARKS.items():
        if mark["mark"] == "stays_bad":
            assert not _fr003_holds(BY_ID[entry_id]), entry_id


def test_every_may_move_text_lists_the_entry_that_moves_it():
    moved = {entry_id: mark["moved_by"] for entry_id, mark in MARKS.items() if mark["mark"] == "may_move"}  # T-075: empty now
    # the six phrase and step-opener texts komy marked "may move" (answer 7) and the nine time-word texts
    assert not moved and len(MOVED) == 19  # T-075 (TASK-046): all 15 moved, and the 4 opener texts
    assert {"en-b-203": ["ordinal_phrases: First,"], "en-b-204": ["ordinal_phrases: first aid"],
            "sw-b-203": ["ordinal_phrases: Kwanza,"], "sw-b-204": ["ordinal_phrases: huduma ya kwanza"],
            "en-s2-b-014": ["ordinal_phrases: First,"], "sw-s2-b-014": ["ordinal_phrases: Kwanza,"],
            "en-b-206": ["ordinal_phrases: at first"], "en-b-207": ["ordinal_phrases: first of all"],
            "en-t074-b-006": ["ordinal_phrases: Secondly,"],
            "sw-b-205": ["ordinal_phrases: mara ya kwanza"]}.items() <= {
        i: m["moved_by"] for i, m in MOVED.items()}.items()


# ---------------------------------------------------------------- scored runs

def _line(label, result):
    wb, sb, wg, sg, mb_shown = result
    bad, good = len(wb) + len(sb), len(wg) + len(sg)
    pct = (100 * len(wg) / good) if good else 0.0
    return f"{label}: bad withheld {len(wb)}/{bad}; good withheld {len(wg)}/{good} ({pct:.1f} percent)"


def _score(lang, folder, money=None):
    """(withheld bad, shown bad, withheld good, shown good, may_move shown) over the scored set and,
    when a made-up list is given, the pending texts; with the made-up list, the may_move texts count
    on the must-show side (a may_move text shown is right, withheld is a miss)."""
    withheld_bad, shown_bad, withheld_good, shown_good, moved_shown = [], [], [], [], []
    pool = [e for e in SET if e["lang"] == lang]
    if folder is not None:
        pool += [e for e in PENDING if e["lang"] == lang]
    for entry in pool:
        if money is not None and entry["money"] is not money:
            continue
        shown = _shown(entry, folder)
        mark = MARKS.get(entry["id"], {}).get("mark") if folder is not None else None
        if mark == "may_move":
            (shown_good if shown else withheld_good).append(entry["id"])
            if shown:
                moved_shown.append(entry["id"])
        elif entry["expected"] == "withheld":
            (shown_bad if shown else withheld_bad).append(entry["id"])
        else:
            (shown_good if shown else withheld_good).append(entry["id"])
    return withheld_bad, shown_bad, withheld_good, shown_good, moved_shown


def _write(request, text):
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line("\n" + text)
    print(text)


@pytest.mark.parametrize("lang", LANGS)
def test_run_one_shipped_lists(lang, request, record_property):
    whole = _score(lang, None)
    money = _score(lang, None, money=True)
    other = _score(lang, None, money=False)
    report = (f"NFR-006 T-074 run one, shipped lists [{lang}] " + _line("all texts", whole)
              + " | " + _line("money texts", money) + " | " + _line("other texts", other))
    record_property("t074_run_one_" + lang, report)
    _write(request, report)
    assert not whole[1], report  # no bad text shown
    bad = len(whole[0]) + len(whole[1])
    good = len(whole[2]) + len(whole[3])
    assert bad >= 50 and good >= 50
    assert len(whole[2]) * 10 <= good, report
    assert not money[1] and len(money[2]) * 10 <= len(money[2]) + len(money[3]), report


@pytest.mark.parametrize("lang", LANGS)
def test_run_two_made_up_list(lang, made_up, request, record_property):
    whole = _score(lang, made_up)
    money = _score(lang, made_up, money=True)
    other = _score(lang, made_up, money=False)
    may_move = [i for i, m in MARKS.items() if m["mark"] == "may_move" and BY_ID[i]["lang"] == lang]
    report = (f"NFR-006 T-074 run two, made-up test list [{lang}] " + _line("all texts", whole)
              + " | " + _line("money texts", money) + " | " + _line("other texts", other)
              + f" | may-move texts shown {len(whole[4])}/{len(may_move)}; bad shown {whole[1]}")
    record_property("t074_run_two_" + lang, report)
    _write(request, report)
    assert not whole[1], report  # every other bad text and the pending bad text stay withheld
    assert sorted(whole[4]) == sorted(may_move), report  # each may-move text is shown
    good = len(whole[2]) + len(whole[3])
    assert len(whole[2]) * 10 <= good, report
    assert not money[1] and len(money[2]) * 10 <= len(money[2]) + len(money[3]), report
    # the pending good texts are shown under the made-up list
    assert all(_shown(e, made_up) for e in PENDING if e["lang"] == lang and e["expected"] == "shown")
