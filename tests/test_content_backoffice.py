"""T-002: komy's content back office (packet TASK-002). Synthetic data
only (CON-004): accounts come from the existing test factories, items and
texts are clearly synthetic ("Fixture article one").

AC1: every content back-office address, GET and POST, with no session, as
a helper, supplier and pickup agrovet, and as komy before the second
factor. AC2: komy creates and edits drafts, one event each, fingerprint
changes. AC3: the preview page renders the hostile text safely. Plus the
migration-matches-models check (hand-written migration, planner decision).
"""
import io
import json
import re

import pytest
from django.test import Client

from apps.content import services
from apps.content.models import WrittenItem
from apps.core.models import AccessLog, EventLog
from apps.parties.models import Account
from tests.test_content_render import HOSTILE_TEXT

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def _sign_in(client, account, role):
    """Sign in through the real phone-code flow."""
    from apps.sms import standin

    from tests import factories

    client.post("/signin/", {"phone": account.phone})
    factories.deliver_outbox()
    code = re.search(r"(\d{6})", standin.last_to(account.phone).body).group(1)
    response = client.post("/signin/code/", {"code": code, "role": role})
    assert response.status_code == 302, response.content
    return client


def komy_client(client, komy):
    """komy signed in with the phone code and the authenticator code."""
    from django_otp.oath import totp
    from django_otp.plugins.otp_totp.models import TOTPDevice

    account = Account.objects.get(id=komy.account_id)
    device = TOTPDevice.objects.create(user=account, name="komy phone", confirmed=True)
    _sign_in(client, account, "komy")
    token = totp(device.bin_key, step=device.step, t0=device.t0, digits=device.digits, drift=device.drift)
    client.post("/komy/otp/", {"token": f"{token:06d}"})
    return client


def _addresses(item_id):
    return ["/komy/content/", "/komy/content/new/", f"/komy/content/{item_id}/",
            f"/komy/content/{item_id}/preview/en/", f"/komy/content/{item_id}/preview/sw/"]


def _item(komy, placement="blog", title_en="Fixture article one", title_sw="Nakala ya jaribio",
          text_en="Fixture text.", text_sw="Maandishi ya jaribio."):
    return services.create_item(komy, placement=placement, title_en=title_en, title_sw=title_sw,
                                text_en=text_en, text_sw=text_sw)


# ------------------------------------------------------------------- AC1


def test_ac1_no_session_is_sent_to_sign_in_and_nothing_is_saved(world, client):
    item = _item(world.komy)
    before = WrittenItem.objects.count()
    for address in _addresses(item.id):
        assert client.get(address).status_code == 302
        assert client.post(address, {}).status_code == 302
    assert WrittenItem.objects.count() == before


def test_ac1_other_roles_are_refused_with_access_log_rows_and_nothing_is_saved(world):
    item = _item(world.komy)
    before = WrittenItem.objects.count()
    for party, role in [(world.helper, "helper"), (world.supplier1, "supplier"), (world.agrovet1, "pickup")]:
        c = _sign_in(Client(), Account.objects.get(party=party), role)
        logged = AccessLog.objects.filter(outcome="refused").count()
        for address in _addresses(item.id):
            assert c.get(address).status_code == 403, address
            assert c.post(address, {"placement": "blog", "title_en": "x", "title_sw": "y"}).status_code == 403
        assert AccessLog.objects.filter(outcome="refused").count() == logged + 2 * len(_addresses(item.id))
        assert WrittenItem.objects.count() == before
    entry = AccessLog.objects.filter(outcome="refused").latest("at")
    assert entry.actor_id and entry.role in ("helper", "supplier", "pickup")


def test_ac1_komy_before_the_second_factor_gets_no_access(world, client):
    item = _item(world.komy)
    before = WrittenItem.objects.count()
    account = Account.objects.get(id=world.komy.account_id)
    _sign_in(client, account, "komy")
    for address in _addresses(item.id):
        got = client.get(address)
        assert got.status_code == 302 and got.url == "/komy/otp/", address
        assert client.post(address, {}).status_code == 302
    assert WrittenItem.objects.count() == before


# ------------------------------------------------------------------- AC2


def test_ac2_komy_creates_and_edits_drafts_with_one_event_each(world, client):
    c = komy_client(client, world.komy)
    form = {"placement": "blog", "title_en": "Fixture article one", "title_sw": "Nakala ya jaribio moja",
            "text_en": "Fixture English text.", "text_sw": "Maandishi ya jaribio."}
    assert c.post("/komy/content/new/", form).status_code == 302
    article = WrittenItem.objects.get(title_en="Fixture article one")
    assert article.kind == "written" and article.placement == "blog"
    assert article.author_account_id == world.komy.account_id
    assert len(article.fingerprint) == 64 and int(article.fingerprint, 16) >= 0

    lesson_form = {"placement": "academy", "title_en": "Fixture lesson one", "title_sw": "Somo la jaribio",
                   "text_en": "Lesson text.", "text_sw": "Maandishi ya somo."}
    assert c.post("/komy/content/new/", lesson_form).status_code == 302
    lesson = WrittenItem.objects.get(title_en="Fixture lesson one")
    assert lesson.placement == "academy"

    # Both are listed in the content back office.
    body = c.get("/komy/content/").content.decode()
    assert "Fixture article one" in body and "Fixture lesson one" in body

    # No approval, withdrawal or visibility field exists yet (packet
    # TASK-003 adds its own migration): "unapproved draft" means exactly that.
    assert not any("approv" in f.name or "withdraw" in f.name or "visib" in f.name
                   for f in WrittenItem._meta.get_fields())

    # Exactly one event per create, naming komy's account id and the item's
    # record id, holding no item text.
    for item in (article, lesson):
        events = list(EventLog.objects.filter(record_id=str(item.id)).order_by("at"))
        assert len(events) == 1
        event = events[0]
        assert event.action == "content.created"
        assert event.actor_id == world.komy.account_id and event.role == "komy"
        assert event.record_type == "content.writtenitem"
        assert event.detail == {} and "Fixture" not in json.dumps(event.detail)

    # Edit each through the form; the fingerprint changes after every edit.
    for item, changes in [(article, {"title_en": "Fixture article one (edited)",
                                     "text_en": "Fixture English text, now longer."}),
                          (lesson, {"text_sw": "Maandishi ya somo, now longer."})]:
        before_fp = item.fingerprint
        posted = {**(lesson_form if item is lesson else form), **changes}
        assert c.post(f"/komy/content/{item.id}/", posted).status_code == 302
        item.refresh_from_db()
        assert item.fingerprint != before_fp
        events = list(EventLog.objects.filter(record_id=str(item.id)).order_by("at"))
        assert len(events) == 2
        edited = events[-1]
        assert edited.action == "content.edited"
        assert edited.actor_id == world.komy.account_id
        assert edited.detail == {} and "Fixture" not in json.dumps(edited.detail)

    # The edited drafts are still listed.
    body = c.get("/komy/content/").content.decode()
    assert "Fixture article one (edited)" in body


def test_ac2_a_refused_form_save_shows_the_reason_and_saves_nothing(world, client):
    c = komy_client(client, world.komy)
    response = c.post("/komy/content/new/", {"placement": "blog", "title_en": "", "title_sw": ""})
    assert response.status_code == 200
    body = response.content.decode()
    assert "Both titles are needed" in body
    assert WrittenItem.objects.count() == 0
    assert EventLog.objects.filter(action__startswith="content.").count() == 0


# ------------------------------------------------------------------- AC3


def test_ac3_preview_page_renders_the_hostile_text_safely(world, client):
    item = _item(world.komy, text_en=HOSTILE_TEXT, text_sw="Maandishi ya jaribio.")
    c = komy_client(client, world.komy)
    page = c.get(f"/komy/content/{item.id}/preview/en/")
    assert page.status_code == 200
    body = page.content.decode()
    lowered = body.lower()
    for element in ("<script", "<img", "<form", "<input"):
        assert element not in lowered
    assert "&lt;script&gt;" in body and "&lt;img" in body and "&lt;form" in body and "&lt;input" in body
    assert 'href="javascript' not in lowered and 'href="data' not in lowered
    assert '<a href="http://example.org/" rel="noopener noreferrer">our site</a>' in body
    assert '<a href="https://example.org/" rel="noopener noreferrer">the guide</a>' in body
    assert body.count('rel="noopener noreferrer"') == 2
    assert "<h2>Heading one</h2>" in body
    assert "<ul><li>first bullet</li><li>second bullet</li></ul>" in body
    assert "<p>First paragraph.</p>" in body and "<p>Second paragraph.</p>" in body
    assert "Fixture article one" in body  # the title, escaped by the template


def test_ac3_preview_rejects_an_unknown_language(world, client):
    item = _item(world.komy)
    c = komy_client(client, world.komy)
    assert c.get(f"/komy/content/{item.id}/preview/fr/").status_code == 404


# --------------------------------------------- migration matches the models


def test_migration_matches_the_models():
    """The 0001 migration is hand-written (workers cannot run
    makemigrations); Django's own autodetector must find no difference
    between it and the models (planner decision in the task record)."""
    from django.core.management import call_command

    out = io.StringIO()
    try:
        call_command("makemigrations", "content", "--check", "--dry-run", stdout=out)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            pytest.fail(f"the content migration does not match the models "
                        f"(exit code {exc.code}):\n{out.getvalue()}")
