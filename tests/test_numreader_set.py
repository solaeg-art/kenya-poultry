"""Shape checks for the SPIKE-002 frozen sentence set (AC1).

The test loads the two sentence files and checks every AC1 minimum: counts
per language, per form class and per kind of number, the required forms, the
hand-written values, and the shape of every record. It imports no reader code
and needs no database.
"""

import json
import re
from pathlib import Path

import pytest

SET_DIR = Path(__file__).resolve().parents[1] / "apps" / "numreader" / "sentence_set"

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
SEPARATOR_RE = re.compile(r"\d,\d{3}")

# AC1 item (3) forms must appear at least twice in the language they belong to;
# the worked examples must appear at least once.
REQUIRED = {
    "en": {
        "twice": ["5 hundred", "half", "double", "a dozen"],
        "once": [
            "manure shed 3 m by 2 m",
            "60 square metres",
            "1 m high",
            "10 m downhill",
            "300 birds",
            "8 feeders",
            "at 18 weeks",
            "for 3 weeks",
            "every 2 days",
            "Step 3 of 8",
            "the third step",
            "KES 200,000 to 500,000",
            "between 5 and 8",
            "200,000",
            "KES 1,500",
            "two hundred thousand",
            "half a million",
            "1.5 m",
            "a quarter",
            "one third",
        ],
    },
    "sw": {
        "twice": ["mia tatu na hamsini", "mia 5", "nusu", "mara mbili", "dazeni"],
        "once": [
            "mita 3 kwa mita 2",
            "mita za mraba 60",
            "kuku 300",
            "vyombo 8",
            "wiki ya 18",
            "kwa wiki 3",
            "kila siku 2",
            "Hatua ya 3 kati ya 8",
            "hatua ya tatu",
            "KES 200,000 hadi 500,000",
            "kati ya 5 na 8",
            "laki mbili",
            "laki 5",
            "elfu ishirini",
            "milioni moja",
            "mita 1.5",
            "robo",
            "theluthi moja",
        ],
    },
}

Q090_NEEDS = ["laki mbili", "laki 5", "elfu ishirini", "milioni moja",
              "KES 200,000 hadi 500,000", "kati ya 5 na 8",
              "mia tatu na hamsini", "nusu", "mara mbili"]


def load(lang):
    path = SET_DIR / (lang + ".json")
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


DATA = {lang: load(lang) for lang in ("en", "sw")}


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_top_level_shape(lang):
    data = DATA[lang]
    assert data["language"] == lang
    assert data["version"] == 1
    assert isinstance(data["with_numbers"], list)
    assert isinstance(data["number_free"], list)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_minimum_counts(lang):
    data = DATA[lang]
    with_numbers = data["with_numbers"]
    number_free = data["number_free"]
    assert len(with_numbers) >= 110, "at least 110 sentences with numbers"
    assert len(number_free) >= 55, "at least 55 number-free sentences"
    assert sum(1 for row in number_free if row["trap"]) >= 12, "at least 12 trap words"


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_form_classes(lang):
    counts = {name: 0 for name in CLASSES}
    for row in DATA[lang]["with_numbers"]:
        assert row["classes"], row["id"] + " has no class label"
        assert set(row["classes"]) <= CLASSES, row["id"] + " has an unknown class"
        for name in row["classes"]:
            counts[name] += 1
    for name in CLASSES:
        assert counts[name] >= 12, "%s: only %d %s sentences" % (lang, counts[name], name)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_kinds(lang):
    counts = {name: 0 for name in KINDS}
    for row in DATA[lang]["with_numbers"]:
        assert row["kinds"], row["id"] + " has no kind label"
        assert set(row["kinds"]) <= KINDS, row["id"] + " has an unknown kind"
        for name in row["kinds"]:
            counts[name] += 1
    for name in KINDS:
        assert counts[name] >= 6, "%s: only %d %s sentences" % (lang, counts[name], name)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_required_forms(lang):
    texts = [row["text"].lower() for row in DATA[lang]["with_numbers"]]
    for phrase in REQUIRED[lang]["twice"]:
        hits = sum(1 for text in texts if phrase.lower() in text)
        assert hits >= 2, "%s: %r appears in %d sentences" % (lang, phrase, hits)
    for phrase in REQUIRED[lang]["once"]:
        hits = sum(1 for text in texts if phrase.lower() in text)
        assert hits >= 1, "%s: %r is missing" % (lang, phrase)
    joined = "\n".join(texts)
    assert "kes" in joined, lang + " has no KES currency prefix"
    assert SEPARATOR_RE.search(joined), lang + " has no thousands separator"
    assert re.search(r"\d", joined), lang + " has no figures"


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_every_sentence(lang):
    seen_ids = set()
    seen_texts = set()
    for row in DATA[lang]["with_numbers"]:
        ident = row["id"]
        assert ident.startswith(lang + "-") and len(ident) == len(lang) + 4
        assert ident not in seen_ids, "duplicate id " + ident
        seen_ids.add(ident)
        text = row["text"]
        assert isinstance(text, str) and text.strip()
        assert text not in seen_texts, "duplicate sentence " + ident
        seen_texts.add(text)
        assert isinstance(row["numbers"], list) and row["numbers"], ident + " has no number"
        cursor = 0
        for number in row["numbers"]:
            assert set(number) == {"surface", "value", "kind"}, ident + " bad number keys"
            surface = number["surface"]
            value = number["value"]
            assert isinstance(surface, str) and surface, ident + " empty surface"
            assert isinstance(value, str) and VALUE_RE.match(value), \
                ident + " bad value " + repr(value)
            assert "," not in value, ident + " value has a separator"
            assert number["kind"] in {"number", "multiplier"}, ident + " bad number kind"
            at = text.find(surface, cursor)
            assert at >= 0, "%s: surface %r missing or out of order" % (ident, surface)
            cursor = at + len(surface)


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_number_free(lang):
    seen_ids = set()
    for row in DATA[lang]["number_free"]:
        ident = row["id"]
        assert ident.startswith(lang + "-nf-")
        assert ident not in seen_ids, "duplicate id " + ident
        seen_ids.add(ident)
        assert isinstance(row["text"], str) and row["text"].strip()
        assert isinstance(row["trap"], bool)
        assert not re.search(r"\d", row["text"]), ident + " contains a digit"


def test_q090():
    sw = DATA["sw"]["with_numbers"]
    marked = [row for row in sw if row.get("q090")]
    assert len(marked) == 20, "exactly 20 Swahili sentences carry q090"
    assert all(row["q090"] is True for row in marked)
    assert not any(row.get("q090") for row in DATA["en"]["with_numbers"])
    kinds = set()
    for row in marked:
        kinds.update(row["kinds"])
    assert kinds == KINDS, "q090 sentences must cover every kind, missing: %s" % (KINDS - kinds)
    blob = " ".join(row["text"] for row in marked).lower()
    for phrase in Q090_NEEDS:
        assert phrase.lower() in blob, "q090 set is missing %r" % phrase


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: this shape test needs no database."""
    return None
