"""The public planner form pages and submit address (packet TASK-005).

Cookie-free handling (Q-105): the planner's own code never reads
`request.user` or the session's contents and never sets a cookie, for any
visitor, signed in or not. It uses the Learn reader's proven technique
(apps/content/views.py) minus its one request.user read: every response
is a cookieless response that drops the Set-Cookie headers the shared
middleware would add, and the visitor's session is frozen for the
response phase, so it is never saved, refreshed or deleted. The pages are
rendered without a request context, so no context processor runs behind
them and nothing behind the template reads the visitor either.

The public switch (ADR-014) is off unless the copy turns it on; with it
off, every planner address, GET or POST, answers one fixed 200 page,
nothing is read from the request, nothing is counted and no request to
the stand-in starts (Q-103 A; TASK-009 owns that page's full checks).

The form token is issued only as a hidden field on the form page and is
stored only as its SHA-256 hash (planner row); it never appears in an
address and is never logged (data handling policy).
"""
import os
import secrets

from django.conf import settings
from django.http import HttpResponse
from django.template import loader
from django.views.decorators.csrf import csrf_exempt

from apps.planner import fields, plans, standin, validate, wording

SW = "sw"
EN = "en"
OTHER = {SW: EN, EN: SW}
FORM_TEMPLATE = "planner/form.html"
PAGE_TEMPLATE = "planner/page.html"


def public_on():
    """The planner switch (ADR-014): off by default, on every copy. A
    copy turns it on with NAKURU_PLANNER_PUBLIC=on in its environment or
    PLANNER_PUBLIC=True in its settings; nothing needs a new value in the
    build, where the switch keeps its default, off (Q-103 A)."""
    value = getattr(settings, "PLANNER_PUBLIC", None)
    if value is None:
        value = os.environ.get("NAKURU_PLANNER_PUBLIC", "")
    return str(value).strip().lower() in ("on", "true", "yes", "1")


class _NoCookieWriting:
    """Drops the cookie headers the shared middleware would add for this
    response: a session refresh, a session-cookie deletion or a CSRF
    cookie (Q-105: no cookie for any visitor, signed in or not)."""

    def set_cookie(self, *args, **kwargs):
        pass

    def delete_cookie(self, *args, **kwargs):
        pass


class _PlannerResponse(_NoCookieWriting, HttpResponse):
    """Every planner response."""


class _FrozenSession:
    """Stands in for the visitor's session during the response phase, so
    the shared middleware saves, refreshes and deletes nothing for them,
    signed in or not. Everything else is delegated unchanged."""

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


def _respond(request, html):
    request.session = _FrozenSession(request.session)
    return _PlannerResponse(html)


def _form_context(lang, token):
    form_fields = []
    for field in fields.FIELDS:
        entry = {
            "name": field["name"],
            "kind": field["kind"],
            "label": wording.text("field_" + field["name"], lang),
        }
        if field["kind"] == "number":
            entry["step"] = field["step"]
        elif field["name"] == fields.COUNTY:
            # The county options are the 47 names themselves.
            entry["choices"] = [{"value": value, "label": value} for value in field["choices"]]
        else:
            entry["choices"] = [
                {"value": value, "label": wording.text("choice_" + value, lang)}
                for value in field["choices"]
            ]
        form_fields.append(entry)
    return {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": wording.text("form_heading", lang),
        "other_lang": OTHER[lang],
        "other_link_text": wording.text("link_to_" + OTHER[lang], lang),
        "layers_only": wording.text("layers_only", lang),
        "warning": wording.text("warning", lang),
        "notice": wording.notice(lang, plans.arrangement_value()),
        "form_fields": form_fields,
        "token": token,
        "submit_label": wording.text("submit", lang),
        "action": f"/planner/{lang}/submit/",
    }


def form_page(request, lang):
    """GET /planner/<lang>/: the twelve fixed fields, the layers-only
    statement, the warning and the notice block above the submit button,
    with a hidden fresh 256-bit token. Nothing is stored (design flow 1)."""
    if not public_on():
        return _not_available(request)
    token = secrets.token_hex(32)
    return _respond(request, loader.render_to_string(FORM_TEMPLATE, _form_context(lang, token)))


@csrf_exempt
def submit(request, lang):
    """POST /planner/<lang>/submit/ with the fields and the form token.
    CSRF is exempt here only (ADR-005): the POST carries no ambient
    credential and the token is claimed once by its unique insert."""
    if not public_on():
        return _not_available(request)
    values = {
        field["name"]: (request.POST.get(field["name"], "") or "").strip()
        for field in fields.FIELDS
    }
    token = (request.POST.get(fields.TOKEN_FIELD, "") or "").strip()
    if not token or validate.invalid(values):
        plans.count_invalid_input()
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_inputs_do_not_fit", lang), link_to_form=True,
        )
    plan, created = plans.claim(token, values)
    if created:
        # The token is claimed by this request alone: the stand-in is
        # asked once, and TASK-007's full client replaces this call.
        standin.record(values, lang)
        plans.finish(plan)
    if plan.state == plan.STATE_PRELIMINARY:
        return _message_page(
            request, lang, wording.text("plan_title", lang),
            wording.text("plan_text", lang),
        )
    return _message_page(
        request, lang, wording.text("page_title", lang),
        wording.text("message_busy", lang), link_to_form=True,
    )


def _message_page(request, lang, title, body, link_to_form=False):
    """One fixed visitor answer, always 200 (ADR-005)."""
    html = loader.render_to_string(PAGE_TEMPLATE, {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": title,
        "paragraphs": [body],
        "link_href": f"/planner/{lang}/" if link_to_form else "",
        "link_text": wording.text("start_again", lang) if link_to_form else "",
    })
    return _respond(request, html)


def _not_available(request):
    """With the switch off: one fixed 200 page, identical for every
    planner address and language. Nothing is read from the request,
    nothing is counted, no request to the stand-in starts (ADR-014)."""
    html = loader.render_to_string(PAGE_TEMPLATE, {
        "lang": "en",
        "page_title": wording.text("not_available_title", "en"),
        "heading": wording.text("not_available_title", "en"),
        "paragraphs": [wording.text("not_available_text", "en")],
        "link_href": "",
        "link_text": "",
    })
    return _respond(request, html)
