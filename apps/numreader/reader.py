"""A rule-based number reader for English and Swahili plan sentences.

One public function, ``read_numbers(text)``, returns the numbers found in a
sentence, in sentence order, one dict per number:

    {"value": "350", "kind": "number", "surface": "mia tatu na hamsini"}

Values are exact strings: whole numbers without separators ("200000"),
decimals as written ("1.5"), fractions ("1/3"). A range is two numbers; an
ordinal is its number; "half"/"nusu" is "1/2"; "a quarter"/"robo" is "1/4";
"a dozen"/"dazeni" is "12"; a multiplier ("double", "twice", "mara mbili")
is "2" with kind "multiplier"; "half a million"/"nusu ya milioni" is
"500000". Units and currency names are not numbers. Word boundaries keep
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
EN_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
EN_SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000}
EN_ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
}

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

# --- regex building blocks ------------------------------------------------


def _alternation(words):
    """Longest-first alternation of word-boundary-safe tokens."""
    return "|".join(sorted(words, key=len, reverse=True))


EN_HEAD = _alternation(list(EN_UNITS) + list(EN_TENS))
EN_SCALE = _alternation(EN_SCALES)
EN_WORD = _alternation(list(EN_UNITS) + list(EN_TENS) + list(EN_SCALES))
SW_SMALL = _alternation(SW_UNITS)
SW_WORD = _alternation(SW_ALL)
SW_SCALE = _alternation(SW_SCALES)
FIGURE = r"\d+(?:,\d{3})*(?:\.\d+)?"

# Priority order matters: fixed phrases first, then scale-word expressions,
# then figures, then English compounds (which must contain a scale word, so a
# bare "one" as a pronoun never matches), then single words last.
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
    r"|(?P<swsc_c>(?:" + SW_WORD + r")(?:\s+na\s+(?:" + SW_WORD + r"))*)))"
    r"|(?P<frac>\d+/\d+)"
    r"|(?P<fig>(?P<fig_n>" + FIGURE + r")(?:\s+(?P<fig_s>" + EN_SCALE + r"))?)"
    r"|(?P<enw>(?:" + EN_HEAD + r")(?:(?:\s+(?:and\s+)?)(?:" + EN_WORD + r"))*"
    r"\s+(?:" + EN_SCALE + r")(?:(?:\s+(?:and\s+)?)(?:" + EN_WORD + r"))*)"
    r"|(?P<word>" + _alternation(
        list(EN_ORDINALS)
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
_WORD_VALUES.update(SW_ALL)

# --- value helpers ---------------------------------------------------------


def _figure_value(digits, scale=None):
    """Exact value of a figure token: separators dropped, decimals kept."""
    digits = digits.replace(",", "")
    if scale is None:
        return digits
    total = int(float(digits)) * scale
    return str(total)


def _english_compound_value(tokens):
    """Value of an English number-word compound such as
    "two hundred and fifty thousand"."""
    total = 0
    current = 0
    for token in tokens:
        if token in EN_UNITS:
            current += EN_UNITS[token]
        elif token in EN_TENS:
            current += EN_TENS[token]
        elif token == "hundred":
            current = (current or 1) * EN_SCALES["hundred"]
        else:  # thousand or million
            total += (current or 1) * EN_SCALES[token]
            current = 0
    return total + current


def _swahili_scale_value(scale, tokens):
    """Value of a Swahili scale-word expression.

    A tens-headed compound belongs to the scale ("elfu arobaini na tano" is
    45 x 1000); a unit-headed compound multiplies the head and adds the rest
    ("mia tatu na hamsini" is 3 x 100 + 50). The connector "na" is skipped.
    """
    values = [SW_ALL[token] for token in tokens if token != "na"]
    if values[0] >= 10:
        return sum(values) * scale
    return values[0] * scale + sum(values[1:])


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
        else:  # single word
            word = match.group("word").lower()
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
