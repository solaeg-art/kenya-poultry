"""The sample step 1 pages of docs/evidence/TASK-020-evidence.md (TASK-019's
pages with TASK-020's lines), made from made-up fixtures (CON-004): the whole
page's text in the page's own order, built by the view's own layout function
from step 1's outputs; tests (tests/test_planner_step1.py,
tests/test_planner_step1_lines.py) prove every line is on the real page. A
test (tests/test_planner_step1_evidence.py) proves the evidence document
holds exactly what this module writes, and the reading table its wording."""
import tempfile
from pathlib import Path

from apps.core import clock
from apps.planner import money_tables as mt, plans, step1, validate, views, wording
from apps.planner.fit_tables import TableSet
from tests import planner_money_fixtures as fx
from tests.planner_plan_fixtures import BASE

BIG = {"length": "5000", "width": "5000", "budget": "50000000"}
LAYERS = {**BIG, "layers": "1000", "flock_start_layers": "day_old_chicks"}
BROILERS = {**BIG, "type_layers": "", "layers": "", "flock_start_layers": "",
            "type_broilers": "on", "broilers": "1000"}
MIXED = {**BIG, "layers": "1000", "flock_start_layers": "day_old_chicks",
         "type_broilers": "on", "broilers": "1000"}
KIENYEJI = {**BIG, "type_layers": "", "layers": "", "flock_start_layers": "",
            "type_kienyeji": "on", "kienyeji": "1000", "flock_start_kienyeji": "day_old_chicks"}
LINEAR = {"length": "60", "width": "40", "layers": "200", "flock_start_layers": "ready_to_lay"}

# (title, money tables, the answers changed from the base set)
SAMPLES = [
    ("Fits: land and money hold all 300 layers (committed made-up tables)", None, {}),
    ("Land holds only part: 300 layers asked on a 20 m by 10 m piece of land", None,
     {"length": "20", "width": "10"}),
    ("Nothing holds: 300 layers asked on a 12 m by 8 m piece of land", None,
     {"length": "12", "width": "8"}),
    ("Money cuts the birds: 200 layers, KES 15,000 (money fixture, linear)", "linear",
     {**LINEAR, "budget": "15000"}),
    ("Budget between the low and high ends: 200 layers, KES 22,000 (linear)", "linear",
     {**LINEAR, "budget": "22000"}),
    ("Budget at the high end: 200 layers, KES 24,000 (linear)", "linear",
     {**LINEAR, "budget": "24000"}),
    ("Dip fixture (i): layers from day-old chicks", "dip", LAYERS),
    ("Ready-to-lay gap fixture (ii): layers bought ready to lay", "ready",
     {**BIG, "layers": "1000", "flock_start_layers": "ready_to_lay"}),
    ("Two-dip variant (iv)", "two_dip", LAYERS),
    ("Broiler setup-dipped check (iii)", "broiler", BROILERS),
    ("Setup fixture: profit above zero, first year below zero", "setup", LAYERS),
    ("No-payback fixture", "no_payback", LAYERS),
    ("Late-payback fixture", "late", LAYERS),
    ("Loss fixture: broilers with a bad batch", "loss", BROILERS),
    ("Mixed fixture: layers and broilers", "mixed", MIXED),
    ("Kienyeji fixture: improved kienyeji from day-old chicks", "kienyeji", KIENYEJI),
]
# TASK-020: far-too-small plans (case 3), dated and no-source figures. The
# dated tables hold values last checked in different months (the same months
# as tests/test_planner_step1_lines.py), read on a moved clock.
CASE3_LAND = {"length": "6", "width": "4"}
CASE3_MONEY = {**BIG, "budget": "5000"}
CASE3_BOTH = {"length": "6", "width": "4", "budget": "5000"}
DATED_MONTHS = {
    "house_cost_m2": "2026-03", "equipment_bird": "2026-03", "place_cost_m2": "2026-03",
    "chick_price": "2026-11", "egg_price": "2026-06", "spent_hen_price": "2026-05",
    "feed_bag_price": "2026-10", "feed_bag_kg": "2026-10",
}
TASK20 = [
    ("Case 3, land short: 300 layers asked on a 6 m by 4 m piece of land", None, CASE3_LAND, None),
    ("Case 3, money short: 300 layers asked, a budget of KES 5,000", None, CASE3_MONEY, None),
    ("Case 3, land and money short: 300 layers on 6 m by 4 m, a budget of KES 5,000", None,
     CASE3_BOTH, None),
    ("Case 3, a mix in feet: 200 layers and 200 broilers on 20 ft by 13 ft, KES 5,000", None,
     {"unit": "feet", "length": "20", "width": "13", "budget": "5000", "type_broilers": "on",
      "broilers": "200", "layers": "200"}, None),
    ("Dated figures on 12 December 2026 (values last checked from March to November 2026)", "dated",
     LAYERS, (2026, 12, 12)),
    ("Dated figures on 1 April 2027: more figures are old", "dated", LAYERS, (2027, 4, 1)),
    ("No source for the egg price: the figures that need it show the no-figure line",
     "no_egg_source", LAYERS, (2026, 12, 12)),
    ("No source for the chick price: the money needed has no figure", "no_chick_source", LAYERS,
     (2026, 12, 12)),
]
# the pages shown in the printed form too: a model (page text without the
# other-language link, top block marked), not a print rendering
PRINTED = tuple(range(8))
SWAHILI = ("A Kiswahili page (the fits case); the count's own lines stay English", None, {})
SWAHILI_MORE = [
    ("A Kiswahili page: land holds only part (20 m by 10 m)", None, {"length": "20", "width": "10"}),
    ("A Kiswahili page: money cuts the birds (linear fixture, KES 15,000)", "linear", {**LINEAR, "budget": "15000"}),
    ("A Kiswahili page: the dip fixture", "dip", LAYERS),
]


def _tables(kind, root):
    if kind is None:
        return None
    rows = {
        "linear": fx.linear_rows, "dip": fx.dip_rows, "ready": fx.ready_rows,
        "two_dip": lambda: fx.dip_rows(fx.TWO_DIP_SETUP), "broiler": fx.broiler_rows_set,
        "setup": fx.setup_fixture_rows, "no_payback": fx.no_payback_rows,
        "late": fx.late_payback_rows, "loss": fx.loss_rows, "mixed": fx.mixed_rows,
        "kienyeji": fx.kienyeji_rows,
    }[kind]()
    kw = {"borrowed": fx.KIENYEJI_BORROWED} if kind == "kienyeji" else {}
    directory = Path(root) / kind
    if not directory.exists():
        directory.mkdir()
        fx.tables(directory, rows, **kw)
    return directory


def _tables20(kind, root):
    """The TASK-020 table sets: dated values, a no-source egg price, a
    no-source chick price (all on the dip fixture's values)."""
    if kind is None:
        return None
    directory = Path(root) / kind
    if not directory.exists():
        directory.mkdir()
        kw = {"dated": {"month": "2026-09", "months": DATED_MONTHS},
              "no_egg_source": {"month": "2026-11", "no_source": {"egg_price|layers|-"}},
              "no_chick_source": {"month": "2026-11", "no_source": {"chick_price|layers|-"}},
              }[kind]
        fx.tables(directory, fx.dip_rows(), **kw)
    return directory


def _kes(n):
    return f"-KES {-n:,}" if n < 0 else f"KES {n:,}"


FAKE_TOKEN = "f" * 64
HOST = "testserver"
NEW_KINDS = ("dated", "no_egg_source", "no_chick_source")


def render(outputs, lang, printed=False):
    """The whole page's text in page order: the top block (case 3), the
    language link, the headings and lines, Claude's two sections (the
    stand-in's slot-only text, filled), the rows with their month and flag,
    the notes with the county note, and the private link. `printed` leaves
    out the other-language link (the print rules hide it) and marks the top
    block, which the print rules repeat at the head of every sheet."""
    t = lambda key: wording.text(key, lang)  # noqa: E731
    other = "en" if lang == "sw" else "sw"
    slots = step1.claude_outputs(outputs)
    sections = views._step1_sections(lang, outputs)
    out = []
    if sections["top_lines"]:
        if printed:
            out.append("[head of every printed sheet]")
        out += [f"{line}" for line in sections["top_lines"]]
        out.append("")
    if not printed:
        out.append(t("link_to_" + other))
    out += [t("plan_title"), t("warning"), "", t("step1_space_heading")]
    out += [f"  {line}" for line in sections["space"]]
    out += [f"  - {line}" for line in sections["type_lines"]]
    out += [f"  {plans.fill(t('standin_space'), slots, lang)}"]
    out += ["", t("step1_budget_heading"), f"  {sections['budget']['text']}",
            f"  {plans.fill(t('standin_money'), slots, lang)}"]
    if sections["budget"].get("checked"):
        out.append(f"  {sections['budget']['checked']}")
    if sections["budget"].get("old"):
        out.append(f"  [flag] {sections['budget']['old']}")
    out += ["", t("step1_money_heading")]
    for row in sections["rows"]:
        out.append(f"  {row['label']}")
        if row["no_figure"]:
            out.append(f"    {row['no_figure_text']}")
            continue
        for case in row["cases"]:
            beside = f"  {case['line']}" if case["line"] else ""
            out.append(f"    {case['name']}: {case['value']}{beside}")
        if row["checked"]:
            out.append(f"    {row['checked']}")
        if row["old"]:
            out.append(f"    [flag] {row['old']}")
        if row["english_label"]:
            out.append(f"    ({row['english_label']})")
    out += ["", t("step1_payback_heading"), f"  {sections['payback']['text']}"]
    if sections["payback"]["setup_loss"]:
        out.append(f"  {sections['payback']['setup_loss']}")
    if sections["restocks"]:
        out += ["", t("step1_restock_heading")]
        for item in sections["restocks"]:
            notes = "".join(f" ({note})" for note in item["notes"])
            out.append(f"  {item['text']}{notes}")
            if item["checked"]:
                out.append(f"    {item['checked']}")
            if item["old"]:
                out.append(f"    [flag] {item['old']}")
    if sections["borrowed"]:
        out += ["", sections["borrowed"]]
    year_month = outputs["oldest_month"]
    out += ["", t("step1_notes_heading"), f"  {wording.money_warning(lang, year_month)}",
            f"  {t('estimate_line')}", f"  {t('structure_note')}", f"  {sections['county_note']}", "",
            t("plan_link_line"), f"{HOST}/planner/{lang}/p/{FAKE_TOKEN}/"]
    return "\n".join(out)


def build(changes, kind, root, today):
    """The step 1 outputs for the base answers with these changes."""
    original = step1.MoneyTables
    directory = _tables20(kind, root) if kind in NEW_KINDS else _tables(kind, root)
    if directory is not None:
        step1.MoneyTables = lambda: mt.MoneyTables(directory)
    try:
        values = {**BASE, **changes}
        values = {k: v for k, v in values.items() if v != ""}
        low, high = step1.bird_range(TableSet())
        answers, failing = validate.read(values, low, high)
        assert not failing, failing
        return step1.build(answers, today=today)
    finally:
        step1.MoneyTables = original


def document(today):
    """The generated block of the evidence document: TASK-019's samples
    (re-laid with TASK-020's lines), then TASK-020's."""
    parts = []
    try:
        clock.set(clock.eat(today.year, today.month, today.day, 10))
        with tempfile.TemporaryDirectory() as root:
            for title, kind, changes in SAMPLES:
                parts.append(f"#### {title}\n\n```\n{render(build(changes, kind, root, today), 'en')}\n```")
            for title, kind, changes in [SWAHILI] + SWAHILI_MORE:
                parts.append(f"#### {title}\n\n```\n{render(build(changes, kind, root, today), 'sw')}\n```")
            parts.append("### TASK-020 pages (screen, then the printed form of the case 3 pages)")
            for index, (title, kind, changes, moved) in enumerate(TASK20):
                day = today
                if moved:
                    day = type(today)(*moved)
                    clock.set(clock.eat(*moved, 10))
                else:
                    clock.set(clock.eat(today.year, today.month, today.day, 10))
                outputs = build(changes, kind, root, day)
                for lang in ("en", "sw"):
                    parts.append(f"#### {title} ({'English' if lang == 'en' else 'Kiswahili'}, on screen)"
                                 f"\n\n```\n{render(outputs, lang)}\n```")
                    if index in PRINTED:
                        parts.append(f"#### {title} ({'English' if lang == 'en' else 'Kiswahili'}, printed form)"
                                     f"\n\n```\n{render(outputs, lang, printed=True)}\n```")
    finally:
        clock.reset()
    return "\n\n".join(parts)


# ---------------------------------------------------- the reading table (AC4)

# The requirements' wording beside each draft (requirements v026): "-" where
# the requirements give the meaning but no words.
REQUIREMENTS_WORDING = {
    "county_note": "BR-008, proposed wording: \"Check with your county about building approval and "
                   "distances from neighbours, boundaries and water sources before building.\"",
    "top_line_land": "FR-019/Q-138: \"Your land or money is not enough; you would need about X more\" (owner "
                     "ruling 2026-12-12: say which is short)",
    "top_line_money": "same base line; money only",
    "top_line_both": "same base line; land and money both short (FR-019: X is the land, the money \"or both\")",
    "top_land_area": "FR-019/\"How much fits\": \"about X more\", the land as an area in the farmer's unit",
    "top_land_longer": "\"How much fits\": \"about N m longer\" (or feet), \"with the area after it\"; same words as the space check",
    "top_land_wider": "\"How much fits\": \"about N m wider\" (or feet), \"with the area after it\"; same words as the space check",
    "fixed_line_money": "FR-019/Q-156, word for word: \"These costs are for the birds you asked for. Your "
                        "money does not cover them.\"",
    "checked_in": "FR-020, \"Months last checked\" (Q-128): \"last checked in March 2026\"",
    "old_range_flag": "FR-020: \"a fixed line (Q-070) saying it may be out of date\"; no words given",
    "no_figure": "FR-020: \"a fixed line saying no reliable published figure was found\"; English is "
                 "TASK-018's line, unchanged",
}
READING_KEYS = tuple(REQUIREMENTS_WORDING)


def reading_table():
    """The AC4 reading table, English beside Swahili beside the requirements'
    wording, one row per new or changed wording entry."""
    rows = ["| Entry | New or changed | English draft | Swahili draft | Requirements' wording |",
            "| --- | --- | --- | --- | --- |"]
    for key in READING_KEYS:
        status = ("changed (replaces the unused shorter entry)" if key == "county_note"
                  else "new Swahili (English unchanged)" if key == "no_figure" else "new")
        en = wording.ENTRIES[key]["en"].replace("|", "\\|")
        sw = wording.ENTRIES[key]["sw"].replace("|", "\\|")
        rows.append(f"| `{key}` | {status} | {en} | {sw} | {REQUIREMENTS_WORDING[key]} |")
    return "\n".join(rows)
