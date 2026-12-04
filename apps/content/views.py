"""Reader pages for the learning section (T-001 spike; packet TASK-004
builds them out).

Every reader response is built here and writes nothing itself: no
form-protection token, no message, no session data, no log entry, no
policy role check (ADR-001). For a visitor who is not signed in each
response — the pages, the bare-root redirect and the 404 missing-address
page alike — keeps out of the session handling (packet F-001): the
response drops every cookie header the shared middleware would add, and
the visitor's session is neither saved, refreshed nor deleted. A
signed-in visitor gets the ordinary behaviour, whose only cookie is the
existing session refresh.
"""
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.template import loader

from apps.content import reader, services


class _NoCookieWriting:
    """Drops the cookie headers the shared middleware would add for this
    one response (a session refresh or a session-cookie deletion)."""

    def set_cookie(self, *args, **kwargs):
        pass

    def delete_cookie(self, *args, **kwargs):
        pass


class _CookielessResponse(_NoCookieWriting, HttpResponse):
    """A reader response for a visitor who is not signed in."""


class _CookielessRedirect(_NoCookieWriting, HttpResponsePermanentRedirect):
    """The bare-root redirect for a visitor who is not signed in."""


class _FrozenSession:
    """Stands in for the visitor's session during the response phase, so
    the shared middleware saves, refreshes and deletes nothing for them
    (packet F-001). Everything else is delegated unchanged."""

    def __init__(self, session):
        self._session = session

    def __getattr__(self, name):
        return getattr(self._session, name)

    @property
    def accessed(self):
        return False

    @property
    def modified(self):
        return False

    def save(self, *args, **kwargs):
        pass


def _respond(request, html, status=200):
    """One reader response: ordinary for a signed-in visitor, cookieless
    for everyone else."""
    if request.user.is_authenticated:
        return HttpResponse(html, status=status)
    request.session = _FrozenSession(request.session)
    return _CookielessResponse(html, status=status)


def root(request, lang):
    return _respond(request, reader.root_page(lang))


def root_redirect(request, lang):
    """The bare root without its final slash: a permanent redirect to the
    slash root, built here so the shared slash-adding middleware never
    answers it (F-015)."""
    target = reader.root_address(lang)
    if request.user.is_authenticated:
        return HttpResponsePermanentRedirect(target)
    request.session = _FrozenSession(request.session)
    return _CookielessRedirect(target)


def list_page(request, lang, placement, page=1):
    html = reader.list_page_html(placement, lang, page)
    if html is None:
        return missing(request, lang)
    return _respond(request, html)


def item_page(request, lang, placement, item_id):
    item = services.published_item(item_id)
    if item is None or item.placement != placement:
        return missing(request, lang)
    return _respond(request, reader.item_page(item, lang))


def privacy(request, lang):
    return _respond(request, reader.privacy_page(lang))


def missing(request, lang, rest=None):
    """Every address under the root that is not a published reader page
    (rest is the unmatched remainder, deliberately unused: the page must
    say nothing about the asked address): status 404 with the one
    missing-address page of its language, no redirect, no cookie."""
    return _respond(request, reader.missing_page(lang), status=404)
