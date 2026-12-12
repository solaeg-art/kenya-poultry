"""The sample step 1 pages of docs/evidence/TASK-019-evidence.md, made from
made-up fixtures (CON-004): the whole page's text in the page's own order,
built by the view's own layout function from step 1's outputs; a test
(tests/test_planner_step1.py) proves every line is on the real page. A test
(tests/test_planner_step1_evidence.py) proves the evidence document holds
exactly what this module writes."""
import tempfile
from pathlib import Path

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


def _kes(n):
    return f"-KES {-n:,}" if n < 0 else f"KES {n:,}"


FAKE_TOKEN = "f" * 64
HOST = "testserver"


def render(outputs, lang):
    """The whole page's text in page order: the language link, the
    headings and lines, Claude's two sections (the stand-in's slot-only
    text, filled), the rows, the notes and the private link."""
    t = lambda key: wording.text(key, lang)  # noqa: E731
    other = "en" if lang == "sw" else "sw"
    slots = step1.claude_outputs(outputs)
    sections = views._step1_sections(lang, outputs)
    out = [t("link_to_" + other), t("plan_title"), t("warning"), "", t("step1_space_heading")]
    out += [f"  {line}" for line in sections["space"]]
    out += [f"  - {line}" for line in sections["type_lines"]]
    out += [f"  {plans.fill(t('standin_space'), slots, lang)}"]
    out += ["", t("step1_budget_heading"), f"  {sections['budget']['text']}",
            f"  {plans.fill(t('standin_money'), slots, lang)}", "",
            t("step1_money_heading")]
    for row in sections["rows"]:
        out.append(f"  {row['label']}")
        if row["no_figure"]:
            out.append(f"    {row['no_figure_text']}")
            continue
        for case in row["cases"]:
            beside = f"  {case['line']}" if case["line"] else ""
            out.append(f"    {case['name']}: {case['value']}{beside}")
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
    if sections["borrowed"]:
        out += ["", sections["borrowed"]]
    year_month = outputs["oldest_month"]
    out += ["", t("step1_notes_heading"), f"  {wording.money_warning(lang, year_month)}",
            f"  {t('estimate_line')}", f"  {t('structure_note')}", "",
            t("plan_link_line"), f"{HOST}/planner/{lang}/p/{FAKE_TOKEN}/"]
    return "\n".join(out)


def build(changes, kind, root, today):
    """The step 1 outputs for the base answers with these changes."""
    original = step1.MoneyTables
    directory = _tables(kind, root)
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
    """The generated block of the evidence document."""
    parts = []
    with tempfile.TemporaryDirectory() as root:
        for title, kind, changes in SAMPLES:
            parts.append(f"#### {title}\n\n```\n{render(build(changes, kind, root, today), 'en')}\n```")
        for title, kind, changes in [SWAHILI] + SWAHILI_MORE:
            parts.append(f"#### {title}\n\n```\n{render(build(changes, kind, root, today), 'sw')}\n```")
    return "\n\n".join(parts)

