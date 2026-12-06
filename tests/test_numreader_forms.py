"""Shape and scored checks for T-015's new forms sentences (AC1, AC2, AC4).

The shape tests load the two new sentence files and check AC1's minimums:
sentences per language and form, the "one" number and pronoun counts, the
number-free trap counts, unique ids, and that every surface is present in its
sentence. The scored tests run ``read_numbers`` over every new sentence and
print each missed, extra or wrong number. The AC4 tests cover the eleventh-hour
idiom, the eleventh and twelfth ordinals in real phrases, a Swahili ordinal
inside a phrase, and the amount and multiplier words read at Base-sha.

Expected values are hand-written from the sentences; the reader never edits
them. Plain pytest, no database.
"""

import json
import re
from pathlib import Path

import pytest

from apps.numreader.reader import read_numbers

SET_DIR = Path(__file__).resolve().parents[1] / "apps" / "numreader" / "forms_set"

FORMS = {
    "swahili_scale_remainder",
    "ordinal_above_tenth",
    "decimal_under_scale",
    "english_bare_words",
    "swahili_bare_below_100",
}
FORM_LANGS = {
    "en": ["ordinal_above_tenth", "decimal_under_scale", "english_bare_words"],
    "sw": [
        "swahili_scale_remainder",
        "ordinal_above_tenth",
        "decimal_under_scale",
        "swahili_bare_below_100",
    ],
}
CLASSES = {"figures", "number_words", "mixed", "amount_words"}
KINDS = {
    "size_units",
    "counts",
    "ages_periods",
    "steps",
    "ranges",
    "separators_currency",
    "large_words",
    "decimals_fractions",
}
VALUE_RE = re.compile(r"^(?:\d+|\d+\.\d+|\d+/\d+)$")

# AC1's named examples: phrase, expected value, and the language it belongs to.
REQUIRED = {
    "sw": [
        ("laki moja na tano", "105000"),
        ("hatua ya kumi na moja", "11"),
        ("ya ishirini", "20"),
        ("elfu 1.5", "1500"),
        ("laki 2.5", "250000"),
        ("kumi na mbili", "12"),
        ("ishirini na tano", "25"),
        ("kuku thelathini na sita", "36"),
    ],
    "en": [
        ("eight feeders", "8"),
        ("twelve weeks", "12"),
        ("eighteen", "18"),
        ("twenty-five", "25"),
        ("twenty five", "25"),
        ("twenty-five thousand", "25000"),
        ("1.5 million", "1500000"),
        ("eleventh", "11"),
        ("twelfth", "12"),
        ("twentieth", "20"),
        ("twenty-first", "21"),
    ],
}

BASE_SHA_AMOUNTS = [
    ("Use half a bag of feed.", "1/2", "number"),
    ("Double the litter in the pen.", "2", "multiplier"),
    ("Take a dozen trays to the store.", "12", "number"),
    ("Tumia nusu ya gunia la chakula.", "1/2", "number"),
    ("Ongeza mara mbili chakula.", "2", "multiplier"),
]


def _load(lang):
    with (SET_DIR / (lang + ".json")).open(encoding="utf-8") as handle:
        return json.load(handle)


DATA = {lang: _load(lang) for lang in ("en", "sw")}


# --- AC1 shape checks ------------------------------------------------------


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_top_level_shape(lang):
    data = DATA[lang]
    assert data["language"] == lang
    assert data["version"] == 1
    assert isinstance(data["with_numbers"], list)
    assert isinstance(data["number_free"], list)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_form_minimums(lang):
    counts = {form: 0 for form in FORM_LANGS[lang]}
    for row in DATA[lang]["with_numbers"]:
        assert row.get("form") in FORMS, row["id"] + " has no known form"
        assert row["form"] in FORM_LANGS[lang], \
            row["id"] + " uses a form that does not exist in " + lang
        counts[row["form"]] += 1
    for form, count in counts.items():
        assert count >= 5, "%s: only %d %s sentences" % (lang, count, form)


def test_one_counts():
    en = DATA["en"]
    number_ones = [row for row in en["with_numbers"] if row.get("one_number")]
    assert len(number_ones) >= 4, "at least 4 sentences where one is a number"
    for row in number_ones:
        assert row["numbers"], row["id"] + " has no number"
        assert row["numbers"][0]["value"] == "1", row["id"] + " one is not 1"
    pronoun_ones = [row for row in en["number_free"] if row.get("one_pronoun")]
    assert len(pronoun_ones) >= 4, "at least 4 sentences where one is a pronoun"
    for row in pronoun_ones:
        assert re.search(r"\bone\b", row["text"], re.IGNORECASE), \
            row["id"] + " has no pronoun one"


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_trap_counts(lang):
    number_free = DATA[lang]["number_free"]
    traps = [row for row in number_free if row["trap"]]
    assert len(traps) >= 12, "%s: only %d trap sentences" % (lang, len(traps))


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_every_sentence_shape(lang):
    data = DATA[lang]
    seen_ids = set()
    seen_texts = set()
    for row in data["with_numbers"]:
        ident = row["id"]
        assert ident.startswith(lang + "-") and ident not in seen_ids, \
            "duplicate or foreign id " + ident
        seen_ids.add(ident)
        text = row["text"]
        assert isinstance(text, str) and text.strip()
        assert text not in seen_texts, "duplicate sentence " + ident
        seen_texts.add(text)
        assert row["classes"], ident + " has no class label"
        assert set(row["classes"]) <= CLASSES, ident + " has an unknown class"
        assert row["kinds"], ident + " has no kind label"
        assert set(row["kinds"]) <= KINDS, ident + " has an unknown kind"
        assert isinstance(row["numbers"], list) and row["numbers"], \
            ident + " has no number"
        cursor = 0
        for number in row["numbers"]:
            assert set(number) == {"surface", "value", "kind"}, \
                ident + " bad number keys"
            surface = number["surface"]
            value = number["value"]
            assert isinstance(surface, str) and surface, ident + " empty surface"
            assert isinstance(value, str) and VALUE_RE.match(value), \
                ident + " bad value " + repr(value)
            assert "," not in value, ident + " value has a separator"
            assert number["kind"] in {"number", "multiplier"}, \
                ident + " bad number kind"
            at = text.find(surface, cursor)
            assert at >= 0, "%s: surface %r missing or out of order" % (
                ident, surface)
            cursor = at + len(surface)
    for row in data["number_free"]:
        ident = row["id"]
        assert ident.startswith(lang + "-") and ident not in seen_ids, \
            "duplicate or foreign id " + ident
        seen_ids.add(ident)
        assert isinstance(row["text"], str) and row["text"].strip()
        assert isinstance(row["trap"], bool)
        assert not re.search(r"\d", row["text"]), ident + " contains a digit"


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_required_examples(lang):
    rows = DATA[lang]["with_numbers"]
    for phrase, value in REQUIRED[lang]:
        found = [
            row for row in rows
            if phrase.lower() in row["text"].lower()
            and any(number["value"] == value for number in row["numbers"])
        ]
        assert found, "%s: %r with value %s is missing" % (lang, phrase, value)


# --- AC2 scored run --------------------------------------------------------


def _mismatches(row):
    """Every missed, extra or wrong number for one with-number sentence."""
    expected = row["numbers"]
    got = read_numbers(row["text"])
    problems = []
    for index in range(max(len(expected), len(got))):
        if index >= len(expected):
            problems.append(
                "extra number %r (position %d)"
                % (got[index]["value"], index + 1))
            continue
        if index >= len(got):
            problems.append(
                "missed %r (position %d)"
                % (expected[index]["value"], index + 1))
            continue
        want, have = expected[index], got[index]
        if have["value"] != want["value"]:
            problems.append(
                "wrong value at position %d: expected %r, reader returned %r"
                % (index + 1, want["value"], have["value"]))
        if have["kind"] != want["kind"]:
            problems.append(
                "wrong kind at position %d: expected %r, reader returned %r"
                % (index + 1, want["kind"], have["kind"]))
    return problems


def _score(data):
    failures = []
    for row in data["with_numbers"]:
        problems = _mismatches(row)
        if problems:
            failures.append(
                row["id"] + ": " + row["text"] + "\n    "
                + "\n    ".join(problems))
    assert not failures, (
        "%d of %d sentences with numbers mismatch\n\n" % (
            len(failures), len(data["with_numbers"]))
        + "\n\n".join(failures))


def test_english_with_numbers():
    """AC2: every English sentence with numbers, exactly, in value and kind."""
    _score(DATA["en"])


def test_swahili_with_numbers():
    """AC2: every Swahili sentence with numbers, exactly, in value and kind."""
    _score(DATA["sw"])


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_number_free_reads_none(lang):
    """AC2: every new number-free sentence finds no number."""
    offenders = []
    for row in DATA[lang]["number_free"]:
        got = read_numbers(row["text"])
        if got:
            offenders.append(
                row["id"] + ": " + row["text"] + " -> "
                + ", ".join(number["value"] for number in got))
    assert not offenders, (
        "%d number-free sentences returned numbers:\n" % len(offenders)
        + "\n".join(offenders))


# --- AC4 specific checks ---------------------------------------------------


def _pairs(text):
    return [(number["value"], number["kind"]) for number in read_numbers(text)]


def test_eleventh_hour_idiom_is_silent():
    """Q-106: the idiom yields no number, and the set's idiom is its own."""
    assert _pairs("The eleventh-hour repair saved the roof.") == []
    hits = [
        row for row in DATA["en"]["number_free"]
        if "eleventh-hour" in row["text"].lower()
    ]
    assert len(hits) == 1, "the set needs exactly one eleventh-hour trap"
    assert hits[0]["text"] != "The eleventh-hour repair saved the roof."


def test_ordinal_day_and_week():
    """AC4: real ordinals above tenth are read as their number."""
    assert _pairs("Move the birds on the eleventh day.") == [("11", "number")]
    assert _pairs("The twelfth week starts laying.") == [("12", "number")]


def test_swahili_ordinal_in_phrase():
    """AC4: a Swahili ordinal above tenth inside a phrase keeps its value."""
    assert _pairs(
        "Katika siku ya kumi na nne tunabadilisha matandazo."
    ) == [("14", "number")]


def test_multipliers_and_amount_words_unchanged():
    """AC4: FR-003's multiplier and amount words still read as at Base-sha."""
    for text, value, kind in BASE_SHA_AMOUNTS:
        assert _pairs(text) == [(value, kind)], text


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: this test needs no database."""
    return None
