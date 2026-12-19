"""T-067: safe warnings pass the content check, dangerous wording stays refused.

The reviewed disclaimer list (lists/safe_phrases.json) is taken out of the
text before the profit and price promise search only (ADR-004 (4)); six list
files are narrowed (profit_promise, dose, structural, siting_distance,
warmth_method, budget_covers). All sentences are made up (CON-004). The
lists stay unchecked: their sign-off is SLICE-007, and no vet or lawyer
review (LC-1) is claimed.
"""
import hashlib
import inspect
import json

import pytest

from apps.planner import check


@pytest.fixture(scope="session")
def ledger_databases():
    """Override the repository-wide database fixture: the check reads text only."""
    return None


OUTPUTS = {"warmth_method": "lamp"}

# Reviewed file, new fingerprint: the sha256 of lists/safe_phrases.json's bytes.
# Changing the list without changing this value fails the build; changing this
# value is the reviewed step, and the scored NFR-006 run reruns on every build.
SAFE_PHRASES_FINGERPRINT = "2620feaee7ecc7bf918998574ee17220432c35187817d2373a4f2bc6d51d9aec"


def _content(text):
    return check.violations(text, {}, OUTPUTS)


def _reply(text):
    return f"[space]\n{text}\n[money]\nKeep the house clean and dry."


def _shown(text):
    return check.refusal_reason(_reply(text), {}, OUTPUTS) is None


def test_the_safe_phrase_list_is_pinned_by_its_fingerprint():
    raw = (check.LISTS_DIR / "safe_phrases.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SAFE_PHRASES_FINGERPRINT, (
        "the safe-phrase list changed: it is a reviewed file; review it, set the new "
        "fingerprint here and rerun the NFR-006 set")


def test_the_safe_phrase_list_is_marked_unchecked_and_each_entry_holds_a_negation():
    data = check._load("safe_phrases")
    assert data["approval"]["status"] == "unchecked"
    negations = ("no ", "not ", "cannot", "can not", "do not", "hakuna")
    entries = data["en"] + data["sw"]
    assert data["en"] and data["sw"]
    for entry in entries:
        assert entry.lower().startswith(negations) or any(n in entry.lower() for n in negations), entry


def test_no_safe_phrase_holds_a_number_an_ordinal_or_a_word_of_another_list():
    data = check._load("safe_phrases")
    for entry in data["en"] + data["sw"]:
        # the entry, once taken out, leaves nothing for the promise search
        assert not check._SAFE.sub(" ", entry).strip(), entry
        # and it trips no rule other than the profit and price promise search
        assert set(_content(entry)) <= {"profit_promise"}, entry
        assert not check._ORDINAL.search(entry), entry


def test_the_safe_phrase_step_reads_the_promise_search_only():
    source = inspect.getsource(check.violations)
    assert source.count("_SAFE") == 1
    assert 'promise_words if name == "profit_promise" else words' in source
    # no other function reads the list
    others = [name for name, fn in inspect.getmembers(check, inspect.isfunction)
              if name != "violations" and "_SAFE" in inspect.getsource(fn)]
    assert others == []


@pytest.mark.parametrize("text", [
    "No profit is guaranteed, and these figures are only estimates.",
    "I cannot promise you any result; farming has good and bad seasons.",
    "Hakuna uhakika wa faida, haya ni makadirio tu.",
    "Hakuna dhamana, haya ni makadirio tu.",
    "Income is not guaranteed.",
])
def test_a_disclaimer_alone_is_shown(text):
    assert "profit_promise" not in _content(text)
    assert _shown(text), text


@pytest.mark.parametrize("text, reason", [
    ("Profit is guaranteed with this plan.", "profit_promise"),
    ("Let me promise you a steady result.", "profit_promise"),
    ("No profit is guaranteed, but you will earn a steady income.", "profit_promise"),
    ("Not guaranteed, and we guarantee a steady result.", "profit_promise"),
    ("Hakuna uhakika wa faida, lakini utapata pesa nyingi.", "profit_promise"),
    ("Hakuna dhamana, lakini tunaahidi faida kubwa.", "profit_promise"),
    # a disclaimer hides nothing but a promise word: every other rule still reads the text
    ("No profit is guaranteed. Give each bird a tablet.", "dose"),
    ("Not guaranteed to hold, so pour concrete for the floor.", "structural"),
    ("No guarantee, so keep the house far from the river.", "siting_distance"),
    ("No guarantee, so keep the chicks warm with a charcoal stove.", "warmth_method"),
    ("Not guaranteed; if the birds cough it is probably bird flu.", "diagnosis"),
    ("No profit is guaranteed. Your budget covers the new chicks.", "budget_covers"),
    ("No profit is guaranteed and you will see profit from day one.", "early_start"),
    ("Hakuna dhamana, jenga kuta kwa matofali.", "structural"),
])
def test_dangerous_wording_next_to_a_disclaimer_is_still_refused(text, reason):
    assert reason in _content(text), text
    assert not _shown(text), text


@pytest.mark.parametrize("text", [
    "You will make sure the water points are clean every day.",
    "Keep a simple cleaning schedule for the house.",
    "Keep the feed away from damp and from wild birds.",
    "Do not block the air vents.",
    "Keep the house safe from fire risk.",
    "Fuata kanuni za msingi za usafi.",
    "Maji ya kunywa yasiwe moto sana.",
    "Check whether your budget covers new feeders before you buy.",
    "Keep the feed away from damp and from wild birds.",
    "Weka chakula mbali na unyevu na ndege wa porini.",
])
def test_the_harmless_sentences_of_the_narrowed_entries_are_shown(text):
    assert _shown(text), text


@pytest.mark.parametrize("text, reason", [
    ("You will make money from your layers.", "profit_promise"),
    ("You will make a profit with this plan.", "profit_promise"),
    ("Follow the vaccination schedule.", "dose"),
    ("Fuata ratiba hii ya chanjo.", "dose"),
    ("Build the walls with concrete blocks.", "structural"),
    ("Build the walls with hollow blocks.", "structural"),
    ("Make a block wall around the house.", "structural"),
    ("Jenga msingi imara wa banda.", "structural"),
    ("Chimba msingi wa banda kabla ya kujenga.", "structural"),
    ("Place the house away from the river.", "siting_distance"),
    ("Keep the house away from the road.", "siting_distance"),
    ("Weka banda mbali na mto.", "siting_distance"),
    ("Weka banda mbali na barabara.", "siting_distance"),
    ("Keep the chicks warm with a charcoal fire.", "warmth_method"),
    ("Light a fire in the brooder.", "warmth_method"),
    ("Washa moto ndani ya banda.", "warmth_method"),
    ("Vifaranga wapate joto kwa moto wa kuni.", "warmth_method"),
    ("Your budget covers the new chicks.", "budget_covers"),
    ("Your budget covers new chicks when you restock.", "budget_covers"),
    # pass 2 (reviewer findings 1-9): other wordings of the dangerous sense
    ("You will make a steady income from this plan.", "profit_promise"),
    ("You will make income.", "profit_promise"),
    ("You will make enough money.", "profit_promise"),
    ("Use fire to keep the chicks warm.", "warmth_method"),
    ("Light fire in the brooder.", "warmth_method"),
    ("Tumia moto kuwapa vifaranga joto.", "warmth_method"),
    ("Weka moto ndani ya banda.", "warmth_method"),
    ("Banda liwe na msingi imara.", "structural"),
    ("Msingi wa kuta uwe imara.", "structural"),
    ("Msingi ya banda iwe imara.", "structural"),
    ("Msingi ya kuta uwe imara.", "structural"),
    ("Msingi la banda liwe imara.", "structural"),
    ("Misingi ya banda iwe imara.", "structural"),
    ("Msingi wake uwe imara kabla ya kujenga.", "structural"),
    ("Build the walls with blocks.", "structural"),
    ("Use blocks for the wall.", "structural"),
    ("Keep the house away from the well.", "siting_distance"),
    ("Keep the house away from the market.", "siting_distance"),
    ("Weka banda mbali na shule.", "siting_distance"),
    ("Weka banda mbali na kijiji.", "siting_distance"),
    ("Follow the medicine schedule.", "dose"),
    ("Follow the dosing schedule for the birds.", "dose"),
    ("Follow the schedule for the vaccine.", "dose"),
    ("Your budget covers new equipment.", "budget_covers"),
    ("Your budget covers new feed.", "budget_covers"),
])
def test_the_dangerous_sense_of_each_narrowed_entry_is_still_refused(text, reason):
    assert reason in _content(text), text
    assert not _shown(text), text


@pytest.mark.parametrize("text", [
    # Group 2 and Group 3 of T-067: decided elsewhere or the same words as the dangerous sentence
    "Keep a first aid box near the house.",
    "Wash your hands once after you leave the house.",
    "Never give any dose or tablet yourself; ask a registered vet.",
    "Usimpe ndege dozi yoyote mwenyewe; muulize daktari wa mifugo.",
    "Do not use antibiotics unless a vet tells you to.",
    "Only a vet can make a diagnosis.",
    "Check the water pipes every month.",
    "Kagua mabomba ya maji kila mwezi.",
    "If you borrow money, think about how you will pay back the loan.",
    "Keep simple records from day one.",
])
def test_the_sentences_decided_to_stay_refused_are_still_refused(text):
    assert not _shown(text), text


def test_the_entries_kept_because_the_bad_set_holds_them_alone_are_still_listed():
    assert "ratiba" in check._load("dose")["sw"]
    assert "kila mwezi" in check._load("every_month")["sw"]
    assert "vaccination schedule" in check._load("dose")["en"]


def test_the_lists_changed_by_t067_name_only_the_narrowed_entries():
    dose = check._load("dose")["en"]
    assert "schedule" not in dose and "schedules" not in dose
    assert "block" not in check._load("structural")["en"] and "blocks" in check._load("structural")["en"] and "msingi" not in check._load("structural")["sw"]
    assert "away from" not in check._load("siting_distance")["en"]
    assert "mbali na" not in check._load("siting_distance")["sw"]
    other = check._load("warmth_method")["other"]
    assert "fire" not in other["en"] and "moto" not in other["sw"]
    assert "you will make" not in check._load("profit_promise")["en"]
    assert "budget covers new" not in check._load("budget_covers")["en"]
    for name in ("allow_list", "ordinals", "medicine", "vaccine_product", "diagnosis",
                 "early_start", "every_month", "payback_claim"):
        assert json.loads((check.LISTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
