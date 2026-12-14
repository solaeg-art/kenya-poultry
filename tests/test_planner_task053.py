"""T-053 (I-002, after SLICE-010): step 2's printed boxes fit the page width, and the English
roadmap line says "their day". Made-up data only (CON-004). No database, no browser, no network.

The Chromium A4 print measurement (AC1 to AC3) is the stand-alone script
docs/evidence/TASK-053/run_print_check.py (CI has no Chromium, so a browser test would add a skip);
these ordinary tests pin what that measurement found the cause to be and the wording change."""
import json
import re
from pathlib import Path

from apps.planner import step2_wording, views
from django.template import loader

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = (ROOT / "templates/planner/step2.html").read_text(encoding="utf-8")


def squash(text):
    """Whitespace-tolerant form: runs of whitespace become one space, none around { } : ; , or tag edges."""
    return re.sub(r"\s*([{}:;,<>=])\s*", r"\1", re.sub(r"\s+", " ", text)).strip()


STYLE = [squash(block) for block in re.findall(r"<style[^>]*>(.*?)</style>", TEMPLATE, re.S)]
PAGE = squash(TEMPLATE)


def enclosing_at_rules(css, rule):
    """The @-rule preludes (e.g. "@media print") around the first `rule` in squashed css; None if absent."""
    at = css.find(rule)
    if at < 0:
        return None
    stack, start = [], 0
    for i, ch in enumerate(css[:at]):
        if ch == "{":
            stack.append(css[start:i])
            start = i + 1
        elif ch in "};":
            if ch == "}":
                stack.pop()
            start = i + 1
    return [prelude for prelude in stack if prelude.startswith("@")]


KEY = "roadmap.roadmap_few_home_chickens.a"
EN = ("You keep a few chickens at home. A whole flock needs more of your time each day, so ask a farmer "
      "with a flock like this what their day is like.")
SW = ("Unafuga kuku wachache nyumbani. Kundi zima linahitaji muda wako zaidi kila siku, kwa hiyo muulize "
      "mfugaji mwenye kundi kama hili siku yake ikoje.")


def test_the_english_few_home_chickens_line_says_their_day_and_the_swahili_is_unchanged():
    """AC4: the exact English sentence; the Swahili sentence is the one shipped before."""
    assert step2_wording.text(KEY, "en") == EN
    assert step2_wording.text(KEY, "sw") == SW


def test_no_english_step_2_wording_entry_says_his_day():
    """AC4: the old wording is gone from the shipped file, in every entry."""
    entries = json.loads((ROOT / "apps/planner/step2_wording.json").read_text(encoding="utf-8"))
    assert not re.search(r"\bhis day\b", json.dumps(entries))


def test_the_reading_table_and_its_generator_carry_the_new_english_line():
    """AC4: the table row (read by the TASK-031 reading-table test) and the generator that writes it agree."""
    table = (ROOT / "docs/evidence/TASK-031/slice-010-reading-table.md").read_text(encoding="utf-8")
    generator = (ROOT / "docs/evidence/TASK-031/make_reading_table.py").read_text(encoding="utf-8")
    assert f"| `{KEY}` | {EN} | {SW} |" in table
    assert not re.search(r"\bhis day\b", table.replace('said "what his day is like"', ""))
    assert not re.search(r"\bhis day\b", generator.replace('said \\"what his day is like\\"', ""))


def test_a_long_unbroken_private_link_may_break_so_it_cannot_widen_the_printed_sheet():
    """AC1 (the cause found by the print measurement): the 64-character private link has no break
    point, and in the print layout's one-cell table (`.sheet{display:table;width:100%}`) it made the
    whole sheet wider than the page; every box ran past the right margin. `overflow-wrap:anywhere`
    on it (TASK-030) lets it break, so the sheet stays the page width. This pins that rule and the
    table it protects (stand-alone Chromium measurement: docs/evidence/TASK-053/)."""
    rule = "a.private{overflow-wrap:anywhere}"
    holders = [enclosing_at_rules(css, rule) for css in STYLE if rule in css]
    assert holders, "the link rule is missing"
    # not inside a screen-only (or any other conditional) block: it must apply when printing
    assert all(not any(r.startswith("@media") and "print" not in r for r in at) for at in holders), holders
    assert ".sheet{display:table;width:100%}" in "".join(STYLE)
    assert '<a class="private" href="{{private_path}}">{{private_text}}</a>' in PAGE


def test_the_print_rules_hide_only_the_screen_link_and_the_delete_form_stays_out_of_the_page_flow():
    """AC2: nothing is hidden in print to make the boxes fit: the only display:none is a.screen."""
    css = "".join(STYLE)
    assert [sel.strip() for sel in re.findall(r"([^{}]*)\{[^{}]*display:none", css)] == ["a.screen"]
    assert "form.screen{height:0;overflow:hidden;visibility:hidden;margin:0}" in css


def test_every_box_class_the_print_measurement_checks_is_in_the_step_2_page():
    """AC1: the boxes the measurement looks at (p.note, .flag, .top) are in the template."""
    for needle in ('<p class="note">', 'class="flag"', '<div class="top">'):
        assert needle in PAGE, needle
    assert views.STEP2_TEMPLATE == "planner/step2.html" and loader.get_template(views.STEP2_TEMPLATE)
