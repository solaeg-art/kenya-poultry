"""TASK-015 (T-033) AC6: the copy, the wordings and the reading. Every new
FR-009 entry exists in English and Swahili, made up and marked unapproved,
uses only the slots its line supplies, and stays apart from the plan's
wording list; the removed entries are gone; a crafted value never reaches
a response body, a log line or a stored row; the evidence lists every
entry. Made-up values only (CON-004).
"""
import inspect
import logging
import re
from pathlib import Path
from string import Formatter

import pytest
from django.test import Client

from apps.core import policy
from apps.core.models import Alert
from apps.planner import plans, refusals, standin, tables, validator, wording
from apps.planner.models import InvalidInputCount, LimitsCount, OutcomeCount, Plan
from tests.planner_limits_helpers import clean_overrides  # noqa: F401

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
LENGTH_SLOTS = {"low", "high"}
SLOTS = {
    "fr009_heading": set(), "fr009_length_metres": LENGTH_SLOTS, "fr009_length_feet": LENGTH_SLOTS,
    "fr009_width_metres": LENGTH_SLOTS, "fr009_width_feet": LENGTH_SLOTS,
    "fr009_land_metres": {"longer", "shorter"}, "fr009_land_feet": {"longer", "shorter"},
    "fr009_budget_choice": set(), "fr009_budget_band": {"band"}, "fr009_layers": LENGTH_SLOTS,
    "fr009_length_no_range": set(), "fr009_width_no_range": set(), "fr009_land_no_range": set(),
    "fr009_budget_band_no_range": set(), "fr009_layers_no_range": set(), "fr009_form_unreadable": set(),
}
EVIDENCE = Path(__file__).resolve().parent.parent / "docs" / "evidence" / "TASK-015-evidence.md"


def test_the_sixteen_new_entries_exist_in_both_languages_and_use_only_their_slots():
    assert set(wording.REFUSAL_ENTRIES) == set(SLOTS) and len(SLOTS) == 16
    for key, allowed in SLOTS.items():
        for lang in LANGS:
            text = wording.refusal_text(key, lang)
            assert text.strip(), (key, lang)
            slots = {name for _, name, _, _ in Formatter().parse(text) if name is not None}
            assert slots == allowed, (key, lang, slots)
            text.format(**{name: "1" for name in allowed})  # fills with no other slot
        assert wording.refusal_text(key, "en") != wording.refusal_text(key, "sw"), key


def test_the_entries_are_made_up_and_marked_unapproved():
    assert wording.REFUSAL_DATA["approval"]["status"] == "unapproved"
    assert "made-up" in wording.REFUSAL_DATA["approval"]["note"].lower()
    assert "Made-up" in wording.REFUSAL_DATA["approval"]["note"]


def test_the_plan_wording_list_is_unchanged_but_for_the_two_removed_entries():
    assert not [key for key in wording.ENTRIES if key.startswith("fr009_")]
    assert "choice_under_200k" not in wording.ENTRIES and "message_inputs_do_not_fit" not in wording.ENTRIES
    assert set(wording.REFUSAL_ENTRIES).isdisjoint(wording.ENTRIES)
    assert sorted(plans._SLOTS) == sorted([
        "land_length", "land_width", "house_length", "house_width", "birds", "target", "feed_kg",
        "water_l", "storage_l", "brooder_m2", "warmth_weeks", "young_feed_g", "vent_opening_m"])


def test_the_english_lines_match_requirements_v014s_own_examples():
    assert wording.refusal_text("fr009_heading", "en") == (
        "Some answers do not fit the rules, so the planner makes no plan:")
    assert wording.refusal_text("fr009_length_metres", "en").format(low="3", high="30") == (
        "Length: must be from 3 to 30 metres.")
    assert wording.refusal_text("fr009_land_metres", "en").format(longer="8", shorter="4") == (
        "Land size: too small for the house and the other places the plan needs. "
        "The smallest land the planner can plan for here is about 8 by 4 metres.")
    assert wording.refusal_text("fr009_budget_choice", "en") == "Budget: choose one of the listed budgets."
    assert wording.refusal_text("fr009_budget_band", "en").format(band="<band>") == (
        "Budget: the planner cannot plan for this budget. The smallest budget it can plan for is <band>.")


def test_the_copy_file_is_made_up_unchecked_and_names_the_tables_and_fingerprints_it_matches():
    text = validator.COPY_FILE.read_text(encoding="utf-8")
    assert "made-up" in text.lower() and "UNCHECKED" in text
    copy = validator.load_copy()
    assert copy.checked is False
    for name in validator.ENGINE_TABLES:
        loaded = tables.load_table(name)
        assert copy.checked_against[name] == (loaded.version, loaded.fingerprint)
    assert copy.signoff["list"] == "LP-P1" and copy.signoff["status"] == "unchecked"


def test_the_composing_step_takes_no_submitted_value():
    assert list(inspect.signature(refusals.compose).parameters) == ["judgement", "lang"]
    source = inspect.getsource(refusals.compose)
    assert "values" not in source and "request" not in source and "POST" not in source
    judged = refusals.Judgement(refusals.REFUSED, lines=[
        {"answer": "length", "unit": "metres", "numbers": {"low": "3", "high": "30"}}])
    assert refusals.compose(judged, "en") == [
        wording.refusal_text("fr009_heading", "en"), "Length: must be from 3 to 30 metres."]


VALID = {
    "length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
    "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
    "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
    "ground": "flat_dry", "experience": "first_time",
}
MARKUP = '<script>alert("x7q")</script>'


@pytest.fixture
def planner_on(settings, monkeypatch, clean_overrides):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    yield


@pytest.mark.parametrize("change,echoed", [
    ({"length": "123456.789"}, ["123456", "789"]),
    ({"width": "98765.4321"}, ["98765", "4321"]),
    ({"layers": "77777.77"}, ["77777"]),
    ({"layers": MARKUP}, ["x7q", "<script>"]),
    ({"budget_band": MARKUP}, ["x7q", "<script>"]),
    ({"county": MARKUP}, ["x7q", "<script>"]),
    ({"unit": MARKUP}, ["x7q", "<script>"]),
    ({"ground": MARKUP}, ["x7q", "<script>"]),
    ({"length": MARKUP, "width": MARKUP, "layers": MARKUP, "budget_band": MARKUP}, ["x7q", "<script>"]),
])
@pytest.mark.parametrize("lang", LANGS)
def test_a_typed_number_or_crafted_value_appears_in_no_body_log_line_or_stored_row(
        planner_on, caplog, change, echoed, lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    with caplog.at_level(logging.DEBUG):
        response = Client().post(f"/planner/{lang}/submit/", {**VALID, **change, "form_token": token})
    body = response.content.decode()
    assert response.status_code == 200 and wording.text("plan_title", lang) not in body
    rows = " ".join(
        str(model.objects.values()[:]) for model in (InvalidInputCount, LimitsCount, OutcomeCount, Alert))
    with policy.system_scope("planner test: reading plans"):
        assert Plan.objects.count() == 0
    for fragment in echoed:
        assert fragment not in body, fragment
        assert fragment not in caplog.text, fragment
        assert fragment not in rows, fragment
    assert token not in caplog.text


def test_the_evidence_lists_every_new_entry_in_both_languages():
    evidence = EVIDENCE.read_text(encoding="utf-8")
    for key in SLOTS:
        for lang in LANGS:
            assert wording.refusal_text(key, lang) in evidence, (key, lang)
        assert f"`{key}`" in evidence
    assert "choice_under_200k" in evidence and "message_inputs_do_not_fit" in evidence  # the removed ones
