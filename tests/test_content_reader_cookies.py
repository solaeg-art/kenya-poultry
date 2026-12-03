"""T-001 spike: reader responses set no cookie through the existing shared
code (packet TASK-001, SPIKE-004 / RISK-107).

Every request below runs through the full existing middleware with the
Django test client. The reader roots /learn/sw/ and /learn/en/ must
return 200 with zero Set-Cookie headers for every visitor who is not
signed in (a cookie-deletion header counts as a cookie header), and at
most the existing session cookie for a signed-in party, with no
event-log or access-log row added. The same visitor states on GET / must
still give the Set-Cookie result they give at Base-sha: it was recorded
by run 1 of this file on 2026-12-03, before the reader routing entry was
added, and is kept in HOME_BASELINE below. Synthetic data only.
"""
import re

import pytest
from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import Client

from apps.core import clock
from apps.core.models import AccessLog, EventLog
from apps.parties import services as party_services
from apps.parties.models import Account
from tests import factories
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

READER_PATHS = ("/learn/sw/", "/learn/en/")

# The Set-Cookie result of GET / per visitor state, recorded at Base-sha
# (caa931d) before the reader routing entry was added, as (cookie name,
# deleted) pairs in header order. A deleted session cookie is the
# deletion header the existing session policy sends after logout.
HOME_BASELINE = {
    "a_half_signin": [("csrftoken", False), ("sessionid", False)],
    "b_helper_idle_expired": [("csrftoken", False), ("sessionid", True)],
    "c_komy_expired": [("csrftoken", False), ("sessionid", True)],
    "d_sessions_revoked": [("csrftoken", False), ("sessionid", True)],
    "e_party_ended": [("csrftoken", False), ("sessionid", True)],
    "f_unknown_cookie": [("csrftoken", False), ("sessionid", True)],
}


def cookie_headers(response):
    """Every Set-Cookie header the response carries, in header order, as
    (cookie name, deleted) pairs. The response's cookie jar is what
    Django serializes into the Set-Cookie headers and is the complete
    ground truth here: every cookie writer on this stack goes through
    response.set_cookie/delete_cookie, and no middleware writes a raw
    Set-Cookie header."""
    return [(name, morsel.value == "") for name, morsel in response.cookies.items()]


def log_counts():
    return (EventLog.objects.count(), AccessLog.objects.count())


def session_rows():
    return {(s.session_key, s.session_data, s.expire_date) for s in Session.objects.all()}


def komy_signed_in_client(client, account):
    """Sign the komy account in through the real phone-code flow, before
    the second-factor step."""
    from apps.sms import standin

    client.post("/signin/", {"phone": account.phone})
    factories.deliver_outbox()
    code = re.search(r"(\d{6})", standin.last_to(account.phone).body).group(1)
    client.post("/signin/code/", {"code": code, "role": "komy"})
    return client


def half_signin_client(world):
    """The front page's phone step posted for a made-up number; the code
    step is not done."""
    c = Client()
    c.get("/")
    account = Account.objects.get(party=world.helper)
    c.post("/signin/", {"phone": account.phone})
    return c


def unknown_cookie_client():
    """A visitor who is not signed in but sends a session cookie whose
    value the server does not know."""
    c = Client()
    c.cookies[settings.SESSION_COOKIE_NAME] = "unknown" + "0" * 25
    return c


def assert_reader_response_is_clean(response, path):
    """200 with zero Set-Cookie headers, checked on the response's cookie
    jar, which is what Django serializes into the Set-Cookie headers and
    is the ground truth here."""
    assert response.status_code == 200, path
    assert cookie_headers(response) == [], (path, cookie_headers(response))


def assert_no_form(page, path):
    lowered = page.lower()
    for marker in ("<form", "<input", "<textarea", "<select", "csrfmiddlewaretoken", "<script"):
        assert marker not in lowered, (path, marker)


# ------------------------------------------------------------------- AC1


def test_ac1_reader_roots_return_200_with_no_cookie_and_no_form(client):
    for path in READER_PATHS:
        response = client.get(path)
        assert_reader_response_is_clean(response, path)
        assert_no_form(response.content.decode(), path)


# ------------------------------------------------------------------- AC2


def test_ac2_signed_in_visitors_get_at_most_the_session_cookie(world):
    komy_account = Account.objects.get(is_komy=True)
    cases = [
        ("helper", signed_in_client(Client(), world.helper, "helper")),
        ("supplier", signed_in_client(Client(), world.supplier1, "supplier")),
        ("pickup agrovet", signed_in_client(Client(), world.agrovet1, "pickup")),
        ("komy before the second factor", komy_signed_in_client(Client(), komy_account)),
    ]
    for name, client in cases:
        before = log_counts()
        for path in READER_PATHS:
            response = client.get(path)
            assert response.status_code == 200, (name, path)
            headers = cookie_headers(response)
            for cookie_name, deleted in headers:
                assert cookie_name == settings.SESSION_COOKIE_NAME, (name, path, headers)
                assert not deleted, (name, path, headers)
        assert log_counts() == before, name
    # The same komy session after the authenticator step: the second
    # factor must be proven accepted before the reader requests run.
    from django_otp.oath import totp
    from django_otp.plugins.otp_totp.models import TOTPDevice

    client = cases[-1][1]
    device = TOTPDevice.objects.create(user=komy_account, name="komy phone", confirmed=True)
    token = totp(device.bin_key, step=device.step, t0=device.t0, digits=device.digits, drift=device.drift)
    otp_response = client.post("/komy/otp/", {"token": f"{token:06d}"})
    assert otp_response.status_code == 302 and otp_response.url == "/komy/", otp_response.status_code
    assert client.get("/komy/").status_code == 200  # the second factor is accepted
    before = log_counts()
    for path in READER_PATHS:
        response = client.get(path)
        assert response.status_code == 200, path
        headers = cookie_headers(response)
        for cookie_name, deleted in headers:
            assert cookie_name == settings.SESSION_COOKIE_NAME and not deleted, (path, headers)
    assert log_counts() == before


# ------------------------------------------------------------------- AC3


def test_ac3a_half_finished_signin_gets_no_cookie_and_no_session_change(world):
    client = half_signin_client(world)
    before_rows, before_logs = session_rows(), log_counts()
    for path in READER_PATHS:
        assert_reader_response_is_clean(client.get(path), path)
    assert session_rows() == before_rows
    assert log_counts() == before_logs
    assert cookie_headers(client.get("/")) == HOME_BASELINE["a_half_signin"]


def test_ac3b_helper_session_past_the_idle_limit(world):
    # Two clients hold the same made-up helper role, one for the GET /
    # baseline and one for the reader checks, so the reader request is
    # the first request after the session goes stale.
    baseline = signed_in_client(Client(), world.helper, "helper")
    reader = signed_in_client(Client(), world.helper, "helper")
    clock.advance(hours=13)
    before_rows, before_logs = session_rows(), log_counts()
    for path in READER_PATHS:
        assert_reader_response_is_clean(reader.get(path), path)
    # The only database change is the session policy ending that session.
    ended = before_rows - session_rows()
    assert len(ended) == 1, (before_rows, session_rows())
    assert session_rows() == before_rows - ended
    assert log_counts() == before_logs
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["b_helper_idle_expired"]


def test_ac3c_komy_session_past_komy_limit(world):
    komy_account = Account.objects.get(is_komy=True)
    baseline = komy_signed_in_client(Client(), komy_account)
    reader = komy_signed_in_client(Client(), komy_account)
    clock.advance(hours=13)
    before_rows, before_logs = session_rows(), log_counts()
    for path in READER_PATHS:
        assert_reader_response_is_clean(reader.get(path), path)
    ended = before_rows - session_rows()
    assert len(ended) == 1, (before_rows, session_rows())
    assert session_rows() == before_rows - ended
    assert log_counts() == before_logs
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["c_komy_expired"]


def test_ac3d_revoked_sessions(world):
    baseline = signed_in_client(Client(), world.supplier1, "supplier")
    reader = signed_in_client(Client(), world.supplier1, "supplier")
    party_services.revoke_sessions(world.komy, world.supplier1)
    before_rows, before_logs = session_rows(), log_counts()
    for path in READER_PATHS:
        assert_reader_response_is_clean(reader.get(path), path)
    ended = before_rows - session_rows()
    assert len(ended) == 1, (before_rows, session_rows())
    assert session_rows() == before_rows - ended
    assert log_counts() == before_logs
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["d_sessions_revoked"]


def test_ac3e_ended_party(world):
    baseline = signed_in_client(Client(), world.agrovet1, "pickup")
    reader = signed_in_client(Client(), world.agrovet1, "pickup")
    party_services.end_party(world.komy, world.agrovet1)
    before_rows, before_logs = session_rows(), log_counts()
    for path in READER_PATHS:
        assert_reader_response_is_clean(reader.get(path), path)
    ended = before_rows - session_rows()
    assert len(ended) == 1, (before_rows, session_rows())
    assert session_rows() == before_rows - ended
    assert log_counts() == before_logs
    assert cookie_headers(baseline.get("/")) == HOME_BASELINE["e_party_ended"]


def test_ac3f_unknown_session_cookie_gets_no_cookie_and_no_session_change():
    client = unknown_cookie_client()
    before_rows, before_logs = session_rows(), log_counts()
    for path in READER_PATHS:
        assert_reader_response_is_clean(client.get(path), path)
    assert session_rows() == before_rows
    assert log_counts() == before_logs
    assert cookie_headers(client.get("/")) == HOME_BASELINE["f_unknown_cookie"]
