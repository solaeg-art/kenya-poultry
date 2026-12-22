"""TASK-044 (T-073, I-002 SLICE-017): the check returns its first refusal reason
in the fixed order, gives tests and the later VER-039 run what they need, keeps
nothing in the live planner, and leaves Claude's instructions unchanged
(ADR-004 "Outcome and reasons", DEC-045 Option A).

AC1 one made-up reply per reason, and the order of two faults;
AC2 the "entry across a line" reporting rule (reporting only, never a letting-through);
AC3 the caller data: the refused ordinal with its neighbouring word, the passed
    ordinals of a shown reply with their time words;
AC4 nothing is stored, counted or logged by the live planner beyond the FR-012 counts;
AC5 both instruction texts and the request stay byte-identical, a list change moves nothing;
AC6 the shipped (empty) lists: every outcome of the NFR-006 set agrees with its reason.

The made-up test list (FR-003's proposed first entries) lives only in tests
(`tests/planner_t072_madeup_lists.py`, imported, never edited); so do the made-up
allow-list entry "once the" and the made-up slot list with a single-case slot.
Offline, made-up text only (CON-004).
"""
import hashlib
import itertools
import json
import logging
import re
import time
from pathlib import Path

import pytest
from django.apps import apps as django_apps
from django.test import Client

from apps.core import clock, policy
from apps.planner import check, client, limits, plans, standin, step1, validate, wording
from apps.planner.fit_tables import TableSet
from apps.planner.models import OutcomeCount, Plan, Step2Count
from tests import planner_t072_madeup_lists as madeup
from tests.planner_plan_fixtures import BASE, case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
VALUES = case_by_name("fr002_example")
ROOT = Path(check.__file__).resolve().parents[2]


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


@pytest.fixture
def folder(tmp_path):
    return madeup.write(tmp_path)


@pytest.fixture
def use(folder, monkeypatch):
    """Point the check at the made-up list (the release always reads the shipped folder)."""
    monkeypatch.setattr(check, "REVIEWED_DIR", folder)
    return folder


@pytest.fixture
def entry_once_the(monkeypatch):
    """The made-up allow-list entry "once the" (AC2); the shipped list is not touched."""
    monkeypatch.setattr(check, "_ALLOWED", check._phrase(["once the"], gap=r"[ \t]+"))


def _outputs():
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(VALUES, low, high)
    assert not failing, failing
    return step1.claude_outputs(step1.build(answers))


def _reply(space, money=None, lang="en"):
    money = money or wording.text("standin_money", lang)
    return f"[space]\n{space}\n[money]\n{money}"


def _report(text, lang="en", **more):
    return check.refusal_report(_reply(text, lang=lang), VALUES, _outputs(), lang, **more)


def _reason(text, lang="en", **more):
    return _report(text, lang, **more).reason


def _variant(tmp_path, lang, group):
    """A made-up list folder whose trigger list lacks one group in one language."""
    triggers = [e for e in madeup.trigger_entries()
                if not (e["language"] == lang and e.get("group") == group)]
    where = tmp_path / f"no_{lang}_{group}"
    where.mkdir()
    return madeup.write(where, triggers=triggers)


# ================================================================== AC1

# One made-up section text per reason, in both languages (every one is
# refused for that reason alone, under the made-up test list).
TEXTS = {
    "promise": {"en": "You will get a guaranteed profit.", "sw": "Utapata faida ya uhakika."},
    "payback_or_timing_claim": {"en": "The plan pays for itself.", "sw": "Mpango unajilipa wenyewe."},
    "structural": {"en": "Use a concrete floor.", "sw": "Tumia sakafu ya zege."},
    "siting": {"en": "Keep it away from the road.", "sw": "Weka kuku mbali na barabara."},
    "warmth": {"en": "Chicks need a charcoal stove.", "sw": "Tumia jiko la mkaa."},
    "medicine_or_dose": {"en": "Follow the vaccination schedule from your vet.",
                         "sw": "Fuata ratiba ya chanjo ya daktari wako."},
    "banned_term": {"en": "Send it by WhatsApp.", "sw": "Tuma kwa WhatsApp."},
    "number": {"en": "The house holds 135 birds.", "sw": "Banda linabeba kuku 135."},
}
ORDINALS = {  # the sub-reasons (a) to (d); (e) needs a list with a closed gate (below)
    "a": {"en": "Collect the first eggs.", "sw": "Kusanya mayai ya kwanza."},
    "b": {"en": "Sell every sixth week.", "sw": "Uza mayai kila mwezi wa tano."},
    "c": {"en": "Give the vaccine in the fourth week.", "sw": "Toa dawa wiki ya pili."},
    "d": {"en": "Hens keep laying until the fifth month.",
          "sw": "Kuku waliochoka wauzwe mwezi wa tano."},
}
# the four lists of reason 5 and the three of reason 4 each reach their own reason
GROUPED = {
    "payback_or_timing_claim": {
        "en": ["The plan pays for itself.", "The budget covers new chicks.",
               "You earn this month after month.", "Profit comes from the very start."],
        "sw": ["Mpango unajilipa wenyewe.", "Bajeti inatosha vifaranga vipya.",
               "Utapata hii kila mwezi.", "Faida inaanza tangu mwanzo kabisa."]},
    "medicine_or_dose": {
        "en": ["Give the antibiotic to the chicks.", "Give the Newcastle vaccine.",
               "Give a dose of the tablet.", "The chick has coccidiosis."],
        "sw": ["Wape vifaranga antibiotiki.", "Wape chanjo ya newcastle.", "Mpe dozi.",
               "Kuku ana mafua ya ndege."]},
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("reason", sorted(TEXTS))
def test_ac1_one_reply_per_reason_returns_exactly_that_reason(use, reason, lang):
    text = TEXTS[reason][lang]
    assert _reason(text, lang) == reason, text
    # and is withheld by the check the live planner runs
    with pytest.raises((check.Unparsed, check.Withheld)):
        check.check_reply(_reply(text, lang=lang), VALUES, _outputs(), lang)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("reason", sorted(GROUPED))
def test_ac1_every_list_of_a_grouped_reason_gives_that_reason(use, reason, lang):
    for text in GROUPED[reason][lang]:
        assert _reason(text, lang) == reason, text


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("sub", sorted(ORDINALS))
def test_ac1_an_ordinal_returns_the_reason_ordinal_with_its_sub_reason(use, sub, lang):
    report = _report(ORDINALS[sub][lang], lang)
    assert (report.reason, report.ordinal_reason) == ("ordinal", sub), ORDINALS[sub][lang]


@pytest.mark.parametrize("lang,text", [("en", "Sell your broilers in the fourth week."),
                                       ("sw", "Uza mayai mwezi wa tano.")])
def test_ac1_an_ordinal_timing_with_the_gate_closed_is_sub_reason_e(tmp_path, lang, text):
    shut = _variant(tmp_path, lang, "restocking")
    report = _report(text, lang, directory=shut)
    assert (report.reason, report.ordinal_reason) == ("ordinal", "e")
    # the same text with the full made-up list is shown
    full = tmp_path / "full"
    full.mkdir()
    assert _report(text, lang, directory=madeup.write(full)).reason is None


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_reply_that_does_not_parse_is_layout_and_a_refusing_character_is_layout(lang):
    plain = {"en": "The land holds many birds.", "sw": "Eneo lina kuku wengi."}[lang]
    assert check.refusal_reason(plain, VALUES, _outputs(), lang) == "layout"
    for bad in ("Keep the h\u200bouse clean.", "Keep the house cl\u0435an.",  # zero-width; Cyrillic e
                "Keep the house\u202e clean."):
        assert _reason(bad, lang) == "layout", repr(bad)


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_slot_not_on_the_list_is_unlisted_slot(lang):
    reply = "[space]\nHolds {chickens} birds.\n[money]\nMoney."
    assert check.refusal_reason(reply, VALUES, _outputs(), lang) == "unlisted_slot"
    # a listed slot the plan does not supply is also an unlisted slot
    reply = "[space]\nHolds {birds} birds.\n[money]\nMoney."
    assert check.refusal_reason(reply, VALUES, {}, lang) == "unlisted_slot"


from apps.planner import list_review  # noqa: E402

# a made-up slot list: the real one with one made-up single-case slot added
SINGLE = {**list_review.slot_list(), "lone": {"source": "money_count", "fill": "single_case"}}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_the_fill_step_raises_the_lone_value_reason_with_a_made_up_slot_list(lang):
    reply = _reply("You keep {birds} birds and the profit is {lone}.", lang=lang)
    report = check.refusal_report(reply, VALUES, _outputs(), lang, slots=SINGLE)
    assert report.reason == "lone_value"
    # a made-up slot list without the single-case slot shows the same reply with its slot filled
    fine = {**SINGLE, "lone": {"source": "money_count", "fill": "three_case"}}
    assert check.refusal_report(reply, VALUES, _outputs(), lang, slots=fine).reason != "lone_value"
    # and the real slot list holds no single-case slot, so no real reply can raise it
    assert list_review.slot_list_problems() == [] and check._lone_slots() == set()


def test_ac1_the_lone_value_comes_after_every_other_reason():
    text = "You keep {birds} birds and the profit is {lone}. Use a concrete floor."
    report = check.refusal_report(_reply(text), VALUES, _outputs(), slots=SINGLE)
    assert report.reason == "structural"
    # an unlisted slot (a slot the list does not hold) is still earlier
    text = "You keep {birds} birds, {chickens}, and the profit is {lone}."
    assert check.refusal_report(_reply(text), VALUES, _outputs(), slots=SINGLE).reason == "unlisted_slot"


def test_ac1_the_reasons_are_the_thirteen_of_the_design_in_the_fixed_order():
    assert check.REASONS == (
        "layout", "unlisted_slot", "ordinal", "entry_across_a_line", "number", "promise",
        "payback_or_timing_claim", "structural", "siting", "warmth", "medicine_or_dose",
        "banned_term", "lone_value")


CONTENT_ORDER = ["ordinal", "number", "promise", "payback_or_timing_claim", "structural",
                 "siting", "warmth", "medicine_or_dose", "banned_term"]


def _one(reason, lang):
    return ORDINALS["a"][lang] if reason == "ordinal" else TEXTS[reason][lang]


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_reply_with_two_faults_returns_the_earlier_one_in_the_order(use, lang):
    for first, second in itertools.combinations(CONTENT_ORDER, 2):
        for texts in ((_one(first, lang), _one(second, lang)), (_one(second, lang), _one(first, lang))):
            assert _reason(" ".join(texts), lang) == first, (first, second)
    # the faults may also stand in different sections: the order is the reply's, not a section's
    reply = _reply(_one("banned_term", lang), money=_one("number", lang), lang=lang)
    assert check.refusal_reason(reply, VALUES, _outputs(), lang) == "number"
    # layout beats everything, an unlisted slot beats everything after it
    everything = _one("ordinal", lang) + " " + _one("number", lang) + " " + _one("promise", lang)
    assert check.refusal_reason(everything, VALUES, _outputs(), lang) == "layout"
    assert check.refusal_reason(
        f"[space]\n{everything} {{chickens}}\n[money]\nMoney.", VALUES, _outputs(), lang) == "unlisted_slot"


def test_ac1_the_entry_across_a_line_reason_sits_between_ordinal_and_number(use, entry_once_the):
    across = "Feed them once\nthe chicks arrive."
    assert _reason(across) == "entry_across_a_line"
    assert _reason(across + " " + ORDINALS["a"]["en"]) == "ordinal"
    assert _reason(across + " " + TEXTS["number"]["en"]) == "entry_across_a_line"
    assert _reason(across + " " + TEXTS["promise"]["en"]) == "entry_across_a_line"
    assert _reason(TEXTS["number"]["en"] + " " + TEXTS["promise"]["en"]) == "number"


def test_ac1_a_reply_that_is_fine_has_no_reason(use):
    for lang in LANGS:
        report = _report({"en": "Keep the house clean and dry.",
                          "sw": "Weka banda safi na kavu."}[lang], lang)
        assert report == check.Report(None)
        assert check.refusal_reason(_reply("Keep it dry.", lang=lang), VALUES, _outputs(), lang) is None


def test_ac1_the_reason_names_the_kept_tests_read_are_unchanged():
    for name in ("layout", "unlisted_slot", "ordinal", "number"):
        assert name in check.REASONS
    assert "listed_word_or_phrase" not in check.REASONS
    found = check.violations("Third, keep 135 birds on the vaccination schedule.", VALUES, _outputs())
    assert isinstance(found, list) and found[:2] == ["ordinal", "number"] and "dose" in found


# ================================================================== AC2

def test_ac2_an_entry_split_by_a_line_break_is_reported_as_such_and_withheld(use, entry_once_the):
    split = "Feed them once\nthe chicks arrive."
    assert _reason(split) == "entry_across_a_line"
    with pytest.raises((check.Unparsed, check.Withheld)):
        check.check_reply(_reply(split), VALUES, _outputs(), "en")
    # still read as a number by the check itself: nothing is let through by the label
    assert "number" in check.violations(split, VALUES, _outputs())
    # the same text with the entry on one line and no other fault is shown
    one_line = "Feed them once the chicks arrive."
    assert _reason(one_line) is None
    assert check.check_reply(_reply(one_line), VALUES, _outputs(), "en")


def test_ac2_a_promise_split_across_a_line_is_the_promise_reason_not_the_entry_reason(use, entry_once_the):
    for text in ("No profit is\nguaranteed.", "No profit is guaranteed\nis wrong, and no income is\nguaranteed."):
        assert _reason(text) == "promise", text
    for lang, text in (("sw", "Hakuna\nuhakika wa faida."), ("sw", "hakuna\ndhamana.")):
        assert _reason(text, lang) == "promise", text
    # the same words on one line are the safe phrase and are shown
    assert _reason("No profit is guaranteed.") is None


@pytest.mark.parametrize("lang,text,one_line", [
    ("en", "Report it at\nonce.", "Report it at once."),
    ("sw", "Ripoti mara\nmoja.", "Ripoti mara moja."),
])
def test_ac2_a_shipped_allow_list_entry_split_by_a_line_break_is_reported_the_same_way(
        use, lang, text, one_line):
    assert _reason(text, lang) == "entry_across_a_line"
    assert _reason(one_line, lang) is None


def test_ac2_an_ordinal_phrase_split_across_a_line_is_the_entry_reason(use):
    assert _reason("Keep a first\naid box near the house.") == "entry_across_a_line"
    assert _reason("Keep a first aid box near the house.") is None
    assert _reason("Weka sanduku la huduma ya\nkwanza.", "sw") == "entry_across_a_line"
    assert _reason("Weka sanduku la huduma ya kwanza.", "sw") is None


def test_ac2_the_label_never_changes_whether_a_text_is_shown(use, entry_once_the):
    texts = ["Feed them once\nthe chicks arrive.", "Report it at\nonce.", "Keep a first\naid box here.",
             "Feed them once\nthe chicks arrive. Collect the first eggs.",
             "Feed them once\nthe chicks arrive. The house holds 135 birds."]
    for text in texts:
        outputs = _outputs()
        shown = True
        try:
            check.check_reply(_reply(text), VALUES, outputs, "en")
        except (check.Unparsed, check.Withheld):
            shown = False
        assert not shown, text
        assert check.violations(text, VALUES, outputs), text


# ================================================================== AC3

def test_ac3_a_refused_ordinal_under_a_returns_it_with_its_neighbouring_word(use):
    report = _report("Collect the first eggs.")
    assert (report.reason, report.ordinal_reason, report.ordinal, report.neighbour) == (
        "ordinal", "a", "first", "eggs")
    assert report.passed == ()


def test_ac3_a_swahili_a_refusal_returns_the_ordinal_and_the_word_before_its_concord(use):
    report = _report("Kusanya mayai ya kwanza.", "sw")
    assert (report.reason, report.ordinal_reason, report.ordinal, report.neighbour) == (
        "ordinal", "a", "kwanza", "mayai")
    report = _report("Chukua kuku wa tano leo.", "sw")
    assert (report.ordinal_reason, report.ordinal, report.neighbour) == ("a", "wa tano", "kuku")


def test_ac3_no_neighbour_is_returned_where_there_is_none_on_that_side(use):
    assert _report("Collect the first.").neighbour is None
    assert _report("Collect {birds} first {birds}.").neighbour is None
    assert _report("Ya kwanza.", "sw").neighbour is None
    assert _report("Done. Ya kwanza.", "sw").neighbour is None
    # only an (a) refusal carries the neighbour
    assert _report("Sell every sixth week.").neighbour is None


def test_ac3_a_shown_reply_returns_each_passed_ordinal_with_its_time_word(use):
    report = _report("Sell your broilers in the fourth week.")
    assert report.reason is None and report.passed == (("fourth", "week"),)
    both = _report("Sell your broilers in the fourth week and your eggs in the fifth month.")
    assert both.passed == (("fourth", "week"), ("fifth", "month"))
    sw = _report("Uza mayai mwezi wa tano.", "sw")
    assert sw.reason is None and sw.passed == (("wa tano", "mwezi"),)


def test_ac3_a_reply_with_no_ordinal_returns_none(use):
    report = _report("Keep the house clean and dry.")
    assert report == check.Report(None, None, None, None, ())
    assert report.passed == ()


def test_ac3_the_passed_ordinals_of_both_sections_are_returned_in_order(use):
    reply = _reply("Sell in the fourth week.", money="Pay in the fifth month.")
    # (the money section holds a trigger word, so that ordinal is withheld, not passed)
    assert check.refusal_report(reply, VALUES, _outputs()).reason == "ordinal"
    reply = _reply("Sell in the fourth week.", money="Look again in the fifth month.")
    report = check.refusal_report(reply, VALUES, _outputs())
    assert report.reason is None and report.passed == (("fourth", "week"), ("fifth", "month"))


def test_ac3_the_data_is_returned_only_to_a_caller_that_asks(use):
    assert check.check_reply(_reply("Sell your broilers in the fourth week."), VALUES, _outputs(), "en")
    assert check.refusal_reason(_reply("Collect the first eggs."), VALUES, _outputs()) == "ordinal"


# ================================================================== AC4

VISIT = "zorblat"  # a made-up word no stored text may hold


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _plain(page):
    import html
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _row(token):
    with policy.system_scope("planner test: reading the row"):
        return Plan.objects.get(token_hash=plans.token_hash(token))


def _rows():
    with policy.system_scope("planner test: counting plan rows"):
        return list(Plan.objects.all())


def _tables_text():
    """Everything the planner keeps in its own tables, as text."""
    out = []
    for model in django_apps.get_app_config("planner").get_models():
        manager = model.objects
        with policy.system_scope("planner test: reading every row"):
            for row in manager.all():
                out.append(repr({f.name: getattr(row, f.name) for f in row._meta.concrete_fields}))
    return "\n".join(out)


class _Spy:
    """Records any call of the check's reporting functions during the live path."""

    def __init__(self, monkeypatch):
        self.calls = []
        for name in ("refusal_report", "refusal_reason", "judge_ordinals", "ordinal_subreason"):
            real = getattr(check, name)
            monkeypatch.setattr(check, name, self._wrap(name, real))

    def _wrap(self, name, real):
        def spy(*args, **kwargs):
            self.calls.append(name)
            return real(*args, **kwargs)
        return spy


WITHHELD_REPLIES = [  # made-up replies each refused with its own reason, each holding VISIT
    ("ordinal", f"Collect the first {VISIT}s."),
    ("number", f"The {VISIT} house holds 135 birds."),
    ("promise", f"You will get a guaranteed {VISIT} profit."),
    ("structural", f"Use a concrete {VISIT} floor."),
]


def _base_values():
    return {k: v for k, v in BASE.items() if v != ""}


def _scan_files(since):
    """The files under the project folder written since `since` (caches, .git
    and the test folder's own scratch space left out)."""
    skip = {"__pycache__", ".git", ".pytest_cache", "node_modules", ".mypy_cache"}
    found = []
    for path in ROOT.rglob("*"):
        if skip & set(path.relative_to(ROOT).parts) or not path.is_file():
            continue
        if path.stat().st_mtime >= since and path.suffix in (".log", ".txt", ".json", ".csv", ".db", ".sqlite3"):
            found.append(path)
    return found


def test_ac4_withheld_and_shown_replies_leave_no_reason_ordinal_word_or_reply_text(
        use, monkeypatch, caplog, world):
    from tests.test_content_backoffice import komy_client
    caplog.set_level(logging.DEBUG)
    started = time.time() - 1
    spy = _Spy(monkeypatch)
    komy = komy_client(Client(), world.komy)
    pages = ("/komy/planner/", "/komy/refusals/", "/komy/")
    before_pages = {path: komy.get(path).content.decode(errors="replace") for path in pages}
    marks = [VISIT, *check.REASONS[3:], "Collect the first", "listed_word_or_phrase"]
    withheld = 0
    for reason, space in WITHHELD_REPLIES:
        reply = _reply(space)
        # the check, asked for its report, names the reason (the same reply the live path gets)
        assert check.refusal_reason(reply, VALUES, _outputs()) == reason
        spy.calls.clear()
        standin.script(reply)
        before = limits.totals()
        token = _token()
        response = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
        after = limits.totals()
        page = _plain(response.content.decode())
        assert wording.text("message_busy", "en") in page
        assert VISIT not in page and "ordinal" not in page.lower() and reason not in page
        assert {k: after[k] - before[k] for k in limits.KINDS} == {
            "requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}
        withheld += 1
        assert spy.calls == [], spy.calls  # the live path never asks for a reason
        assert _rows() == []
    # a shown reply (an ordinal with an approved time word is shown under the made-up list)
    shown_reply = _reply("Sell your broilers in the fourth week. Keep the house clean.")
    standin.script(shown_reply)
    token = _token()
    shown = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert wording.text("plan_title", "en") in _plain(shown.content.decode())
    assert spy.calls == []
    # the plan row holds the shown plan's text as it always did, and nothing else of it
    expected = check.result_text(check.check_reply(shown_reply, VALUES, _outputs(), "en"))
    assert _row(token).result == expected
    # step 2: a withheld attempt, then a good one
    row = _row(token)
    standin.reset()
    good = standin.text("en", "step2")
    first = good.index("\n[comparison]")
    standin.script(good[:first] + f"\nCollect the first {VISIT}s." + good[first:])
    before = limits.totals()
    page = Client().post("/planner/en/confirm/", {"form_token": token}).content.decode()
    assert wording.text("message_busy", "en") in _plain(page) and VISIT not in _plain(page)
    assert spy.calls == []
    assert _row(token).result == row.result and _row(token).state == row.state
    assert limits.totals()["withheld"] - before["withheld"] == 1
    # the stored tables hold none of it: a plan row's columns are those of the base, its
    # text only the shown plan; the counts are the FR-012 counts and nothing else
    stored = _tables_text()
    for mark in marks[:2] + marks[-2:]:
        assert mark not in stored, mark
    plan = _row(token)
    for column in ("inputs", "outputs", "tables_used"):
        value = repr(getattr(plan, column))
        assert "Collect" not in value and "fourth" not in value and "week" not in value.lower().replace(
            "weekly", "")
    assert [f.name for f in Plan._meta.concrete_fields] == [
        "id", "token_hash", "state", "inputs", "created_at", "updated_at", "last_visit", "outputs",
        "result", "tables_used", "attempt", "attempt_started_at", "first_start_at", "set_aside_ref",
        "kept_at", "no_pictures"]
    counts = OutcomeCount.objects.get()
    assert (counts.requested, counts.withheld) == (withheld + 2, withheld + 1)
    # no log line, no back-office page and no file written holds any of it
    lines = "\n".join(f"{r.name} {r.levelname} {r.getMessage()} {r.exc_text or ''}"
                      for r in caplog.records)
    for mark in (VISIT, "entry_across_a_line", "unlisted_slot", "medicine_or_dose", "lone_value",
                 "payback_or_timing_claim", "ordinal_reason", "neighbour", "Collect the first"):
        assert mark not in lines, mark
    for path in pages:
        body = komy.get(path).content.decode(errors="replace")
        assert VISIT not in body and "Collect the first" not in body, path
        for reason in check.REASONS:  # no reason name that the page did not already hold
            assert reason in before_pages[path] or reason not in body, (path, reason)
    assert _scan_files(started) == [] or all(
        VISIT not in p.read_text(errors="replace") for p in _scan_files(started))


def test_ac4_the_live_code_path_does_not_name_the_reporting_functions():
    for name in ("views.py", "plans.py", "backoffice.py", "jobs.py", "client.py", "standin.py"):
        source = (Path(check.__file__).parent / name).read_text(encoding="utf-8")
        for word in ("refusal_reason", "refusal_report", "judge_ordinals", "ordinal_subreason",
                     "Report("):
            assert word not in source, (name, word)
    views = (Path(check.__file__).parent / "views.py").read_text(encoding="utf-8")
    assert "check.check_reply" in views and "check.Withheld" in views


def test_ac4_withheld_carries_only_the_violation_names_and_the_views_drop_it():
    outputs = _outputs()
    with pytest.raises(check.Withheld) as caught:
        check.check_reply(_reply(f"Collect the first {VISIT}s."), VALUES, outputs, "en")
    assert all(isinstance(item, str) and VISIT not in item for item in caught.value.args[0])


# ================================================================== AC5

H_AI = "1bb9f8c2f06988f2640a0213ae4cf8eccbca31ea568404f73c5feebca3672752"
H_STEP2 = "ae36c3413eec36d1719c8c4987cf0d359952488b27574e5719c83b4eb3668a10"
H_REQUEST = {"en": "0cde67a3718418d7aeb30a207cc2ff2e9851a3810114b371f5825720cb94e3be",
             "sw": "229f655f6f527283ca0215d87a3a193b238a23935cbda7b7c78324cb83329ecf"}


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _request_hash(lang):
    return _sha(json.dumps(client.build_request(VALUES, lang, {"birds_total": 135}), sort_keys=True))


def test_ac5_the_instruction_texts_and_the_request_are_byte_identical_to_base_sha():
    # the hashes were taken from 372a70f (the packet's Base-sha); T-070 to T-072 left them alone
    assert _sha(client.AI_INSTRUCTIONS) == H_AI
    assert _sha(client.STEP2_INSTRUCTIONS) == H_STEP2
    for lang in LANGS:
        assert _request_hash(lang) == H_REQUEST[lang]
    assert client.REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")


def test_ac5_the_instructions_still_ask_for_no_ordinal_in_any_sense():
    for text in (client.AI_INSTRUCTIONS, client.STEP2_INSTRUCTIONS):
        lowered = text.lower()
        for word in ("ordinal", "kwanza", "pili", "wa tano", "ya sita", "first aid"):
            assert word in lowered, word
        assert "time word" not in lowered and "approved" not in lowered


def test_ac5_a_list_change_leaves_the_instructions_and_the_request_identical(
        folder, monkeypatch, tmp_path):
    monkeypatch.setattr(check, "REVIEWED_DIR", folder)
    monkeypatch.setattr(check, "_ALLOWED", check._phrase(["once the"], gap=r"[ \t]+"))
    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.setattr(check, "REVIEWED_DIR", madeup.write(other, time=[]))
    assert _sha(client.AI_INSTRUCTIONS) == H_AI and _sha(client.STEP2_INSTRUCTIONS) == H_STEP2
    for lang in LANGS:
        assert _request_hash(lang) == H_REQUEST[lang]


def test_ac5_the_request_the_real_path_sends_carries_the_unchanged_system_text(settings, folder, monkeypatch):
    settings.PLANNER_MODEL = "made-up-model"
    request = client.build_request(VALUES, "en", {})
    before = client._real_messages_kwargs(request)
    monkeypatch.setattr(check, "REVIEWED_DIR", folder)
    after = client._real_messages_kwargs(request)
    assert before == after and after["system"] == client.AI_INSTRUCTIONS


# ================================================================== AC6

SET = json.loads(Path(__file__).with_name("planner_nfr006_set.json").read_text(encoding="utf-8"))


def test_ac6_with_the_shipped_lists_every_outcome_of_the_nfr006_set_agrees_with_its_reason():
    from tests.test_planner_check import _layout, _outputs as set_outputs, _values, _wrap
    names = set(check.REASONS)
    withheld = 0
    for entry in SET:
        values = _values(entry)
        outputs = set_outputs(values)
        reply, layout = _wrap(entry), _layout(entry)
        try:
            check.check_reply(reply, values, outputs, entry["lang"], layout)
            shown = True
        except (check.Unparsed, check.Withheld):
            shown = False
        reason = check.refusal_reason(reply, values, outputs, entry["lang"], layout)
        assert shown == (reason is None), entry["id"]
        assert reason is None or reason in names, (entry["id"], reason)
        withheld += not shown
    assert withheld > 0


def test_ac6_the_shipped_lists_hold_only_entries_komy_approved_and_no_reason_needs_them():
    # T-075 (TASK-046): the lists were filed on komy's word; every entry carries his reference
    # (the build guard) and the refusal reasons above are unchanged.
    from apps.planner import list_review
    assert list_review.problems() == []
    for name in ("time_words", "ordinal_phrases", "trigger_list"):
        data = json.loads((check.LISTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        assert all(entry["reference"]["by"] == "komy" for entry in data["entries"]), name
