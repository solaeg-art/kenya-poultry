"""T-036 (I-002 TASK-017), AC4: every new made-up table file names itself
and its version, holds low, typical and high ends, has one source-record
row per value and a made-up approval naming its fingerprint (the sha256 of
the file's bytes), and holds no structural value (BR-003)."""
import csv
import hashlib
import re
from decimal import Decimal

import pytest

from apps.planner import fit_tables
from apps.planner.tables import parse

NAMES = fit_tables.table_names()
EXPECTED = ["bird_range", "density", "drainage", "experience", "flock_start", "house_parts",
            "house_sizes", "layout", "placement", "places", "ventilation", "warmth_method", "water_storage"]


def raw(name):
    return (fit_tables.TABLE_DIR / f"{name}.csv").read_bytes()


def key_columns(table):
    return [h for h in table.header if h not in ("low", "typical", "high", "use")]


def test_ac4_the_tables_are_the_ones_the_engine_needs():
    assert NAMES == EXPECTED
    # every table has its sources and approval files, and nothing else is in the directory
    files = sorted(p.name for p in fit_tables.TABLE_DIR.iterdir())
    assert files == sorted(f"{n}.{kind}" for n in NAMES for kind in ("csv", "sources.csv", "approval.csv"))


@pytest.mark.parametrize("name", NAMES)
def test_ac4_table_names_itself_and_its_version_unchecked(name):
    table = parse(raw(name))
    assert table.name == name and table.version == "1" and table.checked is False
    text = raw(name).decode()
    assert "CON-004" in text and "UNCHECKED" in text


@pytest.mark.parametrize("name", NAMES)
def test_ac4_every_value_holds_low_typical_and_high_ends(name):
    table = parse(raw(name))
    assert table.header[-4:] == ["low", "typical", "high", "use"]
    assert table.rows
    for row in table.rows:
        assert row["use"] in ("low", "typical", "high")
        ends = [row["low"], row["typical"], row["high"]]
        assert all(e != "" for e in ends)
        try:
            low, typical, high = (Decimal(e) for e in ends)
        except Exception:
            assert len(set(ends)) == 1, row  # a text value repeats its one answer
        else:
            assert low <= typical <= high, row


@pytest.mark.parametrize("name", NAMES)
def test_ac4_one_source_record_row_per_value(name):
    table = parse(raw(name))
    ids = ["|".join(row[k] for k in key_columns(table)) for row in table.rows]
    assert len(set(ids)) == len(ids)
    sources = fit_tables.source_rows(name)
    assert [s["value_id"] for s in sources] == ids
    for s in sources:
        assert s["source"] == "made-up-T036" and s["seller"] in ("yes", "no")
        assert s["confidence"] and s["page_or_excerpt"] and re.fullmatch(r"\d{4}-\d{2}", s["month_checked"])
        assert s["borrowed"] in ("yes", "no")


@pytest.mark.parametrize("name", NAMES)
def test_ac4_made_up_approval_names_the_fingerprint(name):
    approvals = fit_tables.approval_rows(name)
    assert len(approvals) == 1
    approval = approvals[0]
    assert approval["table"] == name and approval["version"] == "1"
    assert approval["fingerprint"] == hashlib.sha256(raw(name)).hexdigest() == parse(raw(name)).fingerprint
    assert "made up" in approval["status"] and "unchecked" in approval["status"]
    assert approval["approved_by"] == "made-up approver"


def test_ac4_bird_range_is_20_to_5000():
    rows = {r["item"]: r for r in parse(raw("bird_range")).rows}
    assert (rows["min_birds"]["typical"], rows["max_birds"]["typical"]) == ("20", "5000")


# BR-003: nothing structural. CON-005: nothing from the reference pictures or
# the Ghanaian plan (a blunt word check; komy's reading is the real check).
BANNED = ["beam", "post", "foundation", "footing", "roof", "raised", "stilt", "concrete",
          "truss", "rafter", "ghana", "cedi", "tiktok", "walled", "wall"]


@pytest.mark.parametrize("name", NAMES)
def test_ac4_no_structural_value_and_no_banned_source(name):
    for path in (fit_tables.TABLE_DIR / f"{name}{s}" for s in (".csv", ".sources.csv", ".approval.csv")):
        words = re.findall(r"[a-z]+", path.read_text().lower().replace("_", " "))
        assert not set(words) & set(BANNED), (path.name, set(words) & set(BANNED))


def test_ac4_every_table_value_the_engine_reads_has_a_row():
    tables = fit_tables.TableSet()
    with pytest.raises(KeyError):
        tables.text("density", "ducks", "birds_per_m2")  # a gap is never guessed
    assert tables.has("density", "layers", "birds_per_m2")
    assert [v["table"] for v in tables.versions()] == ["density"]
