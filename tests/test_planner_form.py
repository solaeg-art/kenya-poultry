"""TASK-005 (T-016): the planner form pages, the notice, the plain refusal
with the invalid-input count, the page weight, and the form token claimed
once (AC1, AC2, AC3, AC5, AC6). Synthetic wording and fixtures only
(CON-004). The build's automatic run keeps the planner switch at its
default, off (Q-103 A), so these tests turn it on for themselves; the
switch-off answer is tested here too.

AC4 (cookies and the no-read rule) is in tests/test_planner_cookieless.py.
"""
import html
import re
import threading
from decimal import Decimal
from html.parser import HTMLParser

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import fields as planner_fields
from apps.planner import standin, tables, wording
from apps.planner.models import Arrangement, InvalidInputCount, Plan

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

# Made-up valid inputs (AC6); the budget band fits the smallest house of
# the made-up ranges table.
VALID = {
    "length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
    "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
    "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
    "ground": "flat_dry", "experience": "first_time",
}

# One made-up fixture per refusal case per language (AC3). The made-up
# ranges: length 2-30 m, width 1.5-12 m, layers 20-5000, smallest house
# 3 m by 2 m, lowest band that fits it is band index 1. Every direction
# FR-009 names has its own fixture: below the minimum, above the maximum,
# not a whole number, a length shorter than the smallest house, and a
# budget band that is not on the form's list. Since requirements v014
# (TASK-015) the refusal is the heading line and one line per answer that
# does not fit (FR-009), so each case also names its expected lines:
# (wording key, slots), in metres.
INVALID_CASES = {
    "length_below_minimum": {"length": "1"},
    "length_above_maximum": {"length": "31"},
    "width_below_minimum": {"width": "1"},
    "width_above_maximum": {"width": "20"},
    "layers_not_whole": {"layers": "300.5"},
    "layers_below_minimum": {"layers": "10"},
    "layers_above_maximum": {"layers": "6000"},
    "length_shorter_than_smallest_house": {"length": "2.5"},
    "budget_band_cannot_fit": {"budget_band": "under_200k"},
}
_LENGTH = ("fr009_length_metres", {"low": "3", "high": "30"})
_WIDTH = ("fr009_width_metres", {"low": "2", "high": "12"})
_LAYERS = ("fr009_layers", {"low": "20", "high": "5000"})
EXPECTED_LINES = {
    "length_below_minimum": [_LENGTH],
    "length_above_maximum": [_LENGTH],
    "width_below_minimum": [_WIDTH],
    "width_above_maximum": [_WIDTH],
    "layers_not_whole": [_LAYERS],
    "layers_below_minimum": [_LAYERS],
    "layers_above_maximum": [_LAYERS],
    "length_shorter_than_smallest_house": [_LENGTH],  # 2.5 m is shorter than the smallest house
    "budget_band_cannot_fit": [("fr009_budget_choice", {})],
}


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


def _paragraphs(page_html):
    """The text of each paragraph of the page's main part."""
    main = re.search(r"<main>(.*?)</main>", page_html, re.S).group(1)
    return [html.unescape(text) for text in re.findall(r"<p>(.*?)</p>", main, re.S)]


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


def test_every_wording_entry_has_both_languages():
    for key, entry in wording.ENTRIES.items():
        for lang in LANGS:
            assert entry.get(lang, "").strip(), (key, lang)


def test_english_warning_is_komys_q057_text_word_for_word():
    assert wording.ENTRIES["warning"]["en"] == Q057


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
    """The twelve fields in FR-001's order with exactly its choices,
    including each "not sure" (AC1)."""
    assert planner_fields.FIELD_NAMES == [
        "length", "width", "unit", "county", "budget_band", "layers",
        "water_source", "power", "flock_start", "warmth", "ground",
        "experience",
    ]
    choices = {f["name"]: f.get("choices") for f in planner_fields.FIELDS}
    assert choices["unit"] == ["metres", "feet"]
    # requirements v014: "under KES 200,000" is off the form
    assert choices["budget_band"] == ["k200k_to_500k", "over_500k"]
    assert choices["water_source"] == ["piped", "borehole", "rain_tank", "none"]
    assert choices["power"] == ["mains", "solar", "none"]
    assert choices["flock_start"] == ["day_old_chicks", "young_birds", "ready_to_lay", "not_sure"]
    assert choices["warmth"] == ["hot", "warm", "cool_highland", "not_sure"]
    assert choices["ground"] == ["flat_dry", "sloping", "wet_after_rain", "not_sure"]
    assert choices["experience"] == ["first_time", "few_home_chickens", "kept_layers"]
    assert len(planner_fields.COUNTIES) == 47
    assert planner_fields.COUNTIES[31] == "Nakuru"
    assert "not_sure" in choices["flock_start"] + choices["warmth"] + choices["ground"]
    for name in ("length", "width", "layers", "county", "budget_band"):
        assert "not_sure" not in (choices.get(name) or []), name


def test_ranges_table_is_made_up_unchecked_and_complete():
    """The made-up ranges table is marked unchecked and carries the rows
    validation reads (AC3)."""
    ranges = tables.load()
    assert ranges.checked is False
    assert ranges.version == "1"
    assert len(ranges.fingerprint) == 64
    assert ranges.rows["length"] == (Decimal("2"), Decimal("30"))
    assert ranges.rows["width"] == (Decimal("1.5"), Decimal("12"))
    assert ranges.rows["layers"] == (Decimal("20"), Decimal("5000"))
    assert ranges.smallest_house == (Decimal("3"), Decimal("2"))
    assert ranges.lowest_budget_band == 1
    raw = tables.FILE.read_text(encoding="utf-8")
    assert "UNCHECKED" in raw and "made-up" in raw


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


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_form_fields_are_exactly_the_twelve(client, lang):
    response = client.get(f"/planner/{lang}/")
    assert response.status_code == 200
    page = response.content.decode()
    parser = _parse_form(page)
    names = [f["name"] for f in parser.fields if f["type"] != "hidden"]
    assert names == planner_fields.FIELD_NAMES, (lang, names)
    hidden = [f["name"] for f in parser.fields if f["type"] == "hidden"]
    assert hidden == [planner_fields.TOKEN_FIELD], (lang, hidden)
    assert parser.textareas == 0, lang
    for field in parser.fields:
        if field["type"] != "select":
            continue
        spec = next(f for f in planner_fields.FIELDS if f["name"] == field["name"])
        assert field["options"] == spec["choices"], (lang, field["name"], field["options"])
    county_options = next(f for f in parser.fields if f["name"] == planner_fields.COUNTY)["options"]
    assert county_options == planner_fields.COUNTIES
    text = _plain(page)
    assert wording.text("layers_only", lang) in text, lang
    assert wording.text("field_" + planner_fields.LENGTH, lang) in text
    # no field asks for a name, phone, exact location or bird type: the
    # exact field list above is the check, and no label mentions them.
    for field in planner_fields.FIELDS:
        label = wording.text("field_" + field["name"], lang).lower()
        for marker in ("name", "phone", "bird type", "bird-type"):
            assert marker not in label, (lang, field["name"], marker)


def test_ac1_each_page_links_to_the_other_language(client):
    for lang, other in (("sw", "en"), ("en", "sw")):
        page = client.get(f"/planner/{lang}/").content.decode()
        assert f'href="/planner/{other}/"' in page, lang


# --------------------------------------------------- AC2: the notice

def _notice_on(page_html):
    """The rendered notice block's text."""
    block = re.search(r'<div class="notice">(.*?)</div>', page_html, re.S)
    assert block, page_html[:200]
    return _plain(block.group(1))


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


# --------------------------------------------------- AC3: plain refusal

@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case,change", sorted(INVALID_CASES.items()))
def test_ac3_inputs_that_do_not_fit_get_the_plain_message(client, lang, case, change):
    values = {**VALID, **change}
    before = _invalid_count()
    plans_before = _plan_count()
    requests_before = standin.count()
    response = _post(client, lang, values, _fresh_token(lang))
    assert response.status_code == 200
    # FR-009 (v014): the heading line, then exactly one line per answer
    # that does not fit, in the page's language
    expected = [wording.refusal_text("fr009_heading", lang)] + [
        wording.refusal_text(key, lang).format(**slots) for key, slots in EXPECTED_LINES[case]]
    assert _paragraphs(response.content.decode()) == expected, (lang, case)
    assert _plan_count() == plans_before, case
    assert standin.count() == requests_before == 0, case
    assert _invalid_count() == before + 1, (lang, case)


def test_ac3_every_refused_submit_counts_once(client):
    """The count equals the number of such submits, all in the same day."""
    total = 0
    for lang in LANGS:
        for case, change in INVALID_CASES.items():
            _post(client, lang, {**VALID, **change}, _fresh_token(lang))
            total += 1
            assert _invalid_count() == total, (lang, case)
    assert _invalid_count() == total


def test_ac3_a_submit_without_a_form_token_is_refused_and_counted(client):
    before = _invalid_count()
    response = client.post("/planner/sw/submit/", VALID)
    assert response.status_code == 200
    assert _paragraphs(response.content.decode()) == [
        wording.refusal_text("fr009_form_unreadable", "sw")]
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
    first = _post(client, "sw", VALID, token)
    assert first.status_code == 200
    assert wording.text("plan_title", "sw") in _plain(first.content.decode())
    second = _post(client, "sw", VALID, token)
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
            results[index] = _post(thread_client, "sw", VALID, token)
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
    post = client.post("/planner/en/submit/", VALID)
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
    import re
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
