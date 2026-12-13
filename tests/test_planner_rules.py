"""The wording list's slot check, the stand-in's slot-only text and the
slot fill. Synthetic data only (CON-004). TASK-029 removed the old
drawing code (`sketch.py`) and the six tests of it that were here (each
named in docs/evidence/TASK-029-evidence.md). TASK-023 removed the old layers-only rule engine and its made-up
rule tables, and with them this file's engine and table tests (each named
in docs/evidence/TASK-023-evidence.md). The plan-page tests are in
tests/test_planner_plan.py; step 1's tables and engine are tested in
tests/test_planner_fit_tables.py and tests/test_planner_fit_engine.py.

The build's automatic run keeps the planner switch at its default, off
(Q-103 A); these tests call the modules directly, so they need the switch
neither on nor off.
"""
import pytest

from apps.planner import wording
from apps.planner.plans import _SLOTS
from tests.planner_plan_fixtures import case_by_name

# Every number slot the plan's texts carry (ADR-004) and the page's own
# slots (the money warning's month, a type's name, the range and the
# "about more" numbers), for the wording-format check below.
FULL_SLOTS = {
    **{slot: "1" for slot in _SLOTS},
    "month": "March 2026",
    "name": "Layers",
    "low": "1",
    "high": "1",
    "more": "about KES 1 to 2 more",
    "amount": "1",
    "unit": "m",
    "area": "1",
    "area_unit": "m",
}


@pytest.fixture
def clean_standin():
    from apps.planner import standin

    standin.reset()
    yield
    standin.reset()


def test_the_warning_is_still_komys_q057_text_word_for_word():
    from tests.test_planner_form import Q057

    assert wording.ENTRIES["warning"]["en"] == Q057


def test_every_wording_entry_formats_with_the_plan_slots():
    """No wording entry carries a slot the platform cannot fill (a typo
    would show a farmer an unfilled slot)."""
    for key, entry in wording.ENTRIES.items():
        for lang in ("en", "sw"):
            entry[lang].format(**FULL_SLOTS)


def test_the_standin_returns_slot_only_text(clean_standin):
    """ADR-004: the stand-in's text carries named number slots and no
    number of its own (step 1's two sections, TASK-019)."""
    from apps.planner import standin

    answers = case_by_name("fr002_example")
    for lang in ("en", "sw"):
        text = standin.record(answers, lang)
        assert "[space]" in text and "[money]" in text, lang
        assert "{birds}" in text and "{budget}" in text, lang
        assert not any(ch.isdigit() for ch in text), text
    assert standin.count() == 2


# ------------------------------------------------------ the slot fill

def test_fill_fills_every_text_the_page_uses():
    """Finding 6: step 1's texts fill from the slot numbers, and a
    needed-but-unsupplied slot raises a clear ValueError, never a KeyError
    500."""
    from apps.planner import plans

    outputs = {"land_length": "40", "land_width": "20", "asked_total": 300,
               "birds_total": 300, "budget": "2000000"}
    assert plans.fill(wording.text("standin_space", "en"), outputs, "en")
    assert plans.fill(wording.text("standin_money", "en"), outputs, "en")
    with pytest.raises(ValueError):
        plans.fill(wording.text("standin_space", "en"), {}, "en")
    with pytest.raises(ValueError):
        plans.fill(wording.text("standin_money", "en"), {"birds_total": 1}, "en")
