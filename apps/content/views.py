"""Reader pages for the learning section (T-001 spike, packet TASK-001).

The reader view serves a form-free page and writes nothing itself: no
form-protection token, no message, no session data, no log entry
(ADR-001). For a visitor who is not signed in it keeps that one response
out of the session handling (packet F-001): the response drops every
cookie header the shared middleware would add, and the visitor's session
is neither saved, refreshed nor deleted. A signed-in visitor gets the
ordinary behaviour, whose only cookie is the existing session refresh.
"""
from django.http import HttpResponse
from django.template import loader

TEMPLATE = "content/reader_layout.html"


class _CookielessResponse(HttpResponse):
    """A reader response for a visitor who is not signed in: the cookie
    headers the shared middleware would add for this one response (a
    session refresh or a session-cookie deletion) are dropped."""

    def set_cookie(self, *args, **kwargs):
        pass

    def delete_cookie(self, *args, **kwargs):
        pass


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


def _page(request, lang):
    return loader.render_to_string(TEMPLATE, {"lang": lang}, request)


def reader(request, lang):
    if request.user.is_authenticated:
        return HttpResponse(_page(request, lang))
    request.session = _FrozenSession(request.session)
    return _CookielessResponse(_page(request, lang))
