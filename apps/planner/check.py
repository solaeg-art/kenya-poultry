"""The check on the AI's text (ADR-004, TASK-007, TASK-021).

The AI answers in a fixed layout: two named sections (step 1: what the
space check and the money check mean), each opened by a
marker line, whose numbers are named slots ("{birds}") the platform fills
from the rule outputs. This module parses the layout, checks the text
while its slots are still unfilled, and only then fills them (ADR-004
(1) to (6)). The text is withheld when the reader finds any number outside
a slot (figures, English or Swahili words, mixed forms, amount words; the
layout writes no step number of its own, so none is excepted), when two
slots touch, or when a word or phrase from the made-up lists appears:
medicine, vaccine product, dose and schedule, diagnosis, structure, siting
distance, a warming way the rules do not name, a promise of profit,
income or price, a payback or "comes back" statement, a statement that the
budget covers new chicks or the restock, an "every month" or "for the 3
years" statement, a profit presented as earlier than its label's start,
and any banned payment or messaging-app word. It reads only the AI's
text, never the page. Because the check reads the text before the slots
are filled, a slot's filled value (the planner's own, in the forms
ADR-023 lays out) is never read, so one amount can never be read in two
spellings.

Ordinals are refused in any sense (v029, ADR-004 (3)): the ordinal list
(lists/ordinals.json) holds them in English and Swahili, and only the
reviewed allow-list (lists/allow_list.json, "mara moja", "at once") is taken
out before the number read. `refusal_reason` returns the one first reason
in the fixed order (layout, unlisted slot, ordinal, other number, listed
word or phrase); `violations` keeps its list shape.

The reviewed disclaimer list (lists/safe_phrases.json, T-067) is taken out
before the profit and price promise search only; no other rule reads it.

The word lists are data files (apps/planner/lists/*.json), made up and
unchecked (sign-off is SLICE-007), so no code file spells a banned word
(CON-002). The banned-word pattern is imported by reference.
"""
import hashlib
import json
import re
from html import escape as _html_escape
from pathlib import Path
from string import Formatter

from apps.core.buildchecks import MONEY_PATH_RE
from apps.numreader.reader import read_numbers
from apps.planner import plans

LISTS_DIR = Path(__file__).resolve().parent / "lists"

# The fixed layout: the section names, in order, each on a marker line.
SECTIONS = ("space", "money")
# TASK-027 and TASK-028: step 2's sections, what the money means, the
# comparison of renting, leasing and building, and one roadmap section for
# each bird type of the plan, in the plan's type order. The layout list is a
# parameter of the functions below (step 1's list is the default, with its
# behaviour unchanged); `step2_layout` makes step 2's from the plan's types.
_STEP2_TYPES = ("layers", "broilers", "kienyeji")


def step2_layout(kinds):
    """The section names of a step 2 reply for a plan with these bird types
    (in the plan's own order: layers, broilers, kienyeji)."""
    unknown = set(kinds) - set(_STEP2_TYPES)
    if unknown or not kinds:
        raise ValueError(f"unknown bird types {sorted(unknown)}")
    return ("money_meaning", "comparison") + tuple(
        f"roadmap_{kind}" for kind in _STEP2_TYPES if kind in kinds)


_MARKER = re.compile(r"^\[(\w+)\]$")

# The words that make a text fail, by the list they come from.
_PLAIN_LISTS = ("medicine", "vaccine_product", "dose", "diagnosis",
                "structural", "siting_distance",
                # TASK-021: the phrase lists of ADR-004 (4)
                "profit_promise", "payback_claim", "budget_covers",
                "every_month", "early_start")

# Two slots with no separator at all ("{a}{b}") would join two planner
# numbers into one the planner never laid out. ADR-004's Consequence
# ("nearly any stray number is wrong") is the ground; slots with a space or
# a line between them stay two readable numbers and pass.
_JOINED_SLOTS = re.compile(r"\}\{")
# A slot is a name in braces; for the word and phrase lists it counts as a
# gap, so "mita {birds} kutoka mto" still reads as "mita kutoka mto".
_SLOT = re.compile(r"\{[^{}]*\}")


def _load(name):
    with (LISTS_DIR / f"{name}.json").open(encoding="utf-8") as handle:
        return json.load(handle)


def _phrase(words, gap=r"\s+"):
    parts = [gap.join(re.escape(piece) for piece in word.split()) for word in words]
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.IGNORECASE)


def _words(entry):
    return list(entry["en"]) + list(entry["sw"])


_PLAIN = {name: _phrase(_words(_load(name))) for name in _PLAIN_LISTS}
_ORDINALS = _load("ordinals")
_ALLOW = _load("allow_list")
# T-067: reviewed disclaimer expressions ("no profit is guaranteed"), each
# holding its own negation; taken out of the text before the profit and
# price promise search only (lists/safe_phrases.json, fingerprint pinned).
_SAFE = _phrase(_words(_load("safe_phrases")))

# The ordinals refused in any sense (ADR-004 (3)): the English and Swahili
# words, Swahili ordinals built from a concord and a number word ("wa tano",
# "ya sita"), and ordinals written with digits ("3rd", "11th").
_ORDINAL = re.compile(
    "|".join([
        _phrase(_ORDINALS["en"] + _ORDINALS["sw"]).pattern,
        r"(?<!\w)(?:" + "|".join(map(re.escape, _ORDINALS["sw_concord"])) + r")\s+(?:"
        + "|".join(map(re.escape, _ORDINALS["sw_number"])) + r")(?!\w)",
        r"(?<!\w)\d+\s?(?:st|nd|rd|th)(?!\w)",
    ]),
    re.IGNORECASE,
)
# English count words the number reader leaves alone (bare "once").
_COUNT_WORDS = _phrase(_ORDINALS["count_words"]["en"] + _ORDINALS["count_words"]["sw"])
# The reviewed allow-list: fixed expressions that state no amount; they are
# taken out of the text before the number read. No entry holds an ordinal.
# T-069: the words of an entry are joined by spaces or tabs only, never by a
# line break, so an entry cannot reach across a line and take a count word
# ("Feed once" + new line + "The chicks arrive") out of the text.
_ALLOWED = _phrase(_words(_ALLOW), gap=r"[ \t]+")
ALLOW_LIST_FINGERPRINT = hashlib.sha256((LISTS_DIR / "allow_list.json").read_bytes()).hexdigest()

# The refusal reasons, in the order the check reports the first (ADR-004).
REASONS = ("layout", "unlisted_slot", "ordinal", "number", "listed_word_or_phrase")

_WARMTH = _load("warmth_method")
_WARMTH_OTHER = _phrase(_words(_WARMTH["other"]))
_WARMTH_NAMED = {key: _phrase(_words(entry)) for key, entry in _WARMTH["named"].items()}


class Unparsed(Exception):
    """The reply's layout or slot names do not parse. `reason` is the
    refusal reason: "layout" or "unlisted_slot"."""

    def __init__(self, message, reason="layout"):
        super().__init__(message)
        self.reason = reason


def _split(reply, layout=SECTIONS):
    """The reply's sections as {name: text with its slots}. The reply must
    be exactly the named sections in order, each opened by its marker line
    alone and holding some text; anything before the first marker, a
    repeated, unknown or missing section, or an empty one does not parse."""
    if not isinstance(reply, str):
        raise Unparsed("not text")
    sections = {}
    order = []
    current = None
    for line in reply.splitlines():
        marker = _MARKER.match(line.strip())
        if marker:
            name = marker.group(1)
            if name not in layout or name in sections:
                raise Unparsed("section name")
            sections[name] = []
            order.append(name)
            current = name
        elif current is None:
            if line.strip():
                raise Unparsed("text before the first marker")
        else:
            sections[current].append(line)
    if tuple(order) != tuple(layout):
        raise Unparsed("sections")
    parsed = {name: "\n".join(lines).strip() for name, lines in sections.items()}
    if not all(parsed.values()):
        raise Unparsed("empty section")
    return parsed


def parse(reply, layout=SECTIONS):
    """The sections of a reply, each with slots of known names only."""
    parsed = _split(reply, layout)
    for text in parsed.values():
        _slot_names(text)
    return parsed


def _slot_names(text):
    """The slot names in a text; a slot of an unknown name, a positional,
    indexed or formatted one, or a broken brace does not parse."""
    names = []
    try:
        for _, name, spec, conversion in Formatter().parse(text):
            if name is None:
                continue
            if spec or conversion or name not in _known_slots():
                raise Unparsed("slot name", "unlisted_slot")
            names.append(name)
    except ValueError as exc:
        raise Unparsed("braces", "unlisted_slot") from exc
    return names


def _known_slots():
    return set(plans._SLOTS) | {"warmth_method"}


def fill_sections(sections, outputs, lang):
    """Every named slot filled from the rule outputs (ADR-004); a slot the
    plan does not supply does not parse."""
    try:
        return {name: plans.fill(text, outputs, lang) for name, text in sections.items()}
    except (ValueError, KeyError, IndexError) as exc:
        raise Unparsed("slot not supplied", "unlisted_slot") from exc


def result_text(filled, layout=SECTIONS):
    """The filled sections as the one stored text, in the same layout."""
    return "\n".join(f"[{name}]\n{filled[name]}" for name in layout)


def stored_sections(result, layout=SECTIONS):
    """The sections of a stored result text, or None when it holds none
    (a row stored without the AI's layout)."""
    try:
        return _split(result, layout)
    except Unparsed:
        return None


def violations(text, inputs, outputs):
    """Why this text must be withheld: a list of short reasons, empty when
    the text may be shown. The text is the AI's own, slots still unfilled:
    every number the reader finds is outside a slot and so is refused
    (ADR-004 (3)). `inputs` is kept for the callers' signature; the check
    needs none of the farmer's answers, as no number may be typed in."""
    reasons = []
    words = _SLOT.sub(" ", text)
    if _ORDINAL.search(words):
        reasons.append("ordinal")
    unlisted = _ALLOWED.sub(" ", text)
    if (read_numbers(unlisted) or _JOINED_SLOTS.search(text)
            or _COUNT_WORDS.search(_SLOT.sub(" ", unlisted))):
        reasons.append("number")
    promise_words = _SAFE.sub(" ", words)
    for name, pattern in _PLAIN.items():
        if pattern.search(promise_words if name == "profit_promise" else words):
            reasons.append(name)
    if MONEY_PATH_RE.search(words):
        reasons.append("banned_term")
    if _WARMTH_OTHER.search(words):
        reasons.append("warmth_method")
    else:
        named = outputs.get("warmth_method")
        for key, pattern in _WARMTH_NAMED.items():
            if key != named and pattern.search(words):
                reasons.append("warmth_method")
                break
    return reasons


def refusal_reason(reply, inputs, outputs, lang="en", layout=SECTIONS):
    """The one reason a reply is refused, or None when it may be shown: the
    first that applies in the fixed order of REASONS (layout, unlisted slot,
    ordinal, other number, listed word or phrase), the check stopping there
    (ADR-004). Only a caller that reports reasons (the VER-039 run, the
    tests) reads this; the live planner keeps only the FR-012 counts."""
    try:
        sections = parse(reply, layout)
    except Unparsed as exc:
        return exc.reason
    # the content checks run first on the unfilled text, as check_reply does
    found = []
    for text in sections.values():
        found += violations(text, inputs, outputs)
    # the slots are filled only to find a slot the plan does not supply; that
    # reason still comes before the content reasons in the fixed order
    try:
        fill_sections(sections, outputs, lang)
    except Unparsed as exc:
        return exc.reason
    for reason, names in (("ordinal", {"ordinal"}), ("number", {"number"})):
        if names & set(found):
            return reason
    return "listed_word_or_phrase" if found else None


def check_reply(reply, inputs, outputs, lang, layout=SECTIONS):
    """The whole check on one reply: returns the filled sections when the
    text may be shown, or raises Unparsed (layout) or Withheld (content).
    The checks run on the unfilled text; the slots are filled only after
    they pass (ADR-004 (5))."""
    sections = parse(reply, layout)
    for text in sections.values():
        reasons = violations(text, inputs, outputs)
        if reasons:
            raise Withheld(reasons)
    return fill_sections(sections, outputs, lang)


class Withheld(Exception):
    """The text failed the check; no part of it is shown."""


def escape(text):
    """The text with any markup made harmless, for the page."""
    return _html_escape(text, quote=False)
