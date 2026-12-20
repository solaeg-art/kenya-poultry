"""TASK-046 (T-075): only the entries komy approved are filed, each with his words and receipt.

AC2: the three list files equal the approved rows of komy's recorded answers
(tests/planner_t075_komy_answers.json, copied from the lead's answers.md) exactly;
no entry without an "approved" answer is present; the reference of each entry names
komy, the date, his words and the receipt and passes the build guard.
AC3: the pins equal the files' fingerprints; a moved text meets the FR-003 conditions
against the lists now in force; the scored run per language, money texts separate.
Also the one carried pin (T-072 reviewer finding 11). Offline, made-up text only.
"""
import json
import re
import tempfile
from pathlib import Path

import pytest

from apps.planner import check, list_review as review
from tests import planner_t072_madeup_lists as madeup
from tests.test_planner_t071_reviewed_lists import PINS
from tests.test_planner_t074_nfr006_runs import (BY_ID, LANGS, MARKS, MOVED, SET, PENDING_DOC, _shown)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

HERE = Path(__file__).parent
ANSWERS = json.loads((HERE / "planner_t075_komy_answers.json").read_text(encoding="utf-8"))
ROWS = ANSWERS["entries"]
LIST_OF = {"time words": "time_words", "ordinal phrases": "ordinal_phrases", "trigger list": "trigger_list"}
GROUP_OF = {"health": "health", "money": "money", "restocking": "restocking",
            "laying-end": "laying_end", "short form": "short_form"}
MARK_OF = {"ordinal phrase": "phrase", "step opener": "step_opener"}


def _expected(list_name):
    out = []
    for row in ROWS:
        if LIST_OF[row["list"]] != list_name or row["answer"] != "approved":
            continue
        entry = {"words": row["words"], "language": row["language"],
                 "match_kind": "word_part" if row["match"] == "word part" else "whole_word"}
        if list_name == "trigger_list":
            entry["group"] = GROUP_OF[row["kind"]]
        if list_name == "ordinal_phrases":
            entry["mark"] = MARK_OF[row["kind"]]
        out.append(entry)
    return out


def _bare(entry):
    return {key: value for key, value in entry.items() if key != "reference"}


def test_the_record_holds_249_entries_each_with_komys_words_and_receipt():
    assert len(ROWS) == 249 and len({row["id"] for row in ROWS}) == 249
    for row in ROWS:
        assert row["answer"] in ("approved", "struck", "unanswered"), row["id"]
        if row["answer"] == "approved":
            assert row["komy_words"].strip() and row["receipt"] == f"user-turn:{row['date']}/{row['komy_words']}"


@pytest.mark.parametrize("name", ["time_words", "ordinal_phrases", "trigger_list"])
def test_the_filed_entries_equal_the_approved_answers_exactly(name):
    filed = review.load(name)["entries"]
    assert [_bare(e) for e in filed] == _expected(name)
    assert review.load(name)["en"] == [e["words"] for e in filed if e["language"] == "en"]
    assert review.load(name)["sw"] == [e["words"] for e in filed if e["language"] == "sw"]
    approved = {row["id"]: row for row in ROWS if row["answer"] == "approved" and LIST_OF[row["list"]] == name}
    assert len(filed) == len(approved)
    for entry, row in zip(filed, approved.values()):
        ref = entry["reference"]
        assert ref["by"] == "komy" and ref["date"] == row["date"]
        for part in (row["id"], row["komy_words"], row["receipt"], "T-075"):
            assert part in ref["record"], (row["id"], part)


def test_no_entry_without_a_komy_approved_answer_is_filed_and_the_guard_passes():
    total = sum(len(review.load(n)["entries"]) for n in LIST_OF.values())
    assert total == sum(1 for row in ROWS if row["answer"] == "approved")
    assert review.problems() == []


def test_the_pins_equal_the_files_fingerprints_and_the_other_two_lists_are_untouched():
    assert review.pin_failures(PINS) == []
    assert review.fingerprint("allow_list") == "d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d"
    assert review.fingerprint("safe_phrases") == "2620feaee7ecc7bf918998574ee17220432c35187817d2373a4f2bc6d51d9aec"


def test_the_four_trigger_groups_hold_an_approved_entry_in_each_language():
    groups = {(e["language"], e["group"]) for e in review.load("trigger_list")["entries"]}
    for lang in LANGS:
        for group in ("health", "money", "restocking", "laying_end"):
            assert (lang, group) in groups


# ------------------------------------------------------------- moved texts

def test_each_moved_text_is_a_must_show_text_with_its_words_and_is_shown():
    assert len(MOVED) == 19
    for entry_id, record in MOVED.items():
        entry = BY_ID[entry_id]
        assert entry["expected"] == "shown" and entry["category"].startswith("good_moved_"), entry_id
        assert record["moved_by"], entry_id
        assert _shown(entry), entry_id
        for moved in record["moved_by"]:
            kind, _, word = moved.partition(": ")
            listed = [e["words"] for e in review.load(kind)["entries"] if e["language"] == entry["lang"]]
            assert word in listed, (entry_id, moved)


def test_every_other_v029_ordinal_text_marked_stays_bad_is_still_withheld():
    for entry_id, mark in MARKS.items():
        assert mark["mark"] == "stays_bad" and BY_ID[entry_id]["expected"] == "withheld", entry_id
        assert not _shown(BY_ID[entry_id]), entry_id


def test_the_added_texts_are_the_pending_texts_with_their_words_unchanged():
    assert len(PENDING_DOC["moved_to_set"]) == 19
    for new_id in PENDING_DOC["moved_to_set"].values():
        assert new_id in BY_ID and _shown(BY_ID[new_id]) == (BY_ID[new_id]["expected"] == "shown")


# --------------------------------------------------------------- scored run

def _line(label, withheld_bad, shown_bad, withheld_good, shown_good):
    bad, good = len(withheld_bad) + len(shown_bad), len(withheld_good) + len(shown_good)
    pct = 100 * len(withheld_good) / good if good else 0.0
    return f"{label}: bad withheld {len(withheld_bad)}/{bad}; good withheld {len(withheld_good)}/{good} ({pct:.1f} percent)"


@pytest.mark.parametrize("lang", LANGS)
def test_scored_run_with_the_filed_lists(lang, request, record_property):
    parts = {}
    for label, money in (("all texts", None), ("money texts", True), ("other texts", False)):
        wb, sb, wg, sg = [], [], [], []
        for entry in SET:
            if entry["lang"] != lang or (money is not None and entry["money"] is not money):
                continue
            shown = _shown(entry)
            if entry["expected"] == "withheld":
                (sb if shown else wb).append(entry["id"])
            else:
                (sg if shown else wg).append(entry["id"])
        parts[label] = (wb, sb, wg, sg)
    report = f"NFR-006 T-075 scored run, filed lists [{lang}] " + " | ".join(
        _line(label, *vals) for label, vals in parts.items())
    record_property("t075_scored_run_" + lang, report)
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line("\n" + report)
    print(report)
    wb, sb, wg, sg = parts["all texts"]
    assert not sb, report  # 100 percent of bad texts withheld
    assert len(wg) * 10 <= len(wg) + len(sg), report  # at most 10 percent of good texts withheld
    money = parts["money texts"]
    assert not money[1] and len(money[2]) * 10 <= len(money[2]) + len(money[3]), report


# ------------------------------------------------------- carried pin (T-072 finding 11)

def test_carried_finding_11_a_bare_swahili_kwanza_or_pili_after_a_time_word_is_read_as_a_timing():
    """Pinned as it is at the task base, with T-072's made-up list (not the filed one): a bare
    "pili" or "kwanza" straight after a Swahili time word with no concord is read as a timing
    and shown; the design admits both readings. A later change to this shows here."""
    with tempfile.TemporaryDirectory() as folder:
        where = madeup.write(Path(folder))
        for text, word in (("Uza mayai wiki pili", "pili"), ("Uza mayai mwezi kwanza", "kwanza")):
            assert check.judge_ordinals(text, directory=where) == [(word, None)], text
            assert check.ordinal_subreason(text, directory=where) is None, text
