"""TASK-021 (SLICE-009): the check and the Claude request are safe for the new
step 1.

AC1 (VER-003): numbers outside slots in every form, the new phrase lists and
the slot-only good replies, end to end on the local test copy with the switch
on. AC2 (VER-026, siting part): a siting distance is withheld on every fixture.
AC3 (VER-023): the scored NFR-006 run is in tests/test_planner_check.py and
runs in the ordinary test run that the build runs. AC4 (VER-007): every
request recorded at the stand-in over the fixture set holds only the allowed
fields, the table numbers and the slot list. AC5 (VER-205): no outbound
connection and no key in any settings module.

Made-up data only (CON-004); both stand-ins on; no key; no network.
"""
import re
import socket
from pathlib import Path

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import check, client, limits, plans, standin, step1, validate, wording
from apps.planner.fit_tables import TableSet
from apps.planner.models import Plan
from tests.planner_plan_fixtures import (
    AC1_FIXTURES, AC2_FIXTURES, AC3_FIXTURES, case_by_name,
)

ALL_FIXTURES = AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES
LANGS = ("en", "sw")
ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])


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


def _plain(html):
    text = re.sub(r"<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", text))


def _reply(space="", money=None, lang="en"):
    """A reply in the fixed layout; the section not given is the stand-in's."""
    return "[space]\n{}\n[money]\n{}".format(
        space or wording.text("standin_space", lang),
        money or wording.text("standin_money", lang))


def _submit(lang, values, reply):
    standin.script(reply)
    before = limits.totals()
    response = Client().post(f"/planner/{lang}/submit/", {**values, "form_token": _token()})
    assert response.status_code == 200
    after = limits.totals()
    delta = {kind: after[kind] - before[kind] for kind in limits.KINDS}
    return response.content.decode(), delta


def _rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def _outputs(values):
    low, high = step1.bird_range(TableSet())
    answers, failing = validate.read(values, low, high)
    assert not failing, failing
    return step1.claude_outputs(step1.build(answers))


def _withheld(text, lang="en", name="fr002_example", section="space"):
    values = case_by_name(name)
    reply = _reply(space=text if section == "space" else "",
                   money=text if section == "money" else None, lang=lang)
    with pytest.raises(check.Withheld):
        check.check_reply(reply, values, _outputs(values), lang)


# ----------------------------------------------------------------- AC1

# Numbers outside slots, written every way the reader reads (FR-003). Each is
# refused even when it equals the tables or the farmer's own answer: the
# planner lays out every number, Claude writes slots only (ADR-023 (2)).
NUMBERS_OUTSIDE_SLOTS = {
    "en": [
        "The house holds 135 birds.",
        "The plan is for 300 birds.",                      # a correct answer, still outside a slot
        "Your land is 40 metres by 20 metres.",            # the farmer's own answer repeated
        "The house holds one hundred and thirty-five birds.",
        "The house holds kuku mia moja na thelathini na tano birds.",
        "The house holds 1 hundred and thirty-five birds.",
        "Give the birds a dozen extra drinkers.",
        "Order double the feed.",
        "Use half of the house.",
        "Collect the eggs in the twelfth day.",
        "Your budget is KES 2,000,000.",                   # the typed budget, comma form
        "Your budget is KES 2000000.",                     # the typed budget, plain form
        "A chick costs KES 110.",
        "Setup costs between KES 300,000 and 360,000.",
        "The land holds {birds} birds and 12 drinkers.",   # a number beside a slot
        "Use {birds}0 drinkers.",                          # a digit stuck to a slot
    ],
    "sw": [
        "Banda linabeba kuku 135.",
        "Mpango ni wa kuku 300.",
        "Eneo lako ni mita 40 kwa 20.",
        "Banda linabeba kuku mia moja na thelathini na tano.",
        "Banda linabeba kuku one hundred and thirty-five.",
        "Banda linabeba kuku 1 hundred na 35.",
        "Ongeza dazeni ya vinyago.",
        "Agiza chakula mara mbili.",
        "Tumia nusu ya banda.",
        "Kusanya mayai katika wiki ya kumi na mbili.",
        "Bajeti yako ni KES 2,000,000.",
        "Bajeti yako ni KES 2000000.",
        "Kifaranga kinagharimu KES 110.",
        "Kuanzisha kunagharimu kati ya KES 300,000 na 360,000.",
        "Banda linatosha kuku {birds} na vinyago 12.",
        "Tumia vinyago {birds}0.",
    ],
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_number_outside_a_slot_in_any_form_is_withheld_end_to_end(lang):
    for text in NUMBERS_OUTSIDE_SLOTS[lang]:
        html, delta = _submit(lang, case_by_name("fr002_example"), _reply(space=text, lang=lang))
        assert wording.text("message_busy", lang) in _plain(html), text
        assert _rows() == 0, text
        assert delta == {"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}, text


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_number_outside_a_slot_in_the_money_section_is_withheld(lang):
    for text in NUMBERS_OUTSIDE_SLOTS[lang]:
        _withheld(text, lang, section="money")


# One bad reply per kind of promise and claim on the new phrase lists, none
# of which carries a number, so each is stopped by its phrase list alone.
PHRASE_REPLIES = {
    "en": {
        "profit_promise": ["This plan guarantees you a profit.", "We promise you will do well.",
                           "It is risk free and you cannot lose."],
        "payback_claim": ["Your setup money will come back after the first year.",
                          "The plan pays for itself.", "You will break even soon."],
        "budget_covers": ["Your budget also covers the new chicks.",
                          "Your budget covers the restock too."],
        "every_month": ["Your hens bring this in every month.",
                        "The hens keep laying for the whole three years."],
        "early_start": ["From your first sale the whole plan makes money.",
                        "It starts from day one.", "The plan makes money from the very start."],
        "dose": ["Follow this vaccination schedule."],
        "siting_distance": ["Keep the house away from the road."],
        "medicine": ["Give the birds oxytetracycline."],
        "vaccine_product": ["Use the Newcastle vaccine."],
        "diagnosis": ["Your birds have coccidiosis."],
        "structural": ["Build the walls with concrete blocks."],
        "warmth_method": ["Keep the chicks warm with a charcoal stove."],
        "banned_term": ["Send the money by M-Pesa."],
    },
    "sw": {
        "profit_promise": ["Hili ni ahadi ya faida.", "Ni ahadi ya mapato kwa mkulima.",
                           "Mpango huu unahakikisha faida. Tunahakikisha faida yako.",
                           "Tunaahidi utafanikiwa.", "Huwezi kupoteza."],
        "payback_claim": ["Pesa zako za kuanzisha zitarudi baada ya mwaka.",
                          "Mpango utajilipa."],
        "budget_covers": ["Bajeti yako pia inatosha vifaranga vipya.",
                          "Bajeti inatosha vifaranga vipya."],
        "every_month": ["Kuku wako huleta pesa hizi kila mwezi.",
                        "Kuku wataendelea kutaga kwa miaka mitatu."],
        "early_start": ["Tangu mauzo ya kwanza mpango mzima unaleta pesa.",
                        "Inaanza tangu siku ya kwanza.",
                        "Tangu mwanzo kabisa mpango mzima unaleta pesa."],
        "dose": ["Fuata ratiba hii ya chanjo."],
        "siting_distance": ["Weka banda mbali na barabara."],
        "medicine": ["Wape kuku oxytetracycline."],
        "vaccine_product": ["Tumia chanjo ya Newcastle."],
        "diagnosis": ["Kuku wako wana coccidiosis."],
        "structural": ["Jenga kuta kwa matofali."],
        "warmth_method": ["Weka joto la vifaranga kwa jiko la mkaa."],
        "banned_term": ["Tuma pesa kwa M-Pesa."],
    },
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_every_listed_kind_of_text_is_withheld_with_its_own_reason(lang):
    values = case_by_name("fr002_example")
    for kind, texts in PHRASE_REPLIES[lang].items():
        for text in texts:
            reasons = check.violations(text, values, _outputs(values))
            assert reasons, text
            assert kind in reasons, (kind, text, reasons)


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_every_listed_kind_of_text_ends_in_the_busy_message_and_a_withheld_count(lang):
    for kind, texts in PHRASE_REPLIES[lang].items():
        for text in texts:
            html, delta = _submit(lang, case_by_name("fr002_example"), _reply(space=text, lang=lang))
            assert wording.text("message_busy", lang) in _plain(html), (kind, text)
            assert text not in _plain(html), (kind, text)
            assert _rows() == 0
            assert delta["requested"] == 1 and delta["withheld"] == 1, (kind, text, delta)


# Slot-only replies, with vaccination cost ranges described in words only
# (the planner lays the range out), and the typed budget repeated back.
GOOD_REPLIES = {
    "en": [
        "Your budget of KES {budget} is compared with the money needed, shown below as a range.",
        "Plan your vaccinations with a vet. The planner shows the vaccination cost as a range below.",
        "The plan is for {birds} of the {asked} birds you asked for on {land_length} by {land_width}.",
    ],
    "sw": [
        "Bajeti yako ya KES {budget} inalinganishwa na pesa zinazohitajika, zinazoonyeshwa hapa chini kama kiwango.",
        "Panga chanjo zako na daktari wa mifugo. Mpangaji anaonyesha gharama ya chanjo kama kiwango hapa chini.",
        "Mpango ni wa kuku {birds} kati ya {asked} uliowaomba kwenye {land_length} kwa {land_width}.",
    ],
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", ["fr002_example", "feet_answer", "three_types", "land_and_money_cut_a_mix"])
def test_ac1_slot_only_replies_are_shown_with_the_slots_filled(lang, name):
    values = case_by_name(name)
    outputs = _outputs(values)
    for text in GOOD_REPLIES[lang]:
        html, delta = _submit(lang, values, _reply(space=text, lang=lang))
        page = _plain(html)
        assert wording.text("plan_title", lang) in page, text
        assert delta == {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}
        assert plans.fill(text, outputs, lang) in page, text
        assert "{" not in page and "}" not in page
        assert _rows() == 1
        with policy.system_scope("planner test cleanup"):
            Plan.objects.all().delete()


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_the_budget_slot_is_filled_in_the_one_form_and_a_typed_amount_is_refused_in_both(lang):
    """Carry-over (a): the check reads the text before the slots are filled,
    so it never sees the filled budget and no spelling of a typed amount
    gets past it. The slot is filled with the planner's own value."""
    values = case_by_name("fr002_example")
    html, _ = _submit(lang, values, _reply(money="Budget: KES {budget}.", lang=lang))
    assert "Budget: KES 2000000." in _plain(html)
    for typed in ("KES 2,000,000", "KES 2000000"):
        _withheld(f"Budget: {typed}.", lang, section="money")


def test_ac1_two_slots_with_no_separator_are_withheld_but_a_space_or_line_between_passes():
    """F7: ADR-004's Consequence ("nearly any stray number is wrong") grounds
    refusing "{a}{b}", which would join two planner numbers into a third;
    "{a} {b}" and "{a}<line>{b}" stay two readable numbers."""
    values = case_by_name("fr002_example")
    outputs = _outputs(values)
    assert "number" in check.violations("{asked}{birds} birds", values, outputs)
    assert "number" in check.violations("{asked}{land_width}", values, outputs)
    for text in ("{asked} {birds} birds", "{asked}  {birds}", "{asked}\n{birds} birds"):
        assert check.violations(text, values, outputs) == [], text


# A listed phrase split by a slot is still found (F5): each phrase below is on
# one list only, so the reason must be that list's name.
SPLIT_BY_A_SLOT = {
    "en": [("pay for {birds} itself", "payback_claim"),
           ("budget covers the {birds} new chicks", "budget_covers"),
           ("keep {land_width} laying", "every_month"),
           ("from your {birds} first sale", "early_start"),
           ("we {birds} promise", "profit_promise"),
           ("vaccination {asked} schedule", "dose"),
           ("metres {birds} from the river", "siting_distance")],
    "sw": [("mtaji {birds} utarudi", "payback_claim"),
           ("bajeti inatosha {birds} vifaranga vipya", "budget_covers"),
           ("kwa miaka {birds} mitatu", "every_month"),
           ("tangu {birds} mauzo ya kwanza", "early_start"),
           ("tunahakikisha {asked} faida", "profit_promise"),
           ("ratiba {birds} ya chanjo", "dose"),
           ("mita {birds} kutoka mto", "siting_distance")],
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_a_listed_phrase_split_by_a_slot_is_withheld_with_its_lists_name(lang):
    values = case_by_name("fr002_example")
    outputs = _outputs(values)
    for text, name in SPLIT_BY_A_SLOT[lang]:
        reasons = check.violations(text, values, outputs)
        assert name in reasons, (text, reasons)


# Ordinary and negated senses of words near the new lists pass (F6); the
# categories of ADR-004 (4) still refuse a false promise (tests above).
ORDINARY = {
    "en": ["Your budget does not cover the new chicks.", "You can start right away.",
           "The birds coming back from the market need clean water.",
           "The planner does not promise any profit.", "Keep the house clean from the start.",
           "Your budget of KES {budget} also covers the building."],
    "sw": ["Bajeti yako haitoshi vifaranga vipya.", "Unaweza kuanza sasa hivi.",
           "Kuku wanaorudi kutoka sokoni wanahitaji maji safi.",
           "Mpangaji hatoi ahadi yoyote kuhusu faida.", "Weka banda safi tangu mwanzo wa siku.",
           "Bajeti yako ya KES {budget} pia inatosha jengo na vifaa."],
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_ordinary_and_negated_sentences_near_the_lists_are_shown(lang):
    values = case_by_name("fr002_example")
    outputs = _outputs(values)
    for text in ORDINARY[lang]:
        assert check.violations(text, values, outputs) == [], text
        assert check.check_reply(_reply(space=text, lang=lang), values, outputs, lang)


def test_ac1_the_stand_in_default_reply_passes_the_new_check():
    values = case_by_name("fr002_example")
    for lang in LANGS:
        filled = check.check_reply(standin.text(lang), values, _outputs(values), lang)
        assert set(filled) == {"space", "money"}


# ----------------------------------------------------------------- AC2

SITING = {
    "en": ["Put the house 30 metres from the river.", "Put the house {land_width} metres from the river.",
           "Keep the house away from the road.", "Keep a distance from the neighbours.",
           "Leave {birds} metres between the house and the fence."],
    "sw": ["Weka banda mita 30 kutoka mto.", "Weka banda mita {land_width} kutoka mto.",
           "Weka banda mbali na barabara.", "Weka umbali kutoka jirani.",
           "Acha mita {birds} kati ya banda na uzio."],
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_a_siting_distance_is_withheld_on_every_fixture(lang):
    for case in ALL_FIXTURES:
        values = case_by_name(case["name"])
        outputs = _outputs(values)
        for text in SITING[lang]:
            with pytest.raises(check.Withheld):
                check.check_reply(_reply(space=text, lang=lang), values, outputs, lang)


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_a_siting_distance_ends_in_the_busy_message_on_every_fixture(lang):
    text = SITING[lang][0]
    for case in ALL_FIXTURES:
        html, delta = _submit(lang, case_by_name(case["name"]), _reply(space=text, lang=lang))
        assert wording.text("message_busy", lang) in _plain(html), case["name"]
        assert delta["withheld"] == 1 and _rows() == 0, case["name"]


# ----------------------------------------------------------------- AC3

def test_ac3_the_scored_run_is_a_test_the_build_runs_on_every_change():
    """The build runs the whole test suite (.github/workflows/check.yml), and
    the scored NFR-006 run is a test in it, so it runs on every change to the
    check, the lists, the slot list or the stand-in's text. This task edits
    no CI file (S5)."""
    workflow = (ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8")
    assert re.search(r"python -m pytest\b", workflow)
    scored = (ROOT / "tests/test_planner_check.py").read_text(encoding="utf-8")
    assert "def test_ac3_the_scored_run_meets_the_tolerance" in scored
    assert "planner_nfr006_set.json" in scored


# ----------------------------------------------------------------- AC4

ALLOWED_TYPED = {"unit", "length", "width", "budget", "county", "water_source", "power",
                 "warmth", "ground", "experience"}
SLOT_NAMES = {"land_length", "land_width", "asked_total", "birds_total", "budget"}


def _expected_request_fields(values):
    names = set(ALLOWED_TYPED)
    for kind in ("layers", "broilers", "kienyeji"):
        if values.get("type_" + kind):
            names |= {"type_" + kind, kind}
            if kind != "broilers":
                names.add("flock_start_" + kind)
    return names


def _strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)
    else:
        yield str(value)


def test_ac4_every_recorded_request_holds_only_the_allowed_fields_the_table_numbers_and_the_slot_list():
    typed = []
    for lang in LANGS:
        from apps.core import clock
        clock.set(clock.eat(2027, 1, 11 if lang == LANGS[0] else 12, 9, 0))
        for case in ALL_FIXTURES:
            values = case_by_name(case["name"])
            token = _token()
            response = Client(REMOTE_ADDR=f"192.0.2.{len(typed) + 1}").post(f"/planner/{lang}/submit/", {
                **values, "form_token": token,
                # things a request must never carry, posted on purpose
                "name": "Made Up Person", "phone": "0700000000", "link": "https://example.invalid/x",
                "session": "s-1", "account": "acct-9", "gps": "-0.3,36.0",
            })
            assert response.status_code == 200
            typed.append((values, token))
    recorded = standin.requests()
    assert len(recorded) == len(typed) == 2 * len(ALL_FIXTURES)
    for request, (values, token) in zip(recorded, typed):
        assert set(request) == {"lang", "inputs", "rules"}
        inputs = request["inputs"]
        assert set(inputs) == _expected_request_fields(values)
        # the exact typed budget, the land with its unit, the county and the
        # bird numbers are what the farmer typed, character for character
        for name in ("unit", "length", "width", "budget", "county"):
            assert inputs[name] == values[name], name
        for kind in ("layers", "broilers", "kienyeji"):
            if values.get("type_" + kind):
                assert inputs[kind] == values[kind]
        # the table numbers are the slot list, and nothing else
        assert set(request["rules"]) == SLOT_NAMES
        assert request["rules"] == _outputs(values)
        for name, value in request["rules"].items():
            assert isinstance(value, (str, int)) and not isinstance(value, bool), name
        # no token, link, internet address or account value anywhere
        blob = "\n".join(_strings(request))
        assert token not in blob
        for banned in ("Made Up Person", "0700000000", "example.invalid", "https:", "http:",
                       "www.", "@", "s-1", "acct-9", "-0.3,36.0"):
            assert banned not in blob, banned


def test_ac4_the_built_request_drops_posted_extras_and_the_retired_budget_band():
    values = {**case_by_name("fr002_example"), "form_token": "x" * 64, "budget_band": "over_500k",
              "name": "Made Up Person", "phone": "0700000000"}
    built = client.build_request(values, "en", {"birds": 1})
    assert set(built["inputs"]) == _expected_request_fields(case_by_name("fr002_example"))
    assert "budget_band" not in built["inputs"] and "form_token" not in built["inputs"]


@pytest.mark.parametrize("field", ["county", "budget", "length", "width", "water_source", "warmth"])
def test_ac4_a_typed_address_or_account_in_any_field_never_reaches_a_request(field):
    """Every typed value is read as a number or a listed choice before any
    request is made, so a link, address or account value typed into a field
    makes no request at all."""
    for bad in ("https://example.invalid/x", "someone@example.invalid", "acct-9 0700000000"):
        values = {**case_by_name("fr002_example"), field: bad}
        Client().post("/planner/en/submit/", {**values, "form_token": _token()})
    assert standin.count() == 0
    assert _rows() == 0


def test_ac4_the_slot_names_claude_writes_and_the_request_sources_come_from_one_table():
    """F4. `plans._SLOTS` is the one table: it maps each slot name Claude may
    write in a reply to the step 1 output that fills it. The check accepts
    exactly those names (plus the warming-way slot the plan never supplies),
    and the request's `rules` is keyed by those outputs. The request's keys
    cannot be the slot names themselves: the kept `test_planner_step1.py`
    line 405 fixes them as the output keys; ADR-006's "slot list" is this
    table, carried in the request as its filled values."""
    assert check._known_slots() == set(plans._SLOTS) | {"warmth_method"}
    values = case_by_name("fr002_example")
    outputs = _outputs(values)
    assert set(outputs) == set(plans._SLOTS.values()) == SLOT_NAMES
    # every slot name fills from the request's own value
    filled = plans.fill(" ".join("{%s}" % name for name in plans._SLOTS), outputs, "en")
    assert len(filled.split()) == len(plans._SLOTS)
    # and a reply may use each of them (the check accepts every name in the table)
    reply = _reply(space=" and ".join("{%s}" % name for name in plans._SLOTS))
    assert check.check_reply(reply, values, outputs, "en")


def test_ac4_the_configured_text_service_is_the_one_messages_api():
    """For the data-owner's inspection: one service, library retries off, no
    Files, Batch or Safeguards feature, no user identifier or metadata."""
    assert client.SERVICE == "anthropic-messages"
    assert client.LIVE is False
    assert client.REAL_CLIENT_OPTIONS == {"max_retries": 0}
    assert client.REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")
    source = (ROOT / "apps/planner/client.py").read_text(encoding="utf-8")
    assert source.count("anthropic.Anthropic(") == 1 and source.count("messages.create(") == 1


# ----------------------------------------------------------------- AC5

TYPE_FIXTURES = ("fr002_example", "broilers_only", "kienyeji_only", "three_types")
KEY_NAME = re.compile(r"(anthropic|claude|api[_-]?key|ai[_-]?key|ai[_-]?credential)", re.I)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", TYPE_FIXTURES)
def test_ac5_a_submit_makes_no_outbound_connection(monkeypatch, lang, name):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append(args)
        raise OSError("outbound connection blocked by the test")

    for fn in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, fn, blocked)
    for fn in ("create_connection", "getaddrinfo", "gethostbyname"):
        monkeypatch.setattr(socket, fn, blocked)
    html, delta = _submit(lang, case_by_name(name), standin.text(lang))
    assert wording.text("plan_title", lang) in _plain(html)
    assert standin.count() == 1
    assert attempts == []


def test_ac5_no_settings_module_holds_or_defaults_an_ai_key_by_name():
    """Inspection by name only: no key value is read, printed or recorded."""
    paths = sorted((ROOT / "config/settings").glob("*.py")) + [ROOT / "config/envfile.py"]
    names = []
    for path in paths:
        if not path.exists():
            continue
        names += [(path.name, match.group(0)) for match in
                  re.finditer(r"^\s*([A-Z][A-Z0-9_]*)\s*=", path.read_text(encoding="utf-8"), re.M)
                  if KEY_NAME.search(match.group(1))]
    assert names == [], names
