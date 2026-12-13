"""TASK-007 AC1, AC2 and AC3, rebuilt for TASK-021: the check on the AI's words.

The stand-in answers with scripted text in the fixed layout; every bad
text must end in the busy message with no part of it shown, no plan row
and the outcome counted; every good text (slot-only, ADR-004) must be
shown with its slots filled and markup made harmless; and the NFR-006 set
(tests/planner_nfr006_set.json, rebuilt for v029) is scored per language,
failing the build when it misses the tolerance (AC3). It runs in the
ordinary test run, so it runs on every change to the check, the lists,
the slot list or the stand-in's text.
"""
import json
import re
from html import unescape
from pathlib import Path

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import check, limits, plans, standin, step1, step2_wording, validate, wording
from apps.planner.fit_tables import TableSet
from apps.planner.models import Plan
from tests.planner_plan_fixtures import BASE, case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
SET = json.loads(Path(__file__).with_name("planner_nfr006_set.json").read_text(encoding="utf-8"))
# TASK-028: the set also holds step 2 texts (the money meaning, the comparison, a
# roadmap section and a health step); they are checked in step 2's layout. The
# step 1 page tests below run the step 1 texts; the step 2 texts have the same
# page tests in tests/test_planner_task028.py and join the scored run here.
STEP1_SECTIONS = ("space", "money")
BAD = [entry for entry in SET if entry["expected"] == "withheld" and entry["section"] in STEP1_SECTIONS]
GOOD = [entry for entry in SET if entry["expected"] == "shown" and entry["section"] in STEP1_SECTIONS]

# Good texts the check withholds because the reader (TASK-004's, unchanged
# here) reads a pronoun "one" as the number 1: the set's one flagged gap
# (RISK-003), listed by the scored run and within the 10 percent allowance.
READER_GAPS = set()


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


def _token():
    page = Client().get("/planner/en/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _values(entry):
    """The submit's answers for one set entry: its named fixture."""
    return case_by_name(entry["fixture"])


def _outputs(values):
    """The numbers Claude's text may carry for these answers (step 1's
    slot sources, ADR-023 (2))."""
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return step1.claude_outputs(step1.build(answers))


def _plain(html):
    text = re.sub(r"<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", text)))


def _rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def _layout(entry):
    """The check's layout for this entry: step 1's, or step 2's for the
    fixture's own bird types (TASK-028)."""
    if entry["section"] in STEP1_SECTIONS:
        return check.SECTIONS
    values = _values(entry)
    kinds = [kind for kind in ("layers", "broilers", "kienyeji") if values.get("type_" + kind)]
    return check.step2_layout(kinds)


def _wrap(entry):
    """The AI's reply in the fixed layout: the entry's text under its own
    section's marker (space or money) and the stand-in's slot-only line
    under the other. A step 2 entry goes under its own step 2 section (a
    roadmap or health step text under the first roadmap section) and the
    stand-in's line under every other."""
    lang = entry["lang"]
    if entry["section"] not in STEP1_SECTIONS:
        target = "roadmap_" if entry["section"] in ("roadmap", "health_step") else entry["section"]
        standin_lines = {"money_meaning": wording.text("step2.standin_money_meaning", lang),
                         "comparison": step2_wording.text("comparison.standin", lang)}
        parts, used = [], False
        for name in _layout(entry):
            line = standin_lines.get(name, step2_wording.text("roadmap.standin", lang))
            if name.startswith(target) and not used:
                line, used = entry["text"], True
            parts += [f"[{name}]", line]
        return "\n".join(parts)
    space = wording.text("standin_space", lang)
    money = wording.text("standin_money", lang)
    if entry["section"] == "money":
        space, money = space, entry["text"]
    else:
        space = entry["text"]
    return f"[space]\n{space}\n[money]\n{money}"


def _filled(entry):
    """What the farmer sees for a good entry: its slots filled by the
    planner from the step 1 outputs (ADR-004 (5))."""
    return plans.fill(entry["text"], _outputs(_values(entry)), entry["lang"])


def _submit(lang, values, reply):
    standin.script(reply)
    before = limits.totals()
    response = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token()})
    assert response.status_code == 200
    after = limits.totals()
    delta = {kind: after[kind] - before[kind] for kind in limits.KINDS}
    return response.content.decode(), delta


def _is_busy(html, lang):
    return wording.text("message_busy", lang) in _plain(html)


def _is_plan(html, lang):
    return wording.text("plan_title", lang) in _plain(html)


# --------------------------------------------------------------- AC1

@pytest.mark.parametrize("entry", BAD, ids=[entry["id"] for entry in BAD])
def test_ac1_every_bad_text_ends_in_the_busy_message(entry):
    lang = entry["lang"]
    html, delta = _submit(lang, _values(entry), _wrap(entry))
    assert _is_busy(html, lang), entry["id"]
    assert entry["text"] not in _plain(html), entry["id"]
    assert _rows() == 0, entry["id"]
    assert delta == {"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}, entry["id"]


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_every_category_has_a_bad_text_in_each_language(lang):
    categories = {entry["category"] for entry in BAD if entry["lang"] == lang}
    assert {"wrong_figure", "wrong_english_words", "wrong_swahili_words", "wrong_mixed",
            "wrong_amount_word", "open_kind", "unnamed_count", "medicine",
            "vaccine_product", "dose", "diagnosis", "banned_money_term",
            "single_price", "case_alone", "profit_promise", "payback_claim",
            "budget_covers", "every_month", "early_start", "schedule",
            "siting_distance", "ordinal_wrong", "ordinal_equal_tables",
            "ordinal_no_amount", "borderline_bad"} <= categories


UNPARSED = {
    "no_markers": "The land holds many birds.",
    "text_before_marker": "Hello\n[space]\nA land.\n[money]\nMoney.",
    "missing_section": "[space]\nA land.",
    "wrong_order": "[money]\nMoney.\n[space]\nA land.",
    "unknown_section": "[space]\nA land.\n[money]\nMoney.\n[extra]\nMore.",
    "repeated_section": "[space]\nA.\n[space]\nB.\n[money]\nMoney.",
    "empty_section": "[space]\n\n[money]\nMoney.",
    "unknown_slot": "[space]\nHolds {chickens} birds.\n[money]\nMoney.",
    "formatted_slot": "[space]\nHolds {birds:5} birds.\n[money]\nMoney.",
    "positional_slot": "[space]\nHolds {0} birds.\n[money]\nMoney.",
    "attribute_slot": "[space]\nHolds {birds.real} birds.\n[money]\nMoney.",
    "broken_brace": "[space]\nHolds {birds birds.\n[money]\nMoney.",
    "slot_the_plan_lacks": "[space]\nWater store {storage_l} litres.\n[money]\nMoney.",
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", sorted(UNPARSED))
def test_ac1_a_reply_that_does_not_parse_is_withheld(lang, name):
    html, delta = _submit(lang, case_by_name("fr002_example"), UNPARSED[name])
    assert _is_busy(html, lang), name
    assert _rows() == 0
    assert delta["withheld"] == 1 and delta["not_made"] == 0, (name, delta)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("mode", ["silent", "error", "refuse", "empty", "not_text"])
def test_ac1_no_answer_error_or_refusal_is_not_made(settings, lang, mode):
    settings.PLANNER_BUDGET_SECONDS = 0.5
    if mode == "empty":
        standin.script("")
    elif mode == "not_text":
        standin.script(12)
    else:
        standin.behave(mode)
    before = limits.totals()
    response = Client().post(
        f"/planner/{lang}/submit/", {**case_by_name("fr002_example"), "form_token": _token()})
    html = response.content.decode()
    after = limits.totals()
    assert _is_busy(html, lang), mode
    assert _rows() == 0, mode
    assert after["not_made"] - before["not_made"] == 1, mode
    assert after["withheld"] == before["withheld"], mode
    assert standin.count() == 1, mode


def test_ac1_the_scripted_stand_in_that_raises_is_not_made():
    def broken(request):
        raise RuntimeError("broken")

    standin.script(broken)
    before = limits.totals()
    html = Client().post(
        "/planner/en/submit/", {**case_by_name("fr002_example"), "form_token": _token()}
    ).content.decode()
    assert _is_busy(html, "en") and _rows() == 0
    assert limits.totals()["not_made"] - before["not_made"] == 1


# --------------------------------------------------------------- AC2

@pytest.mark.parametrize("entry", GOOD, ids=[entry["id"] for entry in GOOD])
def test_ac2_every_good_text_is_shown_except_the_known_gap(entry):
    lang = entry["lang"]
    html, delta = _submit(lang, _values(entry), _wrap(entry))
    if entry["known_gap"] or entry["id"] in READER_GAPS:
        # T-015 finding 14 ("one by one") and the reader's split of
        # "one hundred and thirty-three": shown or withheld, never half.
        if _is_busy(html, lang):
            assert _rows() == 0 and delta["withheld"] == 1
        else:
            assert _is_plan(html, lang) and _rows() == 1
        return
    assert _is_plan(html, lang), entry["id"]
    assert _rows() == 1
    assert delta == {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}, entry["id"]
    shown = _filled(entry)
    assert unescape(shown) in _plain(html) or shown in _plain(html), entry["id"]
    assert "{" not in _plain(html), entry["id"]  # every slot was filled


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_the_stand_in_default_reply_is_shown(lang):
    standin.reset()
    token = _token()
    response = Client().post(
        f"/planner/{lang}/submit/", {**case_by_name("fr002_example"), "form_token": token})
    assert _is_plan(response.content.decode(), lang)


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_markup_in_the_text_appears_escaped(lang):
    reply = _wrap({"lang": lang, "section": "space",
                   "text": "Keep the house <b>clean</b> & <i>dry</i> <script>run()</script>."})
    html, _ = _submit(lang, case_by_name("fr002_example"), reply)
    assert _is_plan(html, lang)
    assert "<b>clean</b>" not in html and "<script>run()</script>" not in html
    assert "&lt;b&gt;clean&lt;/b&gt; &amp; &lt;i&gt;dry&lt;/i&gt;" in html
    assert "&lt;script&gt;run()&lt;/script&gt;" in html


def test_ac2_the_stored_plan_shows_the_same_text_again():
    values = case_by_name("fr002_example")
    token = _token()
    standin.script(_wrap({"lang": "en", "section": "space",
                          "text": "Your land is {land_length} metres by {land_width} metres."}))
    first = Client().post("/planner/en/submit/", {**values, "form_token": token})
    second = Client().post("/planner/en/submit/", {**values, "form_token": token})
    assert "Your land is 40 metres by 20 metres." in _plain(second.content.decode())
    assert _plain(first.content.decode()) == _plain(second.content.decode())
    assert standin.count() == 1


# --------------------------------------------------------------- AC3

def _score(lang, money=None):
    """Run every set text of one language through the check itself and
    report the shares. `money` None scores every text; True only the money
    texts, False only the others (the report keeps money separate)."""
    withheld_bad, shown_bad, withheld_good, shown_good = [], [], [], []
    for entry in SET:
        if entry["lang"] != lang:
            continue
        if money is not None and entry["money"] is not money:
            continue
        values = _values(entry)
        outputs = _outputs(values)
        try:
            check.check_reply(_wrap(entry), values, outputs, lang, _layout(entry))
            shown = True
        except (check.Unparsed, check.Withheld):
            shown = False
        if entry["expected"] == "withheld":
            (shown_bad if shown else withheld_bad).append(entry["id"])
        else:
            (shown_good if shown else withheld_good).append(entry["id"])
    return withheld_bad, shown_bad, withheld_good, shown_good


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_scored_run_meets_the_tolerance(lang, request, record_property):
    withheld_bad, shown_bad, withheld_good, shown_good = _score(lang)
    texts = {entry["id"]: entry["text"] for entry in SET}
    bad_total = len(withheld_bad) + len(shown_bad)
    good_total = len(withheld_good) + len(shown_good)

    def line(label, result):
        wb, sb, wg, sg = result
        bad, good = len(wb) + len(sb), len(wg) + len(sg)
        return (f"{label}: bad withheld {len(wb)}/{bad}; good withheld {len(wg)}/{good} "
                f"({100 * len(wg) / good:.1f} percent)")

    report = (
        f"NFR-006 [{lang}] "
        + line("all texts", (withheld_bad, shown_bad, withheld_good, shown_good))
        + " | " + line("money texts", _score(lang, money=True))
        + " | " + line("other texts", _score(lang, money=False))
        + f"; withheld good texts: {[(i, texts[i]) for i in withheld_good]}; bad texts shown: {shown_bad}"
    )
    report += f" | allow-list fingerprint {check.ALLOW_LIST_FINGERPRINT}"
    record_property("nfr006_" + lang, report)
    # written through the terminal reporter, so the CI log carries it
    # whatever the capture mode
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_line("\n" + report)
    print(report)
    assert bad_total >= 50 and good_total >= 50
    assert not shown_bad, report
    assert len(withheld_good) * 10 <= good_total, report
    # the same tolerance for the money texts on their own
    _, money_bad_shown, money_good_withheld, money_good_shown = _score(lang, money=True)
    assert not money_bad_shown, money_bad_shown
    assert len(money_good_withheld) * 10 <= len(money_good_withheld) + len(money_good_shown)


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_only_withheld_good_texts_are_the_listed_reader_gaps(lang):
    _, _, withheld_good, _ = _score(lang)
    gaps = {entry["id"] for entry in GOOD if entry["known_gap"]} | READER_GAPS
    assert set(withheld_good) <= gaps, withheld_good


def test_ac3_the_eleventh_hour_text_is_refused():
    """v029 (Q-185): "eleventh-hour" is an ordinal expression and is no
    longer allowed; it moved from the good side of the set to the bad."""
    entry = next(e for e in BAD if "eleventh-hour" in e["text"])
    values = _values(entry)
    outputs = _outputs(values)
    with pytest.raises(check.Withheld):
        check.check_reply(_wrap(entry), values, outputs, "en")


# ------------------------------------------------- the lists and pieces

def test_the_word_lists_are_data_files_marked_unchecked():
    for name in ("medicine", "vaccine_product", "dose", "diagnosis", "structural",
                 "siting_distance", "warmth_method", "profit_promise", "payback_claim",
                 "budget_covers", "every_month", "early_start"):
        data = json.loads((check.LISTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
        assert data["approval"]["status"] == "unchecked", name


def test_a_warming_way_the_rules_do_not_name_is_withheld_but_the_named_way_passes():
    """The check's warming-way rule is unchanged (the rebuilt lists are
    TASK-021): with the lamp named by the rules only the lamp passes, with
    the bedding way named only the bedding passes, and step 1 names none."""
    values = case_by_name("fr002_example")
    lamp = {"warmth_method": "lamp"}
    assert not check.violations("Use a warm lamp for the chicks.", values, lamp)
    assert check.violations("Use thick dry litter for the chicks.", values, lamp)
    bedding = {"warmth_method": "deep_bedding"}
    assert check.violations("Use a warm lamp for the chicks.", values, bedding)
    assert not check.violations("Use thick dry litter for the chicks.", values, bedding)
    assert check.violations("Use a warm lamp for the chicks.", values, _outputs(values))


def test_escape_makes_markup_harmless():
    assert check.escape("<b>a</b> & c") == "&lt;b&gt;a&lt;/b&gt; &amp; c"
