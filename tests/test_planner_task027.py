"""TASK-027 (T-048, I-002 SLICE-010): a farmer presses Confirm and gets
step 2's mini business plan.

AC1 (VER-005): every money item of step 2 equals the one count (read here
from the engine and the count called directly), the lines beside the cases,
the materials quantities equal the rules worked from the plan's stored
house-parts values, and a "no source" part gives the no-figure line.
AC2 (VER-005): the Confirm lifecycle, busy cases and the stand-in.
AC3 (VER-018): the monthly step 2 count on a moved clock.
AC4 (VER-031): far-too-small plans on step 2.
AC5 (VER-032): months, the old-range flag and the no-figure line.
The wording rules of the new entries and the step 2 text checks are at the
end. Made-up data only (CON-004); no network, no key.
"""
import html
import json
import re
import threading
from fractions import Fraction
from math import ceil

import pytest
from django.db import connections
from django.test import Client

from apps.core import clock, policy
from apps.planner import check, client, jobs, limits, materials, plans, standin, step1, step2
from apps.planner import money_lines as lines
from apps.planner import money_tables as mt
from apps.planner import validate, views, wording
from apps.planner.fit_tables import NO_SOURCE, TableSet
from apps.planner.models import OutcomeCount, Plan, Step2Count
from tests import planner_house_parts_fixtures as hp
from tests import planner_money_fixtures as fx
from tests.planner_plan_fixtures import BASE
from tests.planner_step1_evidence import (BIG, BROILERS, KIENYEJI, LAYERS, MIXED, _tables,
                                          _tables20)
from tests.test_planner_concurrency import Holders
from tests.test_planner_step1_lines import (BASE as _BASE_FOR_ORACLE, CHECKED, FLAG, MONTH_NAMES,
                                           NO_FIGURE, SHORTAGES, TYPES, _expected_top, _oracle)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
CASE_NAMES = {"en": ("Bad case", "Typical case", "Good case"),
              "sw": ("Hali mbaya", "Hali ya kawaida", "Hali nzuri")}


def _to_head(django_db_blocker):
    from django.core.management import call_command
    with django_db_blocker.unblock():
        for alias in ("default", "planner"):
            call_command("migrate", database=alias, verbosity=0, interactive=False)


@pytest.fixture(scope="module", autouse=True)
def at_head(django_db_setup, django_db_blocker, request):
    """The kept upgrade test of TASK-023 walks both databases to its own
    final migration (0009) and leaves them there. Bring both databases to
    the head before this module runs, and again when it ends, so no test
    that runs later (or alone, or in another order) meets a database left
    behind the head."""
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


def _values(changes=None):
    return {k: v for k, v in {**BASE, **(changes or {})}.items() if v != ""}


def _submit(lang="en", changes=None, token=None):
    token = token or _token(lang)
    response = Client().post(f"/planner/{lang}/submit/", {**_values(changes), "form_token": token})
    assert response.status_code == 200
    return token, response.content.decode()


def _confirm(lang, token):
    response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def _open(lang, token):
    response = Client().post(f"/planner/{lang}/open/", {"form_token": token})
    assert response.status_code == 200
    return response.content.decode()


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _body(page):
    return _plain(page[page.index("<body>"):])


def _row(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.get(token_hash=plans.token_hash(token))


def _exists(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.filter(token_hash=plans.token_hash(token)).exists()


def _busy(page, lang="en"):
    return wording.text("message_busy", lang) in _plain(page)


def _kes(n):
    return f"-KES {-n:,}" if n < 0 else f"KES {n:,}"


def _answers(values):
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return answers


def _count(values, today=None):
    """TASK-017's engine and TASK-018's count called directly."""
    result = step1.plan(_answers(_values(values)), today=today or clock.today_eat())
    return result, result["money"]["plan"]


def _block_list(page):
    """[(heading, text)] of every h2, h3 and h4 block of the page body, in order."""
    body = page[page.index("<body>"):]
    parts = re.split(r"(<h[234]>.*?</h[234]>)", body, flags=re.S)
    return [(_plain(head), _plain(re.split(r"<h[234]>", rest)[0]))
            for head, rest in zip(parts[1::2], parts[2::2])]


def _blocks(page):
    """{heading: text}; a heading used twice (a mix) keeps its last block."""
    return dict(_block_list(page))


def _flat(page):
    return " ".join(f"{head} {text}" for head, text in _block_list(page))


def _tables_for(kind, tmp_path_factory, cache={}):  # noqa: B006 - a module cache on purpose
    if kind is None:
        return None
    if kind not in cache:
        cache[kind] = _tables(kind, tmp_path_factory.mktemp("tables"))
    return cache[kind]


@pytest.fixture
def use_money(monkeypatch):
    def apply(directory):
        if directory is not None:
            monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(directory))
    return apply


# ============================================================ AC1 (VER-005)

FIXTURES = [
    ("dip", LAYERS),
    ("ready", {**BIG, "layers": "1000", "flock_start_layers": "ready_to_lay"}),
    ("setup", LAYERS),
    ("no_payback", LAYERS),
    ("late", LAYERS),
    ("loss", BROILERS),
    ("mixed", MIXED),
    ("kienyeji", KIENYEJI),
]


def _expected_text(label, values):
    names = CASE_NAMES["en"]
    return label + " " + " ".join(f"{n}: {_kes(values[c])}" for n, c in zip(names, step1.CASES))


def _first_birds(mp, money):
    """The first birds from the tables alone: birds times the price of the
    flock start, in each case, to the nearest KES 100."""
    out = {}
    for case in step1.CASES:
        total = Fraction(0)
        for kind, tin in mp.input.types.items():
            start = mp_start(kind, tin)
            item = {"day_old_chicks": "chick_price", "young_birds": "young_bird_price",
                    "ready_to_lay": "ready_bird_price"}[start]
            total += tin.birds * Fraction(money.raw(item, kind, "-", case))
        out[case] = lines.half_up_100(total)
    return out


def mp_start(kind, tin):
    return "day_old_chicks" if kind == "broilers" or tin.flock_start == "not_sure" else tin.flock_start


@pytest.mark.parametrize("name,changes", FIXTURES, ids=[f[0] for f in FIXTURES])
def test_ac1_every_money_item_equals_the_count_with_its_lines(name, changes, use_money, tmp_path_factory):
    directory = _tables_for(name, tmp_path_factory)
    use_money(directory)
    money = mt.MoneyTables(directory)
    token, step_one = _submit("en", changes)
    page = _confirm("en", token)
    text = _plain(page)
    row = _row(token)
    assert row.state == Plan.STATE_STEP2 and "Your full plan" in text
    result, mp = _count(changes)
    flat = _flat(page)

    def shown(label, name):
        figure = mp.display(name)
        assert figure is not None, name
        assert _expected_text(label, figure) in flat, (label, name)

    names = {"houses": "Houses", "places": "Other places", "equipment": "Equipment"}
    for item, label in names.items():
        shown(label, f"setup:{item}")
    assert _expected_text("Setup cost (KES)", mp.display("setup:total")) in flat
    # the first birds: from the tables alone, outside the setup total
    assert _expected_text("First birds", _first_birds(mp, money)) in flat
    assert wording.text("step2.first_birds_note", "en") in text
    # running items of every type, the shared item and the total
    item_labels = {"feed": "Feed", "labour": "Labour", "health": "Vaccination (plan with your vet)",
                   "water_power": "Water and power", "chicks": "New chicks (average per month)"}
    for kind in mp.kinds:
        for item, label in item_labels.items():
            assert _expected_text(label, mp.display(f"running:{kind}:{item}")) in flat, (kind, item)
        if len(mp.kinds) > 1:
            total_label = f"Running cost per month, {kind.capitalize()} (KES)"
            assert _expected_text(total_label, mp.display(f"running:{kind}:total")) in flat
    if "running:shared" in mp.figures:
        assert _expected_text("Costs shared by the whole plan", mp.display("running:shared")) in flat
    assert _expected_text("Running cost per month (KES)", mp.display("running:total")) in flat
    # no vaccination product, dose or schedule
    assert "Vaccination (plan with your vet)" in text
    # income per month, per type for a mix, and the whole plan
    if len(mp.kinds) > 1:
        for kind in mp.kinds:
            assert _expected_text(f"Income per month, {kind.capitalize()} (KES)",
                                  mp.display(f"income:{kind}")) in flat
    assert _expected_text("Income per month (KES)", mp.display("income:total")) in flat
    # profit per month, the first-year figure and the lines beside the cases
    keys = list(mp.kinds) + ["total"] if len(mp.kinds) > 1 else ["total"]
    for key in keys:
        for case in step1.CASES:
            line = mp.profit_lines[key][case]
            if line:
                assert line in text, (key, case)
        fig = mp.display(f"profit:{key}")
        for case in step1.CASES:
            assert _kes(fig[case]) in text
    for case in step1.CASES:
        assert _kes(mp.display("first_year")[case]) in text
        line = mp.first_year_lines[case]
        if line:
            assert line in text, case
    # once for the whole plan: one first-year heading line, one payback line
    assert text.count(mp.payback_line["text"]) == 1
    if mp.payback_line["setup_loss"]:
        assert mp.payback_line["setup_loss"] in text
    for item in mp.restocks:
        assert item["text"] in text
        assert all(note in text for note in item["notes"])
    if "kienyeji" in mp.kinds:
        assert mp.borrowed_line in text
    # each two-ended line is one range whose ends are its good and bad case
    for item in mp.restocks:
        assert item["text"] == lines.restock_text(item["month"], item["good"], item["bad"])
    # the feed price carries its bag size
    for feed in mp.feed_prices:
        assert f"{feed['label']} ({feed['phase']})" in text
    # step 2 carries step 1's outputs as they were laid out (no step 2 figure fits into step 1)
    assert row.outputs["base"] == step1.build(_answers(_values(changes)), today=clock.today_eat())


@pytest.mark.parametrize("name", ["fr002_example", "broilers_only", "kienyeji_only",
                                  "layers_and_broilers", "three_types", "feet_answer"])
def test_ac1_the_committed_fixtures_give_step_2_for_each_type_and_a_mix(name):
    from tests.planner_plan_fixtures import AC1_FIXTURES
    values = next(c["values"] for c in AC1_FIXTURES if c["name"] == name)
    token, _ = _submit("en", {k: values.get(k, "") for k in set(BASE) | set(values)})
    page = _confirm("en", token)
    s2 = _row(token).outputs
    result, mp = _count({k: values.get(k, "") for k in set(BASE) | set(values)})
    text = _plain(page)
    flat = _flat(page)
    assert _expected_text("Setup cost (KES)", mp.display("setup:total")) in flat
    assert _expected_text("Running cost per month (KES)", mp.display("running:total")) in flat
    assert [g["type"] for g in s2["running"]] == list(mp.kinds)
    assert text.count(mp.payback_line["text"]) == 1 and "Your full plan" in text
    assert s2["tables_used"] and all({"table", "version", "fingerprint"} <= set(t) for t in s2["tables_used"])


def test_ac1_no_step_2_for_an_unconfirmed_plan():
    token, step_one = _submit("en")
    row = _row(token)
    assert row.state == Plan.STATE_PRELIMINARY and "base" not in row.outputs
    assert "materials" not in row.outputs and "[money_meaning]" not in row.result
    opened = _open("en", token)
    assert "Your full plan" not in _plain(opened) and "Materials list" not in _plain(opened)
    assert opened == step_one
    # an address that is not a confirm gives no step 2 either
    for path in ("/planner/en/p/%s/" % token,):
        assert "Materials list" not in Client().get(path).content.decode()


# ----------------------------------------------------- the materials list

def _ceil(x):
    return int(ceil(x))


def _worked(design_type, amounts):
    """The materials of one type worked here from the plan's stored design
    values (the rules of the module's docstring, written out again)."""
    parts = design_type["house_parts"]
    num = lambda k: None if parts[k] == NO_SOURCE else Fraction(parts[k])  # noqa: E731
    eave, ridge, dwarf = num("eave_height_m"), num("ridge_height_m"), num("dwarfwall_height_m")
    door_w, door_h = num("door_width_m"), num("door_height_m")
    out = dict.fromkeys(materials.ITEMS, 0)
    for house in design_type["houses"]:
        length, width = Fraction(house["length_m"]), Fraction(house["width_m"])
        around = 2 * (length + width)
        each = {
            "ridge_caps": _ceil(length / amounts["ridge_cap_length_m"]),
            "roof_sheets": None if None in (eave, ridge) else _ceil(
                length * (width + 2 * (ridge - eave)) / amounts["sheet_cover_m2"]),
            "wire_mesh": None if None in (eave, dwarf, door_w, door_h) else _ceil(
                around * (eave - dwarf) - door_w * (door_h - dwarf)),
            "dwarf_blocks": None if None in (dwarf, door_w) else _ceil(
                (around - door_w) * dwarf / amounts["block_face_m2"]),
            "cement_bags": None if None in (dwarf, door_w) else _ceil(
                (around - door_w) * dwarf / amounts["cement_wall_m2_per_bag"]),
        }
        for item, value in each.items():
            out[item] = None if out[item] is None or value is None else out[item] + value
    return out


MAT_LABELS = {"roof_sheets": "Roof sheets", "ridge_caps": "Ridge caps",
              "wire_mesh": "Wire mesh (square metres)", "dwarf_blocks": "Dwarf-wall blocks",
              "cement_bags": "Cement bags"}


@pytest.mark.parametrize("changes", [
    {}, {"layers": "1200", "length": "100", "width": "60", "budget": "9000000"},
    {"type_broilers": "on", "broilers": "300", "length": "80", "width": "50", "budget": "9000000"},
])
def test_ac1_materials_equal_the_rules_worked_from_the_stored_house_parts_and_carry_the_label(changes):
    token, _ = _submit("en", changes)
    page = _confirm("en", token)
    text = _plain(page)
    design = _row(token).outputs["design"]
    amounts = materials.MaterialTables().amounts
    assert wording.text("step2.materials_label", "en") == "Approximate; confirm with your fundi."
    assert wording.text("step2.materials_label", "en") in text
    assert text.index(wording.text("step2.materials_heading", "en")) < text.index(
        wording.text("step2.materials_label", "en")) < text.index("Roof sheets")
    stored = {g["type"]: {i["key"]: i["quantity"] for i in g["items"]}
              for g in _row(token).outputs["materials"]}
    for kind, laid in design["types"].items():
        worked = _worked(laid, amounts)
        assert stored[kind] == worked, kind
        for item, quantity in worked.items():
            assert f"{MAT_LABELS[item]}: {quantity}" in text, (kind, item)
    # the seven stored part sizes are on the row, "no source" kept as it is
    for laid in design["types"].values():
        assert set(laid["house_parts"]) == {
            "eave_height_m", "ridge_height_m", "dwarfwall_height_m", "door_width_m",
            "door_height_m", "footbath_length_m", "footbath_width_m"}


NO_SOURCE_NEEDS = {
    "eave_height_m": {"roof_sheets", "wire_mesh"},
    "ridge_height_m": {"roof_sheets"},
    "dwarfwall_height_m": {"wire_mesh", "dwarf_blocks", "cement_bags"},
    "door_width_m": {"wire_mesh", "dwarf_blocks", "cement_bags"},
    "door_height_m": {"wire_mesh"},
    "footbath_length_m": set(),
}


@pytest.mark.parametrize("part", list(NO_SOURCE_NEEDS))
def test_ac1_a_no_source_house_part_gives_the_no_figure_line_and_no_number(part, tmp_path, monkeypatch):
    rows = hp.rows_of(**{f"layers|3|{part}": NO_SOURCE})
    directory = hp.version(tmp_path, rows)
    monkeypatch.setattr(step1, "TableSet", lambda: TableSet(directory))
    monkeypatch.setattr(views, "TableSet", lambda: TableSet(directory))
    token, _ = _submit("en", {})
    page = _confirm("en", token)
    text = _plain(page)
    stored = {i["key"]: i["quantity"] for i in _row(token).outputs["materials"][0]["items"]}
    design = _row(token).outputs["design"]["types"]["layers"]
    assert design["house_parts"][part] == NO_SOURCE
    for item in materials.ITEMS:
        if item in NO_SOURCE_NEEDS[part]:
            assert stored[item] is None, item
            assert f"{MAT_LABELS[item]}: {NO_FIGURE['en']}" in text, item
        else:
            assert isinstance(stored[item], int) and f"{MAT_LABELS[item]}: {stored[item]}" in text


FORBIDDEN = re.compile(r"post spacing|spacing|\bposts?\b|\bbeams?\b|foundation|roof strength|timber",
                       re.I)


def test_ac1_no_post_spacing_post_or_beam_size_foundation_depth_or_roof_strength_anywhere():
    """BR-003, ADR-024 (1a): not in the materials table, its sources, its
    loader's values and items, the step 2 wording, the stored outputs or the page."""
    for path in materials.TABLE_DIR.glob("*.csv"):
        assert not FORBIDDEN.search(path.read_text(encoding="utf-8")), path.name
    assert not FORBIDDEN.search(" ".join(materials.VALUES + materials.ITEMS))
    assert not [k for k in materials.NEEDS if FORBIDDEN.search(k)]
    for key, entry in wording.ENTRIES.items():
        if key.startswith("step2."):
            assert not FORBIDDEN.search(entry["en"] + " " + entry["sw"]), key
    for lang in LANGS:
        token, _ = _submit(lang, {"type_broilers": "on", "broilers": "300", "length": "80",
                                  "width": "50", "budget": "9000000"})
        page = _confirm(lang, token)
        row = _row(token)
        assert not FORBIDDEN.search(_plain(page)), lang
        assert not FORBIDDEN.search(json.dumps(row.outputs["materials"])), lang


@pytest.mark.parametrize("name", ["fr002_example", "layers_and_broilers", "three_types"])
@pytest.mark.parametrize("lang", LANGS)
def test_step_2_rows_are_chosen_by_identity_for_one_two_and_three_types(name, lang):
    from tests.planner_plan_fixtures import AC1_FIXTURES
    values = next(c["values"] for c in AC1_FIXTURES if c["name"] == name)
    changes = {k: values.get(k, "") for k in set(BASE) | set(values)}
    token, _ = _submit(lang, changes)
    _confirm(lang, token)
    s2 = _row(token).outputs
    result, mp = _count(changes)
    sections = views._step2_sections(lang, s2)
    t = lambda key: wording.text(key, lang)  # noqa: E731
    shown = lambda row: {c["name"]: c["value"] for c in row["cases"]}  # noqa: E731
    names = [wording.text("case_" + c, lang) for c in step1.CASES]

    def want(figure):
        return dict(zip(names, (_kes(mp.display(figure)[c]) for c in step1.CASES)))

    assert sections["setup"][-1]["label"] == t("row_setup")
    assert shown(sections["setup"][-1]) == want("setup:total")
    assert sections["running_total"]["label"] == t("row_running")
    assert shown(sections["running_total"]) == want("running:total")
    assert sections["first_year"]["label"] == t("row_first_year")
    assert shown(sections["first_year"]) == want("first_year")
    kinds = list(mp.kinds)
    expected = ([f"profit:{k}" for k in kinds] if len(kinds) > 1 else []) + ["profit:total"]
    assert len(sections["profit"]) == len(expected)
    for row, figure in zip(sections["profit"], expected):
        assert shown(row) == want(figure), figure
    labels = [r["label"] for r in sections["profit"]]
    assert labels[-1] == t("row_profit_total")
    if len(kinds) > 1:
        assert labels[:-1] == [t("row_profit_type").format(name=t("type_" + k)) for k in kinds]


def test_step_2_rows_by_identity_in_a_no_figure_case(tmp_path_factory, monkeypatch):
    directory = _tables20("no_egg_source", tmp_path_factory.mktemp("t20"))
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(directory))
    changes = {**BIG, "layers": "1000", "flock_start_layers": "day_old_chicks"}
    token, _ = _submit("en", changes)
    _confirm("en", token)
    result, mp = _count(changes)
    sections = views._step2_sections("en", _row(token).outputs)
    for row, figure in ((sections["first_year"], "first_year"),
                        (sections["running_total"], "running:total"),
                        (sections["profit"][-1], "profit:total"), (sections["setup"][-1], "setup:total")):
        assert row["no_figure"] is (mp.figures[figure].no_figure), figure
    assert sections["profit"][-1]["label"] == wording.text("row_profit_total", "en")
    assert any(r["no_figure"] for r in (sections["first_year"], sections["profit"][-1]))


# ============================================================ AC2 (VER-005)

def test_ac2_confirm_is_a_post_with_the_token_in_the_body_and_turns_the_plan_to_step_2():
    clock.set(clock.eat(2026, 12, 1, 9, 0))
    token, first = _submit("en")
    assert 'action="/planner/en/confirm/"' in first and 'name="form_token"' in first
    assert "<button" in first
    clock.set(clock.eat(2026, 12, 20, 9, 0))
    before = _row(token)
    page = _confirm("en", token)
    after = _row(token)
    assert after.state == Plan.STATE_STEP2 and after.last_visit == clock.now() > before.last_visit
    assert after.outputs["base"] == before.outputs and after.result != before.result  # step 2 replaces step 1's text
    assert "Your full plan" in _plain(page)
    # "Open my plan" now shows step 2, and the page is the same page
    assert _open("en", token) == page
    # a GET, or the token in the address, starts nothing
    assert "expired" in _plain(Client().get("/planner/en/confirm/").content.decode()).lower()
    other = _token()
    _submit("en", token=other)
    response = Client().post(f"/planner/en/confirm/?form_token={other}", {})
    assert _row(other).state == Plan.STATE_PRELIMINARY
    assert wording.text("expired_text", "en") in response.content.decode()


def test_ac2_open_for_help_on_step_2_writes_nothing():
    token, _ = _submit("en")
    _confirm("en", token)
    clock.set(clock.eat(2027, 1, 5, 9, 0))
    row = _row(token)
    helped = Client().post("/planner/en/help/", {"form_token": token}).content.decode()
    assert wording.text("help_note", "en") in helped
    assert _row(token).last_visit == row.last_visit


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_a_second_press_while_the_attempt_runs_gets_the_busy_message_and_starts_nothing():
    token, _ = _submit("en")
    standin.reset()
    standin.slow(1.5)
    results = {}

    def first():
        try:
            results["first"] = _confirm("en", token)
        finally:
            connections.close_all()

    thread = threading.Thread(target=first)
    thread.start()
    for _ in range(100):
        if standin.count() == 1:
            break
        threading.Event().wait(0.05)
    assert standin.count() == 1
    second = _confirm("en", token)
    assert _busy(second)
    assert _row(token).state == Plan.STATE_CONFIRMING
    thread.join(timeout=30)
    assert standin.count() == 1  # the second press asked for nothing
    assert "Your full plan" in _plain(results["first"])
    assert _row(token).state == Plan.STATE_STEP2
    assert limits.totals()["requested"] == 2 and limits.in_use() == 0  # the submit and one Confirm
    assert Step2Count.objects.get().count == 1


def test_ac2_an_attempt_stopped_for_5_minutes_is_cleared_and_a_later_press_starts_again():
    clock.set(clock.eat(2026, 12, 1, 9, 0))
    token, _ = _submit("en")
    row = _row(token)
    assert plans.begin_confirm(row) is not None   # an attempt that never ends
    assert _busy(_confirm("en", token))
    clock.set(clock.eat(2026, 12, 1, 9, 4))
    assert _busy(_confirm("en", token)) and _row(token).state == Plan.STATE_CONFIRMING
    clock.set(clock.eat(2026, 12, 1, 9, 6))
    before = limits.totals()["not_made"]
    assert _busy(_confirm("en", token))          # the press that clears it starts nothing
    assert _row(token).state == Plan.STATE_PRELIMINARY and _exists(token)
    assert limits.totals()["not_made"] == before + 1
    assert "Your full plan" in _plain(_confirm("en", token))
    assert _row(token).state == Plan.STATE_STEP2


def test_ac2_the_hourly_sweep_puts_a_stuck_confirm_back_to_step_1_and_never_deletes_it():
    clock.set(clock.eat(2026, 12, 1, 9, 0))
    token, _ = _submit("en")
    plans.begin_confirm(_row(token))
    clock.set(clock.eat(2026, 12, 1, 9, 6))
    done = jobs.sweep()
    assert set(done) == {"deleted", "cleared"} and done == {"deleted": 0, "cleared": 1}
    assert _row(token).state == Plan.STATE_PRELIMINARY
    assert jobs.sweep() == {"deleted": 0, "cleared": 0}
    assert limits.totals()["not_made"] == 1


def test_ac2_a_fifth_planner_request_while_four_run_gets_the_busy_message():
    token, _ = _submit("en")
    with Holders(4):
        page = _confirm("en", token)
    assert _busy(page)
    assert _row(token).state == Plan.STATE_PRELIMINARY
    assert standin.count() == 1 and limits.totals()["turned_away"] == 1
    assert "Your full plan" in _plain(_confirm("en", token))   # a later press succeeds


@pytest.mark.parametrize("how", ["bad_text", "no_layout", "error", "refuse", "silent"])
def test_ac2_a_withheld_or_failed_reply_shows_the_busy_message_keeps_nothing_and_a_later_press_may_succeed(
        how, settings):
    settings.PLANNER_BUDGET_SECONDS = 0.5
    token, _ = _submit("en")
    before = _row(token)
    standin.reset()
    if how == "bad_text":
        standin.script("[money_meaning]\nYou will make 5000 shillings.")
    elif how == "no_layout":
        standin.script("[space]\nThe land is fine.\n[money]\nThe money is fine.")
    else:
        standin.behave(how)
    page = _confirm("en", token)
    assert _busy(page)
    row = _row(token)
    assert row.state == Plan.STATE_PRELIMINARY and "base" not in row.outputs
    assert row.outputs == before.outputs and row.result == before.result
    assert limits.in_use() == 0 and not Step2Count.objects.exists()
    counts = limits.totals()
    expected_kind = "withheld" if how in ("bad_text", "no_layout") else "not_made"
    assert counts[expected_kind] == 1
    standin.reset()
    # TASK-030, extra item (b): only the failing press needs the short budget (the "silent" case
    # ends by it); the later press runs under the normal one, so a slow machine cannot time it out
    del settings.PLANNER_BUDGET_SECONDS
    assert "Your full plan" in _plain(_confirm("en", token))
    assert Step2Count.objects.get().count == 1


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac2_a_plan_deleted_while_the_attempt_runs_is_never_revived():
    token, _ = _submit("en")
    standin.reset()

    def delete_it(request):
        with policy.system_scope("planner test: the plan is deleted mid attempt"):
            Plan.objects.filter(token_hash=plans.token_hash(token)).delete()
        return standin.text("en", "step2")

    standin.script(delete_it)
    page = _confirm("en", token)
    assert _busy(page) and not _exists(token)
    assert not Step2Count.objects.exists()


def test_ac2_with_the_switch_off_confirm_answers_the_not_available_page(settings):
    token, _ = _submit("en")
    settings.PLANNER_PUBLIC = False
    for lang in LANGS:
        response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
        assert response.status_code == 200
        assert wording.text("not_available_text", "en") in response.content.decode()
    assert _row(token).state == Plan.STATE_PRELIMINARY and standin.count() == 1


def test_ac2_an_unknown_or_deleted_token_answers_the_expired_page():
    for token in ("f" * 64, "", "not a token"):
        for lang in LANGS:
            response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
            assert response.status_code == 200
            text = response.content.decode()
            assert wording.text("expired_text", "en") in text and wording.text("expired_text", "sw") in text
    token, _ = _submit("en")
    with policy.system_scope("planner test: delete"):
        Plan.objects.all().delete()
    assert wording.text("expired_text", "en") in _confirm("en", token)
    assert standin.count() == 1


def test_ac2_the_step_2_request_keeps_the_step_1_shape_and_no_money_figure_is_a_slot():
    token, _ = _submit("en")
    standin.reset()
    _confirm("en", token)
    request = standin.requests()[0]
    assert set(request) == {"lang", "inputs", "rules"}
    assert set(request["rules"]) == {"land_length", "land_width", "asked_total", "birds_total", "budget"}
    assert set(plans._SLOTS) == {"land_length", "land_width", "asked", "birds", "budget"}
    assert request["rules"] == step1.claude_outputs(_row(token).outputs["base"])
    assert set(request["inputs"]) <= set(client.allowed_names(request["inputs"]))
    assert limits.in_use() == 0


def test_ac2_the_step_2_text_is_the_checked_stand_in_text_filled_in_the_page_language():
    for lang in LANGS:
        token, _ = _submit(lang)
        page = _confirm(lang, token)
        row = _row(token)
        layout = check.step2_layout(row.outputs["kinds"])
        sections = check.stored_sections(row.result, layout)
        assert list(sections) == list(layout) and layout[0] == "money_meaning"
        assert sections["money_meaning"] == plans.fill(
            wording.text("step2.standin_money_meaning", lang), row.outputs["base"], lang)
        assert sections["money_meaning"] in _plain(page)
        assert check.stored_sections(row.result) is None   # not step 1's layout


# ============================================================ AC3 (VER-018)

def _komy_counts(world):
    from tests.test_content_backoffice import komy_client
    from tests.test_planner_counts import parse
    response = komy_client(Client(), world.komy).get("/komy/planner/")
    assert response.status_code == 200
    return parse(response.content.decode())


def test_ac3_the_monthly_step_2_count_equals_the_first_step_2_plans_and_survives_deletion(world):
    clock.set(clock.eat(2026, 12, 30, 23, 50))
    december = []
    for _ in range(3):
        token, _page = _submit("en")
        december.append(token)
    _confirm("en", december[0])
    _confirm("en", december[0])          # a second press: not counted again
    _open("en", december[0])             # a reopened plan: not counted again
    _confirm("sw", december[1])
    # the third December plan is left at step 1 (a Confirm that failed leaves it so)
    clock.set(clock.eat(2027, 1, 11, 9, 0))
    january = [_submit("en")[0] for _ in range(2)]
    for token in january:
        _confirm("en", token)
    _open("en", january[0])
    assert plans.count_step2(_row(january[0])) is False
    tables, main = _komy_counts(world)
    month = tables["Each month (East Africa Time)"]
    assert month["2026-12"][-1] == 2 and month["2027-01"][-1] == 2
    day = tables["Each day (East Africa Time)"]
    assert day["2026-12-30"][-1] == 2 and day["2027-01-11"][-1] == 2
    # deleting every plan leaves the count
    with policy.system_scope("planner test: delete"):
        Plan.objects.all().delete()
    tables, main = _komy_counts(world)
    assert tables["Each month (East Africa Time)"]["2026-12"][-1] == 2
    assert tables["Each month (East Africa Time)"]["2027-01"][-1] == 2
    # the count holds no answer, token or link; the page lists no plan
    assert {f.name for f in Step2Count._meta.fields} == {"day", "count"}
    for token in december + january:
        assert token not in main and plans.token_hash(token) not in main
    assert "/planner/" not in main and "form_token" not in main


def test_ac3_a_failed_attempt_is_not_counted_and_a_deleted_plan_cannot_be_counted_again(world):
    token, _ = _submit("en")
    standin.behave("error")
    _confirm("en", token)
    assert not Step2Count.objects.exists()
    standin.reset()
    _confirm("en", token)
    assert Step2Count.objects.get().count == 1
    row = _row(token)
    assert row.outputs["counted"] is True
    # a count a crash left unraised is raised once by the next open, never twice
    with policy.system_scope("planner test: marker"):
        Plan.objects.filter(pk=row.pk).update(outputs={**row.outputs, "counted": False})
    Step2Count.objects.all().delete()
    _open("en", token)
    _open("en", token)
    assert Step2Count.objects.get().count == 1


def test_ac3_a_crash_before_the_count_loses_nothing_the_next_open_raises_it_once(world, monkeypatch):
    token, _ = _submit("en")
    with monkeypatch.context() as m:
        class Dying:
            class objects:  # noqa: N801
                @staticmethod
                def get_or_create(*args, **kwargs):
                    raise RuntimeError("the process died before the count")
        m.setattr(plans, "Step2Count", Dying)
        with pytest.raises(RuntimeError):
            _confirm("en", token)
    row = _row(token)
    assert row.state == Plan.STATE_STEP2 and row.outputs["counted"] is False
    assert not Step2Count.objects.exists()
    _open("en", token)
    _open("en", token)
    assert Step2Count.objects.get().count == 1 and _row(token).outputs["counted"] is True


# ============================================================ AC4 (VER-031)

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("unit", ["metres", "feet"])
@pytest.mark.parametrize("shortage", ["land", "money", "both"])
@pytest.mark.parametrize("types", list(TYPES))
def test_ac4_step_2_of_a_far_too_small_plan_is_for_the_birds_asked_with_the_top_line_first(
        types, shortage, unit, lang):
    values = {**TYPES[types], **SHORTAGES[shortage][unit]}
    result = _oracle(values)
    assert result["case"] == 3
    expected = _expected_top(result, lang)
    token, _ = _submit(lang, values)
    page = _confirm(lang, token)
    body = _body(page)
    assert body.startswith(expected[0]), (body[:300], expected)
    assert body.index(expected[0]) < body.index(_plain(re.search(r"<h1>(.*?)</h1>", page).group(0)))
    assert re.search(r'<div class="sheet">\s*<div class="top">', page)
    # the costs' fixed line opens the money section of a money-short plan and is not in the top block
    fixed = wording.text("fixed_line_money", lang)
    top_block = re.search(r'<div class="top">(.*?)</div>', page, re.S).group(1)
    assert fixed not in top_block
    if shortage == "land":
        assert fixed not in body
    else:
        assert body.count(fixed) == 1
        assert body.index(wording.text("step1_budget_heading", lang)) < body.index(fixed) < body.index(
            wording.text("step2.setup_heading", lang))
    # the costs are for the birds asked: the count of the asked birds
    asked = sum(int(values[k]) for k in ("layers", "broilers", "kienyeji") if values.get(k))
    mp = result["money"]["plan"]
    assert result["birds"] == result["asked"] and sum(result["asked"].values()) == asked
    assert _kes(mp.display("setup:total")["typical"]) in body
    assert _row(token).outputs["base"]["birds_total"] == asked
    # the top line's money range carries its month beside it (money short only)
    checked_in = wording.text("checked_in", lang)
    in_top = checked_in.split("{")[0] in _plain(top_block)
    assert in_top == (shortage in ("money", "both"))


# ============================================================ AC5 (VER-032)

DEFAULT_MONTH = "2026-09"
DATED = {"house_cost_m2": "2026-03", "equipment_bird": "2026-03", "place_cost_m2": "2026-03",
         "chick_price": "2026-11", "egg_price": "2026-06", "spent_hen_price": "2026-05",
         "feed_bag_price": "2026-10", "feed_bag_kg": "2026-10"}
SHORT = {**BIG, "layers": "1000", "flock_start_layers": "day_old_chicks", "budget": "5000"}


def _month_text(month, lang):
    year, number = month.split("-")
    return f"{MONTH_NAMES[lang][int(number) - 1]} {year}"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("old,month", [(True, "2026-03"), (False, "2026-11")])
def test_ac5_the_top_line_money_range_carries_its_month_and_the_flag_when_more_than_6_months_old(
        lang, old, month, tmp_path, monkeypatch):
    directory = tmp_path / "set"
    directory.mkdir()
    fx.tables(directory, fx.dip_rows(), month=month)
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(directory))
    clock.set(clock.eat(2026, 12, 12, 10))
    token, step_one = _submit(lang, SHORT)
    page = _confirm(lang, token)
    top = re.search(r'<div class="top">(.*?)</div>', page, re.S).group(1)
    checked = wording.text("checked_in", lang).format(month=_month_text(month, lang))
    flag = wording.text("old_range_flag", lang)
    assert checked in _plain(top) and (flag in _plain(top)) is old
    # the month is the oldest among the values the range uses, equal to the count
    assert _row(token).outputs["base"]["money_more"]["month"] == month
    # the same on the printed form: the top block is the header of every printed sheet
    assert re.search(r'<div class="sheet">\s*<div class="top">', page)
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    printed = re.search(r"@media print\{(.*)\}\s*$", css.strip(), re.S).group(1)
    assert ".sheet>.top{display:table-header-group" in printed
    assert [h.strip() for h in re.findall(r"([^{}]+)\{[^}]*display:none[^}]*\}", printed)] == ["a.screen"]
    # the money warning names the oldest month of the plan
    assert wording.money_warning(lang, month) in _plain(page)
    assert "Your full plan" in _plain(page) or wording.text("step2.title", lang) in _plain(page)


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_exactly_the_step_2_ranges_older_than_6_whole_months_are_flagged(lang, tmp_path, monkeypatch):
    directory = tmp_path / "dated"
    directory.mkdir()
    fx.tables(directory, fx.dip_rows(), month=DEFAULT_MONTH, months=DATED)
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(directory))
    clock.set(clock.eat(2026, 12, 12, 10))
    changes = {**BIG, "layers": "1000", "flock_start_layers": "day_old_chicks"}
    token, _ = _submit(lang, changes)
    page = _confirm(lang, token)
    result, mp = _count(changes, today=clock.today_eat())
    blocks = _blocks(page)
    flag = wording.text("old_range_flag", lang)
    labels = {"setup:houses": "houses", "setup:places": "places", "setup:equipment": "equipment"}
    checked_items = {}
    for item, key in (("setup:houses", "step2.item_houses"), ("setup:places", "step2.item_places"),
                      ("setup:equipment", "step2.item_equipment"),
                      ("running:layers:feed", "step2.item_feed"),
                      ("running:layers:labour", "step2.item_labour"),
                      ("running:layers:chicks", "step2.item_chicks"),
                      ("income:total", "step2.income_total")):
        checked_items[item] = wording.text(key, lang)
    assert labels
    for name, label in checked_items.items():
        block = blocks[label]
        fig = mp.figures[name]
        month = _month_text(fig.oldest_month, lang)
        assert wording.text("checked_in", lang).format(month=month) in block, name
        assert (flag in block) is fig.flagged, name
    flagged = {n for n, f in mp.figures.items() if f.flagged}
    assert flagged and "setup:houses" in flagged and "income:total" in flagged
    assert "running:layers:feed" in flagged or "running:layers:labour" not in flagged
    # a later day flags more figures, never fewer
    clock.set(clock.eat(2027, 4, 1, 10))
    token2, _ = _submit(lang, changes)
    page2 = _confirm(lang, token2)
    result2, mp2 = _count(changes, today=clock.today_eat())
    flagged2 = {n for n, f in mp2.figures.items() if f.flagged}
    assert flagged < flagged2
    assert _plain(page2).count(flag) > _plain(page).count(flag)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", ["no_egg_source", "no_chick_source"])
def test_ac5_an_unsourced_figure_and_every_figure_derived_from_it_show_the_no_figure_line_and_no_number(
        lang, kind, tmp_path_factory, monkeypatch):
    directory = _tables20(kind, tmp_path_factory.mktemp("t20"))
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(directory))
    clock.set(clock.eat(2026, 12, 12, 10))
    changes = {**BIG, "layers": "1000", "flock_start_layers": "day_old_chicks"}
    token, _ = _submit(lang, changes)
    page = _confirm(lang, token)
    result, mp = _count(changes, today=clock.today_eat())
    blocks = _blocks(page)
    none = {n for n, f in mp.figures.items() if f.no_figure}
    assert none
    no_figure = wording.text("no_figure", lang)
    by_label = {
        "income:total": wording.text("step2.income_total", lang),
        "running:layers:chicks": wording.text("step2.item_chicks", lang),
        "running:layers:feed": wording.text("step2.item_feed", lang),
        "setup:houses": wording.text("step2.item_houses", lang),
    }
    for name, label in by_label.items():
        if name in none:
            assert blocks[label].startswith(no_figure) and "KES" not in blocks[label], name
        else:
            assert "KES" in blocks[label] and no_figure not in blocks[label], name
    if "first_year" in none:
        row = blocks[wording.text("row_first_year", lang)]
        assert row.startswith(no_figure) and "KES" not in row


def test_ac5_the_top_line_shows_the_oldest_month_when_its_values_carry_different_months(
        tmp_path, monkeypatch):
    directory = tmp_path / "dated"
    directory.mkdir()
    fx.tables(directory, fx.dip_rows(), month=DEFAULT_MONTH, months=DATED)
    monkeypatch.setattr(step1, "MoneyTables", lambda: mt.MoneyTables(directory))
    clock.set(clock.eat(2026, 12, 12, 10))
    token, _ = _submit("en", SHORT)
    page = _confirm("en", token)
    result, mp = _count(SHORT, today=clock.today_eat())
    months = {mp.tables.month_checked(i) for ids in mp.reads.values() for i in ids}
    assert len(months) > 2 and "2026-03" in months and "2026-11" in months
    oldest = mp.figures["money_needed"].oldest_month
    assert oldest == min(months) == "2026-03"
    top = _plain(re.search(r'<div class="top">(.*?)</div>', page, re.S).group(1))
    assert wording.text("checked_in", "en").format(month=_month_text(oldest, "en")) in top
    for later in sorted(months - {oldest}):
        assert _month_text(later, "en") not in top
    assert wording.text("old_range_flag", "en") in top


# ====================================== wording, the text check, the table

def test_the_step_2_stand_in_text_passes_the_t047_check_in_both_languages():
    token, _ = _submit("en")
    slots = step1.claude_outputs(_row(token).outputs)
    for lang in LANGS:
        reply = standin.text(lang, "step2")
        assert reply.startswith("[money_meaning]\n")
        layout = check.step2_layout(["layers"])
        assert check.refusal_reason(reply, {}, slots, lang, layout) is None
        filled = check.check_reply(reply, {}, slots, lang, layout)
        assert "{" not in filled["money_meaning"]
        # step 1's layout does not take it, and step 2's takes only its own
        assert check.refusal_reason(reply, {}, slots, lang) == "layout"
        assert check.refusal_reason(standin.text(lang), {}, slots, lang, layout) == "layout"
    # a step 2 text that breaks a T-047 rule is refused: a number, an ordinal, an unlisted slot
    for bad, reason in (("[money_meaning]\nYou pay 5000.", "number"),
                        ("[money_meaning]\nThis is the first step.", "ordinal"),
                        ("[money_meaning]\nYou pay {price}.", "unlisted_slot"),
                        ("[money_meaning]\nYou pay {birds}{budget}.", "number")):
        # the other two sections of the grown layout are good, so the reason is the money meaning's
        full = bad + "\n[comparison]\nLook at each way.\n[roadmap_layers]\nDo the steps."
        assert check.refusal_reason(full, {}, slots, "en", check.step2_layout(["layers"])) == reason, bad


def test_the_step_1_layout_and_instruction_are_unchanged_and_the_step_2_instruction_is_separate():
    assert client.INSTRUCTIONS["step1"] is client.AI_INSTRUCTIONS
    request = client.build_request({"unit": "metres"}, "en", {})
    assert client._real_messages_kwargs.__defaults__ == ("step1",)
    from django.test import override_settings
    with override_settings(PLANNER_MODEL="made-up-model"):
        assert client._real_messages_kwargs(request)["system"] == client.AI_INSTRUCTIONS
        assert client._real_messages_kwargs(request, "step2")["system"] == client.STEP2_INSTRUCTIONS
    assert client.STEP2_INSTRUCTIONS != client.AI_INSTRUCTIONS and client.LIVE is False
    for sentence in ("Write no number outside a named slot", "Write no ordinal in any sense",
                     "Write no money figure at all"):
        assert sentence in client.STEP2_INSTRUCTIONS
    assert check.SECTIONS == ("space", "money") and check.step2_layout(["layers"]) == (
        "money_meaning", "comparison", "roadmap_layers")


def test_every_step_2_wording_entry_fills_from_the_fixed_slot_set_and_is_marked_unapproved():
    entries = {k: v for k, v in wording.ENTRIES.items() if k.startswith("step2.")}
    assert len(entries) >= 30 and wording.DATA["approval"]["status"] == "unapproved"
    slots = dict(birds=1, asked=1, budget=1, land_length=1, land_width=1, month=1, name="x", low=1,
                 high=1, more=1, amount=1, unit=1, area=1, area_unit=1)
    for key, entry in entries.items():
        for lang in LANGS:
            assert entry[lang].strip() and entry[lang].format(**slots), (key, lang)
    assert not [k for k in entries if k.startswith(("field_", "type_"))]


def test_the_materials_table_is_made_up_unchecked_in_its_own_folder_and_loaded_and_refused_like_the_others(
        tmp_path):
    import shutil
    assert materials.problems() == []
    assert materials.TABLE_DIR.name == "made_up_materials_tables"
    tables = materials.MaterialTables()
    assert tables.table.checked is False and set(tables.amounts) == set(materials.VALUES)
    assert tables.versions()[0]["fingerprint"] == tables.table.fingerprint
    broken = tmp_path / "broken"
    shutil.copytree(materials.TABLE_DIR, broken)
    path = broken / "materials.csv"
    path.write_text(path.read_text().replace("sheet_cover_m2,2,m2", "sheet_cover_m2,0,m2"))
    assert any("approval does not name the fingerprint" in p for p in materials.problems(broken))
    with pytest.raises(materials.TableRefused):
        materials.MaterialTables(broken)


def test_the_stored_step_2_outputs_are_json_safe_and_name_every_table_used():
    token, _ = _submit("en")
    _confirm("en", token)
    s2 = _row(token).outputs
    assert s2["shape"] == step2.SHAPE
    names = [t["table"] for t in s2["tables_used"]]
    assert "materials" in names and "house_parts" in names and "money_prices" in names
    import json
    assert json.loads(json.dumps(s2)) == s2
    assert s2["base"] == step1.build(_answers(_values()), today=clock.today_eat())


def test_a_press_with_the_attempt_budget_spent_shows_the_busy_message(settings):
    token, _ = _submit("en")
    settings.PLANNER_BUDGET_SECONDS = 0.0
    assert _busy(_confirm("en", token))
    assert _row(token).state == Plan.STATE_PRELIMINARY
