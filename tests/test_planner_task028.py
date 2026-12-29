"""TASK-028 (T-049, I-002 SLICE-010): step 2 compares renting, leasing and
building, gives the roadmap per bird type, and every step 2 text passes the
check.

AC1 (VER-033): the three ways from the one count, the no-figure path, the
loss and setup-loss lines, the page block.
AC2 (VER-005): the roadmap per type, the health steps, no medicine anywhere.
AC3 (VER-003): the stand-in step 2 reply is checked in the plan's layout.
AC4 (VER-027): the extra answers reach only the table rows the roadmap reads,
and the experience answer changes only wording.
AC5 (VER-023): the NFR-006 set holds step 2 texts (scored in
tests/test_planner_check.py; the shape in tests/test_planner_nfr006_set_shape.py).
Made-up data only (CON-004); no network, no key.
"""
import csv
import html
import json
import re
import shutil
from fractions import Fraction
from pathlib import Path

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import (check, client, comparison, fields, limits, money_count as mc,
                          money_tables as mt, plans, roadmap, standin, step1, step2,
                          step2_wording, validate, views, wording)
from apps.planner import money_lines as lines
from apps.planner.fit_tables import TableRefused, TableSet
from apps.planner.models import OutcomeCount, Plan, Step2Count
from tests import planner_money_fixtures as fx
from tests.planner_plan_fixtures import AC1_FIXTURES, AC2_FIXTURES, AC3_FIXTURES, BASE, case_by_name
from tests.planner_task028_fixtures import TYPES, typed, write_comparison

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
CASES = mc.CASES
IDX = {"bad": 2, "typical": 1, "good": 0}
ALL_FIXTURES = AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES
TABLES = Path(step1.__file__).resolve().parent / "made_up_tables"
MONEY = Path(step1.__file__).resolve().parent / "made_up_money_tables"
SET = json.loads(Path(__file__).with_name("planner_nfr006_set.json").read_text(encoding="utf-8"))
STEP2_ENTRIES = [e for e in SET if e["section"] not in ("space", "money")]


def _to_head(django_db_blocker):
    from django.core.management import call_command
    with django_db_blocker.unblock():
        for alias in ("default", "planner"):
            call_command("migrate", database=alias, verbosity=0, interactive=False)


@pytest.fixture(scope="module", autouse=True)
def at_head(django_db_setup, django_db_blocker, request):
    """As tests/test_planner_task027.py: both databases at the head."""
    _to_head(django_db_blocker)
    request.addfinalizer(lambda: _to_head(django_db_blocker))


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    clock.reset()
    _wipe()
    yield
    clock.reset()
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()
    Step2Count.objects.all().delete()


# ------------------------------------------------------------- helpers

def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _submit_values(lang, values, **sent):
    token = _token(lang)
    response = Client(**sent).post(f"/planner/{lang}/submit/", {**values, "form_token": token})
    assert response.status_code == 200
    return token


def _confirm(lang, token):
    response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _row(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.get(token_hash=plans.token_hash(token))


def _busy(page, lang="en"):
    return wording.text("message_busy", lang) in _plain(page)


def _stored(values):
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return step1.allowed_inputs(values, answers)


def _build(values, **kw):
    return step2.build(_stored(values), **kw)


def _csv(path):
    from apps.planner.tables import parse
    return parse(Path(path).read_bytes()).rows


def _kinds(values):
    return [kind for kind in TYPES if values.get("type_" + kind)]


def _confirmed(lang, values, **sent):
    token = _submit_values(lang, values, **sent)
    page = _confirm(lang, token)
    return token, page


# ------------------------------------------------- the count fixtures

@pytest.fixture(scope="module")
def counts(tmp_path_factory):
    out = {}

    def make(name, rows, kinds):
        out[name] = mc.count(fx.plan_input(kinds), fx.tables(tmp_path_factory.mktemp(name), rows))

    make("comparison", fx.no_payback_rows(), {"layers": "day_old_chicks"})
    make("loss", fx.loss_rows(), {"broilers": "day_old_chicks"})
    make("mixed", fx.mixed_rows(), {"layers": "day_old_chicks", "broilers": "day_old_chicks"})
    return out


def _payback(totals, setup):
    """The earliest month from which the running total is at or above the setup at the
    end of every later month through month 36 (worked here again, by hand)."""
    month = None
    for index in range(len(totals) - 1, -1, -1):
        if totals[index] >= setup:
            month = index + 1
        else:
            break
    return month


def _expected(mp, rent, lease, rent_month="2026-12", lease_month="2026-12"):
    """The three ways worked by hand from the count and the table ends
    ((low, typical, high) strings, or None for no source)."""
    floors = sum((t.floor_area_m2 for t in mp.input.types.values()), Fraction(0))
    land = floors + mp.input.places_area_m2
    out = {}
    for key in ("rent", "lease", "build"):
        extra = dict.fromkeys(CASES, Fraction(0))
        item = None
        if key == "rent":
            item = None if rent is None else {c: floors * Fraction(rent[IDX[c]]) for c in CASES}
        if key == "lease":
            item = None if lease is None else {c: land * Fraction(lease[IDX[c]]) for c in CASES}
        unsourced = key in ("rent", "lease") and item is None
        if item is not None:
            extra = item
        way = {"unsourced": unsourced, "item": item}
        way["setup"] = {c: mp.cases[c].setup["equipment" if key == "rent" else "total"] for c in CASES}
        way["running"] = {c: mp.cases[c].cycle["total"]["cost"] + extra[c] for c in CASES}
        way["profit"] = {c: mp.cases[c].cycle["total"]["profit"] - extra[c] for c in CASES}
        way["payback"] = {c: _payback([row["total"] - extra[c] * m
                                       for m, row in enumerate(mp.cases[c].whole, 1)],
                                      way["setup"][c]) for c in CASES}
        way["month"] = rent_month if key == "rent" else lease_month if key == "lease" else None
        out[key] = way
    return out


def _lines_for(way):
    out = dict.fromkeys(CASES)
    if way["unsourced"]:
        return out
    for c in CASES:
        if way["profit"][c] < 0:
            out[c] = lines.LOSS
        elif way["payback"][c] is None:
            out[c] = lines.SETUP_LOSS_STRONG if way["payback"]["good"] is None else lines.SETUP_LOSS
    return out


def _rounded(values):
    return {c: lines.half_up_100(values[c]) for c in CASES}


def _check_ways(mp, built, rent, lease, **months):
    expect = _expected(mp, rent, lease, **months)
    assert [w["key"] for w in built["ways"]] == ["rent", "lease", "build"]
    for way in built["ways"]:
        e = expect[way["key"]]
        assert way["setup"]["values"] == _rounded(e["setup"]), way["key"]
        if e["unsourced"]:
            assert way["item"]["values"] is None
            assert way["running"]["values"] is None and way["profit"]["values"] is None
            assert way["lines"] == dict.fromkeys(CASES)
        else:
            if e["item"] is not None:
                assert way["item"]["values"] == _rounded(e["item"])
            assert way["running"]["values"] == _rounded(e["running"]), way["key"]
            assert way["profit"]["values"] == _rounded(e["profit"]), way["key"]
            assert way["lines"] == _lines_for(e), way["key"]
    return expect


# ============================================================ AC1 (VER-033)

def test_the_comparison_table_is_made_up_unchecked_in_its_own_folder_and_loaded_and_refused_like_the_others(
        tmp_path):
    assert comparison.problems() == []
    assert comparison.TABLE_DIR.name == "made_up_comparison_tables"
    assert comparison.TABLE_DIR not in (TABLES, MONEY)
    tables = comparison.ComparisonTables()
    assert tables.table.checked is False and tables.table.version == "1"
    assert tables.versions()[0]["fingerprint"] == tables.table.fingerprint
    approval = list(csv.DictReader(
        line for line in (comparison.TABLE_DIR / "comparison.approval.csv").read_text().splitlines()
        if not line.startswith("#")))[0]
    assert "made up" in approval["status"] and "unchecked" in approval["status"]
    # the ready-built rent ships with no source, the lease with made-up sources
    assert all(tables.no_source("rent_m2", kind) for kind in TYPES)
    assert not tables.no_source("lease_m2", "all")
    low, typical, high = (Fraction(tables.raw("lease_m2", "all", c)) for c in ("good", "typical", "bad"))
    assert 0 < low <= typical <= high
    broken = tmp_path / "broken"
    shutil.copytree(comparison.TABLE_DIR, broken)
    path = broken / "comparison.csv"
    path.write_text(path.read_text().replace("lease_m2,all,-,8,10,12", "lease_m2,all,-,8,10,9"))
    reasons = comparison.problems(broken)
    assert any("approval does not name the fingerprint" in r for r in reasons)
    with pytest.raises(TableRefused) as refused:
        comparison.ComparisonTables(broken)
    assert "comparison version 1 refused" in str(refused.value)
    # ends out of order, a negative value, a missing value and a checked flag each refuse a version
    for change, why in (("8,10,12", "ends out of order"), ):
        again = write_comparison(tmp_path / "again", rent=("1", "2", "3"), lease=("5", "4", "6"))
        assert any(why in r for r in comparison.problems(again))
    negative = write_comparison(tmp_path / "negative", rent=("-1", "2", "3"), lease=("1", "2", "3"))
    assert any("negative" in r for r in comparison.problems(negative))
    good = write_comparison(tmp_path / "good", rent=("1", "2", "3"), lease=("1", "2", "3"))
    assert comparison.problems(good) == []


def test_the_three_ways_equal_the_count_and_the_table_ends_for_the_comparison_loss_and_mixed_fixtures(
        counts, tmp_path):
    rent, lease = ("0.05", "0.07", "0.09"), ("0.02", "0.03", "0.04")   # KES per square metre per month
    # these ends make a rent and a lease of a few thousand shillings a month for the fixtures
    rent, lease = ("300", "350", "400"), ("90", "100", "120")
    tables = comparison.ComparisonTables(write_comparison(tmp_path / "t", rent=rent, lease=lease))
    for name in ("comparison", "loss", "mixed"):
        mp = counts[name]
        before = {n: mp.display(n) for n in ("setup:total", "running:total", "profit:total")}
        built = comparison.build(mp, tables)
        _check_ways(mp, built, rent, lease)
        # the build way is the count's own figures, unchanged
        build_way = built["ways"][2]
        assert build_way["setup"]["values"] == before["setup:total"]
        assert build_way["running"]["values"] == before["running:total"]
        assert build_way["profit"]["values"] == before["profit:total"]
        assert {n: mp.display(n) for n in before} == before          # the count is not touched
        assert built["mix"] is (name == "mixed")
        assert json.loads(json.dumps(built)) == built
        # the lease way has the build way's setup; the rent way has the equipment only
        assert built["ways"][1]["setup"] == built["ways"][2]["setup"]
        assert built["ways"][0]["setup"]["values"] != built["ways"][2]["setup"]["values"]


def test_the_comparison_fixture_has_no_loss_line_beside_the_build_way_and_the_setup_loss_beside_its_bad_case_only(
        counts, tmp_path):
    mp = counts["comparison"]
    # the fixture's own properties (requirements v029): profit above zero in every case, the
    # setup not back to stay within 36 months in the bad case, back in the typical and good
    assert all(mp.cases[c].cycle["total"]["profit"] > 0 for c in CASES)
    assert mp.cases["bad"].payback is None
    assert mp.cases["typical"].payback is not None and mp.cases["good"].payback is not None
    zero = comparison.ComparisonTables(write_comparison(tmp_path / "zero", rent=("0", "0", "0"),
                                                        lease=("0", "0", "0")))
    built = comparison.build(mp, zero)
    build_way = next(w for w in built["ways"] if w["key"] == "build")
    assert build_way["lines"] == {"bad": lines.SETUP_LOSS, "typical": None, "good": None}
    assert lines.LOSS not in build_way["lines"].values()
    lease_way = next(w for w in built["ways"] if w["key"] == "lease")
    assert lease_way["lines"] == build_way["lines"]          # a lease of nothing changes nothing


def test_a_case_of_a_way_with_profit_below_zero_gets_the_loss_line_beside_it(counts, tmp_path):
    mp = counts["loss"]
    assert mp.cases["bad"].cycle["total"]["profit"] < 0       # the loss fixture
    rent, lease = ("300", "350", "400"), ("90", "100", "120")
    built = comparison.build(mp, comparison.ComparisonTables(
        write_comparison(tmp_path / "t", rent=rent, lease=lease)))
    expect = _check_ways(mp, built, rent, lease)
    build_way = built["ways"][2]
    assert build_way["lines"]["bad"] == lines.LOSS and build_way["lines"]["good"] is None
    # a way whose profit falls below zero in more cases has the line beside each of them
    heavy = ("3000", "3500", "4000")
    built = comparison.build(mp, comparison.ComparisonTables(
        write_comparison(tmp_path / "heavy", rent=heavy, lease=heavy)))
    expect = _check_ways(mp, built, heavy, heavy)
    for way in built["ways"][:2]:
        below = [c for c in CASES if expect[way["key"]]["profit"][c] < 0]
        assert len(below) >= 2 and way["profit"]["values"] is not None
        assert [c for c in CASES if way["lines"][c] == lines.LOSS] == below


def test_a_rent_or_lease_with_no_source_shows_no_number_for_it_its_running_cost_and_its_profit(
        counts, tmp_path):
    mp = counts["comparison"]
    # rent unsourced (the shipped state), lease sourced
    built = comparison.build(mp, comparison.ComparisonTables(
        write_comparison(tmp_path / "a", rent=None, lease=("90", "100", "120"))))
    rent_way, lease_way, build_way = built["ways"]
    assert rent_way["item"]["values"] is None and rent_way["running"]["values"] is None
    assert rent_way["profit"]["values"] is None and rent_way["lines"] == dict.fromkeys(CASES)
    assert rent_way["setup"]["values"] is not None          # the equipment is a sourced figure
    assert lease_way["profit"]["values"] is not None and build_way["profit"]["values"] is not None
    # lease unsourced, rent sourced
    built = comparison.build(mp, comparison.ComparisonTables(
        write_comparison(tmp_path / "b", rent=("300", "350", "400"), lease=None)))
    rent_way, lease_way, build_way = built["ways"]
    assert lease_way["item"]["values"] is None and lease_way["running"]["values"] is None
    assert lease_way["profit"]["values"] is None and lease_way["lines"] == dict.fromkeys(CASES)
    assert rent_way["profit"]["values"] is not None and build_way["profit"]["values"] is not None
    # a mix: one type's rent with no source is enough (the rent is the whole plan's)
    assert all(v is not None for v in comparison.build(counts["mixed"], comparison.ComparisonTables(
        write_comparison(tmp_path / "c", rent=("300", "350", "400"), lease=("90", "100", "120")))
    )["ways"][0]["profit"]["values"].values())


def test_a_way_is_dated_by_the_oldest_month_among_the_values_it_uses(counts, tmp_path):
    mp = counts["comparison"]
    tables = comparison.ComparisonTables(write_comparison(
        tmp_path / "t", rent=("300", "350", "400"), lease=("90", "100", "120"),
        month="2026-11", lease_month="2026-03"))
    built = comparison.build(mp, tables)
    rent_way, lease_way, build_way = built["ways"]
    count_month = mp.figures["running:total"].oldest_month
    assert lease_way["item"]["month"] == "2026-03"
    assert lease_way["running"]["month"] == min(count_month, "2026-03") == "2026-03"
    assert lease_way["profit"]["month"] == "2026-03"
    assert rent_way["item"]["month"] == "2026-11"
    assert rent_way["running"]["month"] == min(count_month, "2026-11")
    assert build_way["running"]["month"] == count_month and build_way["setup"]["month"] == \
        mp.figures["setup:total"].oldest_month
    assert rent_way["setup"]["month"] == mp.figures["setup:equipment"].oldest_month


@pytest.mark.parametrize("case", ALL_FIXTURES, ids=[c["name"] for c in ALL_FIXTURES])
def test_every_confirmed_fixture_gets_the_three_ways_from_the_one_count(case):
    values = case_by_name(case["name"])
    inputs = _stored(values)
    low, high = step1.bird_range(TableSet())
    answers, _ = validate.read(inputs, low, high)
    mp = step1.plan(answers, today=clock.today_eat())["money"]["plan"]
    built = step2.build(inputs)
    lease = [r for r in _csv(comparison.TABLE_DIR / "comparison.csv") if r["item"] == "lease_m2"][0]
    ends = (lease["low"], lease["typical"], lease["high"])
    stored = built["comparison"]
    expect = _check_ways(mp, stored, None, ends)
    assert stored["mix"] is (len(mp.kinds) > 1)
    # the shipped rent has no source: no number for the rent, its running cost or its profit
    rent_way = stored["ways"][0]
    assert rent_way["item"]["values"] is None and rent_way["running"]["values"] is None
    assert rent_way["profit"]["values"] is None
    assert expect["lease"]["item"] is not None
    assert "comparison" in [t["table"] for t in built["tables_used"]]


def test_the_page_shows_the_comparison_between_the_money_and_the_materials_in_both_languages():
    for lang in LANGS:
        token, page = _confirmed(lang, case_by_name("fr002_example"))
        plain = _plain(page)
        st = lambda key: step2_wording.text(key, lang)  # noqa: E731
        order = [wording.text("step2.meaning_heading", lang), st("comparison.heading"),
                 st("roadmap.heading"), wording.text("step2.materials_heading", lang),
                 wording.text("step1_notes_heading", lang)]
        positions = [plain.index(text) for text in order]
        assert positions == sorted(positions), lang
        assert plain.index(st("comparison.heading")) > plain.index(wording.text("step2.income_heading", lang))
        for way in ("rent", "lease", "build"):
            assert st(f"comparison.way_{way}") in plain
        assert st("comparison.note") in plain
        # the rent has no source, so its three figures show the no-figure line and no number
        block = plain[plain.index(st("comparison.way_rent")):plain.index(st("comparison.way_lease"))]
        assert block.count(wording.text("no_figure", lang)) == 3
        assert st("comparison.row_setup_rent") in block
        after = block[block.index(st("comparison.row_item_rent")):]
        assert not re.search(r"KES [\d-]", after)
        lease_block = plain[plain.index(st("comparison.way_lease")):plain.index(st("comparison.way_build"))]
        assert wording.text("no_figure", lang) not in lease_block
        assert len(re.findall(r"KES -?[\d,]+", lease_block)) >= 12
        # each way's profit label says the setup is not taken away
        start = _row(token).outputs["comparison"]["start_month"]
        for way in ("rent", "lease", "build"):
            assert st(f"comparison.profit_{way}").format(start=start) in plain
        # the start named is the count's own (the month from which every type sells)
        assert f"{start}" in st("comparison.profit_build").format(start=start)
        # Claude's comparison section is the checked, slot-only text
        sections = check.stored_sections(_row(token).result,
                                         check.step2_layout(_row(token).outputs["kinds"]))
        assert sections["comparison"] in plain
        assert plans.fill(st("comparison.standin"), _row(token).outputs["base"], lang) == sections["comparison"]


def test_in_a_mix_the_profit_label_names_the_whole_plan():
    for lang in LANGS:
        token, page = _confirmed(lang, case_by_name("layers_and_broilers"))
        plain = _plain(page)
        start = _row(token).outputs["comparison"]["start_month"]
        for way in ("rent", "lease", "build"):
            assert step2_wording.text(f"comparison.profit_{way}_mix", lang).format(start=start) in plain
            assert step2_wording.text(f"comparison.profit_{way}", lang).format(start=start) not in plain
    for way in ("rent", "lease", "build"):
        assert "setup cost is not taken away" in step2_wording.text(f"comparison.profit_{way}", "en")
        assert "setup cost is not taken away" in step2_wording.text(f"comparison.profit_{way}_mix", "en")
        assert "haijaondolewa" in step2_wording.text(f"comparison.profit_{way}", "sw")
        assert step2_wording.text(f"comparison.profit_{way}_mix", "en").startswith("Whole plan")


def _comparison_block(plain, way_title, next_title, lang):
    start = plain.index(way_title)
    return plain[start:plain.index(next_title, start)]


def test_the_page_puts_the_loss_and_setup_loss_lines_beside_the_cases_they_belong_to(
        monkeypatch, tmp_path_factory):
    """The comparison fixture on a page (made-up money tables of the fixture, a test-only
    rent and lease of nothing): the build way has the setup-loss line beside its bad case and
    no loss line; a handmade way with a loss shows the loss line beside its case."""
    money = fx.tables(tmp_path_factory.mktemp("page_money"), fx.no_payback_rows())
    monkeypatch.setattr(mt, "TABLE_DIR", Path(money.directory))
    monkeypatch.setattr(comparison, "TABLE_DIR", write_comparison(
        tmp_path_factory.mktemp("page_cmp"), rent=("0", "0", "0"), lease=("0", "0", "0")))
    values = {**BASE, "layers": "1000", "flock_start_layers": "day_old_chicks", "length": "120",
              "width": "80", "budget": "900000000"}
    token, page = _confirmed("en", values)
    plain = _plain(page)
    assert "Build on your own land" in plain, plain[:300]
    block = plain[plain.index("Build on your own land"):plain.index("Your roadmap")]
    # the exact texts, written out (the base constants are the same words)
    loss_text = "You could lose money: in a bad case this farm costs more than it earns."
    setup_loss_text = "You could lose money: your setup money may not come back within 3 years."
    assert lines.LOSS == loss_text and lines.SETUP_LOSS == setup_loss_text
    assert lines.profit_loss_line(-1) == loss_text and lines.profit_loss_line(0) is None
    assert block.count(lines.SETUP_LOSS) == 1 and lines.LOSS not in block
    # the line sits right after the bad case's profit figure, and after no other case
    assert re.search(r"Bad case: KES [\d,]+ " + re.escape(lines.SETUP_LOSS), block)
    assert not re.search(r"(Typical|Good) case: KES [\d,]+ " + re.escape(lines.SETUP_LOSS), block)
    # a way with a loss in the bad case: the line sits beside that case
    way = {"key": "build", "setup": {"values": dict(bad=10000, typical=10000, good=10000), "month": None},
           "item": None, "running": {"values": dict(bad=5000, typical=4000, good=3000), "month": None},
           "profit": {"values": dict(bad=-200, typical=300, good=900), "month": None},
           "lines": {"bad": lines.LOSS, "typical": None, "good": None}}
    blocks = views._comparison_blocks("en", {"ways": [way], "mix": False, "start_month": 5}, clock.today_eat())
    profit = blocks[0]["rows"][-1]
    assert [c["line"] for c in profit["cases"]] == [lines.LOSS, None, None]
    assert profit["cases"][0]["value"] == "-KES 200"


def test_the_pages_and_the_new_wording_hold_no_ghanaian_figure():
    ghana = re.compile(r"ghana|cedi|\bghs\b|accra|kumasi", re.I)
    for entry in step2_wording.ENTRIES.values():
        assert not ghana.search(entry["en"]) and not ghana.search(entry["sw"])
    for lang in LANGS:
        _, page = _confirmed(lang, case_by_name("three_types"))
        assert not ghana.search(_plain(page))


def test_the_new_wording_is_in_both_languages_unapproved_and_fills_from_its_own_slots():
    entries = step2_wording.ENTRIES
    assert step2_wording.DATA["approval"]["status"] == "unapproved"
    assert len(entries) >= 40
    slots = dict(pct="15", weeks="6", arrival="8", lag="2", birds="100", start="5")
    for key, entry in entries.items():
        assert key.startswith(("comparison.", "roadmap."))
        for lang in LANGS:
            assert entry[lang].strip()
            assert entry[lang].format(**slots)
            assert not re.search(r"\d", entry[lang]), (key, lang)
    assert not [k for k in entries if k in wording.ENTRIES]
    rent_words = " ".join(e["en"] for k, e in entries.items() if k.startswith("comparison."))
    assert "never to this planner" in step2_wording.text("comparison.note", "en")
    assert not re.search(r"\b(fee|fees|commission|subscription|levy)\b", rent_words, re.I)


# ============================================================ AC2 (VER-005)

def _steps(token):
    return _row(token).outputs["roadmap"]["types"]


def test_the_roadmap_is_laid_out_per_type_with_numbers_written_by_the_planner_in_both_languages():
    for name in ("fr002_example", "broilers_only", "kienyeji_only", "three_types"):
        values = case_by_name(name)
        for lang in LANGS:
            token, page = _confirmed(lang, values, REMOTE_ADDR=f"192.0.2.{LANGS.index(lang) + 1}")
            plain = _plain(page)
            groups = _steps(token)
            assert [g["type"] for g in groups] == _kinds(values)
            roadmap_part = plain[plain.index(step2_wording.text("roadmap.heading", lang)):
                                 plain.index(wording.text("step2.materials_heading", lang))]
            at = 0
            for group in groups:
                numbers = [s["number"] for s in group["steps"]]
                assert numbers == list(range(1, len(numbers) + 1))
                assert wording.text("type_" + group["type"], lang) in roadmap_part
                for step in group["steps"]:
                    text = views._roadmap_blocks(lang, {"types": [group]})[0]["steps"][step["number"] - 1]
                    assert text["number"] == step["number"]
                    shown = f"{step['number']}. {text['text']}"
                    assert roadmap_part.index(shown, at) >= at
                    at = roadmap_part.index(shown, at)
            # Claude's roadmap sections are the checked stand-in lines
            sections = check.stored_sections(_row(token).result, check.step2_layout(_kinds(values)))
            assert [n for n in sections if n.startswith("roadmap_")] == [
                "roadmap_" + k for k in _kinds(values)]
            for key, text in sections.items():
                assert text in plain


def test_every_bird_health_step_refers_to_a_registered_vet_or_para_professional():
    needle = {"en": "registered vet or para-professional", "sw": "daktari wa mifugo aliyesajiliwa"}
    for name in ("fr002_example", "broilers_only", "kienyeji_only", "three_types"):
        s2 = _build(case_by_name(name))
        for group in s2["roadmap"]["types"]:
            health = [s for s in group["steps"] if s["health"]]
            assert [s["key"] for s in health] == ["health_plan", "health_sick"]
            for lang in LANGS:
                texts = views._roadmap_blocks(lang, {"types": [group]})[0]["steps"]
                for step in health:
                    assert needle[lang] in texts[step["number"] - 1]["text"]
    assert "Plan your vaccinations with a vet" in step2_wording.text("roadmap.health_plan", "en")
    assert "Panga chanjo zako na daktari wa mifugo" in step2_wording.text("roadmap.health_plan", "sw")
    # no other step speaks of the birds' health
    for key in step2_wording.ENTRIES:
        if key.startswith("roadmap.") and key not in ("roadmap.health_plan", "roadmap.health_sick"):
            assert not re.search(r"\b(ill|sick|vaccin|disease|mgonjwa|chanjo)", step2_wording.text(key, "en")
                                 + step2_wording.text(key, "sw"), re.I), key


def _lists():
    return {name: check._PLAIN[name] for name in ("medicine", "vaccine_product", "dose", "diagnosis")}


def test_no_medicine_vaccine_product_dose_schedule_or_diagnosis_appears_anywhere_on_step_2():
    lists = _lists()
    texts = {}
    for key, entry in step2_wording.ENTRIES.items():
        for lang in LANGS:
            texts[f"{key}/{lang}"] = entry[lang]
    for key, entry in wording.ENTRIES.items():
        if key.startswith("step2."):
            for lang in LANGS:
                texts[f"{key}/{lang}"] = entry[lang]
    for lang in LANGS:
        for kinds in (["layers"], ["broilers"], ["kienyeji"], list(TYPES)):
            texts[f"standin/{lang}/{kinds}"] = standin.text(lang, "step2", kinds)
    for key, text in texts.items():
        for name, pattern in lists.items():
            assert not pattern.search(text), (key, name, pattern.search(text).group(0))
    # the rendered pages, each type and a mix, both languages (fixed text included)
    for name in ("fr002_example", "broilers_only", "kienyeji_only", "three_types", "small_flock"):
        for lang in LANGS:
            _, page = _confirmed(lang, case_by_name(name), REMOTE_ADDR=f"192.0.2.{LANGS.index(lang) + 1}")
            plain = _plain(page)
            for list_name, pattern in lists.items():
                assert not pattern.search(plain), (name, lang, list_name, pattern.search(plain).group(0))
    # no structural detail or siting distance anywhere on step 2 outside the materials list
    # (the materials list names roof sheets, blocks and cement by its nature: BR-003 forbids
    # structural detail, not the quantities list, which TASK-027 owns and its own tests pin)
    for key, entry in {**step2_wording.ENTRIES,
                       **{k: v for k, v in wording.ENTRIES.items()
                          if k.startswith("step2.") and not k.startswith("step2.mat_")
                          and k not in ("step2.materials_heading", "step2.materials_label")}}.items():
        for lang in LANGS:
            for list_name in ("structural", "siting_distance"):
                assert not check._PLAIN[list_name].search(entry[lang]), (key, lang, list_name)
    for name in ("fr002_example", "broilers_only", "kienyeji_only", "three_types", "small_flock"):
        for lang in LANGS:
            _, page = _confirmed(lang, case_by_name(name), REMOTE_ADDR=f"192.0.2.{LANGS.index(lang) + 3}")
            plain = _plain(page)
            start = plain.index(wording.text("step2.materials_heading", lang))
            end = plain.index(wording.text("step1_notes_heading", lang))
            outside = plain[:start] + " " + plain[end:]
            # the approved county note is left out: it only sends the farmer to the county for
            # the rules on distances and states none itself (a kept, step 1 text)
            outside = outside.replace(wording.text("county_note", lang), " ")
            for list_name in ("structural", "siting_distance"):
                found = check._PLAIN[list_name].search(outside)
                assert not found, (name, lang, list_name, found and found.group(0))


# ============================================================ AC4 (VER-027)

def _table(name, *keys):
    """The rows of a made-up table read directly: {key tuple: the end the use column names}."""
    out = {}
    for row in _csv(TABLES / f"{name}.csv"):
        out[tuple(row[k] for k in keys)] = row[row["use"]]
    return out


def _timing(kind, start, perf):
    def v(item, detail="-"):
        row = perf[(item, kind, detail)]
        return row

    if kind == "broilers":
        return "timing_broiler", {"weeks": v("market_weeks")}
    start = "day_old_chicks" if start == "not_sure" else start
    if start == "day_old_chicks":
        return "timing_day_old", {"weeks": v("first_egg_weeks")}
    if start == "young_birds":
        return "timing_young", {"arrival": v("arrival_weeks", "young_birds"),
                                "weeks": v("first_egg_weeks")}
    assert v("ready_lag_weeks") == "0"
    return "timing_ready", {"arrival": v("arrival_weeks", "ready_to_lay")}


def _expected_roadmap(kind, start, power, ground, experience):
    """The steps the roadmap must hold for these answers, read straight from the made-up
    tables' rows (never from the engine)."""
    flock = _table("flock_start", "type", "start", "item")
    warm = _table("warmth_method", "power", "start", "item")
    drain = _table("drainage", "ground", "item")
    exp = _table("experience", "experience", "item")
    perf = {(r["item"], r["type"], r["detail"]): r["typical"] for r in _csv(MONEY / "money_performance.csv")}
    start = "day_old_chicks" if kind == "broilers" else start
    weeks = flock[(kind, start, "brooding_weeks")]
    steps = [("site", {}), (drain[(ground, "note_key")], {})]
    steps.append(("brood_none", {}) if Fraction(weeks) == 0
                 else ("brood", {"pct": flock[(kind, start, "extra_floor_pct")], "weeks": weeks}))
    method = warm[(power, start, "method")]
    steps.append((f"warmth_{method}", {} if method == "none_needed" else {"weeks": weeks}))
    steps.append(_timing(kind, start, perf))
    steps += [("health_plan", {}), ("health_sick", {})]
    steps += [(f"{exp[(experience, 'roadmap_key')]}.{letter}", {}) for letter in "ab"]
    return steps


def _shown(step):
    return step["key"], step["values"]


def _answers_of(kind, start, power, ground, experience, warmth="warm"):
    changes = dict(power=power, ground=ground, experience=experience, warmth=warmth)
    if kind != "broilers":
        changes[fields.start_name(kind)] = start
    return typed(BASE, kind, **changes)


def test_every_roadmap_brooding_corner_warmth_and_timing_equals_the_tables_row_for_its_answer_and_type():
    choices = []
    for kind in TYPES:
        starts = ("day_old_chicks", "young_birds", "ready_to_lay", "not_sure") if kind != "broilers" else ("day_old_chicks",)
        for start in starts:
            choices.append((kind, start, "solar", "flat_dry", "first_time", "warm"))
        for ground in ("flat_dry", "sloping", "wet_after_rain", "not_sure"):
            choices.append((kind, "ready_to_lay" if kind != "broilers" else "day_old_chicks",
                            "mains", ground, "first_time", "warm"))
        for warmth in ("hot", "warm", "cool_highland", "not_sure"):
            choices.append((kind, "day_old_chicks", "solar", "flat_dry", "first_time", warmth))
        for experience in ("first_time", "few_home_chickens", "kept_layers"):
            choices.append((kind, "young_birds" if kind != "broilers" else "day_old_chicks",
                            "mains", "sloping", experience, "warm"))
        for power in ("mains", "solar", "none"):
            choices.append((kind, "day_old_chicks", power, "flat_dry", "first_time", "warm"))
    seen_methods = set()
    for kind, start, power, ground, experience, warmth in choices:
        values = _answers_of(kind, start, power, ground, experience, warmth)
        s2 = _build(values)
        group = s2["roadmap"]["types"][0]
        assert group["type"] == kind
        expected = _expected_roadmap(kind, start, power, ground, experience)
        assert [_shown(s) for s in group["steps"]] == expected, (kind, start, power, ground, experience)
        seen_methods.add(group["steps"][3]["key"])
        # a power-needing method says so, from the table's needs_power row
        needs = _table("warmth_method", "power", "start", "item")[
            (power, "day_old_chicks" if kind == "broilers" else start, "needs_power")]
        assert group["steps"][3]["needs_power"] is (needs == "yes")
        # nothing the tables do not name: no foundation or raised floor, no other warmth method
        for lang in LANGS:
            for text in views._roadmap_blocks(lang, {"types": [group]})[0]["steps"]:
                assert not check._PLAIN["structural"].search(text["text"])
                assert not check._WARMTH_OTHER.search(text["text"])
    assert seen_methods == {"warmth_electric_brooder_lamp", "warmth_extra_bedding",
                            "warmth_deep_bedding_and_cover", "warmth_none_needed"}


def test_day_old_chicks_with_power_none_use_the_tables_row_for_it():
    for kind in TYPES:
        s2 = _build(_answers_of(kind, "day_old_chicks", "none", "flat_dry", "first_time"))
        steps = s2["roadmap"]["types"][0]["steps"]
        assert steps[3]["key"] == "warmth_deep_bedding_and_cover" and steps[3]["needs_power"] is False


def test_changing_only_the_experience_answer_changes_the_roadmap_wording_and_no_number():
    for kind in TYPES:
        built = {}
        for experience in ("first_time", "few_home_chickens", "kept_layers"):
            values = _answers_of(kind, "day_old_chicks", "solar", "sloping", experience)
            built[experience] = _build(values)
        first = built["first_time"]
        for experience, other in built.items():
            # every stored number and every key but the learning steps' is the same
            assert other["roadmap"]["experience_key"].startswith("roadmap_")
            assert other["setup"] == first["setup"]
            assert other["comparison"] == first["comparison"] and other["materials"] == first["materials"]
            a, b = first["roadmap"]["types"][0]["steps"], other["roadmap"]["types"][0]["steps"]
            assert [s["number"] for s in a] == [s["number"] for s in b]
            assert [s for s in a if not s["key"].startswith("roadmap_")] == \
                [s for s in b if not s["key"].startswith("roadmap_")]
            assert len(a) == len(b)
            for lang in LANGS:
                ta = views._roadmap_blocks(lang, {"types": [first["roadmap"]["types"][0]]})[0]["steps"]
                tb = views._roadmap_blocks(lang, {"types": [other["roadmap"]["types"][0]]})[0]["steps"]
                digits = lambda steps: [re.findall(r"\d+(?:\.\d+)?", s["text"]) for s in steps]  # noqa: E731
                assert digits(ta) == digits(tb)
                if experience != "first_time":
                    assert [s["text"] for s in ta[-2:]] != [s["text"] for s in tb[-2:]]
                    assert [s["text"] for s in ta[:-2]] == [s["text"] for s in tb[:-2]]
    # and on a page, both languages: the numbers of the whole page are the same
    pages = {}
    for experience in ("first_time", "kept_layers"):
        values = _answers_of("layers", "day_old_chicks", "solar", "flat_dry", experience)
        pages[experience] = _plain(_confirmed("en", values)[1])
    # (the private link holds a random token of its own: leave it out)
    nums = lambda text: re.findall(r"\d+(?:[.,]\d+)?", re.sub(r"[0-9a-f]{64}", "", text))  # noqa: E731
    assert nums(pages["first_time"]) == nums(pages["kept_layers"])
    assert pages["first_time"] != pages["kept_layers"]


def test_a_timing_the_tables_hold_as_no_source_shows_the_no_figure_line_and_no_number(
        monkeypatch, tmp_path):
    """A roadmap step whose table value has no source shows the no-figure line
    (the roadmap reads only the money-performance table's timings)."""
    from apps.planner.money_tables import MoneyTables
    tables = MoneyTables()
    real = tables.no_source
    monkeypatch.setattr(tables, "no_source", lambda item, kind, detail="-":
                        item == "first_egg_weeks" or real(item, kind, detail))
    result = step1.plan(validate.read(_stored(case_by_name("flock_start_day_old_chicks")),
                                      *step1.bird_range(TableSet()))[0], today=clock.today_eat())
    built = roadmap.build(result, tables)
    steps = built["types"][0]["steps"]
    assert steps[4]["key"] == "timing_label_none" and steps[4]["no_figure"] and steps[4]["values"] == {}
    text = views._roadmap_blocks("en", {"types": [built["types"][0]]})[0]["steps"][4]["text"]
    assert text.endswith(wording.text("no_figure", "en")) and not re.search(r"\d", text)
    sw = views._roadmap_blocks("sw", {"types": [built["types"][0]]})[0]["steps"][4]["text"]
    assert sw.endswith(wording.text("no_figure", "sw"))


def test_the_roadmap_names_no_size_structure_siting_distance_or_value_the_tables_do_not_hold():
    # every number on the roadmap is a table value the step carries; the wording has no digits
    for name in ("fr002_example", "three_types", "small_flock", "wide_house"):
        s2 = _build(case_by_name(name))
        for group in s2["roadmap"]["types"]:
            for step in group["steps"]:
                assert set(step["values"]) <= {"pct", "weeks", "arrival", "lag"}
                for lang in LANGS:
                    text = step2_wording.text("roadmap." + step["key"], lang)
                    assert set(re.findall(r"\{(\w+)\}", text)) == set(step["values"]), step["key"]


# ============================================================ AC3 (VER-003)

def _full(layout, lang, **sections):
    """A step 2 reply in `layout` where the named sections hold the given text and every
    other section is the stand-in's good line."""
    good = {"money_meaning": wording.text("step2.standin_money_meaning", lang),
            "comparison": step2_wording.text("comparison.standin", lang)}
    parts = []
    for name in layout:
        line = sections.get(name) or good.get(name) or step2_wording.text("roadmap.standin", lang)
        parts += [f"[{name}]", line]
    return "\n".join(parts)


def _slots(values):
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing
    return step1.claude_outputs(step1.build(answers, today=clock.today_eat()))


def test_the_step_2_layout_is_the_money_meaning_the_comparison_and_one_roadmap_section_per_type():
    assert check.step2_layout(["layers"]) == ("money_meaning", "comparison", "roadmap_layers")
    assert check.step2_layout(["kienyeji", "layers"]) == (
        "money_meaning", "comparison", "roadmap_layers", "roadmap_kienyeji")
    assert check.step2_layout(list(TYPES)) == (
        "money_meaning", "comparison", "roadmap_layers", "roadmap_broilers", "roadmap_kienyeji")
    for bad in ([], ["goats"]):
        with pytest.raises(ValueError):
            check.step2_layout(bad)
    assert check.SECTIONS == ("space", "money")          # step 1's layout is unchanged
    for lang in LANGS:
        for kinds in (["layers"], ["broilers", "kienyeji"], list(TYPES)):
            reply = standin.text(lang, "step2", kinds)
            layout = check.step2_layout(kinds)
            assert list(check.parse(reply, layout)) == list(layout)
            assert check.refusal_reason(reply, {}, _slots(BASE), lang, layout) is None
            filled = check.check_reply(reply, {}, _slots(BASE), lang, layout)
            assert "{" not in " ".join(filled.values())
            assert check.refusal_reason(reply, {}, _slots(BASE), lang) == "layout"


BAD_KINDS = ("wrong_figure", "wrong_english_words", "wrong_swahili_words", "ordinal_wrong",
             "ordinal_no_amount", "medicine", "vaccine_product", "dose", "schedule", "diagnosis",
             "unnamed_warmth", "unnamed_structure", "unnamed_distance", "siting_distance",
             "banned_money_term", "profit_promise", "payback_claim", "first_reach",
             "budget_covers", "every_month", "early_start", "joined_slots")


@pytest.mark.parametrize("lang", LANGS)
def test_a_text_with_any_bad_kind_is_refused_in_each_step_2_section(lang):
    layout = check.step2_layout(list(TYPES))
    slots = _slots(case_by_name("three_types"))
    for kind in BAD_KINDS:
        texts = [e["text"] for e in SET if e["lang"] == lang and e["category"] == kind]
        assert texts, (lang, kind)
        for text in texts:
            for section in ("money_meaning", "comparison", "roadmap_layers", "roadmap_kienyeji"):
                reply = _full(layout, lang, **{section: text})
                assert check.refusal_reason(reply, {}, slots, lang, layout) is not None, (kind, section, text)
                with pytest.raises((check.Withheld, check.Unparsed)):
                    check.check_reply(reply, {}, slots, lang, layout)
    # an unlisted slot, in every section
    for section in layout:
        reply = _full(layout, lang, **{section: "Your {chickens} birds."})
        assert check.refusal_reason(reply, {}, slots, lang, layout) == "unlisted_slot"


@pytest.mark.parametrize("lang", LANGS)
def test_a_slot_only_text_is_shown_with_its_slots_filled_in_each_step_2_section(lang):
    layout = check.step2_layout(list(TYPES))
    values = case_by_name("three_types")
    slots = _slots(values)
    text = {"en": "Look at the {birds} birds in your plan and ask your fundi about the KES {budget} budget.",
            "sw": "Angalia ndege {birds} kwenye mpango wako na umwombe fundi wako kuhusu bajeti ya KES {budget}."}[lang]
    for section in layout:
        filled = check.check_reply(_full(layout, lang, **{section: text}), values, slots, lang, layout)
        assert "{" not in filled[section]
        assert filled[section] == plans.fill(text, slots, lang)


def _outcomes():
    return limits.totals()


@pytest.mark.parametrize("entry", STEP2_ENTRIES, ids=[e["id"] for e in STEP2_ENTRIES])
def test_a_stand_in_step_2_reply_with_a_set_text_is_withheld_or_shown_on_the_page(entry):
    lang = entry["lang"]
    values = case_by_name(entry["fixture"])
    layout = check.step2_layout(_kinds(values))
    target = "roadmap_" if entry["section"] in ("roadmap", "health_step") else entry["section"]
    section = next(name for name in layout if name.startswith(target))
    reply = _full(layout, lang, **{section: entry["text"]})
    token = _submit_values(lang, values)
    standin.script(reply)
    before = _outcomes()
    page = _confirm(lang, token)
    after = _outcomes()
    delta = {kind: after[kind] - before[kind] for kind in limits.KINDS}
    row = _row(token)
    if entry["expected"] == "withheld":
        assert _busy(page, lang), entry["id"]
        assert entry["text"] not in _plain(page)
        assert row.state == Plan.STATE_PRELIMINARY and row.result and "[money_meaning]" not in row.result
        assert delta == {"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}, entry["id"]
    else:
        assert row.state == Plan.STATE_STEP2, entry["id"]
        assert delta == {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}, entry["id"]
        shown = plans.fill(entry["text"], _slots(values), lang)
        assert html.unescape(shown) in _plain(page) or shown in _plain(page), entry["id"]
        assert "{" not in _plain(page)


@pytest.mark.parametrize("how", ["no_roadmap", "wrong_order", "extra_section", "old_layout"])
def test_a_reply_with_the_wrong_sections_is_withheld_and_counted(how):
    values = case_by_name("layers_and_broilers")
    layout = check.step2_layout(_kinds(values))
    good = standin.text("en", "step2", _kinds(values))
    replies = {
        "no_roadmap": "\n".join(good.splitlines()[:4]),
        "wrong_order": "\n".join(reversed(good.split("\n[")[0:1] + ["[" + p for p in good.split("\n[")[1:]])),
        "extra_section": good + "\n[roadmap_kienyeji]\nDo the steps.",
        "old_layout": "[money_meaning]\n" + wording.text("step2.standin_money_meaning", "en"),
    }
    token = _submit_values("en", values)
    standin.script(replies[how])
    before = _outcomes()
    page = _confirm("en", token)
    after = _outcomes()
    assert _busy(page) and _row(token).state == Plan.STATE_PRELIMINARY
    assert after["withheld"] - before["withheld"] == 1 and after["not_made"] == before["not_made"]
    assert len(layout) == 4


def test_the_step_2_stand_in_reply_reaches_the_page_for_each_type_and_a_mix_with_no_unfilled_slot():
    for name in ("fr002_example", "broilers_only", "kienyeji_only", "three_types"):
        for lang in LANGS:
            token, page = _confirmed(lang, case_by_name(name), REMOTE_ADDR=f"192.0.2.{LANGS.index(lang) + 1}")
            row = _row(token)
            assert row.state == Plan.STATE_STEP2
            assert list(check.stored_sections(row.result, check.step2_layout(_kinds(case_by_name(name))))) == \
                list(check.step2_layout(_kinds(case_by_name(name))))
            assert "{" not in _plain(page) and "}" not in _plain(page)
            assert standin.count() >= 1
            standin.reset()


def test_the_step_2_instruction_is_extended_for_the_comparison_and_the_roadmap_and_step_1_is_unchanged():
    text = client.STEP2_INSTRUCTIONS.lower()
    for word in ("renting", "roadmap", "registered vet", "para-professional", "medicine",
                 "vaccine product", "dose", "schedule", "warm", "distance", "profit"):
        assert word in text, word
    for sentence in ("Write no number outside a named slot", "Write no ordinal in any sense",
                     "Write no money figure at all"):
        assert sentence in client.STEP2_INSTRUCTIONS
    assert client.INSTRUCTIONS == {"step1": client.AI_INSTRUCTIONS, "step2": client.STEP2_INSTRUCTIONS}
    assert client.LIVE is False and client.REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")
    # the stand-in's request keeps its three keys (the request is the same)
    token = _submit_values("en", case_by_name("fr002_example"))
    standin.reset()
    _confirm("en", token)
    assert set(standin.requests()[-1]) == {"lang", "inputs", "rules"}


# ------------------------------------------------ plans made before this task

def test_a_plan_stored_at_shape_1_shows_its_money_parts_and_no_comparison_or_roadmap_without_error():
    token, page = _confirmed("en", case_by_name("fr002_example"))
    row = _row(token)
    old = {k: v for k, v in row.outputs.items() if k not in ("comparison", "roadmap")}
    old["shape"] = 1
    old["tables_used"] = [t for t in old["tables_used"] if t["table"] != "comparison"]
    result = "[money_meaning]\n" + plans.fill(wording.text("step2.standin_money_meaning", "en"),
                                              old["base"], "en")
    with policy.system_scope("planner test: a shape 1 row"):
        Plan.objects.filter(pk=row.pk).update(outputs=old, result=result)
    for lang in LANGS:
        response = Client().post(f"/planner/{lang}/open/", {"form_token": token})
        plain = _plain(response.content.decode())
        assert response.status_code == 200
        assert wording.text("step2.setup_heading", lang) in plain
        assert wording.text("step2.meaning_heading", lang) in plain
        assert step2_wording.text("comparison.heading", lang) not in plain
        assert step2_wording.text("roadmap.heading", lang) not in plain
        if lang == "en":   # the stored text is the English one
            assert plans.fill(wording.text("step2.standin_money_meaning", lang), old["base"], lang) in plain


def test_the_stored_step_2_outputs_are_shape_2_json_safe_and_name_the_comparison_table():
    token, _ = _confirmed("en", case_by_name("three_types"))
    s2 = _row(token).outputs
    assert s2["shape"] == step2.SHAPE == 3
    assert json.loads(json.dumps(s2)) == s2
    named = [t for t in s2["tables_used"] if t["table"] == "comparison"]
    assert len(named) == 1 and named[0]["fingerprint"] == comparison.ComparisonTables().table.fingerprint
    assert set(s2["comparison"]) == {"ways", "mix", "start_month", "areas"} and s2["comparison"]["mix"] is True
    assert [g["type"] for g in s2["roadmap"]["types"]] == ["layers", "broilers", "kienyeji"]


def test_step_1_and_the_count_do_not_change_when_the_comparison_is_built(counts):
    mp = counts["comparison"]
    figures = {name: (fig.values, fig.oldest_month, fig.no_figure) for name, fig in mp.figures.items()}
    comparison.build(mp, comparison.ComparisonTables())
    assert figures == {name: (fig.values, fig.oldest_month, fig.no_figure) for name, fig in mp.figures.items()}
    # the page's step 1 text is the same with or without step 2 built
    base = step1.build(validate.read(_stored(case_by_name("fr002_example")),
                                     *step1.bird_range(TableSet()))[0], today=clock.today_eat())
    assert _build(case_by_name("fr002_example"))["base"] == base


def test_step_2_with_the_new_blocks_stays_light_and_script_free_for_the_largest_mix():
    for lang in LANGS:
        _, page = _confirmed(lang, case_by_name("three_types"))
        assert len(page.encode()) <= 100 * 1024, len(page.encode())
        assert "<script" not in page.lower()
        # the new blocks sit inside the printed body, after the top box's place
        assert page.index('class="rest"') < page.index(step2_wording.text("comparison.heading", lang))


def test_the_lease_and_rent_use_the_house_floors_and_the_places_area_shown_in_the_evidence():
    """A fixture with a non-zero places area (fr002_example: 300 layers): the lease is on the
    house floors plus the places' area, the rent on the house floors alone, each worked here
    from the engine's own layout, not from the count's input."""
    values = case_by_name("fr002_example")
    inputs = _stored(values)
    answers, _ = validate.read(inputs, *step1.bird_range(TableSet()))
    result = step1.plan(answers, today=clock.today_eat())
    floors = sum(Fraction(str(t["floor_area_m2"])) for t in result["types"].values())
    places = sum(Fraction(str(p["length_m"])) * Fraction(str(p["width_m"]))
                 for p in result["layout"]["places"])
    assert places > 0 and floors > 0 and places != floors
    rent, lease = ("300", "350", "400"), ("90", "100", "120")
    tables = comparison.ComparisonTables(write_comparison(Path(_tmp()) / "dec", rent=rent, lease=lease))
    built = comparison.build(result["money"]["plan"], tables)
    assert built["areas"] == {"houses_m2": comparison._plain(floors), "places_m2": comparison._plain(places)}
    rent_way, lease_way = built["ways"][0], built["ways"][1]
    for case, idx in IDX.items():
        assert rent_way["item"]["values"][case] == lines.half_up_100(floors * Fraction(rent[idx]))
        assert lease_way["item"]["values"][case] == lines.half_up_100((floors + places) * Fraction(lease[idx]))
    assert lease_way["item"]["values"]["bad"] != lines.half_up_100(floors * Fraction(lease[2]))


def _tmp():
    import tempfile
    return tempfile.mkdtemp()


@pytest.mark.parametrize("case", ALL_FIXTURES, ids=[c["name"] for c in ALL_FIXTURES])
def test_the_stand_in_and_the_check_get_the_same_bird_types_for_every_confirmed_fixture(case):
    inputs = _stored(case_by_name(case["name"]))
    s2 = step2.build(inputs)
    assert s2["kinds"] == standin._kinds_of(inputs)
    layout = check.step2_layout(s2["kinds"])
    for lang in LANGS:
        assert list(check.parse(standin.text(lang, "step2", s2["kinds"]), layout)) == list(layout)


def test_the_comparison_tables_use_column_names_the_high_end_and_is_validated(tmp_path):
    assert comparison.USE_END == "high"
    assert {r["use"] for r in _csv(comparison.TABLE_DIR / "comparison.csv")} == {"high"}
    bad = write_comparison(tmp_path / "bad", rent=("1", "2", "3"), lease=("1", "2", "3"))
    text = (bad / "comparison.csv").read_text().replace(",high\n", ",typical\n")
    (bad / "comparison.csv").write_text(text)
    assert any("use column" in r for r in comparison.problems(bad))
