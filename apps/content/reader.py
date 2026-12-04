"""The reader page building (packet TASK-004, ADR-008, ADR-010).

Every reader page is built here, in one place, from the published-only
services (services.published_items / published_item — never a second
meaning of "published") and the wording catalogue. The item page for one
item and language is built by one function that depends on neither the
request nor the visitor, so the follow-up weight task can measure the
real page through it. Nothing here writes anything (ADR-001): no event,
no access-log row, no session data, no counter.

Address shapes below the two roots (delegated choice):
  /learn/<lang>/                  the root: links to both lists
  /learn/<lang>/blog/             the blog list, page 1
  /learn/<lang>/blog/<page>/      a further list page (2, 3, ...)
  /learn/<lang>/academy/...       the academy list, same shapes
  /learn/<lang>/blog/<uuid>/      one published blog item page
  /learn/<lang>/academy/<uuid>/   one published academy item page
  /learn/<lang>/privacy/          the privacy note
Every other address under either root is a missing address (the view
answers the one missing-address page of its language).
"""
import re

from django.template import loader
from django.utils import timezone

from apps.content import render as render_marks
from apps.content import services, wording

PAGE_SIZE = 10
TITLE_LIMIT = 120
SUMMARY_LIMIT = 200

_LINK_MARK = re.compile(r"\[([^\]]*)\]\(([^()]*)\)")


# ------------------------------------------------------- addresses


def other(lang):
    return "en" if lang == "sw" else "sw"


def root_address(lang):
    return f"/learn/{lang}/"


def list_address(lang, placement, page=1):
    base = f"/learn/{lang}/{placement}/"
    return base if page <= 1 else f"{base}{page}/"


def item_address(lang, item):
    return f"/learn/{lang}/{item.placement}/{item.id}/"


def privacy_address(lang):
    return f"/learn/{lang}/privacy/"


# ------------------------------------------------- list entry shaping


def _plain_text(text):
    """The item's own text with the marks removed: heading and bullet
    marks dropped, link text kept, link addresses dropped."""
    lines = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("## "):
            stripped = stripped[3:]
        elif stripped.startswith("# ") or stripped.startswith("- "):
            stripped = stripped[2:]
        lines.append(_LINK_MARK.sub(r"\1", stripped))
    return " ".join(lines)


def _cut_at_word(text, limit):
    """Cut at a word boundary so the result stays within the limit; a
    single word longer than the limit is cut at the limit itself."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    return cut[:space] if space > 0 else cut


def _date(item):
    """The item's creation date (owner-approved), East Africa Time."""
    return timezone.localtime(item.created_at).strftime("%Y-%m-%d")


def _entry(item, lang):
    return {
        "address": item_address(lang, item),
        "title": _cut_at_word(item.title(lang), TITLE_LIMIT),
        "summary": _cut_at_word(_plain_text(item.text(lang)), SUMMARY_LIMIT),
        "language_label": wording.language_label(lang),
        "date": _date(item),
    }


# --------------------------------------------------------- the pages


def list_page(placement, lang, page):
    """The list page data for one placement, language and page number, or
    None when the page number is out of range (the view then answers the
    missing-address page). Reads only through the published-only service."""
    items = services.published_items(placement)
    total = items.count()
    last_page = max(1, -(-total // PAGE_SIZE))
    if page < 1 or page > last_page:
        return None
    rows = items[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    heading_key = "blog_heading" if placement == "blog" else "academy_heading"
    return {
        "lang": lang,
        "heading": wording.text(heading_key, lang),
        "empty_text": wording.text("empty_list", lang),
        "entries": [_entry(item, lang) for item in rows],
        "older_address": list_address(lang, placement, page + 1) if page < last_page else None,
        "newer_address": list_address(lang, placement, page - 1) if page > 1 else None,
        "older_label": wording.text("older", lang),
        "newer_label": wording.text("newer", lang),
        "switch_address": list_address(other(lang), placement, page),
    }


def list_page_html(placement, lang, page):
    data = list_page(placement, lang, page)
    if data is None:
        return None
    return loader.render_to_string("content/reader_list.html", data)


def item_page(item, lang):
    """The full item page HTML for one item and language. Depends on
    neither the request nor the visitor (no per-visitor content), so the
    follow-up weight task can call it directly."""
    return loader.render_to_string("content/reader_item.html", {
        "lang": lang,
        "title": item.title(lang),
        "date": _date(item),
        "language_label": wording.language_label(lang),
        "body": render_marks.render_text(item.text(lang)),
        "switch_address": item_address(other(lang), item),
    })


def privacy_page(lang):
    return loader.render_to_string("content/reader_privacy.html", {
        "lang": lang,
        "title": wording.text("privacy_title", lang),
        "paragraphs": [wording.text(key, lang) for key in wording.PRIVACY_KEYS],
        "switch_address": privacy_address(other(lang)),
    })


def missing_page(lang):
    """The one missing-address page of a language: identical bytes for
    every such address, so nothing about the asked address is in it."""
    return loader.render_to_string("content/reader_missing.html", {
        "lang": lang,
        "text": wording.text("missing_text", lang),
        "switch_address": root_address(other(lang)),
    })


def root_page(lang):
    """The root page: the layout's own content (links to both lists)."""
    return loader.render_to_string("content/reader_layout.html", {
        "lang": lang,
        "switch_address": root_address(other(lang)),
    })
