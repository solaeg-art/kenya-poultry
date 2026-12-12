"""TASK-020 (T-039): step 1 carries the "not enough" top line and its two
fixed lines, the county note, a month on every money figure, the old-range
flag, the no-figure line and the money warning's oldest month, on screen
and in the printed form.

AC1 (VER-031, step 1 part): land-short, money-short and both-short
fixtures for each type and a mix, in metres and feet, in both languages.
AC2 (VER-026, county-note part): every step 1 of the planner fixture set.
AC3 (VER-032, page part): dated made-up values, a moved clock, a no-source
value. Expected words are written out here (in English and Swahili); the
numbers come from TASK-017's and TASK-018's own functions, not from the
page's layout code. Synthetic data only (CON-004).
"""
import html
import re

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import money_lines as lines
from apps.planner import money_tables as mt
from apps.planner import money_fit as mf
from apps.planner import standin, step1
from apps.planner.models import Plan
from tests import planner_money_fixtures as fx
from tests.planner_plan_fixtures import AC1_FIXTURES, AC2_FIXTURES, AC3_FIXTURES, BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
COUNTY_NOTE = {
    "en": ("Check with your county about building approval and distances from neighbours, "
           "boundaries and water sources before building."),
    "sw": ("Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, "
           "mipaka na vyanzo vya maji kabla ya kujenga."),
}
TOP = {
    "land": {"en": "Your land is not enough; you would need {x}.",
             "sw": "Eneo lako halitoshi; ungehitaji {x}."},
    "money": {"en": "Your money is not enough; you would need {x}.",
              "sw": "Pesa zako hazitoshi; ungehitaji {x}."},
    "both": {"en": "Your land and money are not enough; you would need {land} and {money}.",
             "sw": "Eneo lako na pesa zako havitoshi; ungehitaji {land} na {money}."},
}
FIXED_MONEY = {"en": "These costs are for the birds you asked for. Your money does not cover them.",
               "sw": "Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia."}
MONTH_NAMES = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"],
    "sw": ["Januari", "Februari", "Machi", "Aprili", "Mei", "Juni", "Julai", "Agosti",
           "Septemba", "Oktoba", "Novemba", "Desemba"],
}
CHECKED = {"en": "Last checked in {month}.", "sw": "Ilikaguliwa mwisho mwezi {month}."}
FLAG = {"en": "This range may be out of date.", "sw": "Kiwango hiki huenda kimepitwa na wakati."}
NO_FIGURE = {"en": lines.NO_FIGURE, "sw": "Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana."}
ROW_LABELS = {
    "en": {"setup": "Setup cost (KES)", "running": "Running cost per month (KES)",
           "profit": "Profit per month once the birds produce (KES)",
           "first_year": "First-year figure after the setup cost (KES)"},
    "sw": {"setup": "Gharama ya kuanzisha (KES)", "running": "Gharama ya uendeshaji kwa mwezi (KES)",
           "profit": "Faida kwa mwezi ndege wakianza kuzalisha (KES)",
           "first_year": "Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)"},
}
UNIT_MARK = {"m": "m", "ft": "ft", "m2": "m²", "ft2": "ft²"}
BIG_M = {"length": "5000", "width": "5000", "budget": "50000000"}


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    clock.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    clock.reset()
    standin.reset()


def _token(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _submit(lang, values):
    values = {k: v for k, v in {**BASE, **values}.items() if v != ""}
    response = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token(lang)})
    assert response.status_code == 200
    return response.content.decode()


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _body(page):
    """The page's text from the start of the body: what a reader meets first."""
    return _plain(page[page.index("<body>"):])


# ------------------------------------------------------- the fixtures (AC1)

TYPES = {
    "layers": {"type_layers": "on", "layers": "300", "flock_start_layers": "ready_to_lay"},
    "broilers": {"type_layers": "", "layers": "", "flock_start_layers": "",
                 "type_broilers": "on", "broilers": "300"},
    "kienyeji": {"type_layers": "", "layers": "", "flock_start_layers": "",
                 "type_kienyeji": "on", "kienyeji": "300", "flock_start_kienyeji": "ready_to_lay"},
    "mix": {"type_layers": "on", "layers": "200", "flock_start_layers": "ready_to_lay",
            "type_broilers": "on", "broilers": "200"},
}
# land: a piece too small for the smallest plan; money: too small for even
# 20 birds; each in metres and in feet (the big land in feet is 5,000 m)
LAND_SHORT = {"metres": {"unit": "metres", "length": "6", "width": "4", "budget": "50000000"},
              "feet": {"unit": "feet", "length": "20", "width": "13", "budget": "50000000"}}
MONEY_SHORT = {"metres": {"unit": "metres", "length": "5000", "width": "5000", "budget": "5000"},
               "feet": {"unit": "feet", "length": "16000", "width": "16000", "budget": "5000"}}
BOTH_SHORT = {"metres": {"unit": "metres", "length": "6", "width": "4", "budget": "5000"},
              "feet": {"unit": "feet", "length": "20", "width": "13", "budget": "5000"}}
SHORTAGES = {"land": LAND_SHORT, "money": MONEY_SHORT, "both": BOTH_SHORT}


def _oracle(values):
    """TASK-017's engine and TASK-018's money fit, called directly with the
    same answers (the layout code is not involved)."""
    values = {**BASE, **values}
    birds = {k: int(values[k]) for k in ("layers", "broilers", "kienyeji") if values.get(k)}
    return mf.plan(values["unit"], values["length"], values["width"], birds, values["budget"],
                   water_source="borehole", power="solar", flock_start="ready_to_lay",
                   warmth="warm", ground="flat_dry", experience="first_time")


def _land_x(more, lang):
    area = UNIT_MARK[more["area_unit"]]
    if more["kind"] == "area":
        return {"en": f"about {more['area']} {area} more",
                "sw": f"takriban {more['area']} {area} zaidi"}[lang]
    unit = UNIT_MARK[more["unit"]]
    if more["side"] == "longer":
        return {"en": f"about {more['amount']} {unit} longer (about {more['area']} {area} more)",
                "sw": f"urefu zaidi wa takriban {more['amount']} {unit} (takriban {more['area']} {area} zaidi)"}[lang]
    return {"en": f"about {more['amount']} {unit} wider (about {more['area']} {area} more)",
            "sw": f"upana zaidi wa takriban {more['amount']} {unit} (takriban {more['area']} {area} zaidi)"}[lang]


def _money_x(more, lang):
    low, high = lines.outward_100(more["good"], more["bad"])
    up_to = more["good"] <= 0 or low == 0
    if lang == "en":
        assert more["text"] == (f"up to about KES {high:,} more" if up_to
                                else f"about KES {low:,} to {high:,} more")
        return more["text"]
    return f"hadi takriban KES {high:,} zaidi" if up_to else f"takriban KES {low:,} hadi {high:,} zaidi"


def _expected_top(result, lang):
    """The top line and the fixed lines that follow it, by the requirements'
    rule: each fixed line when its own shortfall applies."""
    land = result["land_about_more"]
    money = result["money"]["about_more"]
    money_short = money is not None and result["money"]["fits_asked"] is False
    if land is not None and money_short:
        out = [TOP["both"][lang].format(land=_land_x(land, lang), money=_money_x(money, lang))]
    elif land is not None:
        out = [TOP["land"][lang].format(x=_land_x(land, lang))]
    else:
        out = [TOP["money"][lang].format(x=_money_x(money, lang))]
    if money_short:
        out.append(FIXED_MONEY[lang])
    return out


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("unit", ["metres", "feet"])
@pytest.mark.parametrize("shortage", ["land", "money", "both"])
@pytest.mark.parametrize("types", list(TYPES))
def test_ac1_a_far_too_small_plan_opens_with_the_top_line_and_its_fixed_lines(
        types, shortage, unit, lang):
    values = {**TYPES[types], **SHORTAGES[shortage][unit]}
    result = _oracle(values)
    assert result["case"] == 3, (types, shortage, unit)
    # the fixture really is short of what its name says
    assert (result["land_about_more"] is not None) == (shortage in ("land", "both"))
    assert (result["money"]["fits_asked"] is False) == (shortage in ("money", "both"))
    expected = _expected_top(result, lang)
    assert len(expected) == (1 if shortage == "land" else 2)
    page = _submit(lang, values)
    # first on the page, in order, before the page's own heading
    body = _body(page)
    assert body.startswith(" ".join(expected)), (body[:300], expected)
    assert body.index(expected[0]) < body.index(_plain(
        re.search(r"<h1>(.*?)</h1>", page).group(0)))
    # printed form: the same block is the page's first block and the print
    # rules show it (as the header repeated on every printed sheet)
    assert re.search(r'<div class="sheet">\s*<div class="top">', page)
    # the drawing's own line is not on step 1 (SLICE-010)
    assert "This drawing" not in page and "Mchoro huu" not in page
    # the money is for the birds asked, as is the land
    asked = sum(int(values[k]) for k in ("layers", "broilers", "kienyeji") if values.get(k))
    assert result["birds"] == result["asked"] and sum(result["asked"].values()) == asked


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_no_top_line_or_fixed_line_when_the_plan_is_not_case_3(lang):
    for values in ({}, {"length": "20", "width": "10"}, {"budget": "250000"}):
        result = _oracle(values)
        assert result["case"] in (1, 2)
        page = _submit(lang, values)
        assert 'class="top"' not in page
        text = _plain(page)
        for line in (FIXED_MONEY[lang], "This drawing is for the birds", "Mchoro huu", "is not enough;",
                     "; ungehitaji", "; you would need"):
            assert line not in text


def test_ac1_the_print_rules_show_the_top_block_and_hide_nothing_the_farmer_must_read():
    page = _submit("en", {**TYPES["layers"], **LAND_SHORT["metres"]})
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    printed = re.search(r"@media print\{(.*)\}\s*$", css.strip(), re.S).group(1)
    assert ".sheet>.top{display:table-header-group" in printed
    hidden = re.findall(r"([^{}]+)\{[^}]*display:none[^}]*\}", printed)
    assert [h.strip() for h in hidden] == ["a.screen"]   # only the other-language link
    assert "top" not in "".join(hidden) and "note" not in "".join(hidden)


# ------------------------------------------------- the county note (AC2)

FIXTURE_SET = AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES
SITING = re.compile(
    r"(neighbour|boundar|water source|jirani|mpaka|vyanzo vya maji|setback|"
    r"\d[\d.,]*\s*(m|metres|meters|km|ft|feet|mita)\s+(from|away|kutoka))", re.I)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", [c["name"] for c in FIXTURE_SET])
def test_ac2_every_step_1_shows_the_county_note_word_for_word_and_no_siting_distance(name, lang):
    values = next(c["values"] for c in FIXTURE_SET if c["name"] == name)
    page = _submit(lang, values)
    note = COUNTY_NOTE[lang]
    assert f'<p class="note">{note}</p>' in page          # on screen, and the print rules keep it
    assert _plain(page).count(note) == 1
    # no planner-laid line gives a siting distance (the note itself only
    # tells him to ask his county)
    assert not SITING.search(_plain(page).replace(note, "")), name


def test_ac2_the_county_note_is_the_requirements_proposed_wording_and_the_printed_form_keeps_it():
    page = _submit("en", {})
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    assert "p.note" in css and "display:none" not in css.replace("a.screen{display:none}", "")
    assert COUNTY_NOTE["en"] == ("Check with your county about building approval and distances from "
                                 "neighbours, boundaries and water sources before building.")


# ---------------------------------------------------- the dates (AC3)

DEFAULT = "2026-09"
MONTHS = {
    "house_cost_m2": "2026-03", "equipment_bird": "2026-03", "place_cost_m2": "2026-03",
    "chick_price": "2026-11", "egg_price": "2026-06", "spent_hen_price": "2026-05",
    "feed_bag_price": "2026-10", "feed_bag_kg": "2026-10",
}
DATED_ANSWERS = {**BIG_M, "layers": "1000", "flock_start_layers": "day_old_chicks"}


@pytest.fixture(scope="module")
def dated(tmp_path_factory):
    return fx.tables(tmp_path_factory.mktemp("dated"), fx.dip_rows(), month=DEFAULT, months=MONTHS)


@pytest.fixture
def use(monkeypatch):
    def apply(money):
        monkeypatch.setattr(step1, "MoneyTables", lambda: money)
    return apply


def _months_between(month, today):
    year, number = month.split("-")
    return (today.year * 12 + today.month) - (int(year) * 12 + int(number))


def _month_text(month, lang):
    year, number = month.split("-")
    return f"{MONTH_NAMES[lang][int(number) - 1]} {year}"


def _answers(**changes):
    from apps.planner import validate
    from apps.planner.fit_tables import TableSet
    low, high = step1.bird_range(TableSet())
    values = {k: v for k, v in {**BASE, **changes}.items() if v != ""}
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return answers


def _blocks(page):
    return {html.unescape(label): body for label, body in
            re.findall(r"<h3>(.*?)</h3>\s*(.*?)(?=<h3>|<h2>)", page, re.S)}


def _count(money, today):
    from apps.planner import money_count as mc
    return mc.count(fx.plan_input({"layers": "day_old_chicks"}), money, today)


ROW_FIGURES = {"setup": "setup:total", "running": "running:total",
               "profit": "profit:total", "first_year": "first_year"}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("today", [
    (2026, 12, 12), (2027, 2, 28), (2027, 3, 31), (2027, 4, 1), (2027, 6, 15), (2027, 12, 1)])
def test_ac3_every_range_shows_its_month_and_exactly_the_old_ranges_are_flagged(
        dated, use, lang, today):
    use(dated)
    clock.set(clock.eat(*today, 10))
    page = _submit(lang, DATED_ANSWERS)
    day = clock.today_eat()
    mp = _count(dated, day)
    blocks = _blocks(page)
    for key, figure in ROW_FIGURES.items():
        block = blocks[ROW_LABELS[lang][key]]
        month = mp.figures[figure].oldest_month
        assert CHECKED[lang].format(month=_month_text(month, lang)) in html.unescape(block), key
        assert ("class=\"flag\"" in block) == (_months_between(month, day) > 6), (key, month, day)
        if "class=\"flag\"" in block:
            assert FLAG[lang] in html.unescape(block)
        # every figure is a range of three cases in KES, no single value
        assert len(re.findall(r"<li>", block)) == 3
    # each restock line: its own month and flag
    after = page[page.index("</ul>", page.rindex('class="cases"')):]
    for item in mp.restocks:
        month = item["oldest_month"]
        start = after.index(item["text"])
        tail = after[start:after.index("\n", after.index("\n", start) + 1)]
        assert CHECKED[lang].format(month=_month_text(month, lang)) in html.unescape(tail)
        assert (FLAG[lang] in html.unescape(tail)) == (_months_between(month, day) > 6)


def test_ac3_the_boundary_is_more_than_6_whole_months(dated, use):
    use(dated)
    flags = {}
    for today in ((2026, 9, 30), (2026, 10, 1), (2027, 2, 28), (2027, 3, 1), (2027, 4, 1)):
        clock.set(clock.eat(*today, 10))
        page = _submit("en", DATED_ANSWERS)
        flags[today] = [key for key, label in ROW_LABELS["en"].items()
                        if 'class="flag"' in _blocks(page)[label]]
    mp = _count(dated, clock.today_eat())
    oldest = {key: mp.figures[fig].oldest_month for key, fig in ROW_FIGURES.items()}
    assert oldest == {"setup": "2026-03", "running": "2026-09", "profit": "2026-05",
                      "first_year": "2026-03"}
    # 2026-03 is old from October 2026 (7 months), 2026-05 from December, 2026-09 from April 2027
    assert flags[(2026, 9, 30)] == []                    # 6 whole months: not yet old
    assert flags[(2026, 10, 1)] == ["setup", "first_year"]
    assert flags[(2027, 2, 28)] == ["setup", "profit", "first_year"]
    assert flags[(2027, 3, 1)] == ["setup", "profit", "first_year"]
    assert flags[(2027, 4, 1)] == ["setup", "running", "profit", "first_year"]


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_money_warning_names_the_plans_oldest_month_and_follows_the_clock_free_tables(
        dated, use, lang):
    use(dated)
    clock.set(clock.eat(2026, 12, 12, 10))
    page = _submit(lang, DATED_ANSWERS)
    month = _count(dated, clock.today_eat()).oldest_month
    assert month == "2026-03"
    warning = {"en": "last checked in March 2026.", "sw": "vilivyokaguliwa mwisho mwezi Machi 2026."}
    assert warning[lang] in _plain(page)


@pytest.fixture
def newer_tables(tmp_path):
    return fx.tables(tmp_path, fx.dip_rows(), month="2026-11")


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_warning_month_moves_with_the_tables_it_used(newer_tables, use, lang):
    use(newer_tables)
    clock.set(clock.eat(2026, 12, 12, 10))
    page = _submit(lang, DATED_ANSWERS)
    warning = {"en": "last checked in November 2026.", "sw": "vilivyokaguliwa mwisho mwezi Novemba 2026."}
    assert warning[lang] in _plain(page)
    assert 'class="flag"' not in page


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_a_figure_needing_a_no_source_value_shows_the_no_figure_line_and_no_number(
        tmp_path, use, lang):
    money = fx.tables(tmp_path, fx.dip_rows(), month="2026-11", no_source={"egg_price|layers|-"})
    use(money)
    clock.set(clock.eat(2026, 12, 12, 10))
    page = _submit(lang, DATED_ANSWERS)
    mp = _count(money, clock.today_eat())
    blocks = _blocks(page)
    for key, figure in ROW_FIGURES.items():
        block = blocks[ROW_LABELS[lang][key]]
        if mp.figures[figure].no_figure:
            assert f"<p>{NO_FIGURE[lang]}</p>" in block, key
            assert "<li>" not in block and "KES" not in re.sub(r"<[^>]*>", "", block), key
            assert "Last checked" not in block and "Ilikaguliwa" not in block
        else:
            assert "<li>" in block and NO_FIGURE[lang] not in block, key
    assert [k for k, f in ROW_FIGURES.items() if mp.figures[f].no_figure] == ["profit", "first_year"]
    # the payback line is the same line in the page's language (no second spelling)
    assert mp.payback_line["text"] == lines.NO_FIGURE
    assert f'<p lang="{lang}">{NO_FIGURE[lang]}</p>' in page
    if lang == "sw":
        assert lines.NO_FIGURE not in _plain(page)


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_a_no_source_value_in_the_money_needed_shows_the_no_figure_line_in_the_budget_check(
        tmp_path, use, lang):
    money = fx.tables(tmp_path, fx.dip_rows(), month="2026-11", no_source={"chick_price|layers|-"})
    use(money)
    clock.set(clock.eat(2026, 12, 12, 10))
    page = _submit(lang, DATED_ANSWERS)
    section = page[page.index("<h2>", page.index("<h2>") + 1):]
    first = re.search(r"<p[^>]*>([^<]*)</p>", section).group(1)
    assert html.unescape(first) == NO_FIGURE[lang]
    assert _plain(page).count(NO_FIGURE[lang]) >= 2
    assert not re.search(r"KES\s*\d", first)


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_a_plan_stored_before_the_dates_existed_still_opens(use, lang):
    """Plans made by TASK-019 hold no month: the page shows them as it did."""
    from apps.planner import views
    outputs = step1.build(_answers())
    for row in outputs["rows"]:
        row.pop("month")
    for item in outputs["restocks"]:
        item.pop("month_checked")
    sections = views._step1_sections(lang, outputs)
    assert all(r["checked"] is None and r["old"] is None for r in sections["rows"])
    assert sections["top_lines"] == []


LINEAR_ANSWERS = {"length": "60", "width": "40", "layers": "200", "flock_start_layers": "ready_to_lay"}


def _budget_part(page):
    return page.split("<h2>")[2]      # the budget check: the third heading block


@pytest.fixture
def linear_dated(tmp_path):
    return fx.tables(tmp_path, fx.linear_rows(), month="2026-03")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("today,old", [((2026, 9, 30), False), ((2026, 10, 1), True)])
def test_ac3_the_budget_checks_about_a_to_b_more_range_carries_its_month_and_flag(
        linear_dated, use, lang, today, old):
    use(linear_dated)
    clock.set(clock.eat(*today, 10))
    page = _submit(lang, {**LINEAR_ANSWERS, "budget": "15000"})
    part = _budget_part(page)
    assert "<p>" in part and ("takriban KES" if lang == "sw" else "about KES") in part
    assert "hadi takriban" not in part and "up to about" not in part
    from apps.planner import money_count as mc
    plan = mc.count(mc.inputs_from_engine(_oracle({**LINEAR_ANSWERS, "budget": "15000"})),
                    linear_dated, clock.today_eat())
    month = plan.figures["money_needed"].oldest_month
    assert month == "2026-03"
    assert CHECKED[lang].format(month=_month_text(month, lang)) in html.unescape(part)
    assert ('class="flag"' in part) == old
    assert (FLAG[lang] in html.unescape(part)) == old


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_up_to_about_n_more_and_the_typed_budget_carry_no_month(linear_dated, use, lang):
    use(linear_dated)
    clock.set(clock.eat(2027, 6, 1, 10))
    page = _submit(lang, {**LINEAR_ANSWERS, "budget": "22000"})
    part = _budget_part(page)
    assert ("hadi takriban KES" if lang == "sw" else "up to about KES") in part
    assert "Last checked" not in part and "Ilikaguliwa" not in part and 'class="flag"' not in part


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", ["egg", "chick"])
def test_ac3_each_no_source_figure_shows_the_no_figure_line_exactly_once(tmp_path, use, lang, kind):
    money = fx.tables(tmp_path, fx.dip_rows(), month="2026-11", no_source={f"{kind}_price|layers|-"})
    use(money)
    clock.set(clock.eat(2026, 12, 12, 10))
    page = _submit(lang, DATED_ANSWERS)
    mp = _count(money, clock.today_eat())
    line = NO_FIGURE[lang]
    blocks = _blocks(page)
    expected = 0
    for key, figure in ROW_FIGURES.items():
        want = 1 if mp.figures[figure].no_figure else 0
        assert html.unescape(blocks[ROW_LABELS[lang][key]]).count(line) == want, (kind, key)
        expected += want
    budget = 1 if mp.figures["money_needed"].no_figure else 0
    assert _budget_part(page).count(line) == budget
    payback = 1 if mp.payback_line["text"] == lines.NO_FIGURE else 0
    assert page[page.index("</ul>", page.rindex('class="cases"')):].count(line) >= payback
    restocks = sum(1 for r in mp.restocks if r["no_figure"])
    # one line for each affected figure, in whichever path shows it, and no more
    assert _plain(page).count(line) == expected + budget + payback + restocks
    assert expected + budget + payback + restocks >= 1


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_a_new_plan_reopened_later_shows_its_months_and_the_flags_of_that_day(dated, use, lang):
    use(dated)
    clock.set(clock.eat(2026, 12, 12, 10))
    token = _token(lang)
    values = {k: v for k, v in {**BASE, **DATED_ANSWERS}.items() if v != ""}
    first = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": token}).content.decode()
    assert 'class="flag"' in first            # setup, profit, first year are old in December
    clock.set(clock.eat(2027, 4, 1, 10))
    opened = Client().post(f"/planner/{lang}/open/", {"form_token": token}).content.decode()
    blocks = _blocks(opened)
    mp = _count(dated, clock.today_eat())
    for key, figure in ROW_FIGURES.items():
        month = mp.figures[figure].oldest_month
        block = html.unescape(blocks[ROW_LABELS[lang][key]])
        assert CHECKED[lang].format(month=_month_text(month, lang)) in block
        assert (FLAG[lang] in block) == (_months_between(month, clock.today_eat()) > 6)
    assert opened.count('class="flag"') > first.count('class="flag"')   # the running cost is old by April


def test_nfr001_a_case_3_step_1_with_every_new_line_stays_within_100_kb():
    page = _submit("sw", {**TYPES["mix"], **BOTH_SHORT["feet"]})
    assert len(page.encode()) <= 100 * 1024


@pytest.mark.parametrize("lang", LANGS)
def test_the_top_line_says_which_is_short_land_money_or_both(lang):
    for shortage, first in (("land", {"en": "Your land is not enough;", "sw": "Eneo lako halitoshi;"}),
                            ("money", {"en": "Your money is not enough;", "sw": "Pesa zako hazitoshi;"}),
                            ("both", {"en": "Your land and money are not enough;",
                                      "sw": "Eneo lako na pesa zako havitoshi;"})):
        page = _submit(lang, {**TYPES["layers"], **SHORTAGES[shortage]["metres"]})
        assert _body(page).startswith(first[lang]), shortage
        assert "Your land or money" not in page and "Eneo lako au pesa" not in page


@pytest.fixture
def mixed_months(tmp_path):
    months = {"market_bird_price": "2026-01", "egg_price": "2026-08", "house_cost_m2": "2026-04",
              "equipment_bird": "2026-04"}
    return fx.tables(tmp_path, fx.mixed_rows(), month="2026-10", months=months)


def test_the_budget_ranges_month_is_the_asked_birds_own_oldest_month_when_the_plan_is_cut(
        mixed_months, use):
    """Case 2: the plan is for fewer birds than asked; the range "about KES A
    to B more" is the asked birds' money needed, and shows that figure's month."""
    from apps.planner import money_count as mc
    use(mixed_months)
    clock.set(clock.eat(2026, 12, 12, 10))
    answers = {**BIG_M, "layers": "1000", "type_broilers": "on", "broilers": "1000",
               "flock_start_layers": "day_old_chicks"}
    cut = None
    for budget in ("2000000", "1500000", "1000000", "700000", "500000"):
        outputs = step1.build(_answers(**{**answers, "budget": budget}))
        if outputs["case"] == 2 and outputs["money_more"] and not outputs["money_more"]["up_to"]:
            cut = (budget, outputs)
            break
    assert cut, "no case 2 budget found for the fixture"
    budget, outputs = cut
    assert outputs["birds_total"] < outputs["asked_total"]
    from apps.planner import fit_engine
    from apps.planner.fit_tables import TableSet
    asked = {k: int(answers[k]) for k in ("layers", "broilers")}
    laid = fit_engine._layout(TableSet(), asked, dict(
        water_source="borehole", power="solar", flock_start="day_old_chicks", warmth="warm",
        ground="flat_dry", experience="first_time"))
    asked_month = mc.count(mc.inputs_from_engine(laid), mixed_months, clock.today_eat()
                           ).figures["money_needed"].oldest_month
    assert outputs["money_more"]["month"] == asked_month
    page = _submit("en", {**answers, "budget": budget})
    assert CHECKED["en"].format(month=_month_text(asked_month, "en")) in html.unescape(_budget_part(page))


def test_the_budget_ranges_month_comes_from_the_asked_plans_count_not_the_placed_one(
        mixed_months, use, monkeypatch):
    """A wiring guard. With the approved tables' structure the asked and the
    placed plan read the same money-needed values (the same types, the same
    table rows; only the counts of birds and floor areas differ), so no case 2
    fixture can give them different months (checked over 42 cut plans with a
    different month on every value). The count is therefore made to report a
    different month for the asked birds, and the page must show that one."""
    from apps.planner import money_count as mc
    use(mixed_months)
    clock.set(clock.eat(2026, 12, 12, 10))
    answers = {**BIG_M, "layers": "1000", "type_broilers": "on", "broilers": "1000",
               "flock_start_layers": "day_old_chicks", "budget": "1000000"}
    asked_total = 2000
    real = mc.count

    def count(plan_input, tables=None, today=None):
        plan = real(plan_input, tables, today)
        total = sum(t.birds for t in plan_input.types.values())
        plan.figures["money_needed"].oldest_month = "2026-01" if total == asked_total else "2026-09"
        return plan

    monkeypatch.setattr(step1.mc, "count", count)
    outputs = step1.build(_answers(**answers))
    assert outputs["case"] == 2 and outputs["birds_total"] < asked_total
    assert not outputs["money_more"]["up_to"]
    assert outputs["money_more"]["month"] == "2026-01"          # the asked birds' month, not "2026-09"
    page = _submit("en", answers)
    part = html.unescape(_budget_part(page))
    assert CHECKED["en"].format(month="January 2026") in part and "September 2026" not in part
    assert FLAG["en"] in part                                    # 11 months old on 12 December 2026
