"""T-004: zero cookies and zero trace over the full reader address list
(packet TASK-004). This file holds AC2 (zero Set-Cookie per visitor
state on every reader address, the redirect included; no-store and
same-origin on every response; no form; outside links carry
noopener noreferrer) and AC3 (100 scripted reader requests from 10
made-up addresses: no log row, no table row added or changed except the
signed-in sessions' existing save, and no stored value holds a reader
address or the scripted user agent).

Synthetic data only (CON-004): the documentation-range addresses
203.0.113.1 to 203.0.113.10, a made-up user agent, and the synthetic
fixtures from tests.test_content_reader_pages. The protected test files
and their helpers are imported read-only.
"""
import re

import pytest
from django.apps import apps
from django.conf import settings
from django.contrib.sessions.models import Session
from django.db import models, router
from django.test import Client

from apps.core import clock
from apps.core.models import AccessLog, EventLog
from apps.parties import services as party_services
from apps.parties.auth import SESSION_LAST_SEEN
from tests import factories
from tests.test_content_backoffice import komy_client
from tests.test_content_reader_cookies import half_signin_client, unknown_cookie_client
from tests.test_content_reader_pages import assert_no_form, make_item, publish
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

USER_AGENT = "FixtureReader/1.0"
SOURCE_ADDRESSES = [f"203.0.113.{i}" for i in range(1, 11)]


# ---------------------------------------------------------------- fixtures


def ac2_items(komy):
    """The published items the AC2 address list needs: 11 published blog
    articles and 11 published academy lessons (so both lists have a real
    second page), one of them with an outside link to https://example.org/."""
    blog, academy = [], []
    for i in range(11):
        linked = i == 0
        text_en = ("Fixture text with [an outside link](https://example.org/)."
                   if linked else f"Fixture blog text {i}.")
        text_sw = ("Maandishi yenye [kiungo cha nje](https://example.org/)."
                   if linked else f"Maandishi ya blogu {i}.")
        blog.append(publish(make_item(komy, "blog", f"Fixture blog article {i}",
                                      f"Nakala ya blogu {i}", text_en, text_sw)))
        academy.append(publish(make_item(komy, "academy", f"Fixture academy lesson {i}",
                                         f"Somo la akademi {i}", f"Fixture lesson text {i}.",
                                         f"Maandishi ya somo {i}.")))
    return blog, academy


def full_reader_addresses(blog_items, academy_items):
    """Every reader address: both lists in both languages including a
    second page, every published item page, the privacy note, the
    missing-address response and the redirect from each bare root, as
    (address, expected status) pairs."""
    addresses = []
    for lang in ("sw", "en"):
        addresses += [
            (f"/learn/{lang}/", 200),
            (f"/learn/{lang}", 301),
            (f"/learn/{lang}/blog/", 200),
            (f"/learn/{lang}/blog/2/", 200),
            (f"/learn/{lang}/academy/", 200),
            (f"/learn/{lang}/academy/2/", 200),
            (f"/learn/{lang}/privacy/", 200),
            (f"/learn/{lang}/no-such-page/", 404),
        ]
    for item in blog_items + academy_items:
        for lang in ("sw", "en"):
            addresses.append((f"/learn/{lang}/{item.placement}/{item.id}/", 200))
    return addresses


def expired_client(world):
    """A helper whose session went past the idle limit before the reader
    requests run."""
    c = signed_in_client(Client(), world.helper, "helper")
    clock.advance(hours=13)
    return c


def revoked_client(world):
    c = signed_in_client(Client(), world.supplier1, "supplier")
    party_services.revoke_sessions(world.komy, world.supplier1)
    return c


def ended_client(world):
    c = signed_in_client(Client(), world.agrovet1, "pickup")
    party_services.end_party(world.komy, world.agrovet1)
    return c


def visitor_states(world):
    """The visitor states of TASK-001 AC3 plus the four made-up signed-in
    parties: (name, client, signed_in). Each signed-in state uses its own
    party: the sign-in flow refuses a second sign-in for an account that
    is already signed in, and the expired/revoked/ended states above
    already signed world.helper, world.supplier1 and world.agrovet1 in."""
    second_helper = factories.make_party(world.komy, "helper", ["helper"])
    return [
        ("no session", Client(), False),
        ("half-finished sign-in", half_signin_client(world), False),
        ("expired session", expired_client(world), False),
        ("revoked sessions", revoked_client(world), False),
        ("ended party", ended_client(world), False),
        ("unknown session cookie", unknown_cookie_client(), False),
        ("helper", signed_in_client(Client(), second_helper, "helper"), True),
        ("supplier", signed_in_client(Client(), world.supplier2, "supplier"), True),
        ("pickup agrovet", signed_in_client(Client(), world.agrovet2, "pickup"), True),
        ("komy", komy_client(Client(), world.komy), True),
    ]


def set_cookie_evidence(response):
    """Every Set-Cookie header the response carries: the raw serialized
    headers where the response carries them, plus the response's cookie
    jar, which is what Django serializes into the Set-Cookie headers
    (T-001 F-3: never only the jar)."""
    raw = [value for name, value in response.headers.items() if name.lower() == "set-cookie"]
    jar = [(morsel.key, morsel.value == "") for morsel in response.cookies.values()]
    return raw, jar


def assert_zero_cookies(response, state, address):
    raw, jar = set_cookie_evidence(response)
    assert raw == [], (state, address, raw)
    assert jar == [], (state, address, jar)


def assert_only_session_cookie(response, state, address):
    raw, jar = set_cookie_evidence(response)
    for name, deleted in jar:
        assert name == settings.SESSION_COOKIE_NAME, (state, address, jar)
        assert not deleted, (state, address, jar)
    # F-11: the session cookie is actually present on a signed-in reader
    # response.
    assert jar, (state, address, raw)
    for header in raw:
        assert header.startswith(f"{settings.SESSION_COOKIE_NAME}="), (state, address, raw)
        assert "expires=Thu, 01 Jan 1970" not in header, (state, address, raw)


# ------------------------------------------------------------------- AC2


def test_ac2_zero_cookies_and_clean_headers_over_the_full_address_list(world, client):
    blog_items, academy_items = ac2_items(world.komy)
    addresses = full_reader_addresses(blog_items, academy_items)
    for state, c, signed_in in visitor_states(world):
        for address, expected in addresses:
            response = c.get(address)
            assert response.status_code == expected, (state, address, response.status_code)
            if signed_in:
                assert_only_session_cookie(response, state, address)
            else:
                assert_zero_cookies(response, state, address)
            # Every response, the redirect included.
            assert "no-store" in response.headers["Cache-Control"], (state, address)
            assert response.headers["Referrer-Policy"] == "same-origin", (state, address)
            if expected != 301:  # the redirect has no page body to check
                assert_no_form(response.content.decode(), (state, address))


def test_ac2_outside_links_carry_noopener_noreferrer(world, client):
    blog_items, academy_items = ac2_items(world.komy)
    for item in blog_items + academy_items:
        for lang in ("sw", "en"):
            body = client.get(f"/learn/{lang}/{item.placement}/{item.id}/").content.decode()
            for match in re.finditer(r'<a href="https?://[^"]*"[^>]*>', body):
                assert 'rel="noopener noreferrer"' in match.group(0), (item.id, lang, match.group(0))


# ------------------------------------------------------------------- AC3


def _read_db(model):
    return router.db_for_read(model) or "default"


def all_rows():
    """Every row of every table, on the database each model reads from,
    as {model label: set of row tuples}."""
    snapshot = {}
    for model in apps.get_models():
        columns = [field.name for field in model._meta.concrete_fields]
        rows = set()
        for row in model._base_manager.using(_read_db(model)).values_list(*columns):
            rows.add(tuple(str(value) for value in row))
        snapshot[model._meta.label_lower] = rows
    return snapshot


def decoded_sessions():
    return {s.session_key: s.get_decoded() for s in Session.objects.all()}


def log_counts():
    return (EventLog.objects.count(), AccessLog.objects.count())


def text_column_hits(needles):
    """Every stored value in any text column (and JSON column) holding one
    of the needles."""
    hits = []
    for model in apps.get_models():
        columns = [field for field in model._meta.concrete_fields
                   if isinstance(field, (models.CharField, models.TextField, models.JSONField))]
        if not columns:
            continue
        for row in model._base_manager.using(_read_db(model)).values_list(
                *[field.name for field in columns]):
            for value in row:
                as_text = str(value)
                for needle in needles:
                    if needle in as_text:
                        hits.append((model._meta.label_lower, needle))
    return hits


def test_ac3_hundred_scripted_requests_leave_no_trace(world):
    blog_items, academy_items = ac2_items(world.komy)
    addresses = [
        "/learn/sw/", "/learn/en/", "/learn/sw/blog/", "/learn/en/blog/",
        "/learn/sw/academy/", "/learn/en/academy/", "/learn/sw/privacy/",
        "/learn/en/privacy/", f"/learn/sw/blog/{blog_items[0].id}/",
        f"/learn/en/academy/{academy_items[0].id}/",
    ]
    # Ten made-up source addresses: some with no session, some with a
    # half-finished sign-in session, some as made-up helpers. Each helper
    # visitor is its own party: the sign-in flow refuses a second
    # sign-in for an account that is already signed in.
    visitors, half_signin_keys = [], []
    for i, source in enumerate(SOURCE_ADDRESSES, start=1):
        if i % 3 == 1:
            visitors.append((source, Client()))
        elif i % 3 == 2:
            c = half_signin_client(world)
            half_signin_keys.append(c.cookies[settings.SESSION_COOKIE_NAME].value)
            visitors.append((source, c))
        else:
            helper = factories.make_party(world.komy, "helper", ["helper"])
            visitors.append((source, signed_in_client(Client(), helper, "helper")))
    before_rows, before_sessions, before_logs = all_rows(), decoded_sessions(), log_counts()
    before_half = {s.session_key: (s.session_data, str(s.expire_date))
                   for s in Session.objects.all() if s.session_key in half_signin_keys}
    assert len(before_half) == len(half_signin_keys)

    requests = 0
    for i, (source, c) in enumerate(visitors, start=1):
        for j in range(10):
            address = addresses[(i + j) % len(addresses)]
            response = c.get(address, REMOTE_ADDR=source, HTTP_USER_AGENT=USER_AGENT)
            assert response.status_code in (200, 404), (source, address, response.status_code)
            requests += 1
    assert requests == 100

    assert log_counts() == before_logs
    after_rows, after_sessions = all_rows(), decoded_sessions()
    changed = {label for label in before_rows if before_rows[label] != after_rows[label]}
    # No row in any table is added or changed except the signed-in
    # sessions' existing save.
    assert changed <= {"sessions.session"}, changed
    # The half-finished sign-in session rows stay unchanged.
    after_half = {s.session_key: (s.session_data, str(s.expire_date))
                  for s in Session.objects.all() if s.session_key in half_signin_keys}
    assert before_half == after_half
    # Every session row's decoded contents differ only in the last-seen
    # value, and hold no address, user agent or page address.
    assert before_sessions.keys() == after_sessions.keys()
    needles = SOURCE_ADDRESSES + [USER_AGENT, "/learn/"]
    for key in before_sessions:
        before_data, after_data = before_sessions[key], after_sessions[key]
        differing = {name for name in set(before_data) | set(after_data)
                     if before_data.get(name) != after_data.get(name)}
        assert differing <= {SESSION_LAST_SEEN}, (key, differing)
        for data in (before_data, after_data):
            for needle in needles:
                assert needle not in str(data), (key, needle)
    # No stored value in any text column, decoded session contents
    # included, holds any of the 10 addresses or the scripted user agent.
    assert text_column_hits(SOURCE_ADDRESSES + [USER_AGENT]) == []
