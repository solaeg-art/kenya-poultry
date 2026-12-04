"""T-005: komy's approval figure counts the real reader item page
(packet TASK-007). The figure `page_weights(item)` shows and gates is
the UTF-8, uncompressed byte length of the item's reader item page in
that language, exactly as readers are served it.

AC1: the draft figure equals the served page body for a blog article
and an academy lesson, with no session and for a signed-in helper's
request. AC2: the 100,000-byte boundary — exactly at the limit is
approved, one byte over is refused with the exact texts and no approval
record or event. AC3: the approval page shows the served page sizes.
Plus the T-004 F-3 check (owner answer to open question 3): the served
item page fetches no further file.

Synthetic data only (CON-004): items are clearly synthetic ("Fixture
article one"), sized with plain ASCII text so exact byte counts are
easy to reach. Helpers are imported read-only from the existing test
files (tests/test_content_backoffice.py, tests/test_content_reader_pages.py,
tests/test_task001_access.py).
"""
import re

import pytest
from django.test import Client

from apps.content import approval, services
from apps.content.models import ItemApproval
from apps.core.models import EventLog
from tests.test_content_backoffice import komy_client
from tests.test_content_reader_pages import make_item
from tests.test_task001_access import signed_in_client

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

# The four confirmations, as posted from the approval page's checkboxes.
CONFIRMATIONS = {"rule_applied": "yes", "no_building": "yes", "no_supplier": "yes", "people_agreed": "yes"}


def _rich_text(subject):
    """Fixture text using a heading, a bullet list, two paragraphs and a
    link mark to https://example.org/."""
    return (f"Fixture {subject} intro.\n"
            "# Fixture heading\n"
            "- first fixture bullet\n"
            "- second fixture bullet\n"
            f"First fixture paragraph about {subject}. See [the guide](https://example.org/).\n"
            "\n"
            "Second fixture paragraph.")


def _fingerprint(body):
    """The fingerprint the approval page carries in its hidden field."""
    found = re.search(r'<input type="hidden" name="fingerprint" value="([0-9a-f]{64})"', body)
    assert found, body
    return found.group(1)


def _approve(c, item):
    """Open the approval page as komy and approve the version shown with
    all four confirmations; returns (response, weights)."""
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    response = c.post(f"/komy/content/{item.id}/approve/",
                      {**CONFIRMATIONS, "fingerprint": _fingerprint(body)})
    return response, approval.page_weights(item)


def _sized_item(komy, target):
    """A made-up blog item whose Swahili figure is exactly target bytes,
    sized with plain ASCII text (one paragraph, so each added ASCII
    character adds exactly one byte to the served page)."""
    seed = "Maandishi ya jaribio."
    item = make_item(komy, text_sw=seed)
    pad = target - approval.page_weights(item)["sw"]
    assert pad > 0
    services.edit_item(komy, item.id, placement="blog", title_en=item.title_en,
                       title_sw=item.title_sw, text_en=item.text_en,
                       text_sw=seed + "a" * pad)
    item.refresh_from_db()
    assert approval.page_weights(item)["sw"] == target
    return item


# ------------------------------------------------------------------- AC1


def test_ac1_the_draft_figure_equals_the_served_page_in_both_languages(world):
    items = [
        make_item(world.komy, "blog", title_en="Fixture article one",
                  title_sw="Nakala ya jaribio moja",
                  text_en=_rich_text("article"), text_sw=_rich_text("nakala")),
        make_item(world.komy, "academy", title_en="Fixture lesson one",
                  title_sw="Somo la jaribio",
                  text_en=_rich_text("lesson"), text_sw=_rich_text("somo")),
    ]
    c = komy_client(Client(), world.komy)
    for item in items:
        # Called with the item alone, while it is still a draft.
        weights = approval.page_weights(item)
        assert set(weights) == {"en", "sw"}, item.placement
        assert all(isinstance(weight, int) for weight in weights.values()), item.placement
        # komy approves it through the real action; the figure must not
        # change, and the served page must equal it in both languages.
        response, weights_after = _approve(c, item)
        assert response.status_code == 302, item.placement
        assert weights_after == weights, item.placement
        for lang in ("en", "sw"):
            address = f"/learn/{lang}/{item.placement}/{item.id}/"
            anon = Client().get(address)
            assert anon.status_code == 200, address
            assert len(anon.content) == weights[lang], address
            helper = signed_in_client(Client(), world.helper, "helper")
            got = helper.get(address)
            assert got.status_code == 200, address
            assert len(got.content) == weights[lang], address


# ------------------------------------------------------------------- AC2


def test_ac2_the_boundary_swahili_page_is_approved_and_one_byte_more_is_refused(world):
    at_limit = _sized_item(world.komy, approval.PAGE_WEIGHT_LIMIT)
    over_limit = _sized_item(world.komy, approval.PAGE_WEIGHT_LIMIT + 1)
    # Identical except for one more plain character in the Swahili text.
    assert over_limit.text_sw == at_limit.text_sw + "a"
    weights = approval.page_weights(over_limit)
    assert weights["sw"] == approval.PAGE_WEIGHT_LIMIT + 1
    assert weights["en"] <= approval.PAGE_WEIGHT_LIMIT

    # The boundary item is approved by komy with the four confirmations,
    # and its Swahili reader item page, served with no session, is
    # exactly 100,000 bytes.
    c = komy_client(Client(), world.komy)
    response, _ = _approve(c, at_limit)
    assert response.status_code == 302
    assert ItemApproval.objects.filter(item=at_limit, cleared=False).count() == 1
    served = Client().get(f"/learn/sw/blog/{at_limit.id}/")
    assert served.status_code == 200
    assert len(served.content) == 100000

    # The one-byte-over item is refused: no approval record or event is
    # added for it, and the refusal shows the exact texts.
    response, _ = _approve(c, over_limit)
    assert response.status_code == 200
    text = response.content.decode()
    assert "The Swahili page is 100001 bytes" in text
    assert f"the English page is {weights['en']} bytes" in text
    assert "the limit is 100000 bytes per language page" in text
    assert ItemApproval.objects.filter(item=over_limit).count() == 0
    assert services.published_item(over_limit.id) is None
    # Only the boundary item's approval wrote its one event.
    assert EventLog.objects.filter(action="content.approved").count() == 1


# ------------------------------------------------------------------- AC3


def test_ac3_the_approval_page_shows_the_served_page_sizes(world):
    item = make_item(world.komy, title_en="Fixture article one",
                     title_sw="Nakala ya jaribio moja",
                     text_en=_rich_text("article"), text_sw=_rich_text("nakala"))
    c = komy_client(Client(), world.komy)
    body = c.get(f"/komy/content/{item.id}/approve/").content.decode()
    shown = {"en": int(re.search(r"English page: (\d+) bytes", body).group(1)),
             "sw": int(re.search(r"Swahili page: (\d+) bytes", body).group(1))}
    # komy approves it; the served pages must match the shown figures.
    response = c.post(f"/komy/content/{item.id}/approve/",
                      {**CONFIRMATIONS, "fingerprint": _fingerprint(body)})
    assert response.status_code == 302
    for lang in ("en", "sw"):
        served = Client().get(f"/learn/{lang}/blog/{item.id}/")
        assert served.status_code == 200, lang
        assert len(served.content) == shown[lang], lang


# ------------------------------------- T-004 F-3: no further file (open question 3)


def test_the_served_item_page_fetches_no_further_file(world):
    """The reader item page fetches no stylesheet, script, font, picture,
    icon or other outside file on first load (the figure counts the page
    alone, so this matters). Published through komy's real approve
    action."""
    item = make_item(world.komy, title_en="Fixture article one",
                     title_sw="Nakala ya jaribio moja",
                     text_en=_rich_text("article"), text_sw=_rich_text("nakala"))
    approval.approve(world.komy, item.id, rule_confirmed=True,
                     no_building_measurements=True, no_group_buying_supplier=True,
                     people_agreed=True, fingerprint=item.fingerprint)
    for lang in ("sw", "en"):
        body = Client().get(f"/learn/{lang}/blog/{item.id}/").content.decode()
        lowered = body.lower()
        # The only <link> is the inline data icon reference as built.
        for link in re.findall(r"<link\b[^>]*>", lowered):
            assert 'href="data:,' in link, (lang, link)
        assert "<script" not in lowered, lang
        assert "<img" not in lowered, lang
        assert "src=" not in lowered, lang
        assert "url(" not in lowered, lang
