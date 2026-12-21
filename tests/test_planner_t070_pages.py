"""T-070 (I-002 TASK-041) AC4 and AC1 on the planner pages, rendered with the stand-in.

A made-up reply holding markup or an entity is shown escaped as typed on the
step 1 and the step 2 pages, never rendered; a made-up reply with a refusing
character or a figure ends in the busy message with no part of it shown and
is counted as withheld. Made-up text only (CON-004); no network, no key.
These tests are new; no existing test line is changed by T-070.
"""
import html
import re

import pytest
from django.test import Client

from apps.core import clock, policy
from apps.planner import check, limits, standin, step2_wording, wording
from apps.planner.models import OutcomeCount, Plan, Step2Count
from tests.planner_plan_fixtures import case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
TYPES = ("layers", "broilers", "kienyeji")


def _to_head(django_db_blocker):
    from django.core.management import call_command
    with django_db_blocker.unblock():
        for alias in ("default", "planner"):
            call_command("migrate", database=alias, verbosity=0, interactive=False)


@pytest.fixture(scope="module", autouse=True)
def at_head(django_db_setup, django_db_blocker, request):
    """Both databases at the head, as tests/test_planner_task028.py."""
    _to_head(django_db_blocker)
    request.addfinalizer(lambda: _to_head(django_db_blocker))


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()
    Step2Count.objects.all().delete()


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


def _token(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _busy(page, lang):
    return wording.text("message_busy", lang) in _plain(page)


def _step1(lang, text):
    """The step 1 page for a stand-in reply holding `text` in the space section."""
    reply = f"[space]\n{text}\n[money]\n{wording.text('standin_money', lang)}"
    standin.script(reply)
    before = limits.totals()
    response = Client().post(f"/planner/{lang}/submit/", {**case_by_name("fr002_example"),
                                                          "form_token": _token(lang)})
    assert response.status_code == 200
    after = limits.totals()
    return response.content.decode(), {kind: after[kind] - before[kind] for kind in limits.KINDS}


def _step2(lang, text):
    """The step 2 page for a stand-in reply holding `text` in the money meaning section."""
    values = case_by_name("fr002_example")
    token = _token(lang)
    assert Client().post(f"/planner/{lang}/submit/", {**values, "form_token": token}).status_code == 200
    layout = check.step2_layout([kind for kind in TYPES if values.get("type_" + kind)])
    good = {"money_meaning": wording.text("step2.standin_money_meaning", lang),
            "comparison": step2_wording.text("comparison.standin", lang)}
    parts = []
    for name in layout:
        line = text if name == "money_meaning" else good.get(name) or step2_wording.text("roadmap.standin", lang)
        parts += [f"[{name}]", line]
    standin.script("\n".join(parts))
    before = limits.totals()
    response = Client().post(f"/planner/{lang}/confirm/", {"form_token": token})
    assert response.status_code == 200
    after = limits.totals()
    return response.content.decode(), {kind: after[kind] - before[kind] for kind in limits.KINDS}


MARKUP = {
    "en": "Keep the house <b>clean</b> and dry &amp; warm.",
    "sw": "Weka banda <b>safi</b> na kavu &amp; joto.",
}
ESCAPED = {
    "en": "Keep the house &lt;b&gt;clean&lt;/b&gt; and dry &amp;amp; warm.",
    "sw": "Weka banda &lt;b&gt;safi&lt;/b&gt; na kavu &amp;amp; joto.",
}
TYPED = {"en": "Keep the house <b>clean</b> and dry &amp; warm.",
         "sw": "Weka banda <b>safi</b> na kavu &amp; joto."}


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_markup_and_an_entity_are_shown_as_typed_on_the_step_1_page(lang):
    page, delta = _step1(lang, MARKUP[lang])
    assert ESCAPED[lang] in page
    assert "<b>" not in page and "</b>" not in page
    assert TYPED[lang] in _plain(page)
    assert delta == {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_markup_and_an_entity_are_shown_as_typed_on_the_step_2_page(lang):
    page, delta = _step2(lang, MARKUP[lang])
    assert ESCAPED[lang] in page
    assert "<b>" not in page and "</b>" not in page
    assert TYPED[lang] in _plain(page)
    assert delta == {"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}


BAD = {
    "a zero-width space": "Keep the h\u200bouse clean.",
    "a soft hyphen": "Keep the ho\u00aduse clean.",
    "a Cyrillic a": "Keep the house cle\u0430n.",
    "a full-width digit": "Set aside \uff15 bags.",
    "KES5000": "Set aside KES5000 now.",
    "an entity digit": "Set aside &#53; bags.",
    "a Roman numeral": "Sell in week XII.",
    "a number in letters": "Keep fivehundred birds.",
}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", sorted(BAD))
def test_ac1_ac4_a_refused_reply_ends_in_the_busy_message_on_step_1_and_step_2(lang, name):
    for step in (_step1, _step2):
        page, delta = step(lang, BAD[name])
        assert _busy(page, lang), (step.__name__, name)
        assert BAD[name] not in _plain(page)
        assert delta == {"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}, (step.__name__, name)
        standin.reset()
        _wipe()
