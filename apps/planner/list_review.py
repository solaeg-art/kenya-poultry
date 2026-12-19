"""The reviewed word lists as data, and the money mark of every slot (TASK-042).

ADR-004 (3b): the allow-list, the time-word list, the ordinal-phrase list,
the trigger list and the safe-phrase list are data files beside the check's
other word lists. Every entry records its words, its language, its match
kind and komy's approval reference (his words or a record id, and a date).
This module is the build-side guard for those files; no running page reads
it. Nothing here matches a reply against the new lists (TASK-043's work).

* `problems(directory)`: the build refusals, each naming file and entry: an
  entry without an approval reference, an allow-list entry holding an
  ordinal, an ordinal-phrase entry holding a word of the time-word list
  (approved, or offered with `offered_time_words`).
* `fingerprint` and `pin_failures`: each file's pin (sha256 of its bytes).
* `overlap`: when an entry is offered to komy, every word of it that
  another list holds (ADR-004 (3.2)).
* `money_mark`, `slot_marks`, `slot_list_problems`: the money mark of every
  slot, derived from what fills it (ADR-004 (2)); an unknown source is money.

Made-up text only (CON-004): the shipped new lists hold no entry.
"""

import datetime
import hashlib
import json
import re
import unicodedata

from apps.planner import check, plans

LISTS_DIR = check.LISTS_DIR

# The five reviewed lists (ADR-004 (3b)); the file names are the list names.
REVIEWED_LISTS = ("allow_list", "safe_phrases", "time_words", "ordinal_phrases", "trigger_list")

LANGUAGES = ("en", "sw")
MATCH_KINDS = ("whole_word", "word_part")
TRIGGER_GROUPS = ("health", "money", "restocking", "laying_end", "short_form")
ORDINAL_MARKS = ("phrase", "step_opener")
# The lists matched by whole words only (ADR-004 (3a)); a part-of-word match
# kind is allowed in the other reviewed lists only.
WHOLE_WORD_ONLY = ("allow_list", "safe_phrases")

# The approval reference rule (S8). `by` is exactly "komy"; `date` is a real
# calendar date written YYYY-MM-DD; `record` (his words or a record id) is at
# least MIN_RECORD characters once trimmed and holds none of the placeholder
# words below as a whole word (case ignored).
APPROVER = "komy"
MIN_RECORD = 12
PLACEHOLDER = re.compile(
    r"(?<!\w)(?:todo|tbd|tba|n/a|na|x+|placeholder|made[- ]?up|test(?:ing)?|unknown|"
    r"none|null|fixme|dummy|sample|fake|lorem)(?!\w)", re.IGNORECASE)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def load(name, directory=LISTS_DIR):
    with (directory / f"{name}.json").open(encoding="utf-8") as handle:
        return json.load(handle)


def fingerprint(name, directory=LISTS_DIR):
    """The sha256 of one list file's exact bytes: any change, one byte
    included, a struck entry included, changes it."""
    return hashlib.sha256((directory / f"{name}.json").read_bytes()).hexdigest()


def pin_failures(pins, directory=LISTS_DIR):
    """The lists whose fingerprint is not the pinned one (a missing file too)."""
    failures = []
    for name in REVIEWED_LISTS:
        try:
            if fingerprint(name, directory) != pins[name]:
                failures.append(f"{name}.json: fingerprint differs from its pin")
        except OSError:
            failures.append(f"{name}.json: file is missing")
    return failures


# ---- the build refusals ----------------------------------------------------

def _has_text(value):
    return isinstance(value, str) and bool(value.strip())


def _real_date(value):
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _reference_problems(reference):
    """The parts of an approval reference that fail (empty when it passes)."""
    failed = []
    if reference.get("by") != APPROVER:
        failed.append(f"by is not {APPROVER!r}")
    if not _real_date(reference.get("date")):
        failed.append("date is not a real date (YYYY-MM-DD)")
    record = reference.get("record")
    if not _has_text(record) or len(record.strip()) < MIN_RECORD:
        failed.append(f"record is blank or shorter than {MIN_RECORD} characters")
    elif PLACEHOLDER.search(record):
        failed.append("record is a placeholder")
    return failed


def _folded(words):
    return unicodedata.normalize("NFKC", words)


def problems(directory=LISTS_DIR, offered_time_words=()):
    """Every reason the five reviewed lists in `directory` fail the build, as
    short lines that name the file and the entry. Empty when they pass."""
    found = []
    data = {}
    for name in REVIEWED_LISTS:
        try:
            data[name] = load(name, directory)
        except (OSError, ValueError):
            found.append(f"{name}.json: file is missing or is not valid JSON")
    for name in [name for name, content in data.items() if not isinstance(content, dict)]:
        found.append(f"{name}.json: the file is not a JSON object")
        del data[name]
    for name, content in data.items():
        entries = content.get("entries")
        if not isinstance(entries, list):
            found.append(f"{name}.json: no entries list")
            continue
        listed = {lang: [] for lang in LANGUAGES}
        for number, entry in enumerate(entries, 1):
            if not isinstance(entry, dict):
                found.append(f"{name}.json: entry {number} is not an entry")
                continue
            words = entry.get("words")
            label = f"{name}.json: entry {words!r}" if _has_text(words) else f"{name}.json: entry {number}"
            if not _has_text(words):
                found.append(f"{label} has no words")
            if entry.get("language") not in LANGUAGES:
                found.append(f"{label} has no language (en or sw)")
            elif _has_text(words):
                listed[entry["language"]].append(words)
            if entry.get("match_kind") not in MATCH_KINDS:
                found.append(f"{label} has no match kind (whole_word or word_part)")
            elif entry["match_kind"] != "whole_word" and name in WHOLE_WORD_ONLY:
                found.append(f"{label} has match kind {entry['match_kind']}; "
                             f"this list takes whole_word only")
            reference = entry.get("reference")
            if not isinstance(reference, dict):
                found.append(f"{label} has no approval reference")
            else:
                for part in _reference_problems(reference):
                    found.append(f"{label} approval reference: {part}")
            if name == "trigger_list" and entry.get("group") not in TRIGGER_GROUPS:
                found.append(f"{label} has no trigger group")
            if name == "ordinal_phrases" and entry.get("mark") not in ORDINAL_MARKS:
                found.append(f"{label} is not marked phrase or step_opener")
            if name == "allow_list" and _has_text(words) and check._seen(
                    check._ORDINAL, _folded(words)):
                found.append(f"{label} holds an ordinal")
        for lang in LANGUAGES:
            if content.get(lang) != listed[lang]:
                found.append(f"{name}.json: the {lang} list and the entries differ")
    def entries_of(name):
        listed = data.get(name, {}).get("entries")
        return listed if isinstance(listed, list) else []

    time_words = list(offered_time_words)
    time_words += [entry.get("words") for entry in entries_of("time_words")
                   if isinstance(entry, dict) and _has_text(entry.get("words"))]
    if time_words and "ordinal_phrases" in data:
        matcher = check._withhold(time_words)
        for entry in entries_of("ordinal_phrases"):
            if (isinstance(entry, dict) and _has_text(entry.get("words"))
                    and check._seen(matcher, _folded(entry["words"]))):
                found.append(f"ordinal_phrases.json: entry {entry['words']!r} holds a word "
                             f"of the time-word list")
    return found


# ---- the overlap listing for an offered entry (ADR-004 (3.2)) --------------

def _held_lists(directory, target):
    """Every other list's words, by list name: the word and phrase lists of
    ADR-004 (4) and the warmth lists (always the shipped ones), and the other
    reviewed lists (from `directory`). The ordinal
    list is left out: an ordinal phrase holds an ordinal by design, and the
    build already refuses an ordinal in the allow-list."""
    held = {}
    for name in check._PLAIN_LISTS:
        held[name] = check._words(load(name))
    warmth = load("warmth_method")
    held["warmth_method"] = check._words(warmth["other"]) + [
        word for entry in warmth["named"].values() for word in check._words(entry)]
    for name in REVIEWED_LISTS:
        if name != target:
            held[name] = [entry["words"] for entry in load(name, directory).get("entries", [])]
    return held


def overlap(words, target, directory=LISTS_DIR):
    """The words of an offered entry that another list holds, as
    {word: [list names]}; empty when it holds none. `target` is the list the
    entry is offered for (its own words are not "another list"). A word is
    held when it is itself an entry of that list, or lies inside a phrase
    entry of that list found in the offered entry."""
    text = _folded(words)
    tokens = [token for token in dict.fromkeys(check._TOKEN.findall(text.casefold()))]
    result = {}
    for name, entries in _held_lists(directory, target).items():
        if not entries:
            continue
        matcher = check._withhold(entries)
        for token in tokens:
            if check._seen(matcher, token):
                result.setdefault(token, []).append(name)
        # the same reading as `check._seen`: the text, then its joined twin
        seen = check._ELLIPSIS.sub("\u2026", text)
        found = matcher.search(seen) or matcher.search(check._joined(seen))
        if found:
            for token in check._TOKEN.findall(found.group().casefold()):
                if name not in result.get(token, []):
                    result.setdefault(token, []).append(name)
    return {token: result[token] for token in tokens if token in result}


# ---- the money mark of every slot (ADR-004 (2)) ----------------------------

# What fills a slot, by the step 1 output key it is filled from, and whether
# that source is money. Only the sources named here are known not to be money
# or known to be money; any other source is counted as money.
SOURCE_KINDS = {
    "money_count": True,      # any value from the money count
    "price_table": True,
    "money_table": True,
    "typed_budget": True,     # the budget the farmer types
    "money_month": True,      # a month that labels money (the profit label)
    "land_measure": False,    # the typed land length or width
    "bird_count": False,      # the asked or placed bird total
    "table_text": False,      # a name taken from a table text (warming way)
}
OUTPUT_SOURCES = {
    "land_length": "land_measure",
    "land_width": "land_measure",
    "asked_total": "bird_count",
    "birds_total": "bird_count",
    "budget": "typed_budget",
    "warmth_method": "table_text",
}
# How a slot is filled. A money slot fills with all three cases or with both
# ends of a range (ADR-023 (2)); "typed" is the figure the farmer typed. A
# single case or a single planner price is never a slot (ADR-004 outcome).
ALLOWED_FILLS = ("three_case", "two_ended", "typed", "measure", "count", "text", "month")
REFUSED_FILLS = ("single_case", "single_price")
OUTPUT_FILLS = {
    "land_length": "measure",
    "land_width": "measure",
    "asked_total": "count",
    "birds_total": "count",
    "budget": "typed",
    "warmth_method": "text",
}


def money_mark(source):
    """True when the slot is money: a known money source, or a source the
    build cannot classify (an unknown source counts as money)."""
    return SOURCE_KINDS.get(OUTPUT_SOURCES.get(source, source), True)


def slot_list():
    """The real slot list of steps 1 and 2 (`plans._SLOTS`, plus the
    check-only name `warmth_method`): slot name to its filling source and fill."""
    keys = dict(plans._SLOTS)
    keys["warmth_method"] = "warmth_method"
    return {name: {"source": key, "fill": OUTPUT_FILLS.get(key, "unknown")}
            for name, key in keys.items()}


def slot_marks(slots=None):
    """The money mark of every slot of a slot list, derived from its source."""
    slots = slot_list() if slots is None else slots
    return {name: money_mark(slot["source"]) for name, slot in slots.items()}


def slot_list_problems(slots=None):
    """Why a slot list fails the build: a slot filled with a single case or a
    single price, or a fill the build does not know."""
    slots = slot_list() if slots is None else slots
    found = []
    for name, slot in slots.items():
        fill = slot.get("fill")
        if fill in REFUSED_FILLS:
            found.append(f"slot {name!r} fills with a {fill.replace('_', ' ')}")
        elif fill not in ALLOWED_FILLS:
            found.append(f"slot {name!r} has a fill the build does not know")
    return found
