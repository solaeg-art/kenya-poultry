"""TASK-008 (T-019) AC1, AC2, AC4 and AC6: the farmer's private link, the
last-visit rule, the token scheme and the page weights.

The link page (GET) holds two buttons and no plan; only "Open my plan"
shows the plan and counts as a visit; "Open for help" shows it and writes
nothing; every wrong, old, mistyped or deleted link, and every other path
under /planner/, answers one fixed 200 page. Made-up data only; the
stand-in answers; no outbound connection. The build's automatic run keeps
the planner switch off, so these tests turn it on for themselves.

The 100,000-link run (AC4) is ordinary when it takes about two minutes or
less; see LINK_COUNT and the Decisions log of T-019 for the measurement.
"""
import hashlib
import os
import re
import secrets
from html.parser import HTMLParser

import pytest
from django.db import connections
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.core import clock, policy
from apps.core.models import AccessLog, EventLog
from apps.planner import plans, standin, wording
from apps.planner.models import OutcomeCount, Plan
from tests.planner_plan_fixtures import case_by_name
from tests.test_planner_cookieless import _offending, read_spy  # noqa: F401
from tests.test_content_reader_cookies import cookie_headers, unknown_cookie_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

LANGS = ("sw", "en")
VALUES = case_by_name("fr002_example")
# Made-up messaging-app link-preview user agents.
PREVIEW_AGENTS = (
    "WhatsApp/2.23.20.0 A",
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
    "Twitterbot/1.0",
    "TelegramBot (like TwitterBot)",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
)
LINK_COUNT = int(os.environ.get("NAKURU_PLANNER_LINK_COUNT") or 100_000)


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    yield


@pytest.fixture(autouse=True)
def clean_rows():
    standin.reset()
    _wipe()
    yield
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    OutcomeCount.objects.all().delete()


def _token(lang="en"):
    page = Client().get(f"/planner/{lang}/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def make_plan(lang="en", client=None):
    """One plan made by the submit; returns its token."""
    token = _token(lang)
    response = (client or Client()).post(f"/planner/{lang}/submit/", {**VALUES, "form_token": token})
    assert response.status_code == 200 and token in response.content.decode()
    return token


def row(token):
    with policy.system_scope("planner test: reading a plan row"):
        return Plan.objects.get(token_hash=hashlib.sha256(token.encode()).hexdigest())


def rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def link(lang, token):
    return f"/planner/{lang}/p/{token}/"


def press(client, lang, token, what="open", **extra):
    return client.post(f"/planner/{lang}/{what}/", {"form_token": token}, **extra)


class _Attrs(HTMLParser):
    """Every (tag, attribute, value) of a page."""

    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        self.found.extend((tag, name, value or "") for name, value in attrs)


def attrs(html):
    parser = _Attrs()
    parser.feed(html)
    return parser.found


ADDRESS_ATTRS = ("href", "action", "src", "data", "poster", "formaction")


def token_addresses(html, token):
    """Attributes that are addresses and hold the token."""
    return [
        (tag, name, value) for tag, name, value in attrs(html)
        if token in value and (name in ADDRESS_ATTRS or (tag == "meta" and name == "content"))
    ]


def expired_page():
    return Client().get("/planner/en/p/" + "0" * 64 + "/").content


# ------------------------------------------------------------------ AC1

@pytest.mark.parametrize("lang", LANGS)
def test_the_shown_plan_carries_one_clickable_private_link_to_the_link_page(lang):
    token = _token(lang)
    first = Client().post(f"/planner/{lang}/submit/", {**VALUES, "form_token": token}).content.decode()
    repeat = Client().post(f"/planner/{lang}/submit/", {**VALUES, "form_token": token}).content.decode()
    opened = press(Client(), lang, token).content.decode()
    for page in (first, repeat, opened):
        found = token_addresses(page, token)
        assert found == [("a", "href", link(lang, token))], found
        # the same address is also shown as text for copying
        assert link(lang, token) in re.sub(r"<[^>]*>", "", page)
        assert wording.text("plan_link_line", lang) in page
        assert 'content="same-origin"' in page


@pytest.mark.parametrize("lang", LANGS)
def test_the_busy_and_expired_pages_carry_no_token(lang):
    token = "a1" * 32
    plans.claim(token, VALUES)  # a row still writing
    busy = press(Client(), lang, token).content.decode()
    assert wording.text("message_busy", lang) in busy and token not in busy
    gone = press(Client(), lang, "b2" * 32).content.decode()
    assert "b2" * 32 not in gone


@pytest.mark.parametrize("lang", LANGS)
def test_the_link_page_names_only_the_planner_and_two_buttons_and_records_nothing(lang):
    token = make_plan(lang)
    before = row(token)
    events, accesses, counts = EventLog.objects.count(), AccessLog.objects.count(), _counts()
    clock.advance(days=3)
    response = Client().get(link(lang, token))
    assert response.status_code == 200
    page = response.content.decode()
    text = re.sub(r"\s+", " ", re.sub(r"<title>.*?</title>|<style.*?</style>|<[^>]*>", " ", page, flags=re.S)).strip()
    assert text == " ".join([
        wording.text("page_title", lang),
        wording.text("link_open_button", lang),
        wording.text("link_help_button", lang),
    ]).replace("  ", " ")
    # the token travels only in the body of the two POST forms
    assert token_addresses(page, token) == []
    forms = [(name, value) for tag, name, value in attrs(page) if tag == "form"]
    assert sorted(value for name, value in forms if name == "action") == sorted(
        [f"/planner/{lang}/open/", f"/planner/{lang}/help/"])
    assert page.count(f'name="form_token" value="{token}"') == 2
    assert "svg" not in page and wording.text("warning", lang) not in page
    after = row(token)
    assert (after.last_visit, after.updated_at, after.state) == (
        before.last_visit, before.updated_at, before.state)
    assert (EventLog.objects.count(), AccessLog.objects.count(), _counts()) == (events, accesses, counts)


def _counts():
    return [(c.day, c.requested, c.withheld, c.not_made, c.turned_away) for c in OutcomeCount.objects.all()]


@pytest.mark.parametrize("lang", LANGS)
def test_open_my_plan_shows_the_plan_and_open_for_help_shows_what_the_farmer_sees(lang):
    token = make_plan(lang)
    opened = press(Client(), lang, token).content.decode()
    helped = press(Client(), lang, token, "help").content.decode()
    assert wording.text("plan_title", lang) in opened
    assert wording.text("warning", lang) in opened and "<svg" not in opened
    assert wording.text("help_note", lang) in helped
    note = f'<p class="note">{wording.text("help_note", lang)}</p>'
    assert re.sub(r"\n\s*\n", "\n", helped.replace(note, "")) == re.sub(r"\n\s*\n", "\n", opened)
    assert token_addresses(helped, token) == [("a", "href", link(lang, token))]
    # no redirect, no address of a later page holds the token
    for what in ("open", "help"):
        response = press(Client(), lang, token, what)
        assert response.status_code == 200 and "Location" not in response.headers


def _unmatched_requests(token):
    """(method, path) pairs that all answer the fixed expired page."""
    gone = "c3" * 32
    return [
        ("get", link("en", gone)), ("get", link("sw", gone)),
        ("get", "/planner/en/p/short/"), ("get", "/planner/sw/p/" + "z" * 5000 + "/"),
        ("get", "/planner/en/p/%00%FF%C3/"), ("get", "/planner/en/p/%E2%82%AC%F0%9F%90%94/"),
        ("get", "/planner/en/p/" + token.upper() + "/"), ("get", "/planner/en/p/" + token[:-1] + "/"),
        ("get", "/planner/en/p/" + token + "x/"), ("get", "/planner/en/p/" + token),
        ("get", "/planner/en/p/"), ("get", "/planner/en/p//"), ("get", "/planner/fr/p/" + token + "/"),
        ("get", "/planner/en/p/" + token + "/more/"), ("get", "/planner/"), ("get", "/planner/sw/x"),
        ("get", "/planner/en/submit"), ("get", "/planner/xx/"), ("get", "/planner/en/open/"),
        ("get", "/planner/sw/help/"), ("get", "/planner/en/open"), ("get", "/planner/a/b/c/d/"),
        ("post", "/planner/"), ("post", "/planner/en/p/" + token + "/"), ("post", "/planner/zz/open/"),
        ("put", "/planner/en/anything/"), ("delete", "/planner/sw/x/"), ("head", "/planner/en/zz/"),
        ("options", "/planner/"), ("patch", "/planner/en/p/" + token + "/"),
    ]


def test_every_wrong_old_mistyped_or_deleted_link_and_unmatched_path_gets_the_same_expired_page():
    token = make_plan("en")
    expected = expired_page()
    assert wording.text("expired_text", "en").encode() in expected
    assert token.encode() not in expected
    for method, path in _unmatched_requests(token):
        response = getattr(Client(), method)(path)
        assert response.status_code == 200, (method, path[:60])
        if method != "head":
            assert response.content == expected, (method, path[:60])
        assert cookie_headers(response) == [], (method, path[:60])
    # unknown, empty, odd and absent tokens in the body of open and help
    for what in ("open", "help"):
        for lang in LANGS:
            for body in ({"form_token": "d4" * 32}, {"form_token": ""}, {}, {"form_token": "\x00�" * 40},
                         {"form_token": token + " x"}, {"form_token": "€🐔"}):
                response = Client().post(f"/planner/{lang}/{what}/", body)
                assert response.status_code == 200 and response.content == expected, (what, lang, body)
    # a plan deleted by the job is the same page for its own link
    with policy.system_scope("planner test: delete the plan"):
        Plan.objects.all().delete()
    assert Client().get(link("en", token)).content == expected
    assert press(Client(), "sw", token).content == expected
    assert press(Client(), "en", token, "help").content == expected


def test_what_slash_planner_without_a_slash_answers_is_recorded_for_the_evidence():
    """/planner lies outside /planner/; Django's own handling answers it.
    Recorded for the evidence; the planner changes nothing about it."""
    response = Client().get("/planner")
    print("EVIDENCE /planner ->", response.status_code, response.headers.get("Location", ""))
    assert response.status_code in (200, 301, 302, 404)


def test_with_the_switch_off_every_planner_address_answers_the_not_available_page_and_reads_nothing(settings):
    token = make_plan("en")
    before = row(token)
    settings.PLANNER_PUBLIC = False
    expected = Client().get("/planner/en/").content
    assert wording.text("not_available_text", "en").encode() in expected
    paths = ["/planner/", "/planner/en/", "/planner/sw/", "/planner/en/submit/", link("en", token),
             link("sw", "f5" * 32), "/planner/en/open/", "/planner/sw/help/", "/planner/zz/x/y", "/planner/en/p/"]
    with CaptureQueriesContext(connections["planner"]) as planner_queries, \
            CaptureQueriesContext(connections["default"]) as default_queries:
        for method in ("get", "post", "put", "head"):
            for path in paths:
                body = {"form_token": token, **VALUES} if method == "post" else None
                response = getattr(Client(), method)(path, *([body] if body else []))
                assert response.status_code == 200, (method, path)
                if method != "head":
                    assert response.content == expected, (method, path)
    assert len(planner_queries) == 0
    assert not [q for q in default_queries if "planner" in q["sql"]], default_queries.captured_queries
    after = row(token)
    assert (after.last_visit, after.updated_at) == (before.last_visit, before.updated_at)


def test_the_new_addresses_are_cookie_free_and_read_neither_the_user_nor_the_session(read_spy, world):  # noqa: F811
    from tests.test_task001_access import signed_in_client

    token = make_plan("en")
    clients = [Client(), unknown_cookie_client(), signed_in_client(Client(), world.helper, "helper")]
    for client in clients:
        responses = [
            client.get(link("en", token)), press(client, "en", token), press(client, "sw", token, "help"),
            client.get("/planner/en/p/" + "e6" * 32 + "/"), client.get("/planner/elsewhere/"),
            client.post("/planner/en/zz/"),
        ]
        for response in responses:
            assert response.status_code == 200 and cookie_headers(response) == []
    assert _offending(read_spy) == []


# ------------------------------------------------------------------ AC2

def test_last_visit_moves_only_for_the_submit_and_each_open_my_plan_press():
    start = clock.now()
    token = make_plan("en")
    assert row(token).last_visit == start == row(token).attempt_started_at

    # nothing that is not an "Open my plan" press moves it
    clock.advance(days=2)
    visits = []
    Client().get(link("en", token))
    for agent in PREVIEW_AGENTS:
        for method in ("get", "head"):
            response = getattr(Client(), method)(link("en", token), HTTP_USER_AGENT=agent)
            assert response.status_code == 200
    press(Client(), "en", token, "help")
    press(Client(), "sw", token, "help")
    # a repeated submit of the same token shows the plan and moves nothing
    Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert row(token).last_visit == start
    assert row(token).updated_at <= start

    # each press moves it to the moment of the press
    pressed = clock.now()
    press(Client(), "en", token)
    assert row(token).last_visit == pressed
    clock.advance(days=5, hours=3)
    pressed = clock.now()
    assert wording.text("plan_title", "sw") in press(Client(), "sw", token).content.decode()
    visits.append(pressed)
    assert row(token).last_visit == pressed
    clock.advance(days=1)
    Client().get(link("sw", token))
    press(Client(), "en", token, "help")
    assert row(token).last_visit == pressed


def test_nothing_after_deletion_keeps_or_brings_back_a_plan():
    token = make_plan("en")
    with policy.system_scope("planner test: delete the plan"):
        Plan.objects.all().delete()
    clock.advance(days=1)
    for _ in range(2):
        Client().get(link("en", token))
        press(Client(), "en", token)
        press(Client(), "en", token, "help")
    assert rows() == 0


def test_a_press_on_a_plan_still_writing_shows_busy_and_moves_nothing():
    token = "a7" * 32
    plan, created = plans.claim(token, VALUES)
    assert created
    clock.advance(minutes=2)
    page = press(Client(), "en", token).content.decode()
    assert wording.text("message_busy", "en") in page
    assert row(token).last_visit == plan.last_visit and rows() == 1


def test_a_restore_of_the_platform_database_does_not_move_a_last_visit():
    """The restore drill's replay step (apps/ledger/replay.py) runs on the
    restored platform database; plan rows live in the planner database and
    their last visit stays as it was."""
    from apps.ledger import replay

    token = make_plan("en")
    before = row(token)
    clock.advance(days=4)
    replay.replay(restore_point=clock.now())
    after = row(token)
    assert (after.last_visit, after.updated_at, after.state) == (
        before.last_visit, before.updated_at, before.state)


# ------------------------------------------------------------------ AC4

def test_the_token_has_256_random_bits_and_only_its_hash_is_stored():
    tokens = {_token("en") for _ in range(50)}
    assert len(tokens) == 50
    assert all(re.fullmatch(r"[0-9a-f]{64}", token) for token in tokens)
    token = make_plan("en")
    stored = row(token)
    assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest() != token
    # no column of any row, and no other table row, holds the token in clear
    with policy.system_scope("planner test: reading every row"):
        for plan in Plan.objects.all():
            for field in Plan._meta.concrete_fields:
                assert token not in str(getattr(plan, field.attname))
    assert token not in repr(_counts())
    # the link lookup compares the hash only
    assert plans.lookup(token).pk == stored.pk
    assert plans.lookup(token.upper()) is None and plans.lookup(stored.token_hash) is None


def test_a_lookup_never_raises_for_any_text():
    for text in ("", " ", "\x00", "\ud800", "é" * 10_000, "' OR 1=1 --", "%s%s", "a" * 70):
        assert plans.lookup(text) is None


def _random_links(count):
    expected = expired_page()
    client = Client()
    wrong = 0
    for index in range(count):
        response = client.get(link("en" if index % 2 else "sw", secrets.token_hex(32)))
        if response.status_code != 200 or response.content != expected:
            wrong += 1
    return wrong


def test_a_thousand_random_links_find_no_plan_and_get_the_expired_page():
    for _ in range(5):
        make_plan("en")
    assert _random_links(1000) == 0
    assert rows() == 5


def test_100000_random_links_find_no_plan_and_get_the_expired_page():
    for _ in range(5):
        make_plan("en")
    wrong = _random_links(LINK_COUNT)
    assert wrong == 0
    assert rows() == 5


# ------------------------------------------------------------------ AC6

@pytest.mark.parametrize("lang", LANGS)
def test_the_link_page_and_the_plan_page_are_light(lang):
    token = make_plan(lang)
    pages = {
        "link": Client().get(link(lang, token)).content,
        "plan": press(Client(), lang, token).content,
        "help": press(Client(), lang, token, "help").content,
        "expired": expired_page(),
    }
    for name, body in pages.items():
        assert len(body) <= 100 * 1024, (name, len(body))
        page = body.decode()
        assert 'content="same-origin"' in page
        assert "http" not in page and "//" not in re.sub(r"<style.*?</style>", "", page, flags=re.S), name
        assert not re.search(r"<(script|img|iframe|link|object|embed|video|audio)\b", page, re.I), name
        assert "url(" not in page and "@import" not in page, name
        for tag, attr, value in attrs(page):
            if attr in ("src", "action", "href"):
                assert value.startswith("/planner/"), (name, tag, attr)
    print("EVIDENCE page weights", lang, {name: len(body) for name, body in pages.items()})
