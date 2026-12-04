"""T-010: the written-items list shows as cards on phones (packet
TASK-010). Synthetic data only (CON-004): accounts come from the existing
test factories, items and texts are clearly synthetic ("Fixture ...").

The list's own template (templates/content/item_list.html) renders the
same data twice by width: the base's table from 800 px up and a stack of
cards below, switched by page-scoped rules inside the template. These
tests check the rendered markup of both layouts (the browser checks at
320, 768 and 1280 px are the tester's, VER-007): each card carries the
item's title (linking to its edit page), placement, state, created and
changed dates and the Approve, English and Swahili links with the
Base-sha addresses; the table keeps the base's headings and the "None."
empty row; and the page stays komy-only exactly as at the base.
"""
import re

import pytest
from django.test import Client

from apps.core.models import AccessLog
from apps.parties.models import Account
from tests.test_content_approval import _approve, _fingerprint
from tests.test_content_backoffice import _item, _sign_in, komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

HEADINGS = ["Item", "Placement", "State", "Created", "Changed",
            "Approval", "Preview (English)", "Preview (Swahili)"]


def _published(c, item):
    """Approve an item through the approval page's own flow."""
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    assert _approve(c, item, _fingerprint(body)).status_code == 302
    item.refresh_from_db()
    return item


def _withdrawn(c, item):
    """Approve and then withdraw an item through the approval page."""
    _published(c, item)
    assert c.post(f"/komy/content/{item.id}/withdraw/").status_code == 302
    item.refresh_from_db()
    return item


def _cards(body):
    """The markup of the cards section only."""
    found = re.search(r'<div class="ilist-cards">(.*)<div class="ilist-table">', body, re.S)
    assert found, body
    return found.group(1)


def _table(body):
    """The markup of the table section only."""
    found = re.search(r'<div class="ilist-table">(.*)', body, re.S)
    assert found, body
    return found.group(1)


def _card_for(cards, item):
    """The one card's markup, from its edit-page link."""
    # Split the stack into single cards: each starts with its edit link.
    chunks = re.split(r'(?=<div class="card ilist-card">)', cards)
    matches = [chunk for chunk in chunks if f'<a href="/komy/content/{item.id}/">' in chunk]
    assert len(matches) == 1, (item.id, cards)
    return matches[0]


# ------------------------------------------------------------------- AC1


def test_ac1_each_card_carries_every_detail_and_link(world, client):
    c = komy_client(client, world.komy)
    draft = _item(world.komy, title_en="Fixture draft article", title_sw="Nakala ya rasimu")
    published = _published(c, _item(world.komy, title_en="Fixture published article",
                                    title_sw="Nakala iliyochapishwa"))
    withdrawn = _withdrawn(c, _item(world.komy, title_en="Fixture withdrawn article",
                                    title_sw="Nakala iliyoondolewa"))
    response = c.get("/komy/content/")
    assert response.status_code == 200
    body = response.content.decode()
    cards = _cards(body)
    for item, state in [(draft, "draft"), (published, "approved"), (withdrawn, "withdrawn")]:
        card = _card_for(cards, item)
        # The title links to the item's edit page, as at the base.
        assert f'<a href="/komy/content/{item.id}/">{item.title_en}</a>' in card
        # Placement, state, created and changed dates, as at the base.
        assert "<dt>Placement</dt><dd>Blog article</dd>" in card
        assert f"<dt>State</dt><dd>{state}</dd>" in card
        assert re.search(rf"<dt>Created</dt><dd>{item.created_at:%Y-%m-%d} \d\d:\d\d</dd>", card)
        assert re.search(rf"<dt>Changed</dt><dd>{item.updated_at:%Y-%m-%d} \d\d:\d\d</dd>", card)
        # The three links, with the base's texts and addresses.
        assert f'<a href="/komy/content/{item.id}/approve/">Approve</a>' in card
        assert f'<a href="/komy/content/{item.id}/preview/en/">English</a>' in card
        assert f'<a href="/komy/content/{item.id}/preview/sw/">Swahili</a>' in card


def test_ac1_the_table_keeps_the_base_headings_and_empty_row(world, client):
    c = komy_client(client, world.komy)
    body = c.get("/komy/content/").content.decode()
    table = _table(body)
    row = re.search(r"<tr>(.*?)</tr>", table, re.S).group(1)
    for heading in HEADINGS:
        assert f"<th>{heading}</th>" in row
    assert '<td colspan="8" class="muted">None.</td>' in table
    # The cards section says "None." too, for the phone widths.
    assert "None." in _cards(body)
    # The page keeps the base's surroundings: back link, title, button.
    assert '<a href="/komy/">&larr; Back office</a>' in body
    assert "<h1>Content</h1>" in body
    assert '<a class="btn secondary sm" href="/komy/content/new/">Write a new item</a>' in body
    assert "<h2>Written items</h2>" in body


def test_ac1_the_table_rows_match_the_cards(world, client):
    """At every width the list holds the same items, details and
    addresses: the table's row for one item carries the same title link,
    placement, state, dates and three links as its card."""
    c = komy_client(client, world.komy)
    item = _published(c, _item(world.komy, title_en="Fixture article one"))
    body = c.get("/komy/content/").content.decode()
    row = next(line for line in _table(body).splitlines() if f"/komy/content/{item.id}/\"" in line)
    assert f'<a href="/komy/content/{item.id}/">Fixture article one</a>' in row
    assert "<td>Blog article</td>" in row
    assert "<td>approved</td>" in row
    assert f'<a href="/komy/content/{item.id}/approve/">Approve</a>' in row
    assert f'<a href="/komy/content/{item.id}/preview/en/">English</a>' in row
    assert f'<a href="/komy/content/{item.id}/preview/sw/">Swahili</a>' in row
    card = _card_for(_cards(body), item)
    assert f'<a href="/komy/content/{item.id}/">Fixture article one</a>' in card
    assert "<dt>Placement</dt><dd>Blog article</dd>" in card
    assert "<dt>State</dt><dd>approved</dd>" in card
    assert f'<a href="/komy/content/{item.id}/approve/">Approve</a>' in card


# ------------------------------------------------------------------- AC2


def test_ac2_no_session_is_sent_to_sign_in(world, client):
    assert client.get("/komy/content/").status_code == 302 \
        and client.get("/komy/content/").url == "/signin/"


def test_ac2_other_roles_are_refused_with_access_log_rows(world):
    for party, role in [(world.helper, "helper"), (world.supplier1, "supplier"),
                        (world.agrovet1, "pickup")]:
        c = _sign_in(Client(), Account.objects.get(party=party), role)
        logged = AccessLog.objects.filter(outcome="refused").count()
        assert c.get("/komy/content/").status_code == 403
        assert AccessLog.objects.filter(outcome="refused").count() == logged + 1
