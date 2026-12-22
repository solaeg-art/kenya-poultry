"""The planner's two-language wording list (Q-070, ADR-008).

The entries live in apps/planner/wording.json, a data file the build's
banned-word checks do not read, as SPIKE-002 and T-015 kept sentence data
outside .py files (CON-002). On test copies every entry is made up and
marked unapproved; the approval of the list and its startup check are
SLICE-007. Two English values are fixed exactly: the warning (Q-057) and
the standard-keeping sentence about Anthropic (Q-066).

TASK-006 and TASK-007 extend this list without changing the form. The
FR-009 named-back refusal lines (TASK-019) are in
apps/planner/refusal_wording.json.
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
    # TASK-048 (FR-011, ADR-021 (5)): the picture company's line, chosen
    # from the status record, follows the Anthropic sentence.
    from apps.planner import picture_status

    paragraphs.insert(7, picture_status.notice_line(lang))
    return paragraphs


def month_text(month, lang):
    """A "YYYY-MM" month as the money warning names it ("March 2026"); the
    month name is a list entry, the year is the table's own."""
    year, number = month.split("-")
    return f"{text('month_' + str(int(number)), lang)} {year}"


def money_warning(lang, month):
    """The money warning (Q-128) with the month the figures were last
    checked."""
    return text("money_warning", lang).format(month=month_text(month, lang))


# FR-009's refusal lines (requirements v026) live in their own file, so
# wording.ENTRIES stays the page's list. Their slots are the answer's name
# and the bird range from the bird table, never a submitted value
# (apps/planner/step1.py composes them).
REFUSAL_FILE = Path(__file__).resolve().parent / "refusal_wording.json"

with REFUSAL_FILE.open(encoding="utf-8") as _handle:
    REFUSAL_DATA = json.load(_handle)

REFUSAL_ENTRIES = REFUSAL_DATA["entries"]


def refusal_text(key, lang):
    """One FR-009 refusal entry in one language."""
    return REFUSAL_ENTRIES[key][lang]
