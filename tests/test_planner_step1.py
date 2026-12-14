"""TASK-019 (T-038) AC4, VER-002 (core sections): step 1 laid out from
TASK-017's fit engine and TASK-018's money count, with the AI stand-in
replying in slots only. Every figure and every line on the page is read
back and compared with what the engine and the count themselves give for
the same answers (the requirements' fixtures are written into temporary
money tables in the same file format, tests/planner_money_fixtures.py).
No drawing, no picture and no Confirm. Synthetic data only (CON-004).
"""
import datetime as dt
import html
import re
from fractions import Fraction

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import fit_engine, money_count as mc, money_fit as mf, money_lines as lines
from apps.planner import money_tables as mt
from apps.planner import standin, step1, validate, wording
from apps.planner.fit_tables import TableSet
from apps.planner.models import Plan
from tests import planner_money_fixtures as fx
from tests.planner_plan_fixtures import BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
TODAY = dt.date(2027, 1, 11)
BIG = {"length": "5000", "width": "5000", "budget": "50000000"}


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _submit(lang, **changes):
    values = {**BASE, **changes}
    values = {k: v for k, v in values.items() if v != ""}
    response = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token(lang)})
    assert response.status_code == 200
    return response.content.decode()


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page)))


def _kes(n):
    return f"-KES {-n:,}" if n < 0 else f"KES {n:,}"


def _rows(page):
    """The money rows of the page: label -> [(case name, value, text beside
    it)], read from the page's own markup."""
    out = {}
    for label, body in re.findall(r"<h3>(.*?)</h3>\s*(.*?)(?=<h3>|<h2>)", page, re.S):
        label = html.unescape(label)
        cases = []
        for item in re.findall(r"<li>(.*?)</li>", body, re.S):
            text = html.unescape(re.sub(r"<[^>]*>", "", item)).strip()
            name, _, rest = text.partition(": ")
            value, _, beside = rest.partition(" You could lose")
            if beside:
                beside = "You could lose" + beside
            else:
                value, _, beside = rest.partition(" Below zero")
                beside = ("Below zero" + beside) if beside else ""
            cases.append((name, value.strip(), beside.strip()))
        out[label] = cases
    return out


def _answers(**changes):
    low, high = step1.bird_range(TableSet())
    values = {**BASE, **changes}
    values = {k: v for k, v in values.items() if v != ""}
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return answers


# ----------------------------------------------------- the fixtures' tables

class _Fixture:
    def __init__(self, directory, kinds, answers, **kw):
        self.directory, self.kinds, self.answers, self.kw = directory, kinds, answers, kw

    def tables(self):
        return mt.MoneyTables(self.directory)

    def count(self):
        return mc.count(fx.plan_input(self.kinds), self.tables(), TODAY)


LAYERS_1000 = {"type_layers": "on", "layers": "1000"}
BROILERS_1000 = {"type_layers": "", "layers": "", "flock_start_layers": "",
                 "type_broilers": "on", "broilers": "1000"}
MIXED_1000 = {**LAYERS_1000, "type_broilers": "on", "broilers": "1000"}
KIENYEJI_1000 = {"type_layers": "", "layers": "", "flock_start_layers": "",
                 "type_kienyeji": "on", "kienyeji": "1000", "flock_start_kienyeji": "day_old_chicks"}


@pytest.fixture(scope="module")
def fixtures(tmp_path_factory):
    out = {}
    day_old = {"layers": "day_old_chicks"}
    layers = {**BIG, **LAYERS_1000, "flock_start_layers": "day_old_chicks"}

    def make(name, rows, kinds, answers, **kw):
        directory = tmp_path_factory.mktemp(name)
        fx.tables(directory, rows, **kw)
        out[name] = _Fixture(directory, kinds, {**BIG, **answers}, **kw)

    make("dip", fx.dip_rows(), day_old, layers)
    make("two_dip", fx.dip_rows(fx.TWO_DIP_SETUP), day_old, layers)
    make("ready", fx.ready_rows(), {"layers": "ready_to_lay"},
         {**LAYERS_1000, "flock_start_layers": "ready_to_lay"})
    make("broiler", fx.broiler_rows_set(), {"broilers": "day_old_chicks"}, BROILERS_1000)
    make("setup", fx.setup_fixture_rows(), day_old, layers)
    make("no_payback", fx.no_payback_rows(), day_old, layers)
    make("late", fx.late_payback_rows(), day_old, layers)
    make("loss", fx.loss_rows(), {"broilers": "day_old_chicks"}, BROILERS_1000)
    make("mixed", fx.mixed_rows(), {"layers": "day_old_chicks", "broilers": "day_old_chicks"},
         {**MIXED_1000, "flock_start_layers": "day_old_chicks"})
    make("kienyeji", fx.kienyeji_rows(), {"kienyeji": "day_old_chicks"}, KIENYEJI_1000,
         borrowed=fx.KIENYEJI_BORROWED)
    return out


@pytest.fixture
def use(monkeypatch):
    def apply(fixture):
        monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(fixture.directory))
    return apply


def _expected_rows(mp, lang="en"):
    """The rows the count says step 1 shows, in the page's order."""
    rows = [("row_setup", "setup:total", None), ("row_running", "running:total", None)]
    kinds = list(mp.kinds)
    if len(kinds) > 1:
        rows += [("row_profit_type", f"profit:{k}", k) for k in kinds]
    rows += [("row_profit_total", "profit:total", "total"), ("row_first_year", "first_year", "first")]
    return rows


FIXTURE_NAMES = ["dip", "two_dip", "ready", "broiler", "setup", "no_payback", "late", "loss",
                 "mixed", "kienyeji"]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_the_three_case_rows_and_the_lines_equal_the_count(fixtures, use, lang, name):
    fixture = fixtures[name]
    use(fixture)
    mp = fixture.count()
    page = _submit(lang, **fixture.answers)
    rows = _rows(page)
    cases = ("bad", "typical", "good")
    for row_key, figure, which in _expected_rows(mp):
        if row_key == "row_profit_type":
            label = wording.text(row_key, lang).format(name=wording.text("type_" + which, lang))
        else:
            label = wording.text(row_key, lang)
        shown = mp.display(figure)
        got = rows[label]
        assert len(got) == 3, (name, label)
        for (case_name, value, beside), case in zip(got, cases):
            assert case_name == wording.text("case_" + case, lang)
            assert value == _kes(shown[case]), (name, label, case)
            if which in (None,):
                assert beside == ""
            elif which == "first":
                assert beside == (mp.first_year_lines[case] or ""), (name, case)
            elif which == "total":
                assert beside == (mp.profit_lines["total"][case] or ""), (name, case)
            else:
                assert beside == (mp.profit_lines[which][case] or ""), (name, which, case)
    text = _plain(page)
    # the payback line and the line beside it, the restock lines, the labels
    assert mp.payback_line["text"] in text, name
    if mp.payback_line["setup_loss"]:
        assert mp.payback_line["setup_loss"] in text
    for restock in mp.restocks:
        assert restock["text"] in text, (name, restock["text"])
        for note in restock["notes"]:
            assert note in text
    for key, label in mp.labels.items():
        if key == "total_start_month" or (key == "total" and len(mp.kinds) == 1):
            continue   # one type: its own label stands for the whole plan
        assert label in text, (name, key)
    if "kienyeji" in mp.kinds:
        assert lines.BORROWED in text
    else:
        assert lines.BORROWED not in text and "borrowed from layers" not in text


def test_the_requirements_pinned_lines_are_on_the_page(fixtures, use):
    """The dip, ready-to-lay gap, two-dip and broiler setup-dipped lines
    word for word (v026 "The first-year figure and when the setup money
    comes back"), and the line beside each case."""
    use(fixtures["dip"])
    text = _plain(_submit("en", **fixtures["dip"].answers))
    assert ("Your setup money is back to stay in about 25 to 32 months. In a good case, it may come "
            "back around month 18 but drop below again while you raise new birds.") in text
    assert text.count(lines.NOT_YET_BACK) == 3 and lines.SETUP_LOSS not in text
    use(fixtures["ready"])
    text = _plain(_submit("en", **fixtures["ready"].answers))
    assert ("Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a "
            "bad case. In a bad case, it may come back around month 30 but drop below again while "
            "you raise new birds.") in text
    assert lines.SETUP_LOSS in text
    use(fixtures["two_dip"])
    text = _plain(_submit("en", **fixtures["two_dip"].answers))
    assert ("Your setup money is back to stay in about 24 to 32 months. It may come back around "
            "month 17 but drop below again while you raise new birds.") in text
    assert lines.SETUP_LOSS not in text and text.count(lines.NOT_YET_BACK) == 3
    use(fixtures["broiler"])
    text = _plain(_submit("en", **fixtures["broiler"].answers))
    assert lines.DIPPED in text and "Your setup money is back to stay in about 14 months." in text


def test_the_loss_the_setup_and_the_no_payback_fixtures_show_their_lines_beside_the_right_cases(
        fixtures, use):
    use(fixtures["loss"])
    rows = _rows(_submit("en", **fixtures["loss"].answers))
    profit = rows["Profit per month once the birds produce (KES)"]
    assert [bool(beside) for _, _, beside in profit] == [True, False, False]
    assert profit[0][2] == lines.LOSS
    use(fixtures["setup"])
    page = _submit("en", **fixtures["setup"].answers)
    rows = _rows(page)
    assert all(beside == lines.NOT_YET_BACK for _, _, beside in rows["First-year figure after the setup cost (KES)"])
    assert all(beside == "" for _, _, beside in rows["Profit per month once the birds produce (KES)"])
    assert lines.LOSS not in _plain(page)
    use(fixtures["no_payback"])
    rows = _rows(_submit("en", **fixtures["no_payback"].answers))
    first = [beside for _, _, beside in rows["First-year figure after the setup cost (KES)"]]
    assert first == [lines.SETUP_LOSS, lines.NOT_YET_BACK, lines.NOT_YET_BACK]
    use(fixtures["late"])
    page = _submit("en", **fixtures["late"].answers)
    assert "or not within 3 years in a bad case" in _plain(page) and lines.SETUP_LOSS in _plain(page)
    use(fixtures["mixed"])
    page = _submit("en", **fixtures["mixed"].answers)
    rows = _rows(page)
    broilers = rows["Profit per month, Broilers (KES)"]
    assert broilers[0][2] == lines.LOSS
    total = rows["Profit per month once the birds produce (KES)"]
    assert all(beside == "" for _, _, beside in total)
    assert fixtures["mixed"].count().labels["total"] in _plain(page)


def test_the_kienyeji_plan_shows_the_borrowed_from_layers_line(fixtures, use):
    use(fixtures["kienyeji"])
    mp = fixtures["kienyeji"].count()
    text = _plain(_submit("en", **fixtures["kienyeji"].answers))
    assert lines.BORROWED in text and mp.labels["kienyeji"] in text


# ------------------------------------- the profit labels name the first sales

@pytest.mark.parametrize("lang", LANGS)
def test_the_labels_name_the_month_the_first_sales_fall_in(lang):
    """komy's ruling of 2026-12-12: layers month 5, kienyeji month 6,
    broilers week 6; the page uses the count's labels as they are."""
    for changes, expected in (
            ({"flock_start_layers": "day_old_chicks"}, "per month from about month 5, when the hens start laying"),
            ({**KIENYEJI_1000}, "per month from about month 6, when the hens start laying"),
            ({**BROILERS_1000}, "per month from about week 6, the first sale")):
        page = _submit(lang, **BIG, **changes)
        assert expected in _plain(page), changes


def test_a_mix_total_label_names_the_month_from_which_every_type_sells():
    page = _submit("en", **BIG, **MIXED_1000, flock_start_layers="day_old_chicks")
    assert "Whole plan, per month from about month 5, when the layers start laying" in _plain(page)


# -------------------------------------- the space check and the budget check

def _oracle(unit, length, width, birds, budget, money=None, **start):
    answers = dict(water_source="borehole", power="solar", warmth="warm", ground="flat_dry",
                   experience="first_time", flock_start="ready_to_lay")
    answers.update(start)
    return mf.plan(unit, length, width, birds, budget, money=money, **answers)


@pytest.mark.parametrize("lang", LANGS)
def test_the_space_check_holds_fits_cut_and_none(lang):
    t = lambda key, **s: wording.text(key, lang).format(**s)  # noqa: E731
    # fits
    page = _plain(_submit(lang, length="40", width="20", budget="2000000"))
    assert t("space_fits", asked=300) in page and "plan_cut" not in page
    # land holds only part of the birds (money does not limit)
    result = _oracle("metres", 20, 10, {"layers": 300}, 2000000)
    assert result["case"] == 2 and result["land_about_more"]["kind"] == "side"
    page = _plain(_submit(lang, length="20", width="10", budget="2000000"))
    more = result["land_about_more"]
    assert t("space_short", asked=300) in page
    assert t("space_more_" + more["side"], asked=300, amount=more["amount"], unit="m",
             area=more["area"], area_unit="m²") in page
    assert t("plan_cut", birds=result["birds"]["layers"], asked=300) in page
    assert t("space_type_line", name=wording.text("type_layers", lang),
             birds=result["birds"]["layers"], asked=300) in page
    # nothing holds: the plan is for the birds asked
    result = _oracle("metres", 12, 8, {"layers": 300}, 2000000)
    assert result["case"] == 3 and result["land_about_more"] is not None
    page = _plain(_submit(lang, length="12", width="8", budget="2000000"))
    assert t("plan_all", asked=300) in page and t("space_short", asked=300) in page


def test_the_space_check_in_feet_and_about_more_as_an_area():
    result = _oracle("feet", 50, 26, {"layers": 400}, 50000000)
    assert result["land_about_more"]["kind"] == "area"
    page = _plain(_submit("en", unit="feet", length="50", width="26", layers="400", budget="50000000"))
    assert (f"your land would need about {result['land_about_more']['area']} ft² more") in page


@pytest.fixture(scope="module")
def linear(tmp_path_factory):
    directory = tmp_path_factory.mktemp("linear")
    fx.tables(directory, fx.linear_rows())
    return directory


LINEAR_ANSWERS = {"length": "60", "width": "40", "layers": "200"}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("budget,fits,more_en,birds", [
    ("15000", False, "about KES 5,000 to 9,000 more", 125),
    ("22000", False, "up to about KES 2,000 more", 183),     # between the ends: not enough
    ("24000", True, None, 200),                              # the high end: enough
    ("1000", False, "about KES 19,000 to 23,000 more", 200),  # not even 20 birds: case 3
])
def test_the_budget_check_judges_at_the_high_end_and_names_about_x_more_as_one_range(
        monkeypatch, linear, lang, budget, fits, more_en, birds):
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(linear))
    page = _plain(_submit(lang, budget=budget, flock_start_layers="ready_to_lay", **LINEAR_ANSWERS))
    t = lambda key, **s: wording.text(key, lang).format(**s)  # noqa: E731
    shown_budget = f"{int(budget):,}"
    if fits:
        assert t("budget_fits", budget=shown_budget) in page
        assert "does not cover" not in page and "haitoshi pesa" not in page
    else:
        key = "money_more_up_to" if more_en.startswith("up to") else "money_more_range"
        nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", more_en)]
        more = t(key, high=f"{nums[-1]:,}") if key == "money_more_up_to" else t(
            key, low=f"{nums[0]:,}", high=f"{nums[1]:,}")
        assert t("budget_short", budget=shown_budget, asked=200, more=more) in page
        if lang == "en":
            assert more == more_en
    cut = _oracle("metres", 60, 40, {"layers": 200}, int(budget), money=mt.MoneyTables(linear))
    assert cut["birds"] == {"layers": birds}
    assert cut["money"]["fits_asked"] is fits
    if birds != 200:
        assert t("plan_cut", birds=birds, asked=200) in page
    if not fits and birds == 200:
        assert t("plan_all", asked=200) in page


def test_money_about_more_english_words_equal_the_counts_line(monkeypatch, linear):
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(linear))
    from apps.planner import views

    for budget in (1000, 15000, 22000, 23999, 20400):
        outputs = step1.build(_answers(budget=str(budget), flock_start_layers="ready_to_lay",
                                       **LINEAR_ANSWERS))
        if outputs["money_more"] is None:
            continue
        assert views._money_more_text(outputs, "en") == outputs["money_more"]["text"], budget


def test_both_limits_the_land_and_the_money_are_named(monkeypatch, linear):
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(linear))
    page = _plain(_submit("en", length="15", width="8", budget="22000", layers="200",
                          flock_start_layers="ready_to_lay"))
    assert "about 2 m longer" in page and "up to about KES 2,000 more" in page


# ----------------------------------------- Claude's sections, no drawing, no Confirm

@pytest.mark.parametrize("lang", LANGS)
def test_step_1_has_the_explaining_sections_the_warnings_and_the_link_and_nothing_more(lang):
    page = _submit(lang)
    text = _plain(page)
    assert wording.text("plan_title", lang) in text
    # the stand-in answered in slots only; the planner filled them
    assert standin.count() == 1
    request = standin.requests()[0]
    assert set(request["rules"]) == {"land_length", "land_width", "asked_total", "birds_total", "budget"}
    assert wording.text("standin_space", lang).format(birds=300) in text
    assert wording.text("standin_money", lang).format(budget="2000000") in text
    year, number = step1.oldest_month().split("-")
    for fixed in (wording.text("warning", lang), wording.money_warning(lang, f"{year}-{number}"),
                  wording.text("estimate_line", lang), wording.text("structure_note", lang),
                  wording.text("plan_link_line", lang)):
        assert fixed in text, fixed
    # no drawing, no picture; the one Confirm button (TASK-027, allowed change (iv)): a POST
    # form with the token in its body to the fixed address of the page's language
    lowered = page.lower()
    for marker in ("<svg", "<img", "<canvas", "<script"):
        assert marker not in lowered, marker
    # TASK-030 (allowed change (iv), the rights section): the delete form and its button now stand
    # beside the Confirm form, so the forms are counted by their action addresses
    assert lowered.count("<form") == 2 and lowered.count("<button") == 2
    assert page.count(f'action="/planner/{lang}/confirm/"') == 1
    assert page.count(f'action="/planner/{lang}/delete/"') == 1
    assert f'action="/planner/{lang}/confirm/"' in page and 'method="post"' in lowered
    assert re.search(r'<input type="hidden" name="form_token" value="[0-9a-f]{64}">', page)
    assert wording.text("step2.confirm_button", lang) in _plain(page)
    assert re.search(r'href="/planner/%s/p/[0-9a-f]{64}/"' % lang, page)


def test_open_my_plan_shows_the_same_step_1():
    token = _token()
    page = Client().post("/planner/en/submit/", {**BASE, "form_token": token}).content.decode()
    opened = Client().post("/planner/en/open/", {"form_token": token}).content.decode()
    assert opened == page
    helped = Client().post("/planner/en/help/", {"form_token": token}).content.decode()
    assert wording.text("help_note", "en") in helped
    assert helped.replace(f'<p class="note">{wording.text("help_note", "en")}</p>', "") == page


def test_a_swahili_page_marks_the_count_s_english_lines_as_english():
    page = _submit("sw", **BIG, **BROILERS_1000)
    assert 'lang="en"' in page
    mp = mc.count(mc.inputs_from_engine(_oracle(
        "metres", 5000, 5000, {"broilers": 1000}, 50000000)), mt.MoneyTables(), TODAY)
    assert mp.payback_line["text"] in _plain(page)
    assert wording.text("step1_space_heading", "sw") in _plain(page)


# ------------------------------------------------- the flock start per type

def test_each_type_has_its_own_flock_start_and_equals_the_engine_alone():
    base = dict(water_source="borehole", power="solar", warmth="warm", ground="flat_dry",
                experience="first_time")
    answers = _answers(**BIG, type_kienyeji="on", kienyeji="100", layers="100",
                       flock_start_layers="ready_to_lay", flock_start_kienyeji="young_birds")
    result = step1.plan(answers)
    layers = fit_engine.plan("metres", 5000, 5000, {"layers": 100}, flock_start="ready_to_lay", **base)
    kienyeji = fit_engine.plan("metres", 5000, 5000, {"kienyeji": 100}, flock_start="young_birds", **base)
    assert result["types"]["layers"] == layers["types"]["layers"]
    assert result["types"]["kienyeji"] == kienyeji["types"]["kienyeji"]
    assert result["types"]["layers"]["flock_start"] == "ready_to_lay"
    assert result["types"]["kienyeji"]["flock_start"] == "young_birds"


@pytest.mark.parametrize("start", ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"])
@pytest.mark.parametrize("land", [("5000", "5000"), ("20", "10")])
def test_with_the_same_start_for_both_types_the_result_is_money_fits_own(start, land):
    """The per-type wiring changes nothing when both types start the same
    way: the whole result equals TASK-018's money_fit.plan, and so the
    engine's cut, about-more and money count."""
    answers = _answers(length=land[0], width=land[1], type_kienyeji="on", kienyeji="150",
                       layers="150", flock_start_layers=start, flock_start_kienyeji=start,
                       budget="3000000")
    ours = step1.plan(answers, today=TODAY)
    theirs = mf.plan("metres", land[0], land[1], {"layers": 150, "kienyeji": 150}, 3000000,
                     water_source="borehole", power="solar", flock_start=start, warmth="warm",
                     ground="flat_dry", experience="first_time", today=TODAY)
    for key in ("case", "birds", "asked", "share", "types", "layout"):
        assert ours[key] == theirs[key], key
    assert ours["land_about_more"] == theirs["land_about_more"]
    assert ours["money"]["needed_asked"] == theirs["money"]["needed_asked"]
    assert ours["money"]["fits_asked"] == theirs["money"]["fits_asked"]
    assert ours["money"]["plan"].payback_line == theirs["money"]["plan"].payback_line
    assert ours["money"]["plan"].labels == theirs["money"]["plan"].labels


@pytest.mark.parametrize("land,budget", [
    ((20, 15), "50000000"),       # the land cuts the birds
    ((5000, 5000), "250000"),     # the money cuts the birds
    ((20, 15), "400000"),         # both limit
])
def test_a_mixed_plan_with_different_starts_and_a_cut_equals_the_engine_per_type(land, budget):
    """Layers ready to lay and kienyeji as young birds, asked 400 and 300:
    the cut keeps one share for both types; each type's houses equal the
    engine's own for that type alone and that start; the placed birds fit
    the land; the next larger share does not fit the land and the money."""
    base = dict(water_source="borehole", power="solar", warmth="warm", ground="flat_dry",
                experience="first_time")
    answers = _answers(length=str(land[0]), width=str(land[1]), budget=budget, layers="400",
                       type_kienyeji="on", kienyeji="300", flock_start_layers="ready_to_lay",
                       flock_start_kienyeji="young_birds")
    result = step1.plan(answers, today=TODAY)
    assert result["case"] == 2, result["case"]
    placed = result["birds"]
    assert set(placed) == {"layers", "kienyeji"}
    for kind, start in (("layers", "ready_to_lay"), ("kienyeji", "young_birds")):
        alone = fit_engine.plan("metres", 5000, 5000, {kind: placed[kind]}, flock_start=start, **base)
        assert result["types"][kind] == alone["types"][kind], kind
    longer, shorter = max(land), min(land)
    foot = (Fraction(str(result["layout"]["footprint_longer_m"])),
            Fraction(str(result["layout"]["footprint_shorter_m"])))
    assert foot[0] <= longer and foot[1] <= shorter
    share = Fraction(*[int(x) for x in result["share"].split("/")])
    asked = {"layers": 400, "kienyeji": 300}
    bigger = sorted({Fraction(k, n) for n in asked.values() for k in range(1, n + 1)
                     if Fraction(k, n) > share})
    # the next larger share does not fit land and money together
    nxt = {k: int(bigger[0] * n) for k, n in asked.items()}
    starts = answers["flock_start"]
    tables = TableSet()
    laid = step1.layout(tables, nxt, {**base}, starts)
    money_ok = mf.money_fits(mf.needs(mc.inputs_from_engine(laid), mt.MoneyTables())[0],
                             Fraction(budget))
    land_ok = laid["_fp"][0] <= longer and laid["_fp"][1] <= shorter
    assert not (land_ok and money_ok)


def test_experience_changes_no_number_on_step_1():
    pages = []
    for experience in ("first_time", "few_home_chickens", "kept_layers"):
        pages.append(re.sub(r"[0-9a-f]{64}", "T", _plain(_submit("en", experience=experience))))
    assert pages[0] == pages[1] == pages[2]


def test_step_1_names_no_siting_distance_and_no_medicine():
    text = _plain(_submit("en")).lower()
    for word in ("metres from", "vaccine", "medicine", "dose"):
        assert word not in text, word


# -------------------------------------------------- a gap is not the farmer's

def test_a_gap_in_the_money_tables_is_the_neutral_message_with_no_plan_and_no_request(monkeypatch):
    from apps.planner import views

    def broken():
        raise KeyError(("egg_price", "layers", "-"))

    token = _token()
    monkeypatch.setattr(step1, "MoneyTables", broken)
    page = Client().post("/planner/en/submit/", {**BASE, "form_token": token}).content.decode()
    assert wording.text("message_not_planned", "en") in _plain(page)
    with policy.system_scope("planner test: counting plan rows"):
        assert Plan.objects.count() == 0
    assert standin.count() == 0
    assert views  # the module under test is imported


# ------------------------------------------------ the page-number audit (F4)

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _walk_numbers(value, out):
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, dict):
        for item in value.values():
            _walk_numbers(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _walk_numbers(item, out)
    elif isinstance(value, int):
        out.add(abs(Fraction(value)))
    elif isinstance(value, str) and re.fullmatch(r"-?\d+(\.\d+)?", value):
        out.add(abs(Fraction(value)))


AUDIT_CASES = {
    "fits": {},
    "land cut": {"length": "20", "width": "10"},
    "money cut": {"budget": "250000"},
    "mix": {"type_broilers": "on", "broilers": "300", "type_kienyeji": "on", "kienyeji": "100",
            "flock_start_kienyeji": "young_birds"},
    "feet": {"unit": "feet", "length": "130", "width": "65", "layers": "250"},
    "nothing holds": {"length": "12", "width": "8"},
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", sorted(AUDIT_CASES))
def test_every_number_on_step_1_is_an_output_a_step_number_or_the_farmers_own_answer(lang, name):
    """BR-010, RISK-016: the page's own numbers are the engine's and the
    count's outputs (the fit, the cut, the rows, the months, "about X
    more"), the month the figures were last checked, or what the farmer
    typed. The count's own sentences are compared with the count elsewhere
    and are taken out here, so what is left is the planner's own layout."""
    changes = AUDIT_CASES[name]
    values = {**BASE, **changes}
    values = {k: v for k, v in values.items() if v != ""}
    page = _submit(lang, **changes)
    token_free = re.sub(r"[0-9a-f]{64}", "", page)
    # TASK-030 (allowed change (iv), the rights section): "What we keep" carries the keeping
    # periods (30, 31 days, 2 years) and the due date, which are not step 1's outputs; the
    # section is taken out here and its figures are checked in tests/test_planner_task030.py
    token_free = re.sub(r'<section class="keep">.*?</section>', " ", token_free, flags=re.S)
    text = _plain(token_free)
    # the count's own English sentences (TASK-018), taken out
    answers = _answers(**changes)
    outputs = step1.build(answers, today=TODAY)
    own = [outputs["payback"]["text"], outputs["payback"]["setup_loss"] or "", outputs["borrowed"] or ""]
    for row in outputs["rows"]:
        own += [row.get("label") or ""] + list((row.get("lines") or {}).values())
    for item in outputs["restocks"]:
        own += [item["text"]] + list(item["notes"])
    for sentence in filter(None, own):
        text = text.replace(sentence, " ")
    text = re.sub(r"testserver/planner/\w+/p//", " ", text)
    allowed = set()
    _walk_numbers({k: v for k, v in outputs.items() if k != "tables_used"}, allowed)
    _walk_numbers(values, allowed)
    year, month = outputs["oldest_month"].split("-")
    allowed |= {Fraction(int(year))}
    for found in _NUMBER.findall(text):
        number = Fraction(found.replace(",", ""))
        assert number in allowed, (lang, name, found)


@pytest.mark.parametrize("lang", LANGS)
def test_the_whole_page_text_equals_the_evidence_layout(lang):
    """Every line of the evidence's full page rendering (the stand-in's
    sections, the link line and address, the language link included) is on
    the real page."""
    from tests import planner_step1_evidence as ev

    token = _token(lang)
    page = Client().post(f"/planner/{lang}/submit/", {**BASE, "form_token": token}).content.decode()
    text = _plain(page).replace(token, ev.FAKE_TOKEN)
    outputs = step1.build(_answers(), today=TODAY)
    rendered = ev.render(outputs, lang)
    for line in rendered.splitlines():
        line = re.sub(r"\s+", " ", re.sub(r"^\s*(- )?", "", line)).strip()
        if line.startswith("(") and line.endswith(")"):
            line = line[1:-1]   # a label, shown in brackets in the evidence only
        if line:
            assert line in text, line
