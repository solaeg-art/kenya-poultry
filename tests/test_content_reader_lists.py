"""T-004: the lists stay light at the maximum lengths (packet TASK-004
AC7, VER-105). 25 published articles and 25 published lessons whose
titles are 120 characters and whose texts give summaries of the full 200
characters: 10 entries on pages 1 and 2, 5 on page 3, newest first, with
"older" and "newer" links, no img element, and every list page under
100,000 bytes in both languages. The "test copy" half of VER-105 is
TASK-006's; the automated test through the Django test client is the
evidence here.

Synthetic data only (CON-004).
"""
import datetime as dt
import re

import pytest
from django.test import Client

from apps.content import reader as reader_pages
from apps.core import clock
from tests.test_content_reader_pages import make_item, publish

pytestmark = pytest.mark.django_db(databases=["default", "audit"])

TITLE_LIMIT = 120
SUMMARY_LIMIT = 200
PAGE_SIZE = 10


def _max_title(i, kind):
    """A title of exactly 120 characters."""
    prefix = f"Fixture {kind} {i:02d} "
    return prefix + "m" * (TITLE_LIMIT - len(prefix))


def _max_text(i, kind):
    """A text whose summary is exactly 200 characters."""
    prefix = f"Fixture {kind} text {i:02d} "
    return prefix + "s" * (SUMMARY_LIMIT - len(prefix))


def ac7_items(komy):
    """25 published articles and 25 published lessons at the maximum
    lengths, with staggered creation dates so newest-first is checkable
    under the frozen test clock."""
    start = clock.eat(2027, 1, 1, 0, 0)
    articles, lessons = [], []
    for i in range(25):
        created = start + dt.timedelta(hours=i)
        articles.append(publish(make_item(
            komy, "blog", _max_title(i, "article"), _max_title(i, "nakala"),
            _max_text(i, "article"), _max_text(i, "nakala"), created_at=created)))
        lessons.append(publish(make_item(
            komy, "academy", _max_title(i, "lesson"), _max_title(i, "somo"),
            _max_text(i, "lesson"), _max_text(i, "somo"), created_at=created)))
    return articles, lessons


def entries_of(body):
    """The list entries of a rendered list page, in page order."""
    entries = []
    for chunk in body.split('<li class="reader-entry">')[1:]:
        address = re.search(r'href="([^"]+)"', chunk).group(1)
        title = re.search(r'<p class="reader-entry-title"><a href="[^"]*">(.*?)</a></p>', chunk).group(1)
        summary = re.search(r'<p class="reader-entry-summary">(.*?)</p>', chunk).group(1)
        meta = re.search(r'<p class="reader-meta">(.*?)</p>', chunk).group(1)
        entries.append({"address": address, "title": title, "summary": summary, "meta": meta})
    return entries


def _index_of(entry, items, lang):
    """Which fixture item an entry belongs to, from its unique title."""
    for i, item in enumerate(items):
        if item.title(lang) == entry["title"]:
            return i
    raise AssertionError(entry["title"])


def _assert_list_page(client, lang, placement, items, page, expected_indexes, older, newer):
    address = f"/learn/{lang}/{placement}/" if page == 1 else f"/learn/{lang}/{placement}/{page}/"
    response = client.get(address)
    assert response.status_code == 200, address
    body = response.content.decode()
    entries = entries_of(body)
    assert len(entries) == len(expected_indexes), (address, len(entries))
    # Newest first: the entry indexes run down from the newest.
    got = [_index_of(entry, items, lang) for entry in entries]
    assert got == expected_indexes, (address, got)
    for entry in entries:
        assert len(entry["title"]) <= TITLE_LIMIT, (address, entry["title"])
        assert len(entry["summary"]) <= SUMMARY_LIMIT, (address, entry["summary"])
        label = "Kiswahili" if lang == "sw" else "English"
        assert re.fullmatch(rf"{label} \d{{4}}-\d{{2}}-\d{{2}}", entry["meta"]), (address, entry["meta"])
    # "older" and "newer" links only where a further page exists, each
    # pointing at the neighbouring page's own address (the newer link
    # from page 2 goes to the bare list address, from page 3 to page 2).
    base = f"/learn/{lang}/{placement}/"
    assert (f'href="{base}{page + 1}/"' in body) == older, address
    if page > 1:
        newer_address = base if page == 2 else f"{base}{page - 1}/"
        assert (f'href="{newer_address}"' in body) == newer, address
    # No img element, and the page stays under 100,000 bytes.
    assert "<img" not in body.lower(), address
    assert len(response.content) < 100000, (address, len(response.content))
    return body


def test_ac7_lists_paginate_newest_first_and_stay_light(world, client):
    articles, lessons = ac7_items(world.komy)
    for lang in ("sw", "en"):
        for placement, items in (("blog", articles), ("academy", lessons)):
            # Page 1: the 10 newest (indexes 24 down to 15).
            _assert_list_page(client, lang, placement, items, 1, list(range(24, 14, -1)),
                              older=True, newer=False)
            # Page 2: indexes 14 down to 5, with both links.
            _assert_list_page(client, lang, placement, items, 2, list(range(14, 4, -1)),
                              older=True, newer=True)
            # Page 3: the 5 oldest (indexes 4 down to 0), newer only.
            _assert_list_page(client, lang, placement, items, 3, list(range(4, -1, -1)),
                              older=False, newer=True)


def test_ac7_maximum_lengths_are_shown_in_full(world, client):
    articles, _ = ac7_items(world.komy)
    body = client.get("/learn/en/blog/").content.decode()
    entries = entries_of(body)
    assert len(entries) == PAGE_SIZE
    for entry in entries:
        assert len(entry["title"]) == TITLE_LIMIT, entry["title"]
        assert len(entry["summary"]) == SUMMARY_LIMIT, entry["summary"]


def test_ac7_summaries_are_cut_at_a_word_boundary_with_marks_removed(world, client):
    """A longer text and a longer title: the list shows them cut at a word
    boundary, with the marks removed, link text kept and link addresses
    dropped; the item page shows the full title and the rendered marks."""
    long_title = "Fixture long title " + "word " * 23  # 134 characters
    marked_text = ("# Heading line\n- bullet one [label](https://example.org/page)\n"
                   "Final paragraph.\n" + "word " * 50)
    item = publish(make_item(world.komy, "blog", long_title, "Kichwa ndefu cha jaribio",
                             marked_text, "Maandishi marefu ya jaribio."))
    body = client.get("/learn/en/blog/").content.decode()
    entry = entries_of(body)[0]
    assert entry["address"] == f"/learn/en/blog/{item.id}/"
    assert len(entry["title"]) <= TITLE_LIMIT
    assert long_title.startswith(entry["title"]) and long_title[len(entry["title"])] == " "
    assert len(entry["summary"]) <= SUMMARY_LIMIT
    plain = reader_pages._plain_text(marked_text)
    assert plain.startswith(entry["summary"])
    assert len(entry["summary"]) == len(plain) or plain[len(entry["summary"])] == " "
    for dropped in ("#", "https://example.org", "- "):
        assert dropped not in entry["summary"], (dropped, entry["summary"])
    for kept in ("Heading line", "bullet one", "label", "Final paragraph."):
        assert kept in entry["summary"], (kept, entry["summary"])
    # The item page shows the full title and the rendered marks.
    page = client.get(f"/learn/en/blog/{item.id}/").content.decode()
    assert long_title in page
    assert "<h2>Heading line</h2>" in page
    assert '<ul><li>bullet one <a href="https://example.org/page" rel="noopener noreferrer">label</a></li></ul>' in page
