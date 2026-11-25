"""The public front page at /: visitors who are not signed in see what the
platform does and the first sign-in step; a signed-in session still lands
on its own home page. Synthetic data only."""
import re

import pytest

from apps.parties.models import Account
from apps.sms.catalogue import ROLE_STATEMENT
from tests import factories
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def test_visitor_sees_the_front_page_with_the_sign_in_form(client):
    response = client.get("/")
    assert response.status_code == 200
    page = response.content.decode()
    assert "Feed and inputs, <em>bought together.</em>" in page
    form = re.search(r'<form method="post" action="/signin/">(.*?)</form>', page, re.S)
    assert form, "the sign-in form posts to the sign-in step"
    assert 'name="csrfmiddlewaretoken"' in form.group(1) and 'name="phone"' in form.group(1)
    assert ROLE_STATEMENT["en"] in page
    assert "Sign out" not in page
    assert 'id="record"' in page and "made up" in page
    assert 'id="data"' in page and "answered within 14 days" in page


def test_test_copy_says_so_and_production_does_not(client, settings):
    settings.ENVIRONMENT = "staging"
    assert "Pilot test copy" in client.get("/").content.decode()
    settings.ENVIRONMENT = "production"
    assert "Pilot test copy" not in client.get("/").content.decode()


def test_sign_in_from_the_front_page_reaches_the_code_step(world, client):
    from apps.sms import standin

    account = Account.objects.get(party=world.helper)
    client.get("/")
    response = client.post("/signin/", {"phone": account.phone})
    assert response.status_code == 302 and response.url == "/signin/code/"
    factories.deliver_outbox()
    assert re.search(r"\d{6}", standin.last_to(account.phone).body)


def test_signed_in_helper_still_lands_on_the_helper_home(world, client):
    h = signed_in_client(client, world.helper, "helper")
    response = h.get("/")
    page = response.content.decode()
    assert response.status_code == 200
    assert "Register a farmer" in page and "Sign out" in page
    assert 'action="/signin/"' not in page
