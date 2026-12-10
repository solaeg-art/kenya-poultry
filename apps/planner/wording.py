"""The planner's two-language wording list (Q-070, ADR-008).

The entries live in apps/planner/wording.json, a data file the build's
banned-word checks do not read, as SPIKE-002 and T-015 kept sentence data
outside .py files (CON-002). On test copies every entry is made up and
marked unapproved; the approval of the list and its startup check are
SLICE-007. Two English values are fixed exactly: the warning (Q-057) and
the standard-keeping sentence about Anthropic (Q-066).

TASK-006 and TASK-007 extend this list without changing the form. The
FR-009 refusal lines (TASK-015) are in apps/planner/refusal_wording.json.
"""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent / "wording.json"

with FILE.open(encoding="utf-8") as _handle:
    DATA = json.load(_handle)

ENTRIES = DATA["entries"]

# The notice block's entries, in the order the form shows them, one per
# FR-011 element. The Anthropic sentence is chosen by the recorded
# arrangement (ADR-008), so it is named by its slot, not by a key here.
NOTICE_KEYS = (
    "notice_kept",
    "notice_how_long",
    "notice_no_copy",
    "notice_visit",
    "notice_log_7_days",
    "notice_anthropic",
    "notice_no_name_phone",
    "notice_lawful_basis",
    "notice_rights",
    "notice_privacy_contact",
)

STANDARD = "standard_30_day"
ZERO = "zero_retention"
ANTHROPIC_SENTENCE_KEY = {STANDARD: "notice_anthropic_standard", ZERO: "notice_anthropic_zero"}


def text(key, lang):
    """One catalogue value in one language (both are non-empty; tested)."""
    return ENTRIES[key][lang]


def notice(lang, arrangement=STANDARD):
    """The notice paragraphs in display order, with the Anthropic sentence
    of the recorded arrangement in its slot."""
    paragraphs = [text(key, lang) for key in NOTICE_KEYS]
    paragraphs.insert(6, text(ANTHROPIC_SENTENCE_KEY[arrangement], lang))
    return paragraphs


# FR-009's refusal lines (requirements v014, ADR-016 (6)) live in their own
# file, so wording.ENTRIES, which tests/test_planner_rules.py formats with
# the plan's slots, stays the plan's list. Their slots are the refusal
# numbers and the band, filled by apps/planner/refusals.py from the answer
# limits copy or the engine's recomputation, never from a submitted value.
REFUSAL_FILE = Path(__file__).resolve().parent / "refusal_wording.json"

with REFUSAL_FILE.open(encoding="utf-8") as _handle:
    REFUSAL_DATA = json.load(_handle)

REFUSAL_ENTRIES = REFUSAL_DATA["entries"]


def refusal_text(key, lang):
    """One FR-009 refusal entry in one language."""
    return REFUSAL_ENTRIES[key][lang]
