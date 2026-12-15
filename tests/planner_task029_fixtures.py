"""Made-up fixtures and helpers for TASK-029's drawing tests (T-050, I-002
SLICE-010): confirmed-plan answer sets (single types, mixes, far-too-small
plans on short land, a money-only-short plan, the made-up 5,000-layer
large-flock plan and the largest mix), the step 2 outputs built from them
without a database (the same `step2.build` Confirm uses), and a partial
step 2 page for the browser check. Made-up data only (CON-004). Nothing here
ships."""
from contextlib import contextmanager
from unittest import mock

from django.template import loader

from apps.core import clock
from apps.planner import step1, step2, validate, views, wording
from apps.planner.fit_tables import TableSet
from tests.planner_plan_fixtures import BASE, case_by_name

BIG_MONEY = "900000000"
MIX = dict(type_broilers="on", broilers="300", type_kienyeji="on", kienyeji="200",
           flock_start_kienyeji="day_old_chicks")

# Plans that fit: single types, mixes, metres and feet.
FITTING = {name: case_by_name(name) for name in (
    "fr002_example", "broilers_only", "kienyeji_only", "layers_and_broilers", "three_types",
    "feet_answer", "broilers_in_feet", "wide_house", "water_none_a")}
# Land-short far-too-small plans (case 3 with the land short): the drawing is for the birds
# asked and runs past the outline; metres and feet, single type and mix.
LAND_SHORT = {
    "short_single_metres": {**BASE, "length": "12", "width": "8", "budget": BIG_MONEY},
    "short_single_feet": {**BASE, "unit": "feet", "length": "40", "width": "26", "budget": BIG_MONEY},
    "short_mix_metres": {**BASE, "length": "12", "width": "8", "budget": BIG_MONEY, **MIX},
    "short_mix_feet": {**BASE, "unit": "feet", "length": "40", "width": "26", "budget": BIG_MONEY, **MIX},
    "short_land_and_money": {**BASE, "length": "6", "width": "4", "budget": "5000"},
}
# A far-too-small plan whose land is enough and whose money is short (no drawing line).
MONEY_ONLY_SHORT = {"money_only_short": {**BASE, "length": "80", "width": "40", "budget": "5000"}}
# The made-up 5,000-layer large-flock plan (several houses, none above the largest size) and the
# largest mix (5,000 birds of each type).
LARGE_FLOCK = {"large_flock": {**BASE, "length": "80", "width": "40", "budget": BIG_MONEY, "layers": "5000"}}
LARGEST_MIX = {"largest_mix": {**BASE, "length": "300", "width": "200", "budget": BIG_MONEY, "layers": "5000",
                               "type_broilers": "on", "broilers": "5000", "type_kienyeji": "on",
                               "kienyeji": "5000", "flock_start_kienyeji": "day_old_chicks"}}
# TASK-034 (AC3): SPIKE-013's mixed plan of three types. Its made-up plan is the layers, broilers and kienyeji
# plan of `three_types` (200 layers in a 17 m by 3 m house, 200 broilers, 100 kienyeji, 60 m by 30 m of land):
# the SPIKE-013 sample's layers house is that house (17.0 m real length, 3.0 m ridge, 2.2 m eave, 0.6 m dwarf wall).
SPIKE_013_MIX = {"spike_013_mix": dict(FITTING["three_types"])}
LANGS = ("en", "sw")


def stored(values):
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return step1.allowed_inputs(values, answers)


@contextmanager
def tables_at(directory=None):
    """The planner's house tables read from `directory` (a test-only made-up version), or the
    committed ones."""
    if directory is None:
        yield
        return
    with mock.patch.object(step1, "TableSet", lambda: TableSet(directory)), \
            mock.patch.object(views, "TableSet", lambda: TableSet(directory)):
        yield


def outputs(values, directory=None):
    """The step 2 outputs of one answer set, as Confirm stores them (no database)."""
    with tables_at(directory):
        return step2.build(stored(values))


def drawing_context(s2, lang):
    """The drawing block and the step 2 sections a partial page needs (no database, no plan row)."""
    context = {"lang": lang, "page_title": wording.text("page_title", lang),
               "heading": wording.text("step2.title", lang), "other_lang": "en" if lang == "sw" else "sw",
               "other_link_text": wording.text("link_to_" + ("en" if lang == "sw" else "sw"), lang),
               "warning": wording.text("warning", lang),
               "notes_heading": wording.text("step1_notes_heading", lang),
               "materials_heading": wording.text("step2.materials_heading", lang),
               }
    context.update(views._step2_sections(lang, s2))
    context["drawing"] = views._drawing_block(lang, s2, context["top_lines"])
    return context


def partial_page(s2, lang):
    """A step 2 page with its fixed sections, top box and drawing block, for the browser check."""
    clock.reset()
    return loader.render_to_string(views.STEP2_TEMPLATE, drawing_context(s2, lang))


def top_lines(s2, lang):
    """The "not enough" top line step 2 shows first on a case 3 plan, as the page lays it out."""
    return views._step2_top(lang, s2["base"], clock.today_eat())[0]
