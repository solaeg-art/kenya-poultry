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
in the fixed order of `REASONS` (TASK-044, ADR-004 "Outcome and reasons":
layout, unlisted slot, ordinal, entry across a line, number, each listed-word
rule, lone value) and `refusal_report` adds the caller data (the refused
ordinal with its neighbouring word, the passed ordinals of a shown reply with
their time words); `violations` keeps its list shape. Only tests and the later
VER-039 run read these; the live planner reads only the outcome and keeps only
the FR-012 counts (S12).

TASK-043 (ADR-004 (3.1) to (3.4)): with approved entries in the time-word,
ordinal-phrase and trigger lists (all three ship empty, so nothing below lets
a word through yet), an ordinal next to an approved time word passes unless it
counts something, its sentence holds a trigger or laying-end word or a money
slot, or the time word's language has no approved trigger entry in each of the
four groups; an approved phrase or step opener passes. `judge_ordinals` gives
each ordinal its sub-reason (a) to (e). The lists are read again at every check.

The reviewed disclaimer list (lists/safe_phrases.json, T-067) is taken out
before the profit and price promise search only; no other rule reads it.

One reading rule for every list (ADR-004 (3.0), T-070): the text is read
once as two normalised copies (line breaks of every kind as one, Unicode
spaces as a space, curly apostrophes and quotation marks straight, full case
folding; one copy in NFC for the matches that let words through, one in NFKC
for the matches that withhold). A match that lets words through (allow-list,
disclaimer list) takes only spaces or tabs between its words; a span it finds
is cut out of the NFKC copy at the same characters, leaving a word gap. A
match that withholds takes any run of punctuation or markup between its words,
at most one line break, and reads each hyphenated compound twice (split and
joined). Any digit or other number character refuses the text, as do a
number written in letters that is no number word (run-together number words,
Roman numerals); a control or format character, or a letter of another
script, refuses the reply as layout.

The word lists are data files (apps/planner/lists/*.json), made up and
unchecked (sign-off is SLICE-007), so no code file spells a banned word
(CON-002). The banned-word pattern is imported by reference.
"""
import bisect
import functools
import hashlib
import json
import re
import unicodedata
from html import escape as _html_escape
from pathlib import Path
from string import Formatter
from typing import NamedTuple, Optional

from apps.core.buildchecks import MONEY_PATH_RE
from apps.numreader import reader as _reader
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


# ---- the one reading rule (ADR-004 (3.0), T-070) ---------------------------

_ALNUM = r"[^\W_]"  # a letter or a digit: an underscore is no part of a word
_BEFORE = rf"(?<!{_ALNUM})"
_AFTER = rf"(?!{_ALNUM})"
# A match that lets words through reads a word as letters and digits with any
# apostrophe inside it ("ng'ombe" is one word), so it never starts or ends
# inside one.
_THROUGH_BEFORE = rf"(?<!{_ALNUM})(?<!{_ALNUM}')"
_THROUGH_AFTER = rf"(?!{_ALNUM})(?!'{_ALNUM})"
# The gap between the words of a match that withholds: any run of characters
# that are neither letters, digits nor a sentence end, holding at most one
# line break (ADR-004 (3.0), (3.1)). A full stop, question mark or
# exclamation mark ends a sentence only when a space, a line break or the
# end of the text follows it directly; an ellipsis never does (so `_seen`
# reads each run of three or more full stops as one "\u2026" first).
_GAP_UNIT = r"(?:[ \t_]|[^\w\s.!?]|[.!?](?![ \n]|\Z))"
_ELLIPSIS = re.compile(r"\.{3,}")
_WITHHOLD_GAP = rf"(?:{_GAP_UNIT}+(?:\n{_GAP_UNIT}*)?|\n{_GAP_UNIT}*)"
_ONE_LINE_GAP = r"[ \t]+"


def _fold(text):
    """An entry as the check reads text: straight quotes, full case folding."""
    return unicodedata.normalize("NFC", text.translate(_QUOTES)).casefold()


def _phrase(words, gap=_ONE_LINE_GAP):
    """The match that lets words through: whole words, the words of an entry
    joined by `gap` (spaces or tabs only), read on the NFC copy."""
    parts = [gap.join(re.escape(piece) for piece in _fold(word).split()) for word in words]
    return re.compile(
        _THROUGH_BEFORE + "(?:" + "|".join(parts) + ")" + _THROUGH_AFTER, re.IGNORECASE)


def _withhold_entry(entry, part=False):
    """One entry for a match that withholds: its words joined by the
    withholding gap; punctuation inside the entry ("e. coli", "marek's") must
    be present as written; hyphens and spaces between words are a gap. A word
    part (`part`, TASK-043, ADR-004 (3.4)) may stand inside a longer word:
    letters are allowed before its first word and after its last, and the
    leading hyphen that marks it is not matched."""
    entry = _fold(entry)
    if part:
        entry = entry.strip().lstrip("-")
    pieces = re.split(rf"({_ALNUM}+)", entry)
    words = pieces[1::2]
    seps = pieces[0::2]

    def literal(chars, edge=False):
        return "".join(r"[ \t]*\n?[ \t]*" if char.isspace() else re.escape(char)
                       for char in (chars.strip() if edge else chars))

    out = literal(seps[0], edge=True) + ("" if part else _BEFORE)
    for index, word in enumerate(words):
        if index:
            sep = seps[index]
            out += _WITHHOLD_GAP if not sep.strip(" \t-") else literal(sep)
        out += re.escape(word)
    return out + ("" if part else _AFTER) + literal(seps[-1], edge=True)


_TOKEN = re.compile(rf"{_ALNUM}+")


@functools.lru_cache(maxsize=16)
def _tokens(text):
    return frozenset(_TOKEN.findall(text.lower()))


class _Withhold:
    """The match that withholds: whole words, any withholding gap between the
    words of an entry, read on the NFKC copy and on its hyphen-joined twin
    (see `_seen`). `search` tries only the entries whose first word stands in
    the text, which cannot change what it finds, only how fast."""

    def __init__(self, words, extra=""):
        by_first = {}
        for word in words:
            first = _TOKEN.search(_fold(word))
            if first:
                by_first.setdefault(first.group(), []).append(_withhold_entry(word))
        self._by_first = {
            first: re.compile("(?:" + "|".join(parts) + ")", re.IGNORECASE)
            for first, parts in by_first.items()}
        self._extra = re.compile(extra, re.IGNORECASE) if extra else None
        alternatives = [part for parts in by_first.values() for part in parts]
        if extra:
            alternatives.append(extra)
        # every entry in one pattern, to find each match with its place
        self._all = re.compile("(?:" + "|".join(alternatives) + ")", re.IGNORECASE) \
            if alternatives else None

    def finditer(self, text):
        return self._all.finditer(text) if self._all else iter(())

    def search(self, text):
        for first in self._by_first.keys() & _tokens(text):
            found = self._by_first[first].search(text)
            if found:
                return found
        return self._extra.search(text) if self._extra else None


def _withhold(words, extra=""):
    return _Withhold(words, extra)


def _words(entry):
    return list(entry["en"]) + list(entry["sw"])


_QUOTES = {ord(char): "'" for char in "\u2018\u2019\u201b\u02bc\u2032"}
_QUOTES.update({ord(char): '"' for char in "\u201c\u201d\u201e\u201f\u00ab\u00bb\u2033"})
# "I" with a dot folds to "i" and a combining dot, which would split a word:
# read it as the plain letter.
_QUOTES[0x130] = "I"
_LINE_BREAKS = frozenset("\n\r\x85\u2028\u2029")
_FILLER = "\ufffc"  # a slot on the NFC copy: no space, so no entry reaches over it


def _is_latin(char):
    """True for a letter of the Latin script (full-width and other compatibility
    forms of Latin letters included). Another script's letter is a refusing
    character, so a look-alike can never disguise a listed word."""
    name = unicodedata.name(char, "")
    if "LATIN" in name:
        return True
    plain = unicodedata.normalize("NFKC", char)
    return plain != char and all("LATIN" in unicodedata.name(c, "") for c in plain)


def _refusing_character(text):
    """True when the text holds a control or format character other than a
    tab and the line-break characters (zero-width characters, soft hyphens,
    direction marks and overrides included), or a letter of another script."""
    for char in text:
        category = unicodedata.category(char)
        if category in ("Cc", "Cf", "Cs", "Co", "Cn"):
            if char != "\t" and char not in _LINE_BREAKS:
                return True
        elif category[0] == "L" and not _is_latin(char):
            return True
    return False


def _has_figure(text):
    """True when the text holds any character Unicode counts as a number
    (digits of any script, fractions, superscripts, Roman-numeral
    characters), on the text as received, before any normalisation."""
    return any(unicodedata.category(char)[0] == "N" for char in text)


class _Read:
    """One text read once: the NFC copy (for the matches that let words
    through), the NFKC copy (for the matches that withhold), and how a span of
    the first maps to characters of the second."""

    def __init__(self, text):
        nfc, nfkc, self.upper = [], [], []
        self.slots = []  # (index of its gap on the NFKC copy, slot name)
        self._cell_of, self._starts = [], []
        self._nfc_first = None
        size = 0
        last = 0
        for slot in list(_SLOT.finditer(text)) + [None]:
            end = slot.start() if slot else len(text)
            piece = text[last:end]
            if piece.isascii() and "\r" not in piece:
                # plain ASCII: one character is one cell, folded by lower()
                low = piece.lower()
                first = len(self._starts)
                self._starts.extend(range(size, size + len(piece)))
                self._cell_of.extend(range(first, first + len(piece)))
                nfc.append(low)
                nfkc.append(low)
                self.upper.extend(char.isupper() for char in piece)
                size += len(piece)
                piece = ""
            for for_nfc, for_nfkc, flags in self._cells(piece):
                self._starts.append(size)
                self._cell_of.extend([len(self._starts) - 1] * len(for_nfc))
                nfc.append(for_nfc)
                nfkc.append(for_nfkc)
                self.upper.extend(flags)
                size += len(for_nfkc)
            if slot:  # a slot is a word gap
                self.slots.append((size, slot.group()[1:-1]))
                self._starts.append(size)
                self._cell_of.append(len(self._starts) - 1)
                nfc.append(_FILLER)
                nfkc.append(" ")
                self.upper.append(False)
                size += 1
                last = slot.end()
        self._starts.append(size)
        self.nfc = "".join(nfc)
        self.nfkc = "".join(nfkc)

    @staticmethod
    def _cells(text):
        """The text in clusters (a character with the marks that follow it)."""
        clusters = []
        index = 0
        while index < len(text):
            char = text[index]
            if char in _LINE_BREAKS:
                index += 2 if text.startswith("\r\n", index) else 1
                clusters.append("\n")
                continue
            index += 1
            while (index < len(text) and text[index] not in _LINE_BREAKS
                   and unicodedata.category(text[index]) in ("Mn", "Me")):
                char += text[index]
                index += 1
            clusters.append(" " if unicodedata.category(char[0]) == "Zs" and len(char) == 1 else char)
        for cluster in clusters:
            cluster = cluster.translate(_QUOTES)
            cased = unicodedata.normalize("NFKC", cluster)
            folded = unicodedata.normalize("NFKC", cased.casefold())
            if len(folded) == len(cased):
                flags = [char.isupper() for char in cased]
            else:
                flags = [any(char.isupper() for char in cased)] * len(folded)
            yield unicodedata.normalize("NFC", cluster).casefold(), folded, flags

    def nfkc_span(self, start, end):
        """A span of the NFC copy as the span of the NFKC copy it covers."""
        return (self._starts[self._cell_of[start]], self._starts[self._cell_of[end - 1] + 1])

    def nfkc_spans(self, pattern):
        """Every non-empty span `pattern` finds on the NFC copy, as spans of
        the NFKC copy."""
        return [self.nfkc_span(found.start(), found.end())
                for found in pattern.finditer(self.nfc) if found.end() != found.start()]

    def _first_nfc(self):
        if self._nfc_first is None:
            first = [0] * (len(self._starts) - 1)
            for index in range(len(self._cell_of) - 1, -1, -1):
                first[self._cell_of[index]] = index
            self._nfc_first = first + [len(self.nfc)]
        return self._nfc_first

    def nfc_span(self, start, end):
        """A span of the NFKC copy as the span of the NFC copy it covers."""
        first = self._first_nfc()
        cell = bisect.bisect_right(self._starts, start) - 1
        last = bisect.bisect_right(self._starts, end - 1) - 1
        return first[cell], first[last + 1]

    def cut(self, pattern):
        """The NFKC copy, and which of its characters were capitals, with
        every span `pattern` finds on the NFC copy removed at exactly the
        same characters and a word gap left in its place."""
        return self.cut_spans(self.nfkc_spans(pattern))

    def cut_spans(self, found_spans):
        """The same, for spans of the NFKC copy."""
        spans = []
        for start, end in sorted(found_spans):
            if spans and start <= spans[-1][1]:
                spans[-1][1] = max(end, spans[-1][1])
            else:
                spans.append([start, end])
        out, flags, last = [], [], 0
        for start, end in spans:
            out.append(self.nfkc[last:start] + " ")
            flags.extend(self.upper[last:start] + [False])
            last = end
        out.append(self.nfkc[last:])
        flags.extend(self.upper[last:])
        return "".join(out), flags


# A hyphen between two letters or digits: the joined twin of a compound.
_HYPHEN = re.compile(rf"(?<={_ALNUM})[-\u2010\u2011](?={_ALNUM})")


def _joined(text, flags=None):
    """Each hyphenated compound with its hyphens removed ("anti-biotic" as
    "antibiotic"); a match that withholds reads the text and this twin."""
    if flags is None:
        return _HYPHEN.sub("", text)
    out, kept, last = [], [], 0
    for found in _HYPHEN.finditer(text):
        out.append(text[last:found.start()])
        kept.extend(flags[last:found.start()])
        last = found.end()
    out.append(text[last:])
    kept.extend(flags[last:])
    return "".join(out), kept


def _seen(pattern, text):
    """A match that withholds finds its entry in the text or in its joined twin."""
    text = _ELLIPSIS.sub("\u2026", text)
    return bool(pattern.search(text) or pattern.search(_joined(text)))


_PLAIN = {name: _withhold(_words(_load(name))) for name in _PLAIN_LISTS}
_ORDINALS = _load("ordinals")
_ALLOW = _load("allow_list")
# T-067: reviewed disclaimer expressions ("no profit is guaranteed"), each
# holding its own negation; taken out of the text before the profit and
# price promise search only (lists/safe_phrases.json, fingerprint pinned).
# T-070: matched within one line, like the allow-list.
_SAFE = _phrase(_words(_load("safe_phrases")))

# The ordinals refused in any sense (ADR-004 (3)): the English and Swahili
# words, Swahili ordinals built from a concord and a number word ("wa tano",
# "ya sita"), and ordinals written with digits ("3rd", "11th").
# TASK-043: the fixed list only grows (ADR-004 (3.3)): "nth" and "umpteenth", and
# the Swahili number words the number reader knows that the list file lacks.
_ORDINAL_WORDS_EXTRA = ("nth", "umpteenth")
_SW_NUMBER_EXTRA = ("laki", "mbili", "moja")
_SW_CONCORDS = tuple(_ORDINALS["sw_concord"])
_SW_NUMBERS = tuple(_ORDINALS["sw_number"]) + _SW_NUMBER_EXTRA
_ORDINAL = _withhold(
    _ORDINALS["en"] + list(_ORDINAL_WORDS_EXTRA) + _ORDINALS["sw"],
    extra="|".join([
        _BEFORE + "(?:" + "|".join(map(re.escape, _SW_CONCORDS)) + ")(?:"
        + _WITHHOLD_GAP + r"|\s+)(?:"
        + "|".join(map(re.escape, _SW_NUMBERS)) + ")" + _AFTER,
        _BEFORE + r"\d+\s?(?:st|nd|rd|th)" + _AFTER,
    ]),
)
# English count words the number reader leaves alone (bare "once").
_COUNT_WORDS = _withhold(_ORDINALS["count_words"]["en"] + _ORDINALS["count_words"]["sw"])
# The reviewed allow-list: fixed expressions that state no amount; they are
# taken out of the text before the number read. No entry holds an ordinal.
# T-069: the words of an entry are joined by spaces or tabs only, never by a
# line break, so an entry cannot reach across a line and take a count word
# ("Feed once" + new line + "The chicks arrive") out of the text.
_ALLOWED = _phrase(_words(_ALLOW), gap=r"[ \t]+")
ALLOW_LIST_FINGERPRINT = hashlib.sha256((LISTS_DIR / "allow_list.json").read_bytes()).hexdigest()

# The refusal reasons, in the order the check reports the first (ADR-004
# "Outcome and reasons", design v031): a layout that does not parse (a refusing
# character included), an unlisted slot, an ordinal (its sub-reason (a) to (e)
# comes with it), an entry broken across a line, another number, then each
# listed-word rule of (4) as its own reason, and last the lone value that only
# the fill step raises. The strings "layout", "unlisted_slot", "ordinal" and
# "number" are the ones the older tests read.
REASONS = (
    "layout", "unlisted_slot", "ordinal", "entry_across_a_line", "number",
    "promise", "payback_or_timing_claim", "structural", "siting", "warmth",
    "medicine_or_dose", "banned_term", "lone_value")

# The name `violations` gives a failing list, and the reason it reports as.
_REASON_OF = {
    "profit_promise": "promise",
    "payback_claim": "payback_or_timing_claim", "budget_covers": "payback_or_timing_claim",
    "every_month": "payback_or_timing_claim", "early_start": "payback_or_timing_claim",
    "structural": "structural", "siting_distance": "siting", "warmth_method": "warmth",
    "medicine": "medicine_or_dose", "vaccine_product": "medicine_or_dose",
    "dose": "medicine_or_dose", "diagnosis": "medicine_or_dose",
    "banned_term": "banned_term",
}

# A reporting-only reading of the letting-through entries (ADR-004 "Outcome and
# reasons"): the same entries with one line break allowed between their words.
# It decides a label, never an outcome: no text is shown because of it.
_ACROSS_GAP = r"(?:[ \t]+|[ \t]*\n[ \t]*)"


@functools.lru_cache(maxsize=32)
def _across(pattern):
    """`pattern` (a letting-through match, words joined by spaces or tabs) with
    a line break also allowed between the words of an entry."""
    return re.compile(pattern.pattern.replace(r"[ \t]+", _ACROSS_GAP), pattern.flags)

_WARMTH = _load("warmth_method")
_WARMTH_OTHER = _withhold(_words(_WARMTH["other"]))
_WARMTH_NAMED = {key: _withhold(_words(entry)) for key, entry in _WARMTH["named"].items()}

# ---- numbers written in letters that are no number words (ADR-004 (3.0)) ----

# (i) a word made wholly of two or more number words of one language from the
# number reader's own lists ("fivehundred", "miatano", "sitasita").
_NUMBER_WORDS = {
    "en": sorted(set(_reader.EN_UNITS) | set(_reader.EN_TEENS) | set(_reader.EN_TENS)
                 | set(_reader.EN_SCALES) | set(_reader.EN_ORDINALS), key=len, reverse=True),
    "sw": sorted(set(_reader.SW_ALL) | set(_reader.SW_SCALES), key=len, reverse=True),
}
_RUN_TOGETHER = [re.compile("(?:" + "|".join(words) + "){2,}")
                 for words in _NUMBER_WORDS.values()]
# (ii) a Roman numeral in its standard form (I V X L C D M in the usual order).
_ROMAN = re.compile(r"m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})")
# (ii) (b): the fixed list of everyday short words that happen to be numerals.
# It may only lose words (ADR-004 (3.0)); it is matched after case folding.
_ROMAN_EXCEPTIONS = frozenset((
    "mix", "mi", "di", "li", "vi", "ci", "xi", "mm", "mmm", "cm", "ml", "cl", "dl",
    "cc", "mc", "md", "cd", "dc", "dx", "lx", "xl", "xc", "xx", "civ", "dix", "lix"))
# (ii) (c): the time and count words after which a lone I, V or X is a number.
# They may only gain words (ADR-004 (3.0)).
_TIME_COUNT_WORDS = frozenset((
    "week", "weeks", "day", "days", "month", "months", "year", "years", "step", "stage",
    "phase", "batch", "flock", "house", "part", "wiki", "siku", "mwezi", "mwaka", "hatua",
    "kundi", "banda", "nyumba"))
_AFTER_TIME_WORD = re.compile(
    _BEFORE + "(?:" + "|".join(sorted(_TIME_COUNT_WORDS, key=len, reverse=True))
    + r")[ \t]+[ivx]" + _AFTER)
# (ii) (d): a list label, in brackets or at the start of a line before ")" or ".".
_LABEL_BRACKETED = re.compile(r"[(\[][ \t]*([^\W\d_]+)[ \t]*[)\]]")
_LABEL_AT_LINE_START = re.compile(r"^[ \t]*[^\w\s]*[ \t]*([^\W\d_]+)[).]", re.MULTILINE)


def _is_label(word):
    """A numeral as a list label: I, V and X alone, or any standard numeral of
    two or more letters (single L, C, D and M are never numerals)."""
    return bool(_ROMAN.fullmatch(word)) and (len(word) > 1 or word in "ivx")


def _written_number(text, upper):
    """True when the text (NFKC, folded; `upper` marks the capitals) holds a
    number written in letters that is no number word, or a list label."""
    for word in re.finditer(rf"{_ALNUM}+", text):
        token = word.group()
        if any(pattern.fullmatch(token) for pattern in _RUN_TOGETHER):
            return True
        if len(token) > 1 and _ROMAN.fullmatch(token):
            if all(upper[word.start():word.end()]) or token not in _ROMAN_EXCEPTIONS:
                return True
    if _AFTER_TIME_WORD.search(text):
        return True
    return any(_is_label(label.group(1)) for pattern in (_LABEL_BRACKETED, _LABEL_AT_LINE_START)
               for label in pattern.finditer(text))


# ---- an ordinal next to an approved time word, or in an approved phrase ---------
# (TASK-043, ADR-004 (3.1) to (3.4), Q-184, Q-185, Q-198 to Q-212)

# Where the check reads the three reviewed lists it needs (time words, ordinal
# phrases, trigger list). The release always reads the shipped folder; a test
# points this at a made-up folder. The files are read again at every check, so a
# list change (a struck last entry included) works at the next check (Q-210).
REVIEWED_DIR = LISTS_DIR

# The fixed count and share markers (ADR-004 (3.3) (b), Q-211): they only
# withhold, and the building team may add to them, never remove one.
_COUNT_MARKERS_BEFORE = ("a", "an", "another", "every", "each", "per")
_COUNT_MARKERS_AFTER = ("of",)
_COUNT_MARKERS_SW = ("kila",)

TRIGGER_GROUPS = ("health", "money", "restocking")
_LAYING_GROUP = "laying_end"
_GATE_GROUPS = TRIGGER_GROUPS + (_LAYING_GROUP,)
_FIGURE_ORDINAL = re.compile(r"\d")
# A Swahili ordinal is told by the same gap `_ORDINAL` finds it with (a split by a
# line break is still Swahili); the time-word test then asks for one line.
_SW_ORDINAL_FORM = re.compile(
    "(?:" + "|".join(map(re.escape, _SW_CONCORDS)) + ")(?:" + _WITHHOLD_GAP + r"|\s+)(?:"
    + "|".join(map(re.escape, _SW_NUMBERS)) + ")", re.IGNORECASE)
_SW_CONCORD_BEFORE = re.compile(
    _THROUGH_BEFORE + "(?:" + "|".join(map(re.escape, _SW_CONCORDS)) + ")(?:" + _WITHHOLD_GAP
    + r"|\s+)\Z", re.IGNORECASE)
_ONE_LINE_PAIR = re.compile(rf"{_ALNUM}+[ \t]+{_ALNUM}+")
_LIST_MARKS = r"\-*+>\u2022\u2013\u2014\u2023\u25e6\u00b7"
_AT_SENTENCE_START = re.compile(rf"[\s{_LIST_MARKS}]*")
_AT_LINE_START = re.compile(rf"[ \t{_LIST_MARKS}]*")
_SENTENCE_END = re.compile(r"[.!?](?=[ \n]|\Z)|\n[ \t]*\n")
_BEFORE_MARKER = re.compile(
    _BEFORE + "(?P<marker>" + "|".join(map(re.escape, _COUNT_MARKERS_BEFORE)) + ")" + _AFTER
    + _WITHHOLD_GAP + r"\Z", re.IGNORECASE)
_AFTER_MARKER = re.compile(
    _WITHHOLD_GAP + "(?:" + "|".join(map(re.escape, _COUNT_MARKERS_AFTER)) + ")" + _AFTER,
    re.IGNORECASE)
_KILA_BEFORE = re.compile(
    _BEFORE + "(?P<marker>" + "|".join(map(re.escape, _COUNT_MARKERS_SW)) + ")" + _AFTER
    + _WITHHOLD_GAP + r"\Z", re.IGNORECASE)


def _entries(blob):
    """The entries of one reviewed list file as read now; a file that is
    missing or damaged holds none (so the gate stays closed)."""
    try:
        listed = json.loads(blob.decode("utf-8")).get("entries")
    except (ValueError, AttributeError, UnicodeDecodeError):
        return []
    return [entry for entry in listed if isinstance(entry, dict)
            and isinstance(entry.get("words"), str) and entry["words"].strip()
            and entry.get("language") in ("en", "sw")] if isinstance(listed, list) else []


def _approved(entry):
    reference = entry.get("reference")
    return isinstance(reference, dict) and reference.get("by") == "komy"


def _through_alternatives(words):
    return "|".join("[ \\t]+".join(re.escape(piece) for piece in _fold(word).split())
                    for word in words)


class _Reviewed:
    """The reviewed lists compiled for the judgement."""

    def __init__(self, time_blob, phrase_blob, trigger_blob):
        time_words = [entry for entry in _entries(time_blob) if _approved(entry)]
        self.after, self.before = {}, {}
        for lang in ("en", "sw"):
            words = [entry["words"] for entry in time_words if entry["language"] == lang]
            if words:
                inner = _through_alternatives(words)
                self.after[lang] = re.compile(
                    rf"[ \t]+(?P<time>{inner}){_THROUGH_AFTER}", re.IGNORECASE)
                self.before[lang] = re.compile(
                    rf"{_THROUGH_BEFORE}(?P<time>{inner})[ \t]+\Z", re.IGNORECASE)
        phrases = [entry for entry in _entries(phrase_blob) if _approved(entry)]
        phrase_words = [e["words"] for e in phrases if e.get("mark") == "phrase"]
        opener_words = [e["words"] for e in phrases if e.get("mark") != "phrase"]
        self.phrases = self._through(phrase_words)
        self.openers = self._through(opener_words)
        # the reporting-only twins (a line break allowed inside an entry)
        self.phrases_across = _across(self.phrases) if self.phrases else None
        self.openers_across = _across(self.openers) if self.openers else None
        triggers = _entries(trigger_blob)
        self.short_forms = self._withholding(
            [e for e in triggers if e.get("group") == "short_form"])
        self.triggers = self._withholding([e for e in triggers if e.get("group") in TRIGGER_GROUPS])
        self.laying = self._withholding([e for e in triggers if e.get("group") == _LAYING_GROUP])
        self.gate = {lang: all(any(_approved(e) and e["language"] == lang and e.get("group") == group
                                   for e in triggers) for group in _GATE_GROUPS)
                     for lang in ("en", "sw")}

    @staticmethod
    def _through(words):
        if not words:
            return None
        return re.compile(_THROUGH_BEFORE + "(?:" + _through_alternatives(words) + ")"
                          + _THROUGH_AFTER, re.IGNORECASE)

    @staticmethod
    def _withholding(entries):
        whole = [e["words"] for e in entries if e.get("match_kind") != "word_part"]
        parts = [_withhold_entry(e["words"], part=True) for e in entries
                 if e.get("match_kind") == "word_part" and e["words"].strip().lstrip("-").strip()]
        if not whole and not parts:
            return None
        return _Withhold(whole, extra="|".join(parts))


@functools.lru_cache(maxsize=8)
def _compile_reviewed(blobs):
    return _Reviewed(*blobs)


def _reviewed(directory=None):
    """The reviewed lists, read now; compiled again only when a file's bytes
    changed."""
    directory = Path(directory) if directory is not None else REVIEWED_DIR
    blobs = []
    for name in ("time_words", "ordinal_phrases", "trigger_list"):
        try:
            blobs.append((directory / f"{name}.json").read_bytes())
        except OSError:
            blobs.append(b"")
    return _compile_reviewed(tuple(blobs))


def _money_marks():
    """The money mark of every slot of the real slot list (ADR-004 (2))."""
    from apps.planner import list_review  # late: list_review imports this module
    return list_review.slot_marks()


def _same_length_ellipsis(text):
    return _ELLIPSIS.sub(lambda found: "\u2026" * len(found.group()), text)


def _sentence_spans(text, short_forms):
    """The sentences of the NFKC copy as (start, end) spans (ADR-004 (3.1))."""
    forms = [found.span() for found in short_forms.finditer(text)] if short_forms else []
    ends = []
    for found in _SENTENCE_END.finditer(text):
        if found.group()[0] in ".!?" and any(a <= found.start() < b for a, b in forms):
            continue
        ends.append(found.end())
    spans, last = [], 0
    for end in ends:
        spans.append((last, end))
        last = end
    spans.append((last, len(text)))
    return spans


class Judged:
    """The ordinals of one text, each judged: `items` is a list of
    (the ordinal as found, its sub-reason "a" to "e", or None when it passes);
    `cut` the spans of the NFKC copy taken out for the number read."""

    def __init__(self):
        self.items = []
        self.cut = []
        self.entries = []  # the spans a letting-through entry took out (NFKC copy)
        self.starts = []   # where each item stands (NFKC copy), in step with items
        self.extent = {}   # start of an ordinal -> (first, end): its place with any concord
        self.timings = {}  # start of a passed ordinal -> its time word

    @property
    def refused(self):
        return [item for item in self.items if item[1]]


def _judge_read(read, directory=None, marks=None, across=False):
    """`across` is the reporting-only reading (see `_across`): the letting-through
    entries are matched with a line break allowed between their words."""
    judged = Judged()
    reviewed = _reviewed(directory)
    words, nfc = read.nfkc, read.nfc
    plain = _same_length_ellipsis(words)
    # what is taken out for the ordinal judgement and the number read
    allowed = _across(_ALLOWED) if across else _ALLOWED
    phrases = reviewed.phrases_across if across else reviewed.phrases
    openers = reviewed.openers_across if across else reviewed.openers
    nfc_gone = [found.span() for found in allowed.finditer(nfc) if found.end() != found.start()]
    gone = list(read.nfkc_spans(allowed))
    if phrases:
        for found in phrases.finditer(nfc):
            nfc_gone.append(found.span())
            gone.append(read.nfkc_span(*found.span()))
    sentences = None
    if openers:
        sentences = _sentence_spans(plain, reviewed.short_forms)
        for found in openers.finditer(nfc):
            start, end = read.nfkc_span(*found.span())
            if _at_start(plain, start, sentences, read):
                nfc_gone.append(found.span())
                gone.append((start, end))
    judged.cut = list(gone)
    judged.entries = list(gone)
    masked = list(plain)
    for start, end in gone:
        masked[start:end] = "\ufffc" * (end - start)
    masked = "".join(masked)
    masked_nfc = list(nfc)
    for start, end in nfc_gone:
        masked_nfc[start:end] = _FILLER * (end - start)
    masked_nfc = "".join(masked_nfc)
    blocked = [index for index, _ in read.slots]
    blocked_spans = sorted(gone)

    def clear(start, end):
        """No slot and no taken-out entry stands between two words."""
        return (not any(start <= index < end for index in blocked)
                and not any(a < end and start < b for a, b in blocked_spans))

    found_all = list(_ORDINAL.finditer(masked))
    if _HYPHEN.search(masked):
        # an ordinal only the hyphen-joined twin shows ("sec-ond") is refused under (a),
        # judged on its own at its real place (fail-safe: it can never be shown)
        joined, origin = _joined_with_places(masked)
        plain_spans = {found.span() for found in found_all}
        for found in _ORDINAL.finditer(joined):
            span = (origin[found.start()], origin[found.end() - 1] + 1)
            if span not in plain_spans:
                judged.items.append((found.group().casefold(), "a", span[0]))
                judged.extent.setdefault(span[0], span)
    for found in found_all:
        judged.items.append(_judge_one(read, reviewed, found, plain, masked_nfc, clear,
                                       marks, sentences, judged))
    judged.items.sort(key=lambda item: item[2])
    judged.starts = [item[2] for item in judged.items]
    judged.items = [item[:2] for item in judged.items]
    return judged


def _joined_with_places(text):
    """The hyphen-joined twin of `text` and, for each of its characters, the
    place that character has in `text`."""
    out, origin, last = [], [], 0
    for found in _HYPHEN.finditer(text):
        out.append(text[last:found.start()])
        origin.extend(range(last, found.start()))
        last = found.end()
    out.append(text[last:])
    origin.extend(range(last, len(text)))
    return "".join(out), origin


def _at_start(text, start, sentences, read):
    """A step opener lets through only at the start of a sentence or of a line,
    after any list mark (ADR-004 (3b)); a slot in front is no list mark."""
    line = text.rfind("\n", 0, start) + 1
    sentence = max(begin for begin, _ in sentences if begin <= start)
    for begin, pattern in ((line, _AT_LINE_START), (sentence, _AT_SENTENCE_START)):
        if (pattern.fullmatch(text, begin, start)
                and not any(begin <= index < start for index, _ in read.slots)):
            return True
    return False


def _judge_one(read, reviewed, found, plain, masked_nfc, clear, marks, sentences, judged):
    """One ordinal, judged in ADR-004 (3.3)'s order: (b) amount or count; the
    timing test, (a); (e) gate closed; (d) laying-end; (c) health, money or
    restocking. Returns (ordinal, sub-reason or None, place)."""
    start, end = found.span()
    word = found.group().casefold()
    if _FIGURE_ORDINAL.match(word):
        return (word, "b", start)
    swahili = word in _ORDINALS["sw"] or bool(_SW_ORDINAL_FORM.fullmatch(word))
    nfc_start, nfc_end = read.nfc_span(start, end)
    first = start
    one_line = True  # the concord and the number on one line (letting-through reading)
    if swahili and _SW_ORDINAL_FORM.fullmatch(word):
        one_line = bool(_ONE_LINE_PAIR.fullmatch(read.nfc[nfc_start:nfc_end]))
    elif swahili:
        concord = _SW_CONCORD_BEFORE.search(masked_nfc, 0, nfc_start)
        if concord:
            one_line = bool(_ONE_LINE_PAIR.fullmatch(concord.group() + "x"))
            nfc_start = concord.start()
            first = read.nfkc_span(nfc_start, nfc_start + 1)[0]
    judged.extent[start] = (first, end)
    # (b): a count or share marker directly next to the ordinal or its time word
    before = _BEFORE_MARKER.search(plain, 0, first)
    if before and clear(before.end("marker"), first):
        return (word, "b", start)
    after = _AFTER_MARKER.match(plain, end)
    if after and clear(end, after.end()):
        return (word, "b", start)
    # the timing test
    time = None
    if swahili and one_line:
        for lang in ("sw",):
            pattern = reviewed.before.get(lang)
            hit = pattern.search(masked_nfc, 0, nfc_start) if pattern else None
            if hit:
                time = (lang, hit.start("time"), nfc_end, hit)
    elif not swahili:
        pattern = reviewed.after.get("en")
        hit = pattern.match(masked_nfc, nfc_end) if pattern else None
        if hit:
            time = ("en", nfc_start, hit.end("time"), hit)
    if time is None:
        return (word, "a", start)
    lang, time_start, time_end, hit = time
    span = read.nfkc_span(time_start, time_end)
    if swahili:
        # "kila" directly before the time word the ordinal follows
        kila = _KILA_BEFORE.search(plain, 0, span[0])
        if kila and clear(kila.end("marker"), span[0]):
            return (word, "b", start)
    if not reviewed.gate[lang]:
        return (word, "e", start)
    if sentences is None:
        sentences = _sentence_spans(plain, reviewed.short_forms)
    begin, finish = next(span_ for span_ in sentences if span_[0] <= start < span_[1])
    sentence = read.nfkc[begin:finish]
    if reviewed.laying and _seen(reviewed.laying, sentence):
        return (word, "d", start)
    if reviewed.triggers and _seen(reviewed.triggers, sentence):
        return (word, "c", start)
    money = marks
    for index, name in read.slots:
        if begin <= index < finish:
            if money is None:
                money = _money_marks()
            if money.get(name, True):  # a slot the build cannot classify counts as money
                return (word, "c", start)
    judged.cut.append(span)
    judged.timings[start] = hit.group("time").casefold()
    return (word, None, start)


def judge_ordinals(text, directory=None, marks=None):
    """Every ordinal of one section text with its sub-reason: a list of
    (ordinal, "a".."e" when it is withheld, None when it is shown). `directory`
    points the check at a made-up list folder and `marks` at a made-up slot
    list's money marks (slot name to True or False); the release uses neither.
    Only the tests and the VER-039 run read this; the live planner keeps only
    the FR-012 counts (S12)."""
    return _judge_read(_Read(text), directory, marks).items


def ordinal_subreason(text, directory=None, marks=None):
    """The sub-reason (a) to (e) of the first refused ordinal, or None."""
    for _, reason in judge_ordinals(text, directory, marks):
        if reason:
            return reason
    return None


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


def parse(reply, layout=SECTIONS, slots=None):
    """The sections of a reply, each with slots of known names only. A reply
    holding a refusing character does not parse (reason "layout"). `slots` is a
    made-up slot list (name to its source and fill) for a test; the release
    always reads the real one."""
    if isinstance(reply, str) and _refusing_character(reply):
        raise Unparsed("refusing character")
    parsed = _split(reply, layout)
    for text in parsed.values():
        _slot_names(text, slots)
    return parsed


def _slot_names(text, slots=None):
    """The slot names in a text; a slot of an unknown name, a positional,
    indexed or formatted one, or a broken brace does not parse."""
    names = []
    try:
        for _, name, spec, conversion in Formatter().parse(text):
            if name is None:
                continue
            if spec or conversion or name not in _known_slots(slots):
                raise Unparsed("slot name", "unlisted_slot")
            names.append(name)
    except ValueError as exc:
        raise Unparsed("braces", "unlisted_slot") from exc
    return names


def _known_slots(slots=None):
    if slots is not None:
        return set(slots)
    return set(plans._SLOTS) | {"warmth_method"}


def _lone_slots(slots=None):
    """The slots whose fill is a single case or a single price (ADR-004
    "Outcome and reasons"). The real slot list holds none, which the build
    checks (`list_review.slot_list_problems`)."""
    from apps.planner import list_review  # late: list_review imports this module
    listed = list_review.slot_list() if slots is None else slots
    return {name for name, slot in listed.items() if slot.get("fill") in list_review.REFUSED_FILLS}


def fill_sections(sections, outputs, lang, slots=None):
    """Every named slot filled from the rule outputs (ADR-004); a slot the
    plan does not supply does not parse. The fill step is also where a lone
    value is refused (reason "lone_value", ADR-004 "Outcome and reasons"): a
    slot of the slot list that fills with a single case or a single price. No
    real slot does, so a real reply never meets it; a test points `slots` at a
    made-up slot list."""
    lone = _lone_slots(slots)
    met = False
    try:
        filled = {}
        for name, text in sections.items():
            used = {slot for _, slot, _, _ in Formatter().parse(text) if slot is not None} & lone
            met = met or bool(used)
            for slot in used:
                text = text.replace("{" + slot + "}", "0")  # only so the other slots can fill
            filled[name] = plans.fill(text, outputs, lang)
    except (ValueError, KeyError, IndexError) as exc:
        raise Unparsed("slot not supplied", "unlisted_slot") from exc
    if met:
        raise Unparsed("lone value", "lone_value")
    return filled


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


def _ordinal_and_number(text, read, directory, marks, across=False):
    """The ordinal judgement of one text and whether it holds a refused ordinal
    and a refused number. `across` is the reporting-only reading."""
    judged = _judge_read(read, directory, marks, across)
    unlisted, capitals = read.cut_spans(judged.cut)
    joined = _joined(unlisted)
    number = bool(
        _has_figure(_SLOT.sub(" ", text)) or _JOINED_SLOTS.search(text)
        or read_numbers(unlisted) or read_numbers(joined)
        or _COUNT_WORDS.search(unlisted) or _COUNT_WORDS.search(joined)
        or _written_number(unlisted, capitals)
        or _written_number(*_joined(unlisted, capitals)))
    return judged, bool(judged.refused), number


def violations(text, inputs, outputs, directory=None, marks=None, _into=None):
    """Why this text must be withheld: a list of short reasons, empty when
    the text may be shown. The text is the AI's own, slots still unfilled:
    every number the reader finds is outside a slot and so is refused
    (ADR-004 (3)). `inputs` is kept for the callers' signature; the check
    needs none of the farmer's answers, as no number may be typed in.
    `directory` and `marks` point a test at a made-up list folder and a made-up
    slot list's money marks (see `judge_ordinals`); the release uses neither.
    `_into` (a dict) is how `refusal_report` gets the judged ordinals and the
    read of the same text back without reading it twice."""
    reasons = []
    read = _Read(text)
    words = read.nfkc
    judged, ordinal, number = _ordinal_and_number(text, read, directory, marks)
    if _into is not None:
        _into["judged"], _into["read"] = judged, read
    if ordinal:
        reasons.append("ordinal")
    if number:
        reasons.append("number")
    promise_words = read.cut(_SAFE)[0]
    for name, pattern in _PLAIN.items():
        if _seen(pattern, promise_words if name == "profit_promise" else words):
            reasons.append(name)
    if _seen(MONEY_PATH_RE, words):
        reasons.append("banned_term")
    if _seen(_WARMTH_OTHER, words):
        reasons.append("warmth_method")
    else:
        named = outputs.get("warmth_method")
        for key, pattern in _WARMTH_NAMED.items():
            if key != named and _seen(pattern, words):
                reasons.append("warmth_method")
                break
    return reasons


def _number_in(piece):
    """True when a piece of text (NFKC) holds a number by the number read."""
    unlisted, capitals = _Read(piece).cut_spans([])
    return bool(_has_figure(piece) or read_numbers(unlisted) or _COUNT_WORDS.search(unlisted)
                or _written_number(unlisted, capitals))


def _section_reasons(text, outputs, directory, marks):
    """The refusal reasons that apply to one section text, as a set (the
    "entry across a line" label included), with its judged ordinals and read."""
    box = {}
    found = violations(text, {}, outputs, directory, marks, _into=box)
    judged, read = box["judged"], box["read"]
    reasons = {_REASON_OF[name] for name in found if name in _REASON_OF}
    ordinal, number = "ordinal" in found, "number" in found
    if ordinal or number:
        # Reporting only (ADR-004 "Outcome and reasons"): an entry matched across
        # a line break that would have taken out a refused ordinal or number
        # gives the reason "entry across a line" in its place; the text stays
        # withheld, nothing is let through by this.
        again, _, number_left = _ordinal_and_number(text, read, directory, marks, True)
        extra = [span for span in again.entries if span not in judged.entries]
        inside = [start for (_, sub), start in zip(judged.items, judged.starts)
                  if sub and any(a <= start < b for a, b in extra)]
        remaining = any(sub and start not in inside
                        for (_, sub), start in zip(judged.items, judged.starts))
        if remaining:
            reasons.add("ordinal")
        elif ordinal and not inside:
            reasons.add("ordinal")  # (cannot happen; fail safe, never lose a refusal)
        if number and number_left:
            reasons.add("number")
        if inside or (number and any(_number_in(read.nfkc[a:b]) for a, b in extra)):
            reasons.add("entry_across_a_line")
        elif number:
            reasons.add("number")  # (fail safe: a refused number is never left without a reason)
    return reasons, judged, read


_WORD = rf"({_ALNUM}+(?:'{_ALNUM}+)*)"
_WORD_AFTER = re.compile(_WITHHOLD_GAP + _WORD)
_WORD_BEFORE = re.compile(rf"(?<!{_ALNUM}){_WORD}{_WITHHOLD_GAP}\Z")


def _neighbour(read, judged, index):
    """The word next to the ordinal of `judged.items[index]`: in English the
    word after it, in Swahili the word before its concord; None when there is
    none on that side (the text's edge, a sentence end or a slot between)."""
    word = judged.items[index][0]
    start = judged.starts[index]
    first, end = judged.extent.get(start, (start, start + len(word)))
    text = read.nfkc
    if word in _ORDINALS["sw"] or _SW_ORDINAL_FORM.fullmatch(word):
        found = _WORD_BEFORE.search(text, 0, first)
        slot = "}"
    else:
        found = _WORD_AFTER.match(text, end)
        slot = "{"
    if not found or slot in found.group():
        return None
    return found.group(1).casefold()


class Report(NamedTuple):
    """What a caller that asks gets back (tests and the later VER-039 run
    only; the live planner never keeps any of it, S12). `reason` is the first
    refusal reason in the order of REASONS, or None when the reply may be
    shown. For an ordinal refusal: `ordinal_reason` is the sub-reason "a" to
    "e" of the first refused ordinal, `ordinal` that ordinal, and, under (a),
    `neighbour` the word after it (English) or before its concord (Swahili).
    For a reply that is shown: `passed` is each passed ordinal with its time
    word."""
    reason: Optional[str]
    ordinal_reason: Optional[str] = None
    ordinal: Optional[str] = None
    neighbour: Optional[str] = None
    passed: tuple = ()


def refusal_report(reply, inputs, outputs, lang="en", layout=SECTIONS,
                   directory=None, marks=None, slots=None):
    """The reason a reply is refused, the first that applies in the fixed order
    of REASONS (ADR-004 "Outcome and reasons"), the check stopping there, with
    the data a caller that reports reasons needs; or no reason and the passed
    ordinals when the reply may be shown. `directory`, `marks` and `slots` point
    a test at made-up lists (the release uses none of them)."""
    try:
        sections = parse(reply, layout, slots)
    except Unparsed as exc:
        return Report(exc.reason)
    # the content checks run first on the unfilled text, as check_reply does
    found, first, passed = set(), None, []
    for text in sections.values():
        reasons, judged, read = _section_reasons(text, outputs, directory, marks)
        found |= reasons
        if first is None and "ordinal" in reasons:
            index = next(i for i, item in enumerate(judged.items) if item[1])
            first = (judged.items[index][1], judged.items[index][0],
                     _neighbour(read, judged, index) if judged.items[index][1] == "a" else None)
        passed += [(item[0], judged.timings[start])
                   for item, start in zip(judged.items, judged.starts) if item[1] is None]
    # the slots are filled only to find a slot the plan does not supply, which
    # comes before the content reasons, and a lone value, which comes last
    try:
        fill_sections(sections, outputs, lang, slots)
    except Unparsed as exc:
        if exc.reason != "lone_value":
            return Report(exc.reason)
        found.add("lone_value")
    for reason in REASONS:
        if reason in found:
            return Report(reason, *(first if reason == "ordinal" else ()))
    return Report(None, passed=tuple(passed))


def refusal_reason(reply, inputs, outputs, lang="en", layout=SECTIONS,
                   directory=None, marks=None, slots=None):
    """The one reason a reply is refused, or None when it may be shown: the
    first that applies in the fixed order of REASONS, the check stopping there
    (ADR-004). Only a caller that reports reasons (the VER-039 run, the
    tests) reads this; the live planner keeps only the FR-012 counts."""
    return refusal_report(reply, inputs, outputs, lang, layout, directory, marks, slots).reason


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
