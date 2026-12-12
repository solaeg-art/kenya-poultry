"""The check on the AI's text (ADR-004, TASK-007).

The AI answers in a fixed layout: two named sections (step 1: what the
space check and the money check mean), each opened by a
marker line, whose numbers are named slots ("{birds}") the platform fills
from the rule outputs. This module parses the layout, fills the slots,
and withholds the text unless every number the reader finds is a rule
output, a step number or one of the farmer's own answers, and no word
from the made-up lists (medicine, vaccine product, dose, diagnosis,
structure, siting distance, a warming way the rules do not name) and no
banned payment or messaging-app word appears. It reads only the AI's
text, never the page.

The word lists are data files (apps/planner/lists/*.json), made up and
unchecked (sign-off is SLICE-007), so no code file spells a banned word
(CON-002). The banned-word pattern is imported by reference.
"""
import json
import re
from decimal import Decimal
from fractions import Fraction
from html import escape as _html_escape
from pathlib import Path
from string import Formatter

from apps.core.buildchecks import MONEY_PATH_RE
from apps.numreader.reader import read_numbers
from apps.planner import plans

LISTS_DIR = Path(__file__).resolve().parent / "lists"

# The fixed layout: the section names, in order, each on a marker line.
SECTIONS = ("space", "money")
_MARKER = re.compile(r"^\[(\w+)\]$")

# The words that make a text fail, by the list they come from.
_PLAIN_LISTS = ("medicine", "vaccine_product", "dose", "diagnosis",
                "structural", "siting_distance")


def _load(name):
    with (LISTS_DIR / f"{name}.json").open(encoding="utf-8") as handle:
        return json.load(handle)


def _phrase(words):
    parts = [r"\s+".join(re.escape(piece) for piece in word.split()) for word in words]
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.IGNORECASE)


def _words(entry):
    return list(entry["en"]) + list(entry["sw"])


_PLAIN = {name: _phrase(_words(_load(name))) for name in _PLAIN_LISTS}
_WARMTH = _load("warmth_method")
_WARMTH_OTHER = _phrase(_words(_WARMTH["other"]))
_WARMTH_NAMED = {key: _phrase(_words(entry)) for key, entry in _WARMTH["named"].items()}


class Unparsed(Exception):
    """The reply's layout or slot names do not parse."""


def _split(reply):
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
            if name not in SECTIONS or name in sections:
                raise Unparsed("section name")
            sections[name] = []
            order.append(name)
            current = name
        elif current is None:
            if line.strip():
                raise Unparsed("text before the first marker")
        else:
            sections[current].append(line)
    if tuple(order) != SECTIONS:
        raise Unparsed("sections")
    parsed = {name: "\n".join(lines).strip() for name, lines in sections.items()}
    if not all(parsed.values()):
        raise Unparsed("empty section")
    return parsed


def parse(reply):
    """The sections of a reply, each with slots of known names only."""
    parsed = _split(reply)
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
                raise Unparsed("slot name")
            names.append(name)
    except ValueError as exc:
        raise Unparsed("braces") from exc
    return names


def _known_slots():
    return set(plans._SLOTS) | {"warmth_method"}


def fill_sections(sections, outputs, lang):
    """Every named slot filled from the rule outputs (ADR-004); a slot the
    plan does not supply does not parse."""
    try:
        return {name: plans.fill(text, outputs, lang) for name, text in sections.items()}
    except (ValueError, KeyError, IndexError) as exc:
        raise Unparsed("slot not supplied") from exc


def result_text(filled):
    """The filled sections as the one stored text, in the same layout."""
    return "\n".join(f"[{name}]\n{filled[name]}" for name in SECTIONS)


def stored_sections(result):
    """The sections of a stored result text, or None when it holds none
    (a row stored without the AI's layout)."""
    try:
        return _split(result)
    except Unparsed:
        return None


def _as_number(value):
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        return None


def allowed_numbers(inputs, outputs):
    """Every number the AI's text may carry: the rule outputs (including
    the step numbers and days and the sketch sizes) and the farmer's own
    numeric answers."""
    found = set()

    def walk(value):
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        elif isinstance(value, (int, Decimal)) or (
                isinstance(value, str) and re.fullmatch(r"\d+(\.\d+)?", value)):
            number = _as_number(value)
            if number is not None:
                found.add(number)

    walk({key: value for key, value in outputs.items() if key != "tables_used"})
    for value in inputs.values():
        walk(value)
    return found


def violations(text, inputs, outputs):
    """Why this (filled) text must be withheld: a list of short reasons,
    empty when the text may be shown."""
    reasons = []
    allowed = allowed_numbers(inputs, outputs)
    for item in read_numbers(text):
        number = _as_number(item["value"])
        if number is None or number not in allowed:
            reasons.append("number")
            break
    for name, pattern in _PLAIN.items():
        if pattern.search(text):
            reasons.append(name)
    if MONEY_PATH_RE.search(text):
        reasons.append("banned_term")
    if _WARMTH_OTHER.search(text):
        reasons.append("warmth_method")
    else:
        named = outputs.get("warmth_method")
        for key, pattern in _WARMTH_NAMED.items():
            if key != named and pattern.search(text):
                reasons.append("warmth_method")
                break
    return reasons


def check_reply(reply, inputs, outputs, lang):
    """The whole check on one reply: returns the filled sections when the
    text may be shown, or raises Unparsed (layout) or Withheld (content)."""
    filled = fill_sections(parse(reply), outputs, lang)
    for text in filled.values():
        reasons = violations(text, inputs, outputs)
        if reasons:
            raise Withheld(reasons)
    return filled


class Withheld(Exception):
    """The text failed the check; no part of it is shown."""


def escape(text):
    """The text with any markup made harmless, for the page."""
    return _html_escape(text, quote=False)
