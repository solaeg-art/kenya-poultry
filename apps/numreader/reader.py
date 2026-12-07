"""A rule-based number reader for English and Swahili plan sentences.

One public function, ``read_numbers(text)``, returns the numbers found in a
sentence, in sentence order, one dict per number:

    {"value": "350", "kind": "number", "surface": "mia tatu na hamsini"}

Values are exact strings: whole numbers without separators ("200000"),
decimals as written ("1.5"), fractions ("1/3"). A range is two numbers; an
ordinal is its number, including ordinals above tenth ("eleventh" is 11,
"twentieth" is 20, "twenty-first" is 21), except inside the idiom where an
ordinal is directly joined to "hour", with a hyphen or a space ("eleventh-
hour", "the eleventh hour"): there it is an expression, not a count, and
stays silent. "half"/"nusu" is "1/2"; "a quarter"/"robo" is
"1/4"; "a dozen"/"dazeni" is "12"; a multiplier ("double", "twice",
"mara mbili") is "2" with kind "multiplier"; "half a million"/"nusu ya
milioni" is "500000". A decimal figure under a scale word is scaled exactly,
without float loss ("elfu 1.5" and "1.5 million" are 1500 and 1500000; "1.5"
alone stays "1.5"). English bare number words are read ("eight" is 8,
"twelve weeks" is 12, "eighteen" is 18, "twenty-five" and "twenty five" are
25, "twenty-five thousand" is 25000, "twelve hundred" is 1200), except
"one" when it is bound as a pronoun in its own phrase, standing for a thing
already mentioned ("no one", "each one", "the small one", "one of the
feeders"), which stays silent, while a numeric "one" in its own phrase is
still read ("Put the lime in one bucket." is 1). Swahili numbers below one
hundred read as one
number ("kumi na mbili" is 12, "ishirini na tano" is 25). A Swahili scale
word takes its quantity whole ("elfu arobaini na tano" is 45000) and a unit
quantity is multiplied, with the remainder after the head scale word read at
that word's own remainder size ("mia tatu na hamsini" is 350, "elfu mbili na
tano" is 2005, "laki moja na tano" is 105000, "milioni moja na laki tano" is
1500000). Units and currency names are not numbers. Word boundaries keep
words that merely contain a number word inside them ("miaka", "sababu",
"mkutano", "someone", "often") silent. Language is not a parameter: the same
rules work over both languages' sentences.

Standard library only. No network, no file reads at import, no settings.
"""

import re

# --- word lists (integers) ------------------------------------------------

EN_UNITS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
EN_TEENS = {
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}
EN_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
EN_SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000}
EN_ORDINAL_UNITS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
}
EN_ORDINALS = dict(EN_ORDINAL_UNITS)
EN_ORDINALS.update({
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
    "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17,
    "eighteenth": 18, "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
    "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "seventieth": 70,
    "eightieth": 80, "ninetieth": 90,
})

SW_UNITS = {
    "moja": 1, "mbili": 2, "tatu": 3, "nne": 4, "tano": 5,
    "sita": 6, "saba": 7, "nane": 8, "tisa": 9,
}
SW_TENS = {
    "kumi": 10, "ishirini": 20, "thelathini": 30, "arobaini": 40,
    "hamsini": 50, "sitini": 60, "sabini": 70, "themanini": 80,
    "tisini": 90,
}
SW_SCALES = {"mia": 100, "elfu": 1000, "laki": 100000, "milioni": 1000000}
# "pili" is the ordinal "second"; the cardinal two is "mbili".
SW_ORDINALS = {"pili": 2}

SW_ALL = {}
SW_ALL.update(SW_UNITS)
SW_ALL.update(SW_TENS)
SW_ALL.update(SW_ORDINALS)

# What one bare unit or ten adds up to after each scale word's head quantity:
# after mia or elfu the remainder counts as it is; after laki it counts in
# thousands; after milioni a named scale word carries its own scale.
_SW_SUBSCALE = {100: 1, 1000: 1, 100000: 1000, 1000000: 1}

# --- regex building blocks ------------------------------------------------


def _alternation(words):
    """Longest-first alternation of word-boundary-safe tokens."""
    return "|".join(sorted(words, key=len, reverse=True))


EN_HEAD = _alternation(list(EN_UNITS) + list(EN_TEENS) + list(EN_TENS))
EN_SCALE = _alternation(EN_SCALES)
EN_WORD = _alternation(list(EN_UNITS) + list(EN_TENS) + list(EN_SCALES))
EN_TEN = _alternation(EN_TENS)
EN_UNIT_OR_TEEN = _alternation(list(EN_UNITS) + list(EN_TEENS))
EN_ORD_UNIT = _alternation(EN_ORDINAL_UNITS)
SW_SMALL = _alternation(SW_UNITS)
SW_WORD = _alternation(SW_ALL)
SW_SCALE = _alternation(SW_SCALES)
SW_COMPOUND = _alternation(list(SW_ALL) + list(SW_SCALES))
SW_TEN = _alternation(SW_TENS)
SEP = r"[\s\-]+"  # spaces or a hyphen join English compound parts
FIGURE = r"\d+(?:,\d{3})*(?:\.\d+)?"

# Priority order matters: fixed phrases first, then scale-word expressions
# (Swahili scale words before bare Swahili tens), then figures, then English
# compounds (which carry a unit or a scale word, so a bare "one" as a pronoun
# never matches here), then single words last.
_MAIN = re.compile(
    r"\b(?:"
    r"(?P<halfm>half\s+a\s+million)"
    r"|(?P<nusum>nusu\s+ya\s+milioni)"
    r"|(?P<maram>mara\s+(?P<maram_w>" + SW_WORD + r"))"
    r"|(?P<thel>theluthi\s+(?P<thel_w>" + SW_SMALL + r"))"
    r"|(?P<roboc>robo\s+(?P<roboc_w>" + SW_WORD + r"))"
    r"|(?P<thirdf>(?:a|one)\s+third)"
    r"|(?P<quartf>(?:a|one)\s+quarter)"
    r"|(?P<threeq>three\s+quarters)"
    r"|(?P<dozen>a\s+dozen)"
    r"|(?P<dazeni>dazeni(?:\s+moja)?)"
    r"|(?P<swsc>(?P<swsc_s>" + SW_SCALE + r")\s+(?:"
    r"(?P<swsc_f>" + FIGURE + r")"
    r"|(?P<swsc_c>(?:" + SW_COMPOUND + r")(?:\s+(?:na\s+)?(?:" + SW_COMPOUND + r"))*)))"
    r"|(?P<swc>(?P<swc_t>" + SW_TEN + r")\s+na\s+(?P<swc_u>" + SW_SMALL + r"))"
    r"|(?P<frac>\d+/\d+)"
    r"|(?P<fig>(?P<fig_n>" + FIGURE + r")(?:\s+(?P<fig_s>" + EN_SCALE + r"))?)"
    r"|(?P<enw>(?:" + EN_HEAD + r")(?:(?:\s+(?:and\s+)?)(?:" + EN_WORD + r"))*"
    r"\s+(?:" + EN_SCALE + r")(?:(?:\s+(?:and\s+)?)(?:" + EN_WORD + r"))*)"
    r"|(?P<encomp>(?P<encomp_t>" + EN_TEN + r")"
    r"(?:" + SEP + r"(?:(?P<encomp_u>" + EN_UNIT_OR_TEEN + r")"
    r"|(?P<encomp_o>" + EN_ORD_UNIT + r")))?"
    r"(?:" + SEP + r"(?P<encomp_s>" + EN_SCALE + r"))?)"
    r"|(?P<word>" + _alternation(
        list(EN_ORDINALS)
        + list(EN_UNITS) + list(EN_TEENS) + list(EN_TENS)
        + ["double", "twice", "half", "nusu", "robo", "dozen", "dazeni"]
        + list(SW_ALL)
    ) + r")"
    r")\b",
    re.IGNORECASE,
)

# --- single-word lookup tables --------------------------------------------

_HALF_VALUES = {"half": "1/2", "nusu": "1/2", "robo": "1/4"}
_DOZEN_VALUES = {"dozen": "12", "dazeni": "12"}
_MULTIPLIER_WORDS = {"double": "2", "twice": "2"}
_WORD_VALUES = {}
_WORD_VALUES.update(EN_ORDINALS)
_WORD_VALUES.update(EN_UNITS)
_WORD_VALUES.update(EN_TEENS)
_WORD_VALUES.update(EN_TENS)
_WORD_VALUES.update(SW_ALL)

# "one" standing for a thing already named is bound inside its own short
# phrase: the words between the "one" and the nearest clause break (a
# preposition or conjunction, a comma, or the sentence boundary). Any of
# these determiners inside that phrase marks the "one" as a pronoun ("no
# one", "each one", "the small one"); a determiner in an earlier phrase does
# not ("Put the lime in one bucket.").
_ONE_PRONOUN_BEFORE = re.compile(
    r"\b(?:the|a|an|no|each|every|this|that|these|those|which|any|some|"
    r"another|either|neither)\b",
    re.IGNORECASE,
)
# Clause breaks that end one phrase and start the next ("the lime in one",
# "a clean cloth and one", "For each one, add one").
_ONE_PHRASE_BREAK = re.compile(
    r"\b(?:in|on|at|by|with|for|to|from|of|into|onto|upon|up|down|out|off|"
    r"near|under|over|above|below|after|before|between|through|along|"
    r"around|behind|beside|during|since|until|till|against|without|within|"
    r"per|than|as|and|or|but|nor|then|so|yet|if|because|though|although|"
    r"while|when|once|plus|via|amid|toward|towards|across|past)\b",
    re.IGNORECASE,
)
# "one of ..." stands for a member of a named set at any position
# ("One of the feeders is broken.").
_ONE_OF = re.compile(r"\s+of\b", re.IGNORECASE)
# An ordinal joined to "hour", with a hyphen or a space, is an idiom, not a
# count ("eleventh-hour", "the eleventh hour").
_HOUR_IDIOM = re.compile(r"(?:-|\s+)hour\b", re.IGNORECASE)

# --- value helpers ---------------------------------------------------------


def _figure_value(digits, scale=None):
    """Exact value of a figure token: separators dropped, decimals kept.

    With a scale word, a decimal is scaled by exact integer arithmetic, so
    "1.5 thousand" is 1500 and "0.75 million" is 750000 with no float loss,
    and the result is in canonical form with no trailing zeros.
    """
    digits = digits.replace(",", "")
    if scale is None:
        return digits
    whole, _, frac = digits.partition(".")
    numerator = int(whole + frac) if frac else int(whole)
    denominator = 10 ** len(frac)
    scaled = numerator * scale
    if scaled % denominator == 0:
        return str(scaled // denominator)
    # Exact decimal result, built from the digits themselves, in canonical
    # form with no trailing zeros ("1.2345 thousand" is "1234.5").
    text = str(scaled).rjust(len(frac) + 1, "0")
    whole = text[:-len(frac)]
    frac_digits = text[-len(frac):].rstrip("0")
    return whole + "." + frac_digits if frac_digits else whole


def _english_compound_value(tokens):
    """Value of an English number-word compound such as
    "two hundred and fifty thousand"."""
    total = 0
    current = 0
    for token in tokens:
        if token in EN_UNITS:
            current += EN_UNITS[token]
        elif token in EN_TEENS:
            current += EN_TEENS[token]
        elif token in EN_TENS:
            current += EN_TENS[token]
        elif token == "hundred":
            current = (current or 1) * EN_SCALES["hundred"]
        else:  # thousand or million
            total += (current or 1) * EN_SCALES[token]
            current = 0
    return total + current


def _swahili_bare_group(values, scale):
    """Value of one run of bare Swahili number words under a scale word.

    A tens-led run belongs to the scale ("arobaini na tano" under "elfu" is
    45 x 1000). A unit-led run multiplies its head word and adds the rest at
    the scale's remainder size ("tatu na hamsini" under "mia" is 350; "moja
    na tano" under "laki" is 105000).
    """
    if not values:
        return 0
    if values[0] >= 10:
        return sum(values) * scale
    return values[0] * scale + sum(values[1:]) * _SW_SUBSCALE.get(scale, 1)


def _swahili_scale_value(scale, tokens):
    """Value of a Swahili scale-word expression.

    The head scale word takes its whole quantity ("elfu arobaini na tano" is
    45 x 1000). The connector "na" is skipped. A scale word inside the
    compound starts a new group at its own scale ("milioni moja na laki
    tano" is 1000000 + 500000).
    """
    total = 0
    group = []
    current_scale = scale
    for token in tokens:
        if token == "na":
            continue
        if token in SW_SCALES:
            total += _swahili_bare_group(group, current_scale)
            group = []
            current_scale = SW_SCALES[token]
        else:
            group.append(SW_ALL[token])
    total += _swahili_bare_group(group, current_scale)
    return total


def _sentence_prefix(text, position):
    """The text from the last sentence boundary up to ``position``."""
    prefix = text[:position]
    cut = max(prefix.rfind(char) for char in ".!?;\n")
    return prefix[cut + 1:]


def _one_is_pronoun(text, position, end):
    """True when the "one" at ``position`` (ending at ``end``) is bound as a
    pronoun in its own phrase: a determiner between the nearest clause break
    and the "one" ("no one", "the small one"), or "one of ..." at any
    position ("One of the feeders is broken.").
    """
    prefix = _sentence_prefix(text, position)
    start = 0
    for match in _ONE_PHRASE_BREAK.finditer(prefix):
        start = match.end()
    comma = prefix.rfind(",")
    if comma + 1 > start:
        start = comma + 1
    if _ONE_PRONOUN_BEFORE.search(prefix[start:]):
        return True
    return bool(_ONE_OF.match(text, end))


# --- the reader ------------------------------------------------------------


def read_numbers(text):
    """Return the numbers in ``text`` in sentence order.

    One dict per number: {"value": exact string, "kind": "number" or
    "multiplier", "surface": the substring that was read}.
    """
    found = []
    for match in _MAIN.finditer(text):
        if match.group("halfm") or match.group("nusum"):
            value, kind = "500000", "number"
        elif match.group("maram"):
            word = match.group("maram_w").lower()
            value = _MULTIPLIER_WORDS.get(word, str(SW_ALL[word]))
            kind = "multiplier"
        elif match.group("thel"):
            value, kind = str(SW_UNITS[match.group("thel_w").lower()]) + "/3", "number"
        elif match.group("roboc"):
            value, kind = str(SW_ALL[match.group("roboc_w").lower()]) + "/4", "number"
        elif match.group("thirdf"):
            value, kind = "1/3", "number"
        elif match.group("quartf"):
            value, kind = "1/4", "number"
        elif match.group("threeq"):
            value, kind = "3/4", "number"
        elif match.group("dozen") or match.group("dazeni"):
            value, kind = "12", "number"
        elif match.group("swsc"):
            scale = SW_SCALES[match.group("swsc_s").lower()]
            if match.group("swsc_f"):
                value = _figure_value(match.group("swsc_f"), scale)
            else:
                tokens = [t.lower() for t in match.group("swsc_c").split()]
                value = str(_swahili_scale_value(scale, tokens))
            kind = "number"
        elif match.group("swc"):
            value, kind = str(
                SW_TENS[match.group("swc_t").lower()]
                + SW_UNITS[match.group("swc_u").lower()]
            ), "number"
        elif match.group("frac"):
            value, kind = match.group("frac"), "number"
        elif match.group("fig"):
            suffix = match.group("fig_s")
            value = _figure_value(
                match.group("fig_n"),
                EN_SCALES[suffix.lower()] if suffix else None,
            )
            kind = "number"
        elif match.group("enw"):
            tokens = [
                t.lower() for t in match.group("enw").split() if t.lower() != "and"
            ]
            value, kind = str(_english_compound_value(tokens)), "number"
        elif match.group("encomp"):
            base = EN_TENS[match.group("encomp_t").lower()]
            if match.group("encomp_u"):
                unit = match.group("encomp_u").lower()
                base += EN_UNITS.get(unit, EN_TEENS.get(unit, 0))
            elif match.group("encomp_o"):
                base += EN_ORDINAL_UNITS[match.group("encomp_o").lower()]
            scale = match.group("encomp_s")
            value = str(base * EN_SCALES[scale.lower()]) if scale else str(base)
            kind = "number"
        else:  # single word
            word = match.group("word").lower()
            if word in EN_ORDINALS and _HOUR_IDIOM.match(text, match.end()):
                continue  # an idiom like "eleventh-hour" is no count
            if word == "one" and _one_is_pronoun(
                text, match.start(), match.end()
            ):
                continue  # "one" standing for a thing already named
            if word in _MULTIPLIER_WORDS:
                value, kind = _MULTIPLIER_WORDS[word], "multiplier"
            elif word in _HALF_VALUES:
                value, kind = _HALF_VALUES[word], "number"
            elif word in _DOZEN_VALUES:
                value, kind = _DOZEN_VALUES[word], "number"
            else:
                value, kind = str(_WORD_VALUES[word]), "number"
        found.append({
            "value": value,
            "kind": kind,
            "surface": match.group(0),
        })
    return found
