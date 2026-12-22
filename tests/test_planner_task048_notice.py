"""TASK-048 (I-002 SLICE-012) AC5 and AC6: the step 1 notice and "What we keep" on every plan
page name the picture company with the line the status record allows, in both languages; the
notice still shows no budget band; no test copy holds a picture key and a submit, a Confirm and
the gate make no outbound request. Made-up records and the stand-in only."""
import html
import re
import socket

import pytest
from django.test import Client

from apps.core import policy
from apps.planner import picture_provider, picture_status, plans, standin, wording
from apps.planner.models import Plan
from tests.planner_plan_fixtures import BASE
from tests.test_planner_task048_gate import record, three_steps

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("en", "sw")
UNKNOWN = "We do not yet know how long it keeps what it receives"


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    yield
    standin.reset()


def _plain(page):
    page = re.sub(r"<style.*?</style>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", page))).strip()


def _notice(page):
    return _plain(re.search(r'<div class="notice">(.*?)</div>', page, re.S).group(1))


def _token(lang):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _pages(lang):
    token = _token(lang)
    client = Client()
    step1 = client.post(f"/planner/{lang}/submit/", {**BASE, "form_token": token}).content.decode()
    helped = client.post(f"/planner/{lang}/help/", {"form_token": token}).content.decode()
    step2 = client.post(f"/planner/{lang}/confirm/", {"form_token": token}).content.decode()
    return step1, helped, step2


def _keep_section(page, lang):
    return _plain(page[page.index(wording.text("keep.heading", lang)):])


def _use(monkeypatch, made):
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: made)


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_until_the_keeping_terms_are_recorded_the_notice_says_it_does_not_yet_know(lang, monkeypatch):
    _use(monkeypatch, record())
    line = picture_status.notice_line(lang)
    assert "Made-Up Picture Co" in line and "[company]" not in line
    if lang == "en":
        assert UNKNOWN in line
    notice = _notice(Client().get(f"/planner/{lang}/").content.decode())
    assert notice.count(line) == 1
    assert "band" not in notice.lower() and "bandi" not in notice.lower()  # still no budget band
    assert line in wording.notice(lang)  # the notice() list carries it too, after the Anthropic sentence
    assert wording.notice(lang).index(line) == 7


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_after_the_keeping_terms_are_recorded_the_approved_keeping_line_replaces_it(lang, monkeypatch):
    _use(monkeypatch, record(**three_steps()))
    line = picture_status.notice_line(lang)
    assert line == wording.text("picture.notice_keeping_approved", lang).replace("[company]", "Made-Up Picture Co")
    notice = _notice(Client().get(f"/planner/{lang}/").content.decode())
    assert notice.count(line) == 1
    assert wording.text("picture.notice_keeping_unknown", lang).replace("[company]", "Made-Up Picture Co") not in notice
    if lang == "en":
        assert UNKNOWN not in notice


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("approved", [False, True])
def test_ac5_what_we_keep_on_every_plan_page_carries_the_same_line(lang, approved, monkeypatch):
    _use(monkeypatch, record(**three_steps()) if approved else record())
    line = picture_status.notice_line(lang)
    step1, helped, step2 = _pages(lang)
    for name, page in (("step 1", step1), ("help view", helped), ("step 2", step2)):
        keep = _keep_section(page, lang)
        assert keep.count(line) == 1, (name, lang, approved)
        assert keep.index(line) > keep.index(wording.text(
            wording.ANTHROPIC_SENTENCE_KEY[plans.arrangement_value()], lang)), name
        assert keep.index(line) < keep.index(wording.text("notice_privacy_contact", lang)), name


def test_ac5_the_shipped_record_gives_the_unknown_line_and_its_unapproved_text_is_made_up():
    assert picture_status.notice_line("en").count("[company]") == 0
    assert UNKNOWN in picture_status.notice_line("en")


@pytest.mark.parametrize("lang", LANGS)
def test_ac6_a_submit_a_confirm_and_the_gate_make_no_outbound_request(lang, monkeypatch, settings):
    assert settings.PLANNER_PICTURE_CREDENTIAL == ""

    def refuse(*args, **kwargs):
        raise AssertionError("an outbound connection was tried")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    step1, helped, step2 = _pages(lang)
    assert wording.text("keep.heading", lang) in step2
    assert picture_status.gate() == picture_status.STAND_IN
    assert picture_provider.connector() == picture_provider.STAND_IN
    with picture_provider.use_test_provider():
        assert picture_status.gate(record()) == picture_status.NO_KEY
    with policy.system_scope("planner test: counting rows"):
        assert Plan.objects.count() == 1
