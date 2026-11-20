"""Test-phones page for hosted staging: locked by its own password, shows
the SMS sent to test phones (sign-in codes included) from a store the web
process and the worker share, lets a tester reply through the real SMS
webhook, never shows komy's authenticator code, and does not exist outside
hosted staging. Made-up data only."""
import datetime as dt
import re

import pytest
from django.core.cache import caches
from django.core.management import call_command
from django.db import connection

from apps.core import clock, policy
from apps.farmers.models import Farmer
from apps.parties.models import Account
from apps.testphones import inbox, views
from tests import factories

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

PASSWORD = "made-up-test-phones-password"


@pytest.fixture
def hosted(settings):
    settings.ENVIRONMENT = "staging"
    settings.ROOT_URLCONF = "config.urls_hosted_staging"
    settings.SMS_ADAPTER = "apps.testphones.adapter.TestPhoneAdapter"
    settings.TEST_PHONES_PASSWORD = PASSWORD
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "tp-default"},
        "testphones": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "tp-inbox"},
    }
    caches["testphones"].clear()
    yield settings
    caches["testphones"].clear()


def unlocked(client):
    response = client.post("/test-phones/", {"password": PASSWORD})
    assert response.status_code == 302
    return client


def test_page_does_not_exist_outside_hosted_staging(settings, client):
    assert not getattr(settings, "TEST_PHONES_PASSWORD", "")
    assert client.get("/test-phones/").status_code == 404


def test_page_is_off_without_a_password_even_with_its_urls(hosted, client):
    hosted.TEST_PHONES_PASSWORD = ""
    assert client.get("/test-phones/").status_code == 404


def test_page_is_off_in_any_other_environment(hosted, client):
    hosted.ENVIRONMENT = "production"
    assert client.get("/test-phones/").status_code == 404


def test_locked_until_the_right_password_and_shows_nothing_before(hosted, client, world):
    account = Account.objects.get(party=world.helper)
    client.post("/signin/", {"phone": account.phone})
    factories.deliver_outbox()
    page = client.get("/test-phones/").content.decode()
    assert "Test-phones password" in page and account.phone not in page
    wrong = client.post("/test-phones/", {"password": "not-the-password"})
    assert wrong.status_code == 403 and account.phone not in wrong.content.decode()
    unlocked(client)
    assert account.phone in client.get("/test-phones/").content.decode()


def test_sign_in_code_reaches_the_page_and_signs_in(hosted, client, world):
    from django.test import Client

    account = Account.objects.get(party=world.helper)
    tester = Client()
    tester.post("/signin/", {"phone": account.phone})
    factories.deliver_outbox()  # the worker's send step
    page = unlocked(client).get(f"/test-phones/?n={account.phone}").content.decode()
    code = re.search(r"(?<!\d)(\d{6})(?!\d)", [m for m in inbox.messages() if m["to"] == account.phone][-1]["body"]).group(1)
    assert code in page
    response = tester.post("/signin/code/", {"code": code, "role": "helper"})
    assert response.status_code == 302


def test_never_shows_komys_authenticator_code(hosted, client, world):
    page = unlocked(client).get("/test-phones/").content.decode()
    assert "authenticator code now" not in page
    assert "komy's authenticator code is never shown here" in page


def test_reply_from_a_test_phone_goes_through_the_real_webhook(hosted, client, world):
    farmer = factories.register_farmer(world, complete=False)
    factories.deliver_outbox()
    phone = farmer.test_phone
    body = [m for m in inbox.messages() if m["to"] == phone][-1]["body"]
    code = re.search(r"(?<!\d)(\d{6})(?!\d)", body).group(1)
    response = unlocked(client).post("/test-phones/", {"number": phone, "text": f"{code} ACCEPT"})
    assert response.status_code == 302
    with policy.system_scope("test"):
        assert Farmer.objects.get(id=farmer.id).is_registered
    assert any(m["direction"] == "out" and m["body"] == f"{code} ACCEPT" for m in inbox.messages())


def test_reply_needs_a_kenyan_number_and_text(hosted, client):
    page = unlocked(client).post("/test-phones/", {"number": "12345", "text": "HELP"}).content.decode()
    assert "Enter a Kenyan mobile number" in page
    page = client.post("/test-phones/", {"number": "+254700000123", "text": "  "}).content.decode()
    assert "Type the reply first." in page


def test_twenty_wrong_passwords_in_an_hour_lock_the_page_for_everyone(hosted, client):
    from django.test import Client

    for _ in range(views.MAX_FAILURES_PER_HOUR):
        assert client.post("/test-phones/", {"password": "wrong"}).status_code == 403
    refused = Client().post("/test-phones/", {"password": PASSWORD})
    assert refused.status_code == 403 and "Too many wrong passwords" in refused.content.decode()


def test_unlock_lasts_eight_hours(hosted, client):
    unlocked(client)
    clock.set(clock.now() + dt.timedelta(hours=views.UNLOCK_HOURS, minutes=1))
    try:
        assert "Test-phones password" in client.get("/test-phones/").content.decode()
    finally:
        clock.reset()


def test_messages_are_kept_for_24_hours_only(hosted):
    inbox.add("+254700000123", "made-up message", "in")
    assert len(inbox.messages()) == 1
    clock.set(clock.now() + dt.timedelta(hours=24, minutes=1))
    try:
        assert inbox.messages() == []
    finally:
        clock.reset()


def test_shared_store_is_a_database_table_the_app_role_can_use(hosted):
    hosted.CACHES = {**hosted.CACHES, "testphones": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "nakuru_test_phone_inbox"}}
    call_command("createcachetable", "nakuru_test_phone_inbox", database="default", verbosity=0)
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE nakuru_app")
    try:
        inbox.add("+254700000124", "made-up message", "in")
        assert [m["body"] for m in inbox.messages()] == ["made-up message"]
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")
