"""TASK-026 (T-047, I-002 SLICE-010): step 1 meets requirements v029 and
design v017. Made-up data only (CON-004).

AC1 the check's one refusal reason in the fixed order, the ordinal rule, the
    allow-list ("mara moja", "at once"), the allow-list's fingerprint (VER-003);
AC2 the AI instruction text (the scored NFR-006 run is in test_planner_check.py);
AC3 the label month and week, kept apart from the restock month (VER-214 (7));
AC4 the money-short pair, shown and printed, with a moved clock (VER-032);
AC5 the two Swahili "none" labels (VER-001).
"""
import hashlib
import html
import re
from fractions import Fraction
from pathlib import Path

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import check, client, fields, limits, money_count as mc, plans
from apps.planner import standin, step1, validate, wording
from apps.planner.fit_tables import TableSet
from apps.planner.models import Plan
from tests import planner_money_fixtures as fx
from tests import planner_money_tables as pmt
from tests.planner_plan_fixtures import BASE, case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
M = Fraction(365, 12)


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    clock.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    clock.reset()
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _outputs(values):
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return step1.claude_outputs(step1.build(answers))


def _reply(space, money=None, lang="en"):
    money = money or wording.text("standin_money", lang)
    return f"[space]\n{space}\n[money]\n{money}"


def _submit(lang, values, reply):
    standin.script(reply)
    before = limits.totals()
    response = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token(lang)})
    assert response.status_code == 200
    after = limits.totals()
    return response.content.decode(), {kind: after[kind] - before[kind] for kind in limits.KINDS}


def _rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


# ================================================================== AC1

VALUES = case_by_name("fr002_example")

# One reply per reason, in both languages: the layout, an unlisted slot, an
# ordinal, another number and a listed word or phrase (ADR-004).
REASON_REPLIES = {
    "en": {
        "layout": "The land holds many birds.",
        "unlisted_slot": "[space]\nHolds {chickens} birds.\n[money]\nMoney.",
        "ordinal": _reply("Third, clean the house before the chicks arrive."),
        "number": _reply("The house holds 135 birds."),
        "promise": _reply("You will get a guaranteed profit."),
        "payback_or_timing_claim": _reply("The plan pays for itself."),
        "structural": _reply("Use a concrete floor."),
        "siting": _reply("Keep it away from the road."),
        "warmth": _reply("Chicks need a charcoal stove."),
        "medicine_or_dose": _reply("Follow the vaccination schedule from your vet."),
        "banned_term": _reply("Send it by WhatsApp."),
    },
    "sw": {
        "layout": "Eneo lina kuku wengi.",
        "unlisted_slot": "[space]\nBanda lina {kuku} wengi.\n[money]\nPesa.",
        "ordinal": _reply("Pili, safisha banda kabla vifaranga hawajafika.", lang="sw"),
        "number": _reply("Banda linabeba kuku 135.", lang="sw"),
        "promise": _reply("Utapata faida ya uhakika.", lang="sw"),
        "payback_or_timing_claim": _reply("Mpango unajilipa wenyewe.", lang="sw"),
        "structural": _reply("Tumia sakafu ya zege.", lang="sw"),
        "siting": _reply("Weka kuku mbali na barabara.", lang="sw"),
        "warmth": _reply("Tumia jiko la mkaa.", lang="sw"),
        "medicine_or_dose": _reply("Fuata ratiba ya chanjo ya daktari wako.", lang="sw"),
        "banned_term": _reply("Tuma kwa WhatsApp.", lang="sw"),
    },
}
# TASK-044 (v031): "entry across a line" needs a made-up allow-list entry and "lone_value" a
# made-up slot list, so neither can come from a reply to the shipped lists; both are proven
# in tests/test_planner_t073_refusal_reasons.py.
NEEDS_MADE_UP_DATA = ("entry_across_a_line", "lone_value")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("reason", [r for r in check.REASONS if r not in NEEDS_MADE_UP_DATA])
def test_ac1_one_reply_per_reason_gives_that_reason_and_is_withheld(lang, reason):
    reply = REASON_REPLIES[lang][reason]
    assert check.refusal_reason(reply, VALUES, _outputs(VALUES), lang) == reason
    html_page, delta = _submit(lang, VALUES, reply)
    assert wording.text("message_busy", lang) in _plain(html_page)
    assert _rows() == 0
    assert delta == {"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}


def test_ac1_the_reasons_are_the_thirteen_of_the_design_in_the_fixed_order():
    assert check.REASONS == (
        "layout", "unlisted_slot", "ordinal", "entry_across_a_line", "number", "promise",
        "payback_or_timing_claim", "structural", "siting", "warmth", "medicine_or_dose",
        "banned_term", "lone_value")


def test_ac1_a_reply_refused_for_several_reasons_reports_the_first_in_order():
    outputs = _outputs(VALUES)
    everything = ("Third, keep 135 birds on the vaccination schedule. {birds}")
    # layout beats everything after it
    assert check.refusal_reason("First 135 schedule {chickens}", VALUES, outputs) == "layout"
    # an unlisted slot beats an ordinal, a number and a listed phrase
    assert check.refusal_reason(
        f"[space]\n{everything} {{chickens}}\n[money]\nMoney.", VALUES, outputs) == "unlisted_slot"
    # an ordinal beats a number and a listed phrase, wherever the number is
    assert check.refusal_reason(f"[space]\n{everything}\n[money]\nMoney.", VALUES, outputs) == "ordinal"
    assert check.refusal_reason(
        "[space]\nKeep 135 birds on the vaccination schedule.\n[money]\nThe first year.",
        VALUES, outputs) == "ordinal"
    # a number beats a listed phrase
    assert check.refusal_reason(
        "[space]\nKeep 135 birds on the vaccination schedule.\n[money]\nMoney.", VALUES, outputs) == "number"
    # a reply that is fine has no reason
    assert check.refusal_reason(_reply("Keep the house clean and dry."), VALUES, outputs) is None


def test_ac1_the_list_shape_of_violations_is_kept():
    outputs = _outputs(VALUES)
    assert check.violations("Keep the house clean and dry.", VALUES, outputs) == []
    found = check.violations("Third, keep 135 birds on the vaccination schedule.", VALUES, outputs)
    assert isinstance(found, list) and found[:2] == ["ordinal", "number"] and "dose" in found


ORDINAL_TEXTS = {
    # T-075 (TASK-046): the texts an approved phrase or opener of komy's lets through
    # ("First,", "first aid", "first of all", "at first", "Kwanza,", "huduma ya kwanza",
    # "mara ya kwanza") and the four texts next to an approved time word ("the fifth week",
    # "the forty-second week", "wiki ya pili", "mwezi wa sita") are no longer in this table.
    "en": ["at the eleventh hour", "The eleventh-hour repair", "the second hour", "the twentieth day",
           "twenty-first day", "the 3rd house", "the 11th day", "the 21st day", "Firstly, clean the drinkers"],
    "sw": ["siku ya tano", "saa ya ishirini",
           "Kwanza kabisa, angalia maji"],
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_every_ordinal_in_any_sense_is_refused_as_an_ordinal(lang):
    outputs = _outputs(VALUES)
    for text in ORDINAL_TEXTS[lang]:
        assert "ordinal" in check.violations(text, VALUES, outputs), text
        assert check.refusal_reason(_reply(text, lang=lang), VALUES, outputs, lang) == "ordinal", text


def test_ac1_words_that_only_look_like_ordinals_pass():
    outputs = _outputs(VALUES)
    for text in ("Pilipili is not a number.", "Check the drinkers each morning.",
                 "Panga chanjo zako na daktari wa mifugo.", "Weka banda safi tangu mwanzo wa kila siku."):
        assert "ordinal" not in check.violations(text, VALUES, outputs), text


def test_ac1_slot_only_replies_with_mara_moja_or_at_once_are_shown_with_slots_filled():
    for lang, text in (("sw", "Funga mlango mara moja kuku {birds} wakiwa ndani."),
                       ("en", "Close the door at once when the {birds} birds are inside.")):
        outputs = _outputs(VALUES)
        assert check.violations(text, VALUES, outputs) == [], text
        page, delta = _submit(lang, VALUES, _reply(text, lang=lang))
        assert wording.text("plan_title", lang) in _plain(page)
        assert delta == {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}
        shown = plans.fill(text, outputs, lang)
        assert shown in _plain(page) and "{" not in _plain(page)


def test_ac1_the_working_default_allows_at_once_and_refuses_the_other_oncees():
    """Working default awaiting komy's own record (AC2): "at once" and
    "mara moja" pass; bare "once", "once a day" and "mara moja kwa siku" are
    refused, as is a number beside an allowed expression."""
    outputs = _outputs(VALUES)
    assert check.violations("Report it at once.", VALUES, outputs) == []
    assert check.violations("Ripoti mara moja.", VALUES, outputs) == []
    assert "number" in check.violations("Check the feeders once, then leave them.", VALUES, outputs)
    assert "number" in check.violations("Once a chick arrives, check the water.", VALUES, outputs)
    assert "dose" in check.violations("Check the water once a day.", VALUES, outputs)
    assert "dose" in check.violations("Safisha vinyago mara moja kwa siku.", VALUES, outputs)
    assert check.refusal_reason(_reply("Check the water once a day."), VALUES, outputs) == "number"
    assert check.refusal_reason(
        _reply("Safisha vinyago mara moja kwa siku.", lang="sw"), VALUES, outputs, "sw") == "medicine_or_dose"
    # the allowed expression does not hide another number next to it
    assert "number" in check.violations("Ripoti mara moja moja.", VALUES, outputs)
    assert "number" in check.violations("Report it at once, in 3 days.", VALUES, outputs)


def test_ac1_no_allow_list_entry_holds_an_ordinal_and_the_list_is_marked_unchecked():
    data = check._ALLOW
    assert data["approval"]["status"] == "unchecked"
    entries = data["en"] + data["sw"]
    assert entries
    for entry in entries:
        assert not check._ORDINAL.search(entry), entry
        assert check.violations(entry, VALUES, _outputs(VALUES)) == [], entry


# Reviewed file, new fingerprint: the sha256 of lists/allow_list.json's bytes.
# Changing the list without changing this value fails the build; changing
# this value is the reviewed step, and the scored NFR-006 run (in
# test_planner_check.py, which prints the fingerprint) reruns on every build.
ALLOW_LIST_FINGERPRINT = "d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d"


def test_ac2_the_allow_list_is_pinned_by_its_fingerprint():
    raw = (check.LISTS_DIR / "allow_list.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == check.ALLOW_LIST_FINGERPRINT
    assert check.ALLOW_LIST_FINGERPRINT == ALLOW_LIST_FINGERPRINT, (
        "the allow-list changed: review it, set the new fingerprint here and rerun the NFR-006 set")


def test_ac2_the_ordinal_list_is_a_data_file_marked_unchecked():
    assert check._ORDINALS["approval"]["status"] == "unchecked"


def test_ac2_without_the_allow_list_the_good_set_texts_that_rely_on_it_are_refused(monkeypatch):
    """Behavioural: every good set text holding an allow-list entry is shown
    by the check; the same text with the allow-list switched off is refused,
    so the scored run does read the allow-list."""
    import json
    entries = json.loads(Path(__file__).with_name("planner_nfr006_set.json").read_text(encoding="utf-8"))
    relying = [e for e in entries if e["expected"] == "shown"
               and re.search(r"(?<!\w)(?:at once|mara moja)(?!\w)", e["text"])]
    assert {e["lang"] for e in relying} == {"en", "sw"}

    def reason(entry):
        values = case_by_name(entry["fixture"])
        return check.refusal_reason(_reply(entry["text"], lang=entry["lang"]), values, _outputs(values),
                                    entry["lang"])

    assert all(reason(e) is None for e in relying)
    monkeypatch.setattr(check, "_ALLOWED", re.compile(r"(?!)"))
    assert all(reason(e) == "number" for e in relying)


def test_ac2_twice_is_a_number_and_twice_a_day_a_dose_and_the_list_notes_say_why():
    outputs = _outputs(VALUES)
    assert "number" in check.violations("Check the water twice.", VALUES, outputs)
    assert "dose" in check.violations("Check the water twice a day.", VALUES, outputs)
    note = check._ORDINALS["approval"]["note"]
    assert "twice" in note and "once" in note and "thrice" in note and "tail word" in note
    assert check._ORDINALS["count_words"]["en"] == ["once", "thrice"]


def test_ac1_refusal_reason_and_check_reply_agree_on_every_reply():
    outputs = _outputs(VALUES)
    for lang in LANGS:
        replies = list(REASON_REPLIES[lang].values()) + [
            _reply("First 135 {birds}", lang=lang), f"[space]\nFirst {{chickens}}\n[money]\nOk.",
            _reply("Keep the house clean and dry.", lang=lang)]
        for reply in replies:
            reason = check.refusal_reason(reply, VALUES, outputs, lang)
            try:
                check.check_reply(reply, VALUES, outputs, lang)
                assert reason is None, reply
            except (check.Unparsed, check.Withheld):
                assert reason is not None, reply


def test_ac2_the_instruction_text_names_the_kinds_of_number_and_ordinal_it_forbids():
    text = client.AI_INSTRUCTIONS.lower()
    for kind in ("figure", "number word", "amount word", "ordinal", "first aid", "at first",
                 "first of all", "kwanza", "pili", "wa tano", "ya sita", "english or swahili"):
        assert kind in text, kind
    assert "Write no number outside a named slot" in client.AI_INSTRUCTIONS
    assert client.REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")
    assert client.LIVE is False


def test_ac2_the_real_request_sends_the_instruction_text(settings):
    settings.PLANNER_MODEL = "made-up-model"
    request = client.build_request(VALUES, "en", {})
    assert client._real_messages_kwargs(request)["system"] == client.AI_INSTRUCTIONS


# ================================================================== AC3

# The tables hold decimal weeks, so a first sale is a whole number of weeks
# or a decimal one; the exact edge days (38, 43, 365/12 x 5) are asserted on
# the label functions above and bracketed here by the nearest decimal weeks.
def _layer_spec(weeks):
    weeks = Fraction(str(weeks))
    return dict(fx.BASE_LAYER, first_egg=(weeks - 1, weeks, weeks + 1))


def _count_layers(tmp_path, first_egg_weeks, start="day_old_chicks", kind="layers"):
    rows = pmt.merge(pmt.layer_rows(kind, _layer_spec(first_egg_weeks)),
                     pmt.setup_for(kind, fx.N, start, tuple(x * fx.THOUSAND for x in fx.DIP_SETUP), 100),
                     pmt.places_free())
    return mc.count(fx.plan_input({kind: start}), fx.tables(tmp_path, rows))


def _count_broilers(tmp_path, weeks):
    spec = dict(fx.BROILER_SPEC, market_weeks=Fraction(str(weeks)))
    return mc.count(fx.plan_input({"broilers": "day_old_chicks"}),
                    fx.tables(tmp_path, fx.broilers_rows(spec, fx.BROILER_SETUP)))


def _label_month(plan, kind):
    return int(plan.labels[kind].split("about month ")[1].split(",")[0])


def _label_week(plan):
    return int(plan.labels["broilers"].split("about week ")[1].split(",")[0])


@pytest.mark.parametrize("day,month", [
    (0, 1), (1, 1), (140, 5), (154, 6), (M * 5, 5), (M * 5 + 1, 6), (M, 1), (M + Fraction(1, 100), 2)])
def test_ac3_the_label_month_counts_an_edge_day_in_the_earlier_month(day, month):
    assert mc.start_month(day) == month


@pytest.mark.parametrize("day,week", [(0, 1), (1, 1), (7, 1), (8, 2), (38, 6), (42, 6), (43, 7)])
def test_ac3_the_broiler_label_week(day, week):
    assert mc.start_week(day) == week


def test_ac3_kienyeji_from_day_old_chicks_with_a_first_egg_on_day_154_reads_month_6(tmp_path):
    plan = _count_layers(tmp_path, 22, kind="kienyeji")
    assert plan.cases["typical"].types["kienyeji"].first_sale_day == 154
    assert plan.labels["kienyeji"].startswith("per month from about month 6, when the hens start laying")


def test_ac3_a_first_egg_on_day_140_reads_month_5(tmp_path):
    plan = _count_layers(tmp_path, 20)
    assert plan.cases["typical"].types["layers"].first_sale_day == 140
    assert _label_month(plan, "layers") == 5


def test_ac3_a_first_sale_either_side_of_day_365_over_12_times_5_reads_month_5_then_6(tmp_path_factory):
    """Day 5 x 365/12 is 152.08...; the tables hold decimal weeks, so the
    plan is bracketed by 21.7 weeks (151.9 days) and 21.8 weeks (152.6 days);
    the exact edge day and the day after are asserted on mc.start_month
    above (month 5, then month 6)."""
    before = _count_layers(tmp_path_factory.mktemp("before"), "21.7")
    after = _count_layers(tmp_path_factory.mktemp("after"), "21.8")
    assert _label_month(before, "layers") == 5 and _label_month(after, "layers") == 6


def test_ac3_a_first_sale_on_day_0_reads_week_1_and_month_1(tmp_path_factory):
    ready = fx.layers_rows(dict(fx.READY_SPEC), fx.READY_SETUP, "ready_to_lay")
    plan = mc.count(fx.plan_input({"layers": "ready_to_lay"}), fx.tables(tmp_path_factory.mktemp("ready"), ready))
    assert plan.cases["typical"].types["layers"].first_sale_day == 0
    assert _label_month(plan, "layers") == 1
    broiler = _count_broilers(tmp_path_factory.mktemp("b0"), "0")
    assert broiler.cases["typical"].types["broilers"].first_sale_day == 0
    assert _label_week(broiler) == 1


@pytest.mark.parametrize("weeks,week", [("5.5", 6), ("6", 6), ("6.2", 7)])
def test_ac3_broiler_first_sales_near_days_38_42_and_43_read_week_6_6_and_7(tmp_path, weeks, week):
    """38.5, 42 and 43.4 days stand in for the days 38, 42 and 43 (decimal
    weeks only); the exact days are asserted on mc.start_week above."""
    plan = _count_broilers(tmp_path, weeks)
    assert plan.cases["typical"].types["broilers"].first_sale_day == Fraction(str(weeks)) * 7
    assert _label_week(plan) == week


def test_ac3_the_mixed_total_names_the_month_of_the_type_that_sells_last(tmp_path_factory):
    rows = pmt.dedupe(pmt.merge(
        fx.layers_rows(_layer_spec(20), fx.MIXED_LAYER_SETUP, "day_old_chicks"),
        pmt.merge(pmt.layer_rows("kienyeji", _layer_spec(22)),
                  pmt.setup_for("kienyeji", fx.N, "day_old_chicks",
                                tuple(x * fx.THOUSAND for x in fx.KIENYEJI_SETUP), 100),
                  pmt.places_free())))
    plan = mc.count(fx.plan_input({"layers": "day_old_chicks", "kienyeji": "day_old_chicks"}),
                    fx.tables(tmp_path_factory.mktemp("mix"), rows))
    assert _label_month(plan, "layers") == 5 and _label_month(plan, "kienyeji") == 6
    assert plan.labels["total_start_month"] == 6
    assert plan.labels["total"].startswith("Whole plan, per month from about month 6, when the kienyeji")


def test_ac3_the_restock_x_stays_the_elapsed_month_rounded_down_and_is_not_the_label_rule(
        tmp_path_factory):
    """The build fails if one rule is used for both: on the dip and the
    ready-to-lay gap fixtures the restock months are the elapsed months
    (17, 34 and 12, 29) while the label rule on the same flock arrivals
    would give one more, so neither rule can stand in for the other."""
    for name, rows, kinds, months in (
            ("dip", fx.dip_rows(), {"layers": "day_old_chicks"}, [17, 34]),
            ("ready", fx.ready_rows(), {"layers": "ready_to_lay"}, [12, 29])):
        plan = mc.count(fx.plan_input(kinds), fx.tables(tmp_path_factory.mktemp(name), rows))
        assert [r["month"] for r in plan.restocks] == months, name
        for stock in plan.restocks:
            arrivals = [plan.cases[c].types["layers"].flocks[stock["n"]]["arrival"] for c in mc.CASES]
            earliest = min(arrivals)
            assert stock["month"] == int(earliest // M)              # rounded down
            assert mc.start_month(earliest) == stock["month"] + 1    # the label rule differs here
    # and on an edge day the two rules also differ
    assert mc.month_of(M * 5) == 6 and mc.start_month(M * 5) == 5


def test_ac3_step_1_shows_the_new_labels(monkeypatch, tmp_path_factory):
    layers = fx.tables(tmp_path_factory.mktemp("s1l"), fx.layers_rows(_layer_spec(22), fx.DIP_SETUP, "day_old_chicks"))
    broilers = fx.tables(tmp_path_factory.mktemp("s1b"),
                         fx.broilers_rows(dict(fx.BROILER_SPEC, market_weeks=Fraction("6.2")), fx.BROILER_SETUP))
    big = {"length": "5000", "width": "5000", "budget": "50000000"}
    for money, answers, expect in (
            (layers, {"layers": "1000", "flock_start_layers": "day_old_chicks"}, "from about month 6"),
            (broilers, {"type_layers": "", "layers": "", "flock_start_layers": "",
                        "type_broilers": "on", "broilers": "1000"}, "from about week 7")):
        monkeypatch.setattr(step1, "MoneyTables", lambda money=money: money)
        values = {k: v for k, v in {**BASE, **big, **answers}.items() if v != ""}
        page = Client().post("/planner/en/submit/", {**values, "form_token": _token()}).content.decode()
        assert expect in _plain(page), expect
        standin.reset()


# ================================================================== AC4

MONEY_SHORT = {"unit": "metres", "length": "5000", "width": "5000", "budget": "5000",
               "type_layers": "on", "layers": "300", "flock_start_layers": "ready_to_lay"}
MONTHS = {"en": ["January", "February", "March", "April", "May", "June", "July", "August",
                 "September", "October", "November", "December"],
          "sw": ["Januari", "Februari", "Machi", "Aprili", "Mei", "Juni", "Julai", "Agosti",
                 "Septemba", "Oktoba", "Novemba", "Desemba"]}
CHECKED = {"en": "Last checked in {month}.", "sw": "Ilikaguliwa mwisho mwezi {month}."}
FLAG = {"en": "This range may be out of date.", "sw": "Kiwango hiki huenda kimepitwa na wakati."}
RANGE = {"en": re.compile(r"about KES [\d,]+ to [\d,]+ more"),
         "sw": re.compile(r"takriban KES [\d,]+ hadi [\d,]+ zaidi")}


@pytest.fixture
def money_pair(monkeypatch, tmp_path_factory):
    """Two money-short step 1 fixtures on made-up tables with a moved clock:
    one whose figures were last checked in March 2026, 9 whole months before
    the moved clock (old), one checked in November 2026 (recent)."""
    old = fx.tables(tmp_path_factory.mktemp("old"), fx.linear_rows(), month="2026-03")
    recent = fx.tables(tmp_path_factory.mktemp("recent"), fx.linear_rows(), month="2026-11")

    def page(lang, which):
        money = {"old": old, "recent": recent}[which]
        monkeypatch.setattr(step1, "MoneyTables", lambda: money)
        clock.set(clock.eat(2026, 12, 13, 10))      # March is 9 whole months back, November 1
        values = {"length": "60", "width": "40", "layers": "200", "flock_start_layers": "ready_to_lay",
                  "budget": "1000"}
        values = {k: v for k, v in {**BASE, **values}.items() if v != ""}
        standin.reset()
        return Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token(lang)}).content.decode()

    return page


def _top(page):
    return re.search(r'<div class="top">(.*?)</div>', page, re.S).group(1)


def _budget(page):
    return page.split("<h2>")[2]


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_old_figures_flag_only_the_budget_checks_range_and_the_top_line_counts_once(money_pair, lang):
    page = money_pair(lang, "old")
    top, budget = _top(page), _budget(page).split("<h2>")[0]
    in_top = RANGE[lang].search(html.unescape(top))
    assert in_top, top
    # the top line's money range carries neither month nor flag
    assert "Last checked" not in top and "Ilikaguliwa" not in top and 'class="flag"' not in top
    # the same range in the budget check carries its month and the old-figure flag
    assert in_top.group(0) in html.unescape(budget)
    assert CHECKED[lang].format(month=f"{MONTHS[lang][2]} 2026") in html.unescape(budget)
    assert FLAG[lang] in html.unescape(budget) and budget.count('class="flag"') == 1
    # every flag on the page sits beside a month line, none in the top line
    assert page.count('class="flag"') == page.count('class="small">' + CHECKED[lang].split("{")[0])


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_recent_figures_carry_the_month_and_no_flag(money_pair, lang):
    page = money_pair(lang, "recent")
    top, budget = _top(page), _budget(page).split("<h2>")[0]
    in_top = RANGE[lang].search(html.unescape(top))
    assert in_top and in_top.group(0) in html.unescape(budget)
    assert "Last checked" not in top and "Ilikaguliwa" not in top
    assert CHECKED[lang].format(month=f"{MONTHS[lang][10]} 2026") in html.unescape(budget)
    assert 'class="flag"' not in page and FLAG[lang] not in html.unescape(page)


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_the_printed_page_keeps_the_month_line_the_flag_and_repeats_the_top_line(money_pair, lang):
    page = money_pair(lang, "old")
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    printed = re.search(r"@media print\{(.*)\}\s*$", css.strip(), re.S).group(1)
    hidden = [h.strip() for h in re.findall(r"([^{}]+)\{[^}]*display:none[^}]*\}", printed)]
    assert hidden == ["a.screen"]          # nothing the farmer must read is hidden in print
    assert ".sheet>.top{display:table-header-group" in printed
    assert ".flag" not in "".join(hidden) and ".small" not in "".join(hidden)


# ================================================================== AC5

def _options(page, name):
    select = re.search(rf'<select id="id_{name}" name="{name}"[^>]*>(.*?)</select>', page, re.S).group(1)
    return [(value, html.unescape(label)) for value, label in
            re.findall(r'<option value="([^"]*)"[^>]*>(.*?)</option>', select, re.S)]


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_the_water_and_the_power_none_choices_read_differently_in_swahili(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    water = dict(_options(page, fields.WATER_SOURCE))
    power = dict(_options(page, fields.POWER))
    if lang == "sw":
        assert water["none"] == "Hakuna chanzo cha maji"
        assert power["none"] == "Hakuna umeme"
        assert water["none"] != power["none"]
    else:
        assert water["none"] == power["none"] == "None"


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_values_order_and_every_other_label_are_unchanged(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    spec = {f["name"]: f for f in fields.FIELDS}
    for name in (fields.WATER_SOURCE, fields.POWER):
        options = _options(page, name)
        assert [value for value, _ in options] == [""] + spec[name]["choices"]
        for value, label in options[1:]:
            if value != "none":
                assert label == wording.text("choice_" + value, lang)
    assert wording.text("choice_none_water", "en") == wording.text("choice_none_power", "en") == "None"
    assert "choice_none" not in wording.ENTRIES
    assert spec[fields.WATER_SOURCE]["choices"] == ["piped", "borehole", "rain_tank", "none"]
    assert spec[fields.POWER]["choices"] == ["mains", "solar", "none"]
