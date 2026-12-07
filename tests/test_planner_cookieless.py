"""TASK-005 AC4 (T-016): the planner's handling of a request reads
neither `request.user` nor the session's contents, and every planner
response — GET of both form pages and the submit POST — carries zero
Set-Cookie headers for every visitor state of
tests/test_content_reader_cookies.py: a client with no session, a
half-finished sign-in, expired or revoked sessions, an ended party, an
unknown session cookie and signed-in parties (Q-105; no comparison with
Learn, whose signed-in result keeps the session refresh). The cookies of
the non-planner addresses stay as they were (the home baseline of that
file, unchanged).

The visitor states are built with the existing helpers, unchanged. The
no-read check follows the lead's handover note (readiness-009 F-023): it
covers the planner's views and everything they call (template rendering
and context processors included) and excludes the shared middleware that
runs before the view — apps/parties/middleware.py and the other
middleware in config/settings/base.py — by failing only on a read whose
call stack comes from the planner's own code or the template rendering.

The build's automatic run keeps the planner switch off (Q-103 A); these
tests turn it on. Synthetic data only.
"""
import traceback

import pytest
from django.contrib.auth import middleware as auth_middleware
from django.contrib.sessions.backends.db import SessionStore
from django.test import Client, override_settings

from apps.core import clock, policy
from apps.parties import services as party_services
from apps.planner import standin
from apps.planner.models import Plan
from tests.test_content_reader_cookies import (
    HOME_BASELINE,
    cookie_headers,
    half_signin_client,
    komy_signed_in_client,
    unknown_cookie_client,
)
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

# A made-up token shape; its submit answers the refusal page or the plan
# page, both of which must stay cookie-free.
SUBMIT_VALUES = {
    "length": "10", "width": "6", "unit": "metres", "county": "Nakuru",
    "budget_band": "k200k_to_500k", "layers": "300", "water_source": "borehole",
    "power": "solar", "flock_start": "ready_to_lay", "warmth": "warm",
    "ground": "flat_dry", "experience": "first_time",
    "form_token": "0" * 64,
}

READ_PATHS = ("/planner/sw/", "/planner/en/")
SUBMIT_PATHS = ("/planner/sw/submit/", "/planner/en/submit/")


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    """These tests run with the planner switch on (Q-103 A)."""
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = True
    yield


@pytest.fixture(autouse=True)
def clean_planner_rows():
    """Fresh stand-in and plan rows for every test here."""
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


def assert_zero_cookies(response, path):
    assert response.status_code == 200, path
    assert cookie_headers(response) == [], (path, cookie_headers(response))


# ------------------------------------------------------------ AC4 part 1

def test_ac4_no_session_gets_zero_cookies_on_both_pages_and_the_submit():
    for path in READ_PATHS:
        assert_zero_cookies(Client().get(path), path)
    for path in SUBMIT_PATHS:
        assert_zero_cookies(Client().post(path, SUBMIT_VALUES), path)


def test_ac4_half_finished_signin_gets_zero_cookies(world):
    client = half_signin_client(world)
    for path in READ_PATHS:
        assert_zero_cookies(client.get(path), path)
    for path in SUBMIT_PATHS:
        assert_zero_cookies(client.post(path, SUBMIT_VALUES), path)
    assert cookie_headers(client.get("/")) == HOME_BASELINE["a_half_signin"]


def test_ac4_unknown_session_cookie_gets_zero_cookies():
    client = unknown_cookie_client()
    for path in READ_PATHS:
        assert_zero_cookies(client.get(path), path)
    for path in SUBMIT_PATHS:
        assert_zero_cookies(client.post(path, SUBMIT_VALUES), path)
    assert cookie_headers(client.get("/")) == HOME_BASELINE["f_unknown_cookie"]


def test_ac4_signed_in_parties_get_zero_cookies(world):
    """Signed in or not, every planner response is cookie-free (Q-105),
    and the non-planner home page keeps its own behaviour."""
    from apps.parties.models import Account

    komy_account = Account.objects.get(is_komy=True)
    cases = [
        ("helper", signed_in_client(Client(), world.helper, "helper")),
        ("supplier", signed_in_client(Client(), world.supplier1, "supplier")),
        ("pickup agrovet", signed_in_client(Client(), world.agrovet1, "pickup")),
        ("komy", komy_signed_in_client(Client(), komy_account)),
    ]
    for name, client in cases:
        for path in READ_PATHS:
            assert_zero_cookies(client.get(path), (name, path))
        for path in SUBMIT_PATHS:
            assert_zero_cookies(client.post(path, SUBMIT_VALUES), (name, path))


def test_ac4_expired_revoked_and_ended_states_get_zero_cookies(world):
    """Expired helper session, revoked sessions and an ended party: the
    session policy acts before the view (F-023's exclusion), and the
    planner answers are still cookie-free."""
    # past the idle limit
    reader = signed_in_client(Client(), world.helper, "helper")
    baseline = signed_in_client(Client(), world.helper, "helper")
    clock.advance(hours=13)
    for path in READ_PATHS:
        assert_zero_cookies(reader.get(path), path)
    for path in SUBMIT_PATHS:
        assert_zero_cookies(reader.post(path, SUBMIT_VALUES), path)
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["b_helper_idle_expired"]

    # revoked sessions
    reader = signed_in_client(Client(), world.supplier1, "supplier")
    baseline = signed_in_client(Client(), world.supplier1, "supplier")
    party_services.revoke_sessions(world.komy, world.supplier1)
    for path in READ_PATHS:
        assert_zero_cookies(reader.get(path), path)
    for path in SUBMIT_PATHS:
        assert_zero_cookies(reader.post(path, SUBMIT_VALUES), path)
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["d_sessions_revoked"]

    # ended party
    reader = signed_in_client(Client(), world.agrovet1, "pickup")
    baseline = signed_in_client(Client(), world.agrovet1, "pickup")
    party_services.end_party(world.komy, world.agrovet1)
    for path in READ_PATHS:
        assert_zero_cookies(reader.get(path), path)
    for path in SUBMIT_PATHS:
        assert_zero_cookies(reader.post(path, SUBMIT_VALUES), path)
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["e_party_ended"]


# ------------------------------------------------------------ AC4 part 2

# A read of request.user or the session's contents fails the test when its
# call stack runs inside the planner's own code or the template rendering
# it calls (F-023). The shared middleware and what it calls before the
# view are excluded: their frames are outside the view.
BAD_FRAMES = (
    "/apps/planner/",
    "/django/template/",
    "django/contrib/auth/context_processors.py",
    "django/contrib/messages/context_processors.py",
    "django/template/context_processors.py",
)


def _frames():
    return {frame.filename.replace("\\", "/") for frame in traceback.extract_stack()[:-1]}


@pytest.fixture
def read_spy(monkeypatch):
    """Records every read of request.user and every read of the session's
    contents, with the call stack it came from.

    request.user is a SimpleLazyObject that the shared middleware resolves
    once, before the view, so watching get_user alone would never see a
    later planner read (review finding 1). The spy therefore also wraps
    the resolved user in an attribute-access recorder: any later
    `request.user.<anything>` — from planner code, the template rendering
    it calls, or a context processor — is recorded with its call stack,
    while the recorder itself is not a read (attribute writes pass
    through)."""
    reads = []

    real_process_request = auth_middleware.AuthenticationMiddleware.process_request

    class _UserReadRecorder:
        def __init__(self, user):
            object.__setattr__(self, "_user", user)
            object.__setattr__(self, "_reads", reads)

        def __getattribute__(self, name):
            if name.startswith("_"):
                return object.__getattribute__(self, name)
            object.__getattribute__(self, "_reads").append(("user", _frames()))
            return getattr(object.__getattribute__(self, "_user"), name)

        def __setattr__(self, name, value):
            setattr(object.__getattribute__(self, "_user"), name, value)

    def watched_process_request(self, request):
        real_process_request(self, request)
        request.user = _UserReadRecorder(request.user)

    monkeypatch.setattr(
        auth_middleware.AuthenticationMiddleware, "process_request", watched_process_request
    )

    def watch(method):
        real = getattr(SessionStore, method)

        def wrapper(self, *args, **kwargs):
            reads.append(("session", _frames()))
            return real(self, *args, **kwargs)

        return wrapper

    for method in ("get", "__getitem__", "__contains__", "load", "decode",
                   "items", "keys", "values", "pop"):
        monkeypatch.setattr(SessionStore, method, watch(method))
    return reads


def _offending(reads):
    return [
        (kind, sorted(frames))
        for kind, frames in reads
        if any(bad in frame for frame in frames for bad in BAD_FRAMES)
    ]


@override_settings(PLANNER_PUBLIC=True)
def test_ac4_planner_handling_reads_neither_the_user_nor_the_session(read_spy, world):
    """GET of both form pages and the submit POST, as a visitor with no
    session and as a signed-in party: no read of request.user or of the
    session's contents happens inside the planner's handling."""
    cases = [
        ("no session", Client()),
        ("unknown cookie", unknown_cookie_client()),
        ("half signin", half_signin_client(world)),
        ("signed in", signed_in_client(Client(), world.helper, "helper")),
    ]
    for name, client in cases:
        for path in READ_PATHS:
            client.get(path)
        for path in SUBMIT_PATHS:
            client.post(path, SUBMIT_VALUES)
        assert _offending(read_spy) == [], (name, _offending(read_spy))
