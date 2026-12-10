"""The public planner form pages and submit address (packet TASK-005,
plan page TASK-006).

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

The plan page (TASK-006): after a valid submit the farmer reads his
preliminary plan — the house, the sketch, the feed and water, the steps,
the warning and both notes, every "approximate" label of an unchecked
table. Every number on it is a rule output, a step number or his own
answer; the AI's slot-only text is filled from the rule outputs (ADR-004)
and the fixed texts are added by the page. A second submit of the same
token shows that plan, or the busy message while the first attempt runs.
"""
import os
import secrets
import time

from django.conf import settings
from django.http import HttpResponse
from django.template import loader
from django.utils.safestring import mark_safe
from django.views.decorators.csrf import csrf_exempt

from apps.planner import (
    check, client, engine, fields, limits, limitsgate, plans, refusals, sketch,
    validate, wording,
)

SW = "sw"
EN = "en"
OTHER = {SW: EN, EN: SW}
FORM_TEMPLATE = "planner/form.html"
PAGE_TEMPLATE = "planner/page.html"
PLAN_TEMPLATE = "planner/plan.html"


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
    if not limitsgate.submits_open():
        # The limits list check has not passed for this release (ADR-016
        # (7)(i), (8)): new submits are closed, the busy message shows.
        limitsgate.count_turned_away()
        return _busy(request, lang)
    token = secrets.token_hex(32)
    return _respond(request, loader.render_to_string(FORM_TEMPLATE, _form_context(lang, token)))


@csrf_exempt
def submit(request, lang):
    """POST /planner/<lang>/submit/ with the fields and the form token.
    CSRF is exempt here only (ADR-005): the POST carries no ambient
    credential and the token is claimed once by its unique insert.

    A GET, or any non-POST method, is answered without counting an
    invalid input, creating a plan row or asking the stand-in (T-016
    review pass 2, finding 3)."""
    if not public_on():
        return _not_available(request)
    if request.method != "POST":
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_post_only", lang), link_to_form=True,
        )
    values = {
        field["name"]: (request.POST.get(field["name"], "") or "").strip()
        for field in fields.FIELDS
    }
    token = (request.POST.get(fields.TOKEN_FIELD, "") or "").strip()
    if not limitsgate.submits_open():
        # ADR-016 (7)(i): while the limits list check has no current pass
        # every new submit gets the busy message, counted under its own
        # reason; nothing else is touched.
        limitsgate.count_turned_away()
        return _busy(request, lang)
    if not token or validate.unreadable(values):
        plans.count_invalid_input()
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.refusal_text("fr009_form_unreadable", lang), link_to_form=True,
        )
    started = time.monotonic()
    try:
        # The validator lists what its copy refuses, the unchanged engine
        # runs once on the answers (the only plan computation of the
        # submit, before the token is claimed, a slot taken or a request
        # sent) and decides answer by answer (ADR-016 (7)).
        judgement = refusals.judge(values)
        if judgement.kind == refusals.PLAN:
            outputs = plans.jsonify(judgement.outputs)
    except Exception:  # noqa: BLE001 - a gap, a wording mismatch or an unreadable copy
        # A gap in the shipped tables (the build tests make one
        # un-shippable), or a wording mismatch, is not the farmer's
        # invalid input: one neutral fixed answer, nothing counted, no
        # plan row, no request to the AI (finding 4).
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_not_planned", lang), link_to_form=True,
        )
    if judgement.disagree:
        limitsgate.disagreement(judgement.listed, judgement.refused)
    if judgement.kind == refusals.UNEXPLAINED:
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_not_planned", lang), link_to_form=True,
        )
    if judgement.kind == refusals.REFUSED:
        plans.count_invalid_input()
        return _message_page(
            request, lang, wording.text("page_title", lang),
            refusals.compose(judgement, lang), link_to_form=True,
        )
    plan = _make_plan(token, values, lang, outputs, started)
    if plan is not None and plan.state == plan.STATE_PRELIMINARY:
        return _plan_page(request, lang, plan, token)
    return _message_page(
        request, lang, wording.text("page_title", lang),
        wording.text("message_busy", lang), link_to_form=True,
    )


def _make_plan(token, values, lang, outputs, started):
    """Flow 2b to 3: at most four calls at once across the whole site (a
    fifth is turned away at once, with no row and no request), the token
    claimed once, the AI asked once inside the budget, its text checked,
    and only a checked text becomes a plan. Every other end leaves no row
    and counts once as withheld (failed check) or not made (no answer,
    error, refusal). Returns the plan to show, or None for the busy
    message. The slot is freed on every exit (ADR-006)."""
    slot = limits.try_acquire()
    if slot is None:
        # A repeat of a token whose plan exists makes no call of its own,
        # so it is not turned away: it shows that plan or the busy message.
        existing = plans.find(token)
        if existing is not None:
            return existing
        limits.count(limits.TURNED_AWAY)
        return None
    claimed = None
    try:
        plan, created = plans.claim(token, values)
        if not created:
            # A repeated submit of the same token makes no request of its
            # own (TASK-005 AC6): the plan once preliminary, else busy.
            return plan
        claimed = plan
        limits.count(limits.REQUESTED)
        try:
            reply = client.ask(values, lang, outputs, started)
        except client.Failure:
            limits.count(limits.NOT_MADE)
            return None
        try:
            filled = check.check_reply(reply, values, outputs, lang)
        except (check.Unparsed, check.Withheld):
            limits.count(limits.WITHHELD)
            return None
        plans.finish(plan, outputs, check.result_text(filled))
        limits.record_time(time.monotonic() - started)
        claimed = None
        return plan
    finally:
        if claimed is not None:
            plans.discard(claimed)
        limits.release(slot)


def _ai_line(plan, section, fallback_key, lang):
    """One section of the checked AI text, with any markup made harmless;
    a row stored without the AI's layout shows the fixed made-up line."""
    sections = check.stored_sections(plan.result)
    if sections is None:
        return plans.fill(wording.text(fallback_key, lang), plan.outputs, lang)
    return mark_safe(check.escape(sections[section]))


def _plan_page(request, lang, plan, token, help_note=False):
    """The preliminary plan: the land and the rule-sized house, the
    sketch, the feed and water, the steps and the labels; the warning,
    the structure note and the county note are page-fixed texts
    (ADR-004), shown always."""
    outputs = plan.outputs
    context = {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": wording.text("plan_title", lang),
        "other_lang": OTHER[lang],
        "other_link_text": wording.text("link_to_" + OTHER[lang], lang),
        "warning": wording.text("warning", lang),
        "house_heading": wording.text("plan_house_heading", lang),
        "land_line": wording.text("land_line", lang).format(
            land_length=plans.fmt(outputs["land_length"]),
            land_width=plans.fmt(outputs["land_width"]),
        ),
        "house_line": _ai_line(plan, "house", "standin_house", lang),
        "sketch_heading": wording.text("plan_sketch_heading", lang),
        "sketch_markup": mark_safe(sketch.render(
            outputs["sketch"], outputs["land_length"], outputs["land_width"],
            outputs["house_length"], outputs["house_width"], lang)),
        "feed_water_heading": wording.text("plan_feed_water_heading", lang),
        "feed_line": _ai_line(plan, "feed_water", "standin_feed_water", lang),
        "vent_heading": wording.text("plan_vent_heading", lang),
        "vent_text": plans.fill(wording.text("vent_line", lang), outputs, lang),
        "steps_heading": wording.text("plan_steps_heading", lang),
        "steps": [
            wording.text("step_line", lang).format(
                day=step["day"], action=wording.text("step_" + step["action_key"], lang))
            for step in outputs["steps"]
        ],
        "notes_heading": wording.text("plan_notes_heading", lang),
        "structure_note": wording.text("structure_note", lang),
        "county_note": wording.text("county_note", lang),
        "data_heading": wording.text("plan_data_heading", lang),
        "labels": [],
        # The farmer's private link (TASK-008): one clickable link to the
        # link page (GET, records nothing) and the same address as text.
        "link_line": wording.text("plan_link_line", lang),
        "private_path": f"/planner/{lang}/p/{token}/",
        "private_text": f"{request.get_host()}/planner/{lang}/p/{token}/",
    }
    if help_note:
        context["help_note"] = wording.text("help_note", lang)
    if outputs.get("adjusted"):
        context["too_many_text"] = wording.text("message_too_many_layers", lang).format(
            target=outputs["target"], birds=outputs["birds"],
            reason=wording.text("reason_" + outputs["limit"], lang),
        )
    if outputs.get("storage_l") is not None:
        context["water_first_text"] = wording.text("message_water_first", lang)
        context["water_storage_text"] = wording.text("water_storage_line", lang).format(
            storage_l=plans.fmt(outputs["storage_l"]),
        )
    if plan.inputs.get(fields.POWER) == "none":
        context["no_power_text"] = wording.text("message_no_power", lang).format(
            warmth_method=wording.text(
                "choice_method_" + outputs["warmth_method"], lang),
        )
    if int(outputs["warmth_weeks"]) > 0:
        context["brooding_text"] = wording.text("brooding_line", lang).format(
            brooder_m2=plans.fmt(outputs["brooder_m2"]),
            warmth_weeks=outputs["warmth_weeks"],
            young_feed_g=outputs["young_feed_g"],
            warmth_method=wording.text(
                "choice_method_" + outputs["warmth_method"], lang),
        )
    ground = plan.inputs.get(fields.GROUND)
    if ground in ("sloping", "wet_after_rain"):
        context["drainage_text"] = wording.text("note_drainage_" + ground, lang)
    for used in plan.tables_used:
        if not used.get("checked", False):
            context["labels"].append(wording.text("label_" + used["table"], lang))
    return _respond(request, loader.render_to_string(PLAN_TEMPLATE, context))


def _message_page(request, lang, title, body, link_to_form=False):
    """One fixed visitor answer, always 200 (ADR-005). `body` is one text
    or, for a refusal, the list of its lines."""
    html = loader.render_to_string(PAGE_TEMPLATE, {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": title,
        "paragraphs": [body] if isinstance(body, str) else body,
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


# ------------------------------------------------------ the private link
# (TASK-008, ADR-005): the link page (GET) names only the planner and two
# buttons; the token goes to the POST only in the form body, so no page
# after the link page has the token in an address of its own.

LINK_TEMPLATE = "planner/link.html"


def _token_of(request):
    return (request.POST.get(fields.TOKEN_FIELD, "") or "").strip()


def _expired(request):
    """The one fixed 200 answer for a wrong, old, mistyped or deleted link
    and for every path under /planner/ that matches no planner address. It
    holds both languages, so every such answer is the same page."""
    html = loader.render_to_string(PAGE_TEMPLATE, {
        "lang": "en",
        "page_title": wording.text("page_title", "en"),
        "heading": wording.text("expired_title", "en") + " / " + wording.text("expired_title", "sw"),
        "paragraphs": [wording.text("expired_text", "en"), wording.text("expired_text", "sw")],
        "link_href": "",
        "link_text": "",
    })
    return _respond(request, html)


def _busy(request, lang):
    return _message_page(
        request, lang, wording.text("page_title", lang),
        wording.text("message_busy", lang), link_to_form=True,
    )


@csrf_exempt
def link_page(request, lang, token):
    """GET /planner/<lang>/p/<token>/: the light page with two buttons. It
    reads only whether the plan still exists, records nothing and never
    moves a last visit, so a link preview made by a messaging app keeps
    no plan alive."""
    if not public_on():
        return _not_available(request)
    if request.method != "GET" or plans.lookup(token) is None:
        return _expired(request)
    html = loader.render_to_string(LINK_TEMPLATE, {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "token": token,
        "open_action": f"/planner/{lang}/open/",
        "help_action": f"/planner/{lang}/help/",
        "open_label": wording.text("link_open_button", lang),
        "help_label": wording.text("link_help_button", lang),
    })
    return _respond(request, html)


def _shown(request, lang, helping):
    """The plan behind a POSTed token, for "Open my plan" (moves the last
    visit) or "Open for help" (writes nothing at all)."""
    if not public_on():
        return _not_available(request)
    if request.method != "POST":
        return _expired(request)
    token = _token_of(request)
    plan = plans.lookup(token) if token else None
    if plan is None:
        return _expired(request)
    if plan.state != plan.STATE_PRELIMINARY:
        # Still writing: the busy message and nothing moves. A press (not
        # a help view) also clears an attempt stuck for over 5 minutes.
        if not helping:
            plans.clear_if_stale(plan)
        return _busy(request, lang)
    if not helping and not plans.record_visit(plan):
        return _expired(request)
    return _plan_page(request, lang, plan, token, help_note=helping)


@csrf_exempt
def open_plan(request, lang):
    """POST /planner/<lang>/open/: shows the plan and counts as a visit."""
    return _shown(request, lang, helping=False)


@csrf_exempt
def help_plan(request, lang):
    """POST /planner/<lang>/help/: shows what the farmer would see and
    changes nothing."""
    return _shown(request, lang, helping=True)


@csrf_exempt
def unmatched(request, *args, **kwargs):
    """Every other path under /planner/, any method: the same fixed page
    as an unknown link; with the switch off, the not-available page."""
    if not public_on():
        return _not_available(request)
    return _expired(request)
