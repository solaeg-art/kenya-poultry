"""TASK-005 (T-016), brought to the free-entry form of requirements v026 by
TASK-019 (T-038): the planner form pages (AC1, VER-001), the statements and
the notice above submit (AC3, VER-020, the automated part), the page
weight and the form token claimed once. Synthetic wording and fixtures
only (CON-004). The build's automatic run keeps the planner switch at its
default, off (Q-103 A), so these tests turn it on for themselves; the
switch-off answer is tested here too.

AC4 of TASK-005 (cookies and the no-read rule) is in
tests/test_planner_cookieless.py. FR-009's refusals (VER-009) are in
tests/test_planner_fr009.py and step 1's page (VER-002) in
tests/test_planner_step1.py.
"""
import html
import re
import threading
from html.parser import HTMLParser

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import fields as planner_fields
from apps.planner import standin, step1, wording
from apps.planner.models import Arrangement, InvalidInputCount, Plan
from tests.planner_plan_fixtures import BASE

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("sw", "en")

# Fixed exactly (FR-011 / Q-066 and FR-002 / Q-057).
Q066 = ("The plan text is written by Anthropic's AI, Claude. Anthropic "
        "normally keeps what it receives for 30 days, may keep items its "
        "safety systems flag for up to 2 years, and keeps copies longer "
        "when the law requires. We never send your name or phone number.")
Q057 = ("This is a preliminary guide, not a construction or veterinary "
        "plan. Have it checked by a qualified fundi, engineer and vet "
        "before building. We are not responsible for how it is built or "
        "used.")
# The money warning as requirements v026 BR-010 (Q-128) fixes it; the
# month is filled in.
Q128 = ("All prices, costs and profits are estimates from published sources "
        "last checked in {month}. They change. Check prices locally before "
        "you spend money. We do not promise any profit.")
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]


@pytest.fixture(autouse=True)
def clean_standin():
    standin.reset()
    yield
    standin.reset()


@pytest.fixture(autouse=True)
def clean_plans():
    """No plan row from an earlier test is visible to a test here (the
    simultaneous test commits outside the test transaction and cleans up
    after itself)."""
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    """These tests run with the planner switch on (Q-103 A: only the
    planner's own tests switch it on; the build's run keeps it off)."""
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    yield


def _plain(page_html):
    """The page's text: tags out, entities resolved, spacing flattened,
    so wording entries are matched word for word."""
    text = html.unescape(re.sub(r"<[^>]*>", " ", page_html))
    return re.sub(r"\s+", " ", text)


def _fresh_token(lang="sw"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    found = re.search(r'name="form_token" value="([0-9a-f]{64})"', page)
    assert found, page
    return found.group(1)


def _post(client, lang, values, token):
    return client.post(f"/planner/{lang}/submit/", {**values, "form_token": token})


def _invalid_count():
    row = InvalidInputCount.objects.filter(day=clock.today_eat()).first()
    return row.count if row else 0


def _plan_count():
    """The guarded plan row is read through the policy scope, as the
    service does (TB-2)."""
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


# ------------------------------------------------- wording-list shape

def test_wording_list_is_made_up_and_marked_unapproved():
    """CON-004: the list says so itself."""
    assert wording.DATA["approval"]["status"] == "unapproved"
    assert "made up" in wording.DATA["approval"]["note"]
    assert "unchecked" in wording.DATA["approval"]["note"]
    assert wording.REFUSAL_DATA["approval"]["status"] == "unapproved"


def test_every_wording_entry_has_both_languages():
    for entries in (wording.ENTRIES, wording.REFUSAL_ENTRIES):
        for key, entry in entries.items():
            for lang in LANGS:
                assert entry.get(lang, "").strip(), (key, lang)


def test_english_warning_is_komys_q057_text_word_for_word():
    assert wording.ENTRIES["warning"]["en"] == Q057


def test_english_money_warning_is_the_q128_text_word_for_word():
    assert wording.ENTRIES["money_warning"]["en"] == Q128


def test_notice_entries_cover_every_fr011_element():
    """One wording-list entry per FR-011 element, on the notice path in
    order, plus the two Anthropic sentence slots (ADR-008)."""
    expected = (
        "notice_kept", "notice_how_long", "notice_no_copy", "notice_visit",
        "notice_log_7_days", "notice_anthropic", "notice_no_name_phone",
        "notice_lawful_basis", "notice_rights", "notice_privacy_contact",
    )
    assert wording.NOTICE_KEYS == expected
    for key in expected:
        for lang in LANGS:
            assert wording.ENTRIES[key][lang].strip(), (key, lang)
    for slot in ("notice_anthropic_standard", "notice_anthropic_zero"):
        for lang in LANGS:
            assert wording.ENTRIES[slot][lang].strip(), (slot, lang)


def test_no_anthropic_sentence_says_the_copy_is_gone_within_31_days():
    """No sentence that mentions Anthropic or Claude says or implies that
    Anthropic's copy is gone within 31 days, or a "shortest" setting
    (FR-011, AC2)."""
    for key, entry in wording.ENTRIES.items():
        if not key.startswith("notice"):
            continue
        for lang in LANGS:
            sentence = entry[lang]
            if "Anthropic" in sentence or "Claude" in sentence:
                assert "31" not in sentence, (key, lang, sentence)
                assert "shortest" not in sentence.lower(), (key, lang, sentence)


def test_fields_match_fr001_exactly():
    """FR-001 v026's fields with exactly its choices (AC1): no budget band,
    a typed number each for length, width and budget, a typed whole number
    for each bird type, the Q-141 experience choices, a flock start only
    for layers and kienyeji."""
    assert [f["name"] for f in planner_fields.FIELDS] == [
        "unit", "length", "width", "budget", "county", "layers", "broilers",
        "kienyeji", "water_source", "power", "flock_start", "warmth",
        "ground", "experience",
    ]
    by_name = {f["name"]: f for f in planner_fields.FIELDS}
    assert "budget_band" not in by_name
    for name in ("length", "width", "budget"):
        assert by_name[name]["kind"] == "number"
    for name in ("layers", "broilers", "kienyeji"):
        assert by_name[name]["kind"] == "count"
    choices = {name: f.get("choices") for name, f in by_name.items()}
    assert choices["unit"] == ["metres", "feet"]
    assert choices["water_source"] == ["piped", "borehole", "rain_tank", "none"]
    assert choices["power"] == ["mains", "solar", "none"]
    assert choices["flock_start"] == ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"]
    assert by_name["flock_start"]["per_type"] == ("layers", "kienyeji")
    assert choices["warmth"] == ["hot", "warm", "cool_highland", "not_sure"]
    assert choices["ground"] == ["flat_dry", "sloping", "wet_after_rain", "not_sure"]
    assert choices["experience"] == ["first_time", "few_home_chickens", "kept_layers"]
    assert len(planner_fields.COUNTIES) == 47
    assert planner_fields.COUNTIES[31] == "Nakuru"
    for name in ("length", "width", "budget", "county", "unit", "experience"):
        assert "not_sure" not in (choices.get(name) or []), name


def test_the_bird_range_is_read_once_from_the_bird_table():
    from apps.planner.fit_tables import TableSet

    assert step1.bird_range(TableSet()) == (20, 5000)


# --------------------------------------------------- AC1: the form

class _FormParser(HTMLParser):
    """Lists the form's fields in page order: inputs and selects."""

    def __init__(self):
        super().__init__()
        self.fields = []
        self._select = None
        self._options = []
        self.textareas = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input":
            self.fields.append({"name": attrs.get("name"), "kind": "input",
                                "type": attrs.get("type"), "options": []})
        elif tag == "select":
            self._select = attrs.get("name")
            self._options = []
        elif tag == "option" and self._select is not None:
            self._options.append(attrs.get("value"))
        elif tag == "textarea":
            self.textareas += 1

    def handle_endtag(self, tag):
        if tag == "select" and self._select is not None:
            self.fields.append({"name": self._select, "kind": "select",
                                "type": "select", "options": self._options})
            self._select = None


def _parse_form(page_html):
    parser = _FormParser()
    parser.feed(page_html)
    return parser


FORM_NAMES = [
    "unit", "length", "width", "budget", "county",
    "type_layers", "layers", "flock_start_layers",
    "type_broilers", "broilers",
    "type_kienyeji", "kienyeji", "flock_start_kienyeji",
    "water_source", "power", "warmth", "ground", "experience",
]


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_form_fields_are_exactly_fr001s(client, lang):
    response = client.get(f"/planner/{lang}/")
    assert response.status_code == 200
    page = response.content.decode()
    parser = _parse_form(page)
    names = [f["name"] for f in parser.fields if f["type"] != "hidden"]
    assert names == FORM_NAMES, (lang, names)
    hidden = [f["name"] for f in parser.fields if f["type"] == "hidden"]
    assert hidden == [planner_fields.TOKEN_FIELD], (lang, hidden)
    assert parser.textareas == 0, lang
    types = {f["name"]: f["type"] for f in parser.fields}
    for name in ("length", "width", "budget", "layers", "broilers", "kienyeji"):
        assert types[name] == "number", name
    for name in ("type_layers", "type_broilers", "type_kienyeji"):
        assert types[name] == "checkbox", name
    spec = {f["name"]: f for f in planner_fields.FIELDS}
    selects = {f["name"]: f["options"] for f in parser.fields if f["type"] == "select"}
    # every select starts with the empty "choose one" option, then exactly
    # its listed choices
    for name, options in selects.items():
        base = "flock_start" if name.startswith("flock_start_") else name
        assert options == [""] + spec[base]["choices"], (lang, name, options)
    assert selects["county"][1:] == planner_fields.COUNTIES
    # one flock-start question per layer or kienyeji type, none for broilers
    assert [n for n in selects if n.startswith("flock_start")] == [
        "flock_start_layers", "flock_start_kienyeji"]
    assert "flock_start_broilers" not in names
    # experience once; no band, no free text, no name, phone or location
    assert names.count("experience") == 1
    assert "budget_band" not in names and "band" not in " ".join(names)
    text = _plain(page)
    assert wording.text("coverage_statement", lang) in text, lang
    for field in ("length", "width", "budget", "county", "unit"):
        assert wording.text("field_" + field, lang) in text, (lang, field)
    for key in [k for k in wording.ENTRIES if k.startswith(("field_", "type_"))]:
        label = wording.text(key, lang).lower()
        for marker in ("phone", "band", "exact location"):
            assert marker not in label, (lang, key, marker)
    # the retired band's label (TASK-023 removed its wording key) is not on the page
    assert "budget_band" not in page
    assert {"en": "Budget band", "sw": "Kundi la bajeti"}[lang] not in text


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_the_allowed_range_is_shown_beside_each_bird_field(client, lang):
    page = client.get(f"/planner/{lang}/").content.decode()
    hint = wording.text("range_birds", lang).format(low="20", high="5,000")
    for kind in ("layers", "broilers", "kienyeji"):
        block = re.search(
            rf'<div class="bird">(?:(?!</div>).)*name="{kind}"(?:(?!</div>).)*</div>', page, re.S)
        assert block, kind
        assert hint in _plain(block.group(0)), (lang, kind)
    assert page.count(hint) == 3


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_experience_is_asked_once_with_the_q141_choices(client, lang):
    page = client.get(f"/planner/{lang}/").content.decode()
    options = _parse_form(page)
    experience = next(f for f in options.fields if f["name"] == "experience")
    assert experience["options"] == ["", "first_time", "few_home_chickens", "kept_layers"]
    for key in ("first_time", "few_home_chickens", "kept_layers"):
        assert wording.text("choice_" + key, lang) in _plain(page)
    assert wording.text("choice_kept_layers", "en") == "Kept chickens as a business before"


def test_ac1_each_page_links_to_the_other_language(client):
    for lang, other in (("sw", "en"), ("en", "sw")):
        page = client.get(f"/planner/{lang}/").content.decode()
        assert f'href="/planner/{other}/"' in page, lang


def _result_page(client, lang, **changes):
    """Submit the base answer set with some answers changed; the page."""
    return _post(client, lang, {**BASE, **changes}, _fresh_token(lang)).content.decode()


def _is_result(page, lang):
    text = _plain(page)
    return wording.text("plan_title", lang) in text and \
        wording.refusal_text("fr009_heading", lang) not in text


SIZES = ("0.5", "3", "5000")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("unit", ["metres", "feet"])
@pytest.mark.parametrize("side", ["length", "width"])
@pytest.mark.parametrize("size", SIZES)
def test_ac1_lengths_and_widths_of_every_size_give_a_result(client, lang, unit, side, size):
    page = _result_page(client, lang, unit=unit, **{side: size})
    assert _is_result(page, lang), (unit, side, size)
    assert standin.count() >= 1


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("budget", ["1", "150000", "50000000"])
def test_ac1_budgets_of_every_size_give_a_result(client, lang, budget):
    assert _is_result(_result_page(client, lang, budget=budget), lang), budget


# The bird counts are tried on land and money that hold them, so the
# result is quick; the cut with too little land or money is tested in
# tests/test_planner_step1.py.
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("kind", ["layers", "broilers", "kienyeji"])
@pytest.mark.parametrize("birds", ["20", "5000"])
def test_ac1_20_and_5000_birds_of_each_type_give_a_result(client, lang, kind, birds):
    changes = {"length": "5000", "width": "5000", "budget": "50000000",
               "type_layers": "", "layers": "", "flock_start_layers": "",
               "type_" + kind: "on", kind: birds}
    if kind != "broilers":
        changes["flock_start_" + kind] = "day_old_chicks"
    assert _is_result(_result_page(client, lang, **changes), lang), (kind, birds)


# ----------------------------- AC3: the statements and the notice (VER-020)

def _notice_on(page_html):
    """The rendered notice block's text."""
    block = re.search(r'<div class="notice">(.*?)</div>', page_html, re.S)
    assert block, page_html[:200]
    return _plain(block.group(1))


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_four_statements_come_before_the_submit_button_word_for_word(client, lang):
    page = client.get(f"/planner/{lang}/").content.decode()
    text = _plain(page)
    month = step1.oldest_month()
    year, number = month.split("-")
    month_name = wording.text(f"month_{int(number)}", lang) + " " + year
    statements = [
        wording.text("coverage_statement", lang),
        wording.text("warning", lang),
        wording.text("money_warning", lang).format(month=month_name),
    ]
    statements += wording.notice(lang, Arrangement.STANDARD)
    before_submit = _plain(page[:page.index("<button")])
    for statement in statements:
        assert statement in before_submit, (lang, statement)


def test_ac3_the_english_statements_are_the_requirements_wording(client):
    page = client.get("/planner/en/").content.decode()
    text = _plain(page)
    assert "This planner covers layers, broilers and improved kienyeji, on deep litter only." in text
    assert Q057 in text
    year, number = step1.oldest_month().split("-")
    assert Q128.format(month=f"{MONTHS_EN[int(number) - 1]} {year}") in text
    assert Q066 in text


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_the_notice_names_the_new_answers_and_no_budget_band(client, lang):
    notice = _notice_on(client.get(f"/planner/{lang}/").content.decode())
    kept = wording.text("notice_kept", lang)
    assert kept in notice
    if lang == "en":
        for name in ("length and width", "budget you type", "county", "bird types and numbers",
                     "other choices"):
            assert name in kept, name
    assert "band" not in notice.lower() and "bandi" not in notice.lower()
    # the notice holds exactly the picture-company line the status record allows (slot 7,
    # after the Anthropic sentence; SLICE-012, ADR-021 (5)), once, and still no budget band (line 410)
    assert notice.count(wording.notice(lang, Arrangement.STANDARD)[7]) == 1


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_notice_shows_every_entry_word_for_word_before_submit(client, lang):
    page = client.get(f"/planner/{lang}/").content.decode()
    notice = _notice_on(page)
    for paragraph in wording.notice(lang, Arrangement.STANDARD):
        assert paragraph in notice, (lang, paragraph)
    # the notice block sits before the submit button
    assert page.index('<div class="notice">') < page.index("<button"), lang


def test_ac2_standard_arrangement_shows_komys_q066_sentence(client):
    page = client.get("/planner/en/").content.decode()
    assert Q066 in _notice_on(page)


def test_ac2_zero_retention_arrangement_shows_that_slots_entry_instead(client):
    Arrangement.objects.update_or_create(id=1, defaults={"value": Arrangement.ZERO})
    page = client.get("/planner/en/").content.decode()
    notice = _notice_on(page)
    assert wording.ENTRIES["notice_anthropic_zero"]["en"] in notice
    assert Q066 not in notice


def test_ac2_with_no_record_the_standard_sentence_shows(client):
    Arrangement.objects.all().delete()
    page = client.get("/planner/en/").content.decode()
    assert Q066 in _notice_on(page)


# --------------------------------- a submit without a form token is refused

def test_a_submit_without_a_form_token_is_refused_and_counted(client):
    before = _invalid_count()
    response = client.post("/planner/sw/submit/", BASE)
    assert response.status_code == 200
    assert _plain(response.content.decode()).count(
        wording.refusal_text("fr009_form_unreadable", "sw")) == 1
    assert _plan_count() == 0
    assert standin.count() == 0
    assert _invalid_count() == before + 1


# --------------------------------------------------- AC5: page weight

@pytest.mark.parametrize("lang", LANGS)
def test_ac5_first_load_is_within_100kb_and_loads_nothing_outside(client, lang):
    page = client.get(f"/planner/{lang}/").content.decode()
    assert len(page.encode("utf-8")) <= 100 * 1024, lang
    lowered = page.lower()
    for marker in ("<img", "<script", "<link", "src=", "http://", "https://"):
        assert marker not in lowered, (lang, marker)
    assert '<meta name="referrer" content="same-origin">' in page, lang


# --------------------------------------------------- AC6: one token, one plan

def test_ac6_second_submit_of_the_same_token_shows_the_plan(client):
    token = _fresh_token()
    first = _post(client, "sw", BASE, token)
    assert first.status_code == 200
    assert wording.text("plan_title", "sw") in _plain(first.content.decode())
    second = _post(client, "sw", BASE, token)
    assert second.status_code == 200
    assert wording.text("plan_title", "sw") in _plain(second.content.decode())
    assert _plan_count() == 1
    assert standin.count() == 1


@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_ac6_simultaneous_submits_of_one_token_make_exactly_one_plan(client):
    """Two submits released together while the stand-in is slowed: exactly
    one plan row and one stand-in request; the second shows the plan or
    the busy message. The threads run without the test transaction, so
    this test cleans up after itself."""
    standin.slow(1.0)
    token = _fresh_token()
    barrier = threading.Barrier(2)
    results = [None, None]
    errors = []

    def worker(index):
        try:
            thread_client = Client()
            barrier.wait(timeout=30)
            results[index] = _post(thread_client, "sw", BASE, token)
        except Exception as exc:  # noqa: BLE001 - recorded and asserted on
            errors.append(exc)
        finally:
            from django.db import connections

            connections.close_all()

    try:
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        assert not errors, errors
        assert all(r.status_code == 200 for r in results)
        texts = [_plain(r.content.decode()) for r in results]
        shown = [wording.text("plan_title", "sw") in text for text in texts]
        busy = [wording.text("message_busy", "sw") in text for text in texts]
        assert shown.count(True) >= 1, texts
        assert all(plan or wait for plan, wait in zip(shown, busy)), texts
        assert _plan_count() == 1
        assert standin.count() == 1
    finally:
        standin.slow(0.0)
        with policy.system_scope("planner test cleanup"):
            Plan.objects.all().delete()


# --------------------------------------------- the switch (ADR-014, Q-103 A)

def test_the_planner_is_off_by_default(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    del settings.PLANNER_PUBLIC
    from apps.planner.views import public_on

    assert public_on() is False


def test_switch_off_answers_one_fixed_page_and_creates_nothing(settings):
    settings.PLANNER_PUBLIC = False
    client = Client()
    get_sw = client.get("/planner/sw/")
    get_en = client.get("/planner/en/")
    post = client.post("/planner/en/submit/", BASE)
    for response in (get_sw, get_en, post):
        assert response.status_code == 200
    assert get_sw.content == get_en.content == post.content
    text = _plain(get_sw.content.decode())
    assert wording.text("not_available_title", "en") in text
    assert wording.text("not_available_text", "en") in text
    assert 'name="form_token"' not in get_sw.content.decode()
    assert _plan_count() == 0
    assert standin.count() == 0
    assert _invalid_count() == 0


# ------------------------------- the isolated plan model keeps its guard

def test_plan_model_keeps_the_service_boundary():
    """The plan model sits outside the platform-wide model registry, so
    the existing build checks (buildchecks.protected_models,
    unscoped_reads) cannot see it (Decisions log). This planner-side
    check holds the same line the build checks hold for registered
    farmer-data models: the planner's surface files (views, urls, the
    management command) reach the plan row only through the service
    module, which enters the policy scope after the token matches
    (TB-1, TB-2)."""
    from pathlib import Path

    clone = Path(__file__).resolve().parents[1]
    surface = [
        clone / "apps" / "planner" / "views.py",
        clone / "apps" / "planner" / "urls.py",
        clone / "apps" / "planner" / "management" / "commands" / "create_planner_database.py",
    ]
    managers = re.compile(r"\bPlan\.(objects|_base_manager|_default_manager)\b")
    offenders = []
    for path in surface:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if managers.search(line):
                offenders.append(f"{path.relative_to(clone)}:{number}")
    assert not offenders, offenders
