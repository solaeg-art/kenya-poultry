"""T-004: anyone reads published articles and lessons in either language
(packet TASK-004). This file holds AC1 (published-only lists and item
pages, the missing-address matrix, the bare-root redirects and the
no-slash rule), AC4 (the privacy note), AC5 (both languages, language
links, the wording catalogue) and AC6 (the group-buying link).

Synthetic data only (CON-004): items are clearly synthetic ("Fixture
article one"), created as rows directly with approval rows for the
published state (the published-only query defines "published", see the
task record's Constraints). The protected test files are imported
read-only where a helper is reused.
"""
import pytest
from django.test import Client

from apps.content import services, wording
from apps.content.models import ItemApproval, ItemWithdrawal, WrittenItem
from apps.core import clock

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

UNKNOWN_ID = "00000000-0000-0000-0000-000000000000"


# ---------------------------------------------------------------- fixtures


def make_item(komy, placement="blog", title_en="Fixture article one", title_sw="Nakala ya jaribio",
              text_en="Fixture text.", text_sw="Maandishi ya jaribio.", created_at=None):
    """A written item row made directly; the fingerprint is computed the
    same way the services compute it."""
    return WrittenItem.objects.create(
        kind=WrittenItem.KIND_WRITTEN,
        placement=placement,
        title_en=title_en,
        title_sw=title_sw,
        text_en=text_en,
        text_sw=text_sw,
        fingerprint=services.fingerprint(WrittenItem.KIND_WRITTEN, placement, title_en, title_sw,
                                         text_en, text_sw),
        author_account_id=komy.account_id,
        created_at=created_at or clock.now(),
    )


def publish(item):
    """komy's approval as a row: the published-only query defines
    "published", so a current, un-cleared approval with the item's
    fingerprint publishes it."""
    ItemApproval.objects.create(
        item=item,
        rule_confirmed=True,
        no_building_measurements=True,
        no_group_buying_supplier=True,
        people_agreed=True,
        fingerprint=item.fingerprint,
        approved_by_account_id=item.author_account_id,
    )
    return item


def withdraw(item, komy):
    ItemWithdrawal.objects.create(item=item, withdrawn_by_account_id=komy.account_id)
    return item


def ac1_items(komy):
    """The AC1 fixtures: 2 published articles, 1 draft article, 1
    withdrawn article, 1 approved-then-edited article, 2 published
    lessons, 1 draft lesson."""
    published_articles = [
        publish(make_item(komy, "blog", "Fixture article one", "Nakala ya jaribio moja",
                          "Fixture text one.", "Maandishi ya jaribio moja.")),
        publish(make_item(komy, "blog", "Fixture article two", "Nakala ya jaribio mbili",
                          "Fixture text two.", "Maandishi ya jaribio mawili.")),
    ]
    draft_article = make_item(komy, "blog", "Fixture draft article", "Nakala rasimu",
                              "Fixture draft text.", "Maandishi rasimu.")
    withdrawn_article = withdraw(publish(make_item(
        komy, "blog", "Fixture withdrawn article", "Nakala iliyoondolewa",
        "Fixture withdrawn text.", "Maandishi yaliyoondolewa.")), komy)
    edited_article = publish(make_item(
        komy, "blog", "Fixture edited article", "Nakala iliyohaririwa",
        "Fixture edited text.", "Maandishi yaliyohaririwa."))
    services.edit_item(komy, edited_article.id, placement="blog",
                       title_en=edited_article.title_en, title_sw=edited_article.title_sw,
                       text_en=edited_article.text_en + " More.", text_sw=edited_article.text_sw)
    published_lessons = [
        publish(make_item(komy, "academy", "Fixture lesson one", "Somo la jaribio moja",
                          "Fixture lesson text one.", "Maandishi ya somo moja.")),
        publish(make_item(komy, "academy", "Fixture lesson two", "Somo la jaribio mbili",
                          "Fixture lesson text two.", "Maandishi ya somo mawili.")),
    ]
    draft_lesson = make_item(komy, "academy", "Fixture draft lesson", "Somo rasimu",
                             "Fixture draft lesson text.", "Maandishi ya somo rasimu.")
    return {
        "published_articles": published_articles,
        "published_lessons": published_lessons,
        "draft_article": draft_article,
        "draft_lesson": draft_lesson,
        "withdrawn_article": withdrawn_article,
        "edited_article": edited_article,
    }


def item_addresses(items, published_only=True):
    """The reader addresses of the given items, in both languages."""
    addresses = []
    for item in items:
        for lang in ("sw", "en"):
            addresses.append(f"/learn/{lang}/{item.placement}/{item.id}/")
    return addresses


def base_reader_addresses():
    """The reader addresses that exist without item fixtures: the roots
    (slash and bare), both lists, the privacy note and one missing
    address, in both languages."""
    addresses = []
    for lang in ("sw", "en"):
        addresses += [
            f"/learn/{lang}/",
            f"/learn/{lang}",
            f"/learn/{lang}/blog/",
            f"/learn/{lang}/academy/",
            f"/learn/{lang}/privacy/",
            f"/learn/{lang}/no-such-page/",
        ]
    return addresses


def assert_no_form(page, path):
    lowered = page.lower()
    for marker in ("<form", "<input", "<textarea", "<select", "csrfmiddlewaretoken", "<script"):
        assert marker not in lowered, (path, marker)


# ------------------------------------------------------------------- AC1


def test_ac1_lists_show_exactly_the_published_items(world, client):
    items = ac1_items(world.komy)
    for lang in ("sw", "en"):
        blog = client.get(f"/learn/{lang}/blog/").content.decode()
        assert blog.count('<li class="reader-entry">') == 2, lang
        for item in items["published_articles"]:
            assert item.title(lang) in blog, (lang, item.id)
            assert f'href="/learn/{lang}/blog/{item.id}/"' in blog, (lang, item.id)
        for hidden in (items["draft_article"], items["withdrawn_article"], items["edited_article"]):
            assert hidden.title(lang) not in blog, (lang, hidden.id)
        academy = client.get(f"/learn/{lang}/academy/").content.decode()
        assert academy.count('<li class="reader-entry">') == 2, lang
        for item in items["published_lessons"]:
            assert item.title(lang) in academy, (lang, item.id)
            assert f'href="/learn/{lang}/academy/{item.id}/"' in academy, (lang, item.id)
        assert items["draft_lesson"].title(lang) not in academy, lang


def test_ac1_published_item_pages_return_200_with_their_text(world, client):
    items = ac1_items(world.komy)
    for item in items["published_articles"] + items["published_lessons"]:
        for lang in ("sw", "en"):
            address = f"/learn/{lang}/{item.placement}/{item.id}/"
            response = client.get(address)
            assert response.status_code == 200, address
            body = response.content.decode()
            assert item.title(lang) in body, address
            assert f"<p>{item.text(lang)}</p>" in body, address  # the rendered text
            assert "/signin/" not in body, address  # no sign-in redirect or prompt
            assert_no_form(body, address)


def test_ac1_every_non_published_address_answers_the_one_missing_page(world, client):
    items = ac1_items(world.komy)
    missing_addresses = []
    for lang in ("sw", "en"):
        missing_addresses += [
            # a draft, a withdrawn item, an edited-not-reapproved item
            f"/learn/{lang}/blog/{items['draft_article'].id}/",
            f"/learn/{lang}/blog/{items['withdrawn_article'].id}/",
            f"/learn/{lang}/blog/{items['edited_article'].id}/",
            f"/learn/{lang}/academy/{items['draft_lesson'].id}/",
            # an unknown random id, in both list shapes
            f"/learn/{lang}/blog/{UNKNOWN_ID}/",
            f"/learn/{lang}/academy/{UNKNOWN_ID}/",
            # an address that matches no reader address shape
            f"/learn/{lang}/no-such-page/",
            # no-slash forms: a list, the privacy note and a published
            # item's address, none of them redirected
            f"/learn/{lang}/blog",
            f"/learn/{lang}/privacy",
            f"/learn/{lang}/blog/{items['published_articles'][0].id}",
        ]
    bodies = {}
    for address in missing_addresses:
        response = client.get(address)
        assert response.status_code == 404, (address, response.status_code)
        lang = "sw" if "/learn/sw" in address else "en"
        bodies.setdefault(lang, set()).add(response.content)
    # Per language, byte-identical for every such address.
    assert bodies["sw"] == {client.get("/learn/sw/no-such-page/").content}
    assert bodies["en"] == {client.get("/learn/en/no-such-page/").content}
    # The missing-address page carries the privacy-note link, the
    # language-switch link to the other root and the group-buying link.
    body = client.get("/learn/sw/no-such-page/").content.decode()
    assert 'href="/learn/sw/privacy/"' in body
    assert 'href="/learn/en/"' in body
    assert 'href="/"' in body
    assert_no_form(body, "/learn/sw/no-such-page/")


def test_ac1_bare_roots_redirect_and_outside_addresses_are_unchanged(world, client):
    for lang in ("sw", "en"):
        response = client.get(f"/learn/{lang}")
        assert response.status_code == 301, lang
        assert response["Location"] == f"/learn/{lang}/", lang
    # Addresses outside the two roots answer exactly as at Base-sha: the
    # platform's own not-found answer, not the reader missing-address page.
    for address in ("/no-such-page/", "/learn/", "/learn/xx/", "/learn/xx/no-such/"):
        response = client.get(address)
        assert response.status_code == 404, address
        body = response.content.decode()
        assert 'href="/learn/sw/privacy/"' not in body, address
        assert 'href="/learn/en/privacy/"' not in body, address


# ------------------------------------------------------------------- AC4


def address_lang(address):
    return "sw" if address.startswith("/learn/sw") else "en"


def test_ac4_every_reader_page_links_to_the_privacy_note(world, client):
    items = ac1_items(world.komy)
    addresses = base_reader_addresses() + item_addresses(
        items["published_articles"] + items["published_lessons"])
    addresses += ["/learn/sw/blog", "/learn/en/blog"]  # missing pages, no slash
    for address in addresses:
        if address in ("/learn/sw", "/learn/en"):
            continue  # the redirect has no page body
        body = client.get(address).content.decode()
        assert f'href="/learn/{address_lang(address)}/privacy/"' in body, address


def test_ac4_the_privacy_note_exists_in_both_languages(world, client):
    en = client.get("/learn/en/privacy/").content.decode()
    assert "Our own logs may keep internet addresses for up to 7 days." in en
    assert "These pages set no cookies for readers who are not signed in." in en
    assert "YouTube may set its own cookies once a reader taps play." in en
    assert ("Our hosting company may keep visitor addresses in its own logs; "
            "we do not control how long") in en
    sw = client.get("/learn/sw/privacy/").content.decode()
    for key in ("privacy_own_logs", "privacy_no_cookies", "privacy_youtube", "privacy_host"):
        assert wording.CATALOGUE[key]["sw"] in sw, key
    # The exact English host sentence is the catalogue value (Q-061).
    assert wording.CATALOGUE["privacy_host"]["en"] == (
        "Our hosting company may keep visitor addresses in its own logs; we do not control how long")


# ------------------------------------------------------------------- AC5


def test_ac5_each_language_shows_its_own_title_and_text(world, client):
    item = publish(make_item(world.komy, "blog",
                             title_en="Fixture English title", title_sw="Kichwa cha Kiswahili cha jaribio",
                             text_en="Fixture English text.", text_sw="Maandishi ya Kiswahili ya jaribio."))
    sw = client.get(f"/learn/sw/blog/{item.id}/").content.decode()
    assert "Kichwa cha Kiswahili cha jaribio" in sw
    assert "<p>Maandishi ya Kiswahili ya jaribio.</p>" in sw
    assert "Fixture English title" not in sw and "Fixture English text" not in sw
    en = client.get(f"/learn/en/blog/{item.id}/").content.decode()
    assert "Fixture English title" in en
    assert "<p>Fixture English text.</p>" in en
    assert "Kichwa cha Kiswahili" not in en and "Maandishi ya Kiswahili" not in en


def test_ac5_every_reader_page_links_to_the_same_page_in_the_other_language(world, client):
    items = ac1_items(world.komy)
    item = items["published_articles"][0]
    cases = [
        (f"/learn/sw/", "/learn/en/"),
        (f"/learn/sw/blog/", "/learn/en/blog/"),
        (f"/learn/sw/academy/", "/learn/en/academy/"),
        (f"/learn/sw/blog/{item.id}/", f"/learn/en/blog/{item.id}/"),
        (f"/learn/sw/privacy/", "/learn/en/privacy/"),
        (f"/learn/sw/no-such-page/", "/learn/en/"),
        (f"/learn/en/", "/learn/sw/"),
        (f"/learn/en/blog/", "/learn/sw/blog/"),
        (f"/learn/en/academy/", "/learn/sw/academy/"),
        (f"/learn/en/academy/{items['published_lessons'][0].id}/",
         f"/learn/sw/academy/{items['published_lessons'][0].id}/"),
        (f"/learn/en/privacy/", "/learn/sw/privacy/"),
        (f"/learn/en/no-such-page/", "/learn/sw/"),
    ]
    for address, switch in cases:
        body = client.get(address).content.decode()
        assert f'href="{switch}"' in body, (address, switch)


def test_ac5_list_entries_show_a_language_label(world, client):
    ac1_items(world.komy)
    sw = client.get("/learn/sw/blog/").content.decode()
    assert wording.CATALOGUE["swahili_name"]["sw"] in sw
    en = client.get("/learn/en/academy/").content.decode()
    assert wording.CATALOGUE["english_name"]["en"] in en


def test_ac5_every_catalogue_key_has_both_languages():
    for key, values in wording.CATALOGUE.items():
        assert values.get("en", "").strip(), key
        assert values.get("sw", "").strip(), key


def test_ac5_the_layout_shows_the_catalogue_wordings():
    """The layout carries its own chrome wordings; they must stay equal to
    the catalogue values (one effective source of truth)."""
    client = Client()
    for lang in ("sw", "en"):
        body = client.get(f"/learn/{lang}/").content.decode()
        for key in ("page_title", "heading", "root_intro", "blog_heading", "academy_heading",
                    "privacy_link", "group_buying_link"):
            assert wording.CATALOGUE[key][lang] in body, (lang, key)
        other = "en" if lang == "sw" else "sw"
        assert wording.switch_label(other) in body, lang


# ------------------------------------------------------------------- AC6


def test_ac6_exactly_one_group_buying_link_on_every_reader_page(world, client):
    items = ac1_items(world.komy)
    addresses = base_reader_addresses() + item_addresses(
        items["published_articles"] + items["published_lessons"])
    addresses += ["/learn/sw/blog", "/learn/en/no-such-page/"]
    for address in addresses:
        if address in ("/learn/sw", "/learn/en"):
            continue  # the redirect has no page body
        lang = address_lang(address)
        expected = wording.CATALOGUE["group_buying_link"][lang]
        body = client.get(address).content.decode()
        assert body.count('href="/"') == 1, (lang, address)
        assert f'<a href="/">{expected}</a>' in body, (lang, address)
        assert "join" not in body.lower(), (lang, address)
