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
import functools
import hashlib
import json
import re
import unicodedata
from html import escape as _html_escape
from pathlib import Path
from string import Formatter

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


def _withhold_entry(entry):
    """One entry for a match that withholds: its words joined by the
    withholding gap; punctuation inside the entry ("e. coli", "marek's") must
    be present as written; hyphens and spaces between words are a gap."""
    pieces = re.split(rf"({_ALNUM}+)", _fold(entry))
    words = pieces[1::2]
    seps = pieces[0::2]

    def literal(chars, edge=False):
        return "".join(r"[ \t]*\n?[ \t]*" if char.isspace() else re.escape(char)
                       for char in (chars.strip() if edge else chars))

    out = literal(seps[0], edge=True) + _BEFORE
    for index, word in enumerate(words):
        if index:
            sep = seps[index]
            out += _WITHHOLD_GAP if not sep.strip(" \t-") else literal(sep)
        out += re.escape(word)
    return out + _AFTER + literal(seps[-1], edge=True)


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
        self._cell_of, self._starts = [], []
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

    def cut(self, pattern):
        """The NFKC copy, and which of its characters were capitals, with
        every span `pattern` finds on the NFC copy removed at exactly the
        same characters and a word gap left in its place."""
        spans = []
        for found in pattern.finditer(self.nfc):
            if found.end() == found.start():
                continue
            start = self._starts[self._cell_of[found.start()]]
            end = self._starts[self._cell_of[found.end() - 1] + 1]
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
_ORDINAL = _withhold(
    _ORDINALS["en"] + _ORDINALS["sw"],
    extra="|".join([
        _BEFORE + "(?:" + "|".join(map(re.escape, _ORDINALS["sw_concord"])) + ")(?:"
        + _WITHHOLD_GAP + r"|\s+)(?:"
        + "|".join(map(re.escape, _ORDINALS["sw_number"])) + ")" + _AFTER,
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

# The refusal reasons, in the order the check reports the first (ADR-004).
REASONS = ("layout", "unlisted_slot", "ordinal", "number", "listed_word_or_phrase")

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
    """The sections of a reply, each with slots of known names only. A reply
    holding a refusing character does not parse (reason "layout")."""
    if isinstance(reply, str) and _refusing_character(reply):
        raise Unparsed("refusing character")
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
    read = _Read(text)
    words = read.nfkc
    if _seen(_ORDINAL, words):
        reasons.append("ordinal")
    unlisted, capitals = read.cut(_ALLOWED)
    joined = _joined(unlisted)
    if (_has_figure(_SLOT.sub(" ", text)) or _JOINED_SLOTS.search(text)
            or read_numbers(unlisted) or read_numbers(joined)
            or _COUNT_WORDS.search(unlisted) or _COUNT_WORDS.search(joined)
            or _written_number(unlisted, capitals)
            or _written_number(*_joined(unlisted, capitals))):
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
