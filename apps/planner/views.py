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

Step 1 (TASK-019): after a submit whose answers can all be used, the
farmer reads step 1 — the space check, the budget check, the rough money
figures and their lines, the warnings. Every number on it is a fit-engine
or money-count output or his own answer; the AI's slot-only text is
filled from those outputs (ADR-004, ADR-023) and the fixed texts are
added by the page. A second submit of the same token shows that plan, or
the busy message while the first attempt runs. Answers that are missing
or cannot be read (FR-009) get the heading line and one line each, no
plan and no request to the AI.
"""
import logging
import os
import re
import secrets
import struct
import time
import zlib
from decimal import Decimal
from fractions import Fraction

from django.conf import settings
from django.http import HttpResponse
from django.template import loader
from django.utils.safestring import mark_safe
from django.views.decorators.csrf import csrf_exempt

from apps.core import clock
from apps.planner import (
    address_limit, check, claude_alerts, claude_money, client, fields, findings, harm, house_view, launch_checks, limits, picture_request, picture_status, pictures, plans,
    remake, site_plan, step1, step2, step2_wording, tableerror, validate, wording,
)
from apps.planner import money_lines as lines
from apps.planner.fit_tables import TableSet
from apps.planner.models import Picture, ResultMark

SW = "sw"
EN = "en"
OTHER = {SW: EN, EN: SW}
FORM_TEMPLATE = "planner/form.html"
PAGE_TEMPLATE = "planner/page.html"
PLAN_TEMPLATE = "planner/plan.html"
STEP2_TEMPLATE = "planner/step2.html"
# TASK-052 (ADR-020 (5)): the Confirm request waits for its pictures until
# this long after the press (under 110 seconds, leaving time to lay out the
# page), reading their states this often.
PICTURE_WAIT_SECONDS = 104
PICTURE_READ_SECONDS = 2
PICTURE_CACHE = "private, max-age=604800"


def public_on():
    """The planner switch (ADR-014): off by default, on every copy. A
    copy turns it on with NAKURU_PLANNER_PUBLIC=on in its environment or
    PLANNER_PUBLIC=True in its settings; nothing needs a new value in the
    build, where the switch keeps its default, off (Q-103 A). On
    production it also stays off while a launch check fails (TASK-070)."""
    value = getattr(settings, "PLANNER_PUBLIC", None)
    if value is None:
        value = os.environ.get("NAKURU_PLANNER_PUBLIC", "")
    return str(value).strip().lower() in ("on", "true", "yes", "1") and not launch_checks.refusals()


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


def _choice_entries(field, lang):
    if field["name"] == fields.COUNTY:
        # The county options are the 47 names themselves.
        return [{"value": value, "label": value} for value in field["choices"]]
    return [{"value": value, "label": wording.text(_choice_key(field, value), lang)}
            for value in field["choices"]]


# The water list's and the power list's "none" choices have an entry each,
# so the Swahili form names what is absent (Q-179); the value stays "none".
_NONE_KEYS = {fields.WATER_SOURCE: "choice_none_water", fields.POWER: "choice_none_power"}


def _choice_key(field, value):
    if value == "none":
        return _NONE_KEYS[field["name"]]
    return "choice_" + value


def _select(name, label, field, lang):
    return {"kind": "choice", "name": name, "label": label,
            "choose": wording.text("choose_one", lang),
            "choices": _choice_entries(field, lang)}


def _form_context(lang, token):
    """The form's fields in the order the farmer fills them (FR-001): unit,
    length, width, budget, county, the three bird types each with its tick
    box, its typed number and its allowed range (and, for layers and
    kienyeji, its flock-start question), then water, power, warmth,
    ground and experience."""
    by_name = {field["name"]: field for field in fields.FIELDS}
    low, high = step1.bird_range(TableSet())
    range_text = wording.text("range_birds", lang).format(
        low=f"{low:,}", high=f"{high:,}")
    form_fields = [
        _select(fields.UNIT, wording.text("field_unit", lang), by_name[fields.UNIT], lang),
        {"kind": "number", "name": fields.LENGTH, "label": wording.text("field_length", lang)},
        {"kind": "number", "name": fields.WIDTH, "label": wording.text("field_width", lang)},
        {"kind": "number", "name": fields.BUDGET, "label": wording.text("field_budget", lang)},
        _select(fields.COUNTY, wording.text("field_county", lang), by_name[fields.COUNTY], lang),
        {"kind": "heading", "label": wording.text("field_types", lang)},
    ]
    for kind in fields.BIRD_TYPES:
        entry = {
            "kind": "bird", "name": kind, "flag": fields.type_flag(kind),
            "flag_label": wording.text("type_" + kind, lang),
            "label": wording.text("field_count_" + kind, lang),
            "range": range_text, "start": None,
        }
        if kind in fields.START_TYPES:
            entry["start"] = _select(
                fields.start_name(kind), wording.text("field_flock_start_" + kind, lang),
                by_name[fields.FLOCK_START], lang)
        form_fields.append(entry)
    for name in (fields.WATER_SOURCE, fields.POWER, fields.WARMTH, fields.GROUND,
                 fields.EXPERIENCE):
        form_fields.append(_select(name, wording.text("field_" + name, lang), by_name[name], lang))
    return {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": wording.text("form_heading", lang),
        "other_lang": OTHER[lang],
        "other_link_text": wording.text("link_to_" + OTHER[lang], lang),
        "coverage": wording.text("coverage_statement", lang),
        "warning": wording.text("warning", lang),
        "money_warning": wording.money_warning(lang, step1.oldest_month()),
        "notice": wording.notice(lang, plans.arrangement_value()),
        "form_fields": form_fields,
        "token": token,
        "submit_label": wording.text("submit", lang),
        "action": f"/planner/{lang}/submit/",
        # TASK-036: while the Claude pot is full the shared pause message
        # takes the place of the submit button (the same check as the submit's).
        # TASK-062: so it does during a harm pause, which is read first.
        "pause_message": (wording.text("message_pause", lang)
                          if harm.paused() or claude_money.fast_verdict() == claude_money.PAUSED else ""),
    }


def form_page(request, lang):
    """GET /planner/<lang>/: the form's fields, the coverage statement, the
    warning, the money warning and the notice block above the submit
    button, with a hidden fresh 256-bit token. Nothing is stored (design
    flow 1)."""
    if not public_on():
        return _not_available(request)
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
        name: (request.POST.get(name, "") or "").strip()
        for name in fields.posted_names() + [fields.BUDGET_BAND]
    }
    token = (request.POST.get(fields.TOKEN_FIELD, "") or "").strip()
    if not token:
        plans.count_invalid_input()
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.refusal_text("fr009_form_unreadable", lang), link_to_form=True,
        )
    started = time.monotonic()
    try:
        # The plain checks (ADR-016 (2)), then, before the token is claimed,
        # a slot taken or a request sent, the one computation of step 1.
        tables = TableSet()
        low, high = step1.bird_range(tables)
        answers, failing = validate.read(values, low, high)
        if not failing:
            outputs = step1.build(answers)
    except Exception:  # noqa: BLE001 - a gap in the shipped tables is not the farmer's input
        # A gap in the shipped tables (the build tests make one
        # un-shippable) is not the farmer's invalid input: one neutral
        # fixed answer, no plan row, no request to the AI, one table-error
        # count and one alert (ADR-017 (10)); not an invalid input.
        tableerror.record(tableerror.GAP)
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_not_planned", lang), link_to_form=True,
        )
    if failing:
        # FR-009: the heading line and one line for each answer that is
        # missing or cannot be used; one invalid-input count and nothing
        # else is stored; no plan and no request to the AI.
        plans.count_invalid_input()
        return _message_page(
            request, lang, wording.text("page_title", lang),
            step1.refusal_lines(failing, lang, low, high, answers["unreadable"]),
            link_to_form=True,
        )
    inputs = step1.allowed_inputs(values, answers)
    start = address_limit.Start(address_limit.client_address(request))
    try:
        plan = _make_plan(token, inputs, lang, outputs, started, start)
        if plan is DAY_FULL:
            return _message_page(
                request, lang, wording.text("page_title", lang),
                wording.text("message_day_limit", lang), link_to_form=True,
            )
        if plan is PAUSED:
            return _message_page(
                request, lang, wording.text("page_title", lang),
                wording.text("message_pause", lang), link_to_form=True,
            )
        if plan is not None and plan.state != plan.STATE_WRITING and _held(plan):
            page = _held_page(request, lang, token)
            start.shown()           # a held step 1 counts toward the address's 5
            return page
        if plan is not None and _removed(plan):
            return _remake_page(request, lang, token)
        if plan is not None and plans.resumed_step2(plan):
            plan = plans.show_held_step2(plan)
        if plan is not None and plan.state == plan.STATE_PRELIMINARY:
            page = _plan_page(request, lang, plan, token)
            start.shown()
            return page
        if plan is not None and plan.state == plan.STATE_STEP2:
            return _step2_page(request, lang, plan, token)
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_busy", lang), link_to_form=True,
        )
    finally:
        start.end()


# What _make_plan returns when the Claude month has no room for a new start:
# the submit shows the shared pause message (a plan, or None for busy, otherwise).
PAUSED = object()
# The same, when the day's overall limit of new plans, or the limit from one
# address, is reached: the submit shows the daily-limit message.
DAY_FULL = object()


def _make_plan(token, values, lang, outputs, started, start):
    """Flow 2b to 3: at most four calls at once across the whole site (a
    fifth is turned away at once, with no row and no request), the token
    claimed once, the AI asked once inside the budget, its text checked,
    and only a checked text becomes a plan. Every other end leaves no row
    and counts once as withheld (failed check) or not made (no answer,
    error, refusal). Returns the plan to show, PAUSED for the shared pause
    message, DAY_FULL for the daily-limit message, or None for the busy
    message. The slot is freed on every exit
    (ADR-006).

    TASK-036 (FR-008, ADR-007): before the AI is asked, the locked step
    holds the most this step 1 can cost and sets aside the most its step 2
    can cost; a start that does not fit makes no request and leaves no row
    and no entry. The request is settled on every exit, and a start that
    shows nothing gives back its set-aside at once.

    TASK-056 (FR-018, ADR-013): at most 60 new starts a day reach the AI. The
    day's count is read here first, before the pots and the four-call limit,
    and checked again and raised inside the locked step.

    TASK-057 (FR-018, DEC-015): at most 5 a day from one address, shown and
    running. `start` is read after the overall limit and the money check (a
    paused month says so to every address) and before the four-call limit, and taken only once a slot is held and the token is claimed, so a
    submit turned away or a repeated tap never counts.

    TASK-062 (ADR-013): a harm pause is read before all of these, and again
    inside the locked step; either way the submit gets the pause message and
    is counted as turned away by the harm pause."""
    if harm.paused():
        existing = plans.find(token)
        if existing is not None:
            return existing
        harm.count_turn_away()
        return PAUSED
    if limits.day_full():
        # A repeat of a token whose plan exists makes no request of its own.
        existing = plans.find(token)
        if existing is not None:
            return existing
        limits.count_daily_limit()
        return DAY_FULL
    verdict = claude_money.fast_verdict()
    if verdict != claude_money.OK:
        # A repeat of a token whose plan exists makes no request of its own.
        existing = plans.find(token)
        if existing is not None:
            return existing
        return PAUSED if verdict == claude_money.PAUSED else None
    if start.full():
        existing = plans.find(token)
        if existing is not None:
            return existing
        address_limit.count_turn_away()
        return DAY_FULL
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
    admission = None
    asked = False
    # What the request ends as, once known: (actual cost or None, keep the
    # set-aside). The one settle runs in `finally`, after the slot is freed,
    # and the admission is dropped only once settle has succeeded.
    outcome = None
    try:
        plan, created = plans.claim(token, values)
        if not created:
            # A repeated submit of the same token makes no request of its
            # own (TASK-005 AC6): the plan once preliminary, else busy.
            return plan
        claimed = plan
        if not start.take():
            # Others from this address took the last places since the read above.
            address_limit.count_turn_away()
            return DAY_FULL
        verdict, admission = claude_money.admit()
        if verdict == claude_money.HARM_PAUSED:
            harm.count_turn_away()
            return PAUSED
        if verdict == claude_money.DAY_FULL:
            limits.count_daily_limit()
            return DAY_FULL
        if verdict != claude_money.OK:
            return PAUSED if verdict == claude_money.PAUSED else None
        # TASK-048 (ADR-021 (4)): the picture gate is asked at every new step 1
        # and its answer travels with the admission; under a closed gate the
        # pot set nothing aside (TASK-049) and the plan is "no pictures".
        if admission.picture_gate in picture_status.NO_PICTURE_STATES:
            plans.mark_no_pictures(plan)
        plans.record_first_start(plan, admission.at, admission.set_aside)
        limits.count(limits.REQUESTED)
        if outputs.get("case_order_failed"):
            # cases out of order: step 1 shows the no-figure line; one count
            # and one alert, taken once with the claim so a repeat tap adds none
            tableerror.record(tableerror.ORDER)
        slots = step1.claude_outputs(outputs)
        try:
            asked = True
            reply = client.ask(values, lang, slots, started)
        except client.Failure as failure:
            limits.count(limits.NOT_MADE)
            outcome = (None, False)
            claude_alerts.refusal(failure.form)
            return None
        cost = getattr(reply, "usd", None)
        try:
            filled = check.check_reply(reply, values, slots, lang)
        except (check.Unparsed, check.Withheld):
            limits.count(limits.WITHHELD)
            outcome = (cost, False)
            return None
        # TASK-065: under a harm pause the result is unsettled here and the
        # resume may have to check the reply again; the settle below drops the
        # copy unless the result is held or stays unsettled
        kept = plans.kept_reply(reply, lang)
        stored = {**outputs, plans.HELD_REPLY: kept} if harm.paused() else outputs
        if plans.finish(plan, stored, check.result_text(filled)) is None:
            # The attempt was stopped or its plan deleted while this request
            # ran: the result is never stored or shown; only this request's
            # own hold is settled, and the set-aside (released with the row)
            # is not given anything back.
            claimed = None
            outcome = (cost, False)
            return None
        limits.record_time(time.monotonic() - started)
        claimed = None
        outcome = (cost, True)
        return plan
    finally:
        try:
            try:
                if claimed is not None:
                    plans.discard(claimed)
            finally:
                limits.release(slot)
        finally:
            if admission is not None:
                # No outcome yet means any other end: nothing is shown. The
                # most-cost when a request may have gone out; nothing when
                # none did.
                cost, keep = outcome or (None if asked else Decimal(0), False)
                try:
                    claude_money.settle(admission, cost, keep=keep)
                except Exception:
                    # Never release the hold unrecorded (TASK-038): it stays
                    # open so the pot keeps counting it, and the hourly
                    # tidy-up records it at its most-cost. The set-aside goes
                    # back unless a plan was made.
                    try:
                        claude_money.keep_hold_open(admission, keep=keep)
                    except Exception:  # noqa: BLE001 - the first error is the one to show
                        pass
                    if keep:
                        _copy_held(plan, admission.set_aside, kept)
                    raise
                if keep:
                    _copy_held(plan, admission.set_aside, kept)


def _copy_held(plan, set_aside_ref, kept):
    """The plan row's copy of a held result, after the settle's commit. A lost
    copy changes nothing the farmer sees: the ledger is the truth. A result
    neither held nor unsettled keeps no reply (TASK-065)."""
    try:
        if claude_money.step1_held(set_aside_ref):
            plans.record_held(plan, kept)
        elif (plans.HELD_REPLY in plan.outputs
                and ResultMark.PENDING not in claude_money.marks_of(set_aside_ref)):
            plans.drop_held_reply(plan)
    except Exception:  # noqa: BLE001 - the answer stands whatever this does
        logging.getLogger(__name__).exception("the held result could not be copied to the plan")


def _held(plan):
    """May this plan's result not be shown (TASK-063)? A plan still writing is
    not asked about an unsettled result: it has none to show yet."""
    if not claude_money.any_marks():
        return False
    return claude_money.result_held(plans.set_aside_of(plan),
                                    unsettled_too=plan.state != plan.STATE_WRITING)


def _held_page(request, lang, token):
    """The one page of a held plan (TASK-063): the held message and the
    private link; no part of any result."""
    return _message_page(
        request, lang, wording.text("page_title", lang),
        wording.text("message_held", lang), private=_private_link(request, lang, token))


def _removed(plan):
    """Did the resume remove this plan's step 1 (TASK-065)?"""
    return (plan.state == plan.STATE_PRELIMINARY
            and (plan.outputs or {}).get(plans.REMAKE_DUE) == "step1")


def _remake_page(request, lang, token):
    """A result the resume removed, shown when a visit brings no remade one
    (TASK-065, TASK-066), and a visit while a remake runs: the busy message and
    the private link; no part of any result."""
    return _message_page(
        request, lang, wording.text("page_title", lang),
        wording.text("message_busy", lang), private=_private_link(request, lang, token))


def _remake_confirm(request, lang, token):
    """A Confirm posted where a remake is due and none may start (a harm
    pause): counted as a visit; nothing is kept, checked, asked or started."""
    plan = plans.lookup(token)
    if plan is None or not plans.record_visit(plan):
        return _expired(request)
    return _remake_page(request, lang, token)


def _private_link(request, lang, token):
    """The farmer's private link (TASK-008): one clickable link to the link
    page (GET, records nothing) and the same address as text."""
    return {
        "link_line": wording.text("plan_link_line", lang),
        "private_path": f"/planner/{lang}/p/{token}/",
        "private_text": f"{request.get_host()}/planner/{lang}/p/{token}/",
    }


def _ai_line(plan, section, fallback_key, lang):
    """One section of the checked AI text, with any markup made harmless;
    a row stored without the AI's layout shows the fixed made-up line."""
    sections = check.stored_sections(plan.result)
    if sections is None:
        return plans.fill(wording.text(fallback_key, lang), plan.outputs, lang)
    return mark_safe(check.escape(sections[section]))


def _kes(amount):
    """Whole KES for the page: KES 12,300, or -KES 12,300 below zero."""
    return f"-KES {-amount:,}" if amount < 0 else f"KES {amount:,}"


def _typed_kes(text):
    """The farmer's own budget as KES with thousands commas."""
    whole, _, rest = text.partition(".")
    return f"{int(whole):,}" + (f".{rest}" if rest else "")


_UNIT_MARK = {"m": "m", "ft": "ft", "m2": "m\u00b2", "ft2": "ft\u00b2"}


def _land_more(outputs, lang):
    """The land's "about X more" sentence (ADR-024 (4)), or None when the
    land holds every bird asked."""
    more = outputs["land_more"]
    if more is None:
        return None
    asked = outputs["asked_total"]
    area_unit = _UNIT_MARK[more["area_unit"]]
    if more["kind"] == "area":
        return wording.text("space_more_area", lang).format(
            asked=asked, area=more["area"], area_unit=area_unit)
    return wording.text("space_more_" + more["side"], lang).format(
        asked=asked, amount=more["amount"], unit=_UNIT_MARK[more["unit"]],
        area=more["area"], area_unit=area_unit)


def _money_more_text(outputs, lang):
    """Money "about X more" as one range (ADR-017 (14)): the same words as
    the count's English line, in the page's language."""
    more = outputs["money_more"]
    if more["up_to"]:
        return wording.text("money_more_up_to", lang).format(high=f"{more['high']:,}")
    return wording.text("money_more_range", lang).format(
        low=f"{more['low']:,}", high=f"{more['high']:,}")


def _land_x(outputs, lang):
    """The land part of the top line's X (FR-019): the area in the farmer's
    unit, or the side needed when a side is the limit (the same numbers as
    the space check's own line)."""
    more = outputs["land_more"]
    area_unit = _UNIT_MARK[more["area_unit"]]
    if more["kind"] == "area":
        return wording.text("top_land_area", lang).format(area=more["area"], area_unit=area_unit)
    return wording.text("top_land_" + more["side"], lang).format(
        amount=more["amount"], unit=_UNIT_MARK[more["unit"]], area=more["area"], area_unit=area_unit)


def _top_lines(lang, outputs):
    """Case 3 (FR-019, ADR-023 (1)): the "not enough" top line first, then
    the costs' fixed line when the money is short. X comes from the
    space check and the budget check (the fixed tables), never from the
    AI. Other cases have none."""
    if outputs["case"] != 3:
        return []
    land = outputs["land_more"] is not None
    money = (not outputs["money_no_figure"] and outputs["money_enough"] is False
             and outputs["money_more"] is not None)
    if not land and not money:
        return []
    # the line says which is short; its entries take the slots the wording list
    # already has: the land part fills `area` and the money part fills `more`
    if land and money:
        top = wording.text("top_line_both", lang).format(
            area=_land_x(outputs, lang), more=_money_more_text(outputs, lang))
    elif land:
        top = wording.text("top_line_land", lang).format(more=_land_x(outputs, lang))
    else:
        top = wording.text("top_line_money", lang).format(more=_money_more_text(outputs, lang))
    out = [top]
    # the drawing's own fixed line belongs with the drawing (SLICE-010; owner
    # ruling 2026-12-12), so step 1 carries only the money line
    if money:
        out.append(wording.text("fixed_line_money", lang))
    return out


def _dated(month, lang, today):
    """The month a figure was last checked and the old-range flag (FR-020):
    flagged when more than 6 whole months before the current month (Kenya
    time). A plan stored without a month shows neither."""
    if not month:
        return None, None
    flag = wording.text("old_range_flag", lang) if step1.is_old(month, today) else None
    return wording.text("checked_in", lang).format(month=wording.month_text(month, lang)), flag


def _no_figure_lang(text, lang):
    """The count's own English lines stay English on a Swahili page (their
    Swahili waits for the wording release); its no-figure line is one
    wording entry in both languages. Returns the text and the language mark."""
    if text == lines.NO_FIGURE:
        return wording.text("no_figure", lang), lang
    return text, EN


def _step1_sections(lang, outputs):
    """The step 1 blocks laid out in the fixed order of ADR-023 (1): the
    space check, the budget check, the money rows with the lines beside
    their cases, the payback line, the restock lines. The money count's
    own lines and labels are the count's English wording (TASK-018);
    `lang="en"` marks them on a Swahili page until komy releases their
    Swahili."""
    t = lambda key, **slots: wording.text(key, lang).format(**slots)  # noqa: E731
    today = clock.today_eat()
    asked, birds = outputs["asked_total"], outputs["birds_total"]
    space = []
    if outputs["land_more"] is None:
        space.append(t("space_fits", asked=asked))
    else:
        space.append(t("space_short", asked=asked))
        space.append(_land_more(outputs, lang))
    type_lines = []
    if outputs["case"] == 3:
        space.append(t("plan_all", asked=asked))
    elif outputs["case"] == 2:
        space.append(t("plan_cut", birds=birds, asked=asked))
        type_lines = [
            t("space_type_line", name=wording.text("type_" + kind, lang),
              birds=outputs["birds"][kind], asked=outputs["asked"][kind])
            for kind in fields.BIRD_TYPES if kind in outputs["asked"]
        ]
    if outputs["money_no_figure"]:
        budget = {"text": wording.text("no_figure", lang), "english": False}
    elif outputs["money_enough"]:
        budget = {"text": t("budget_fits", budget=_typed_kes(outputs["budget"])),
                  "english": False}
    else:
        more = outputs["money_more"]
        # "about KES A to B more" is a range and carries its month and flag;
        # "up to about KES N more" is the one exempt form (FR-003)
        checked, old = (None, None) if more["up_to"] else _dated(more.get("month"), lang, today)
        budget = {"text": t("budget_short", budget=_typed_kes(outputs["budget"]),
                            asked=asked, more=_money_more_text(outputs, lang)),
                  "english": False, "checked": checked, "old": old}
    rows = []
    for row in outputs["rows"]:
        if row["key"] == "profit_type":
            label = t("row_profit_type", name=wording.text("type_" + row["type"], lang))
        else:
            label = wording.text("row_" + row["key"], lang)
        checked, old = _dated(row.get("month"), lang, today)
        entry = {"label": label, "cases": [], "no_figure": row["values"] is None,
                 "english_label": row.get("label"), "no_figure_text": wording.text("no_figure", lang),
                 "checked": checked, "old": old}
        if row["values"] is not None:
            for case in ("bad", "typical", "good"):
                entry["cases"].append({
                    "name": wording.text("case_" + case, lang),
                    "value": _kes(row["values"][case]),
                    "line": (row.get("lines") or {}).get(case),
                })
        rows.append(entry)
    payback = dict(outputs["payback"])
    payback["text"], payback["lang"] = _no_figure_lang(payback["text"], lang)
    restocks = []
    for item in outputs["restocks"]:
        text, mark = _no_figure_lang(item["text"], lang)
        checked, old = (None, None) if item["text"] == lines.NO_FIGURE else _dated(
            item.get("month_checked"), lang, today)
        restocks.append({**item, "text": text, "lang": mark, "checked": checked, "old": old})
    return {
        "top_lines": _top_lines(lang, outputs),
        "space": space, "type_lines": type_lines, "budget": budget, "rows": rows,
        "payback": payback,
        "restocks": restocks,
        "borrowed": outputs["borrowed"],
        "county_note": wording.text("county_note", lang),
    }


def _keep_context(lang, plan, token):
    """The "What we keep" section and the "Delete my plan now" button
    (TASK-030, ADR-009), the same on every plan page after "Open my plan",
    step 1 and step 2, and on the help view. The due date is the East Africa
    calendar day of the last visit as stored, plus 30 days (a plan that was
    just opened is read after its visit moved). The 31-day line, the
    Anthropic sentence of the recorded arrangement and the privacy contact
    are the form notice's own entries, not copies. Page context only: it is
    no part of any step's outputs."""
    due = plan.last_visit.astimezone(clock.EAT).date() + plans.KEEP_FOR
    date_text = f"{due.day} {wording.text('month_' + str(due.month), lang)} {due.year}"
    anthropic = wording.ANTHROPIC_SENTENCE_KEY[plans.arrangement_value()]
    return {
        "keep_heading": wording.text("keep.heading", lang),
        "keep_lines": [
            wording.text("keep.answers", lang),
            wording.text("keep.due", lang).replace("[date]", date_text),
            wording.text("notice_no_copy", lang),
            wording.text(anthropic, lang),
            picture_status.notice_line(lang),
            wording.text("notice_privacy_contact", lang),
        ],
        "delete_lead": wording.text("keep.delete_lead", lang),
        "delete_label": wording.text("keep.delete_button", lang),
        "delete_action": f"/planner/{lang}/delete/",
        "token": token,
    }


def _notice_context(lang, plan):
    """The "figure since corrected" notice (TASK-064, FR-014, design flow 13),
    on every showing of a step 1 or step 2 that used a version a finding named.
    Page context only; a noticed step 1 shows no Confirm button. A step 2 made
    under corrected figures says so (TASK-066)."""
    context = {}
    if plan.state == plan.STATE_STEP2 and (plan.outputs or {}).get(plans.CORRECTED):
        context["made_corrected_notice"] = wording.text("made_corrected_notice", lang)
    if findings.noticed(plan.tables_used):
        context["corrected_notice"] = wording.text("figure_corrected_notice", lang)
    return context


def _noticed_page(request, lang, token):
    """A Confirm posted on a noticed step 1 (TASK-064): the plan with its
    notice, counted as a visit. Nothing is kept, checked, asked or started."""
    plan = plans.lookup(token)
    if plan is None or not plans.record_visit(plan):
        return _expired(request)
    plan = plans.lookup(token)          # read again: the page shows the moved visit
    if plan is None:
        return _expired(request)
    return _plan_page(request, lang, plan, token)


def _plan_page(request, lang, plan, token, help_note=False):
    """Step 1: the space check, the budget check, the rough money figures,
    Claude's two explaining sections (slot-only, checked), the fixed notes
    and the Confirm button (TASK-027); no drawing and no picture (later
    slices).
    The warning, the money warning, the estimate line and the structure
    note are page-fixed texts (ADR-004, ADR-023), shown always."""
    outputs = plan.outputs
    context = {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": wording.text("plan_title", lang),
        "other_lang": OTHER[lang],
        "other_link_text": wording.text("link_to_" + OTHER[lang], lang),
        "warning": wording.text("warning", lang),
        "money_warning": wording.money_warning(lang, outputs["oldest_month"]),
        "estimate_line": wording.text("estimate_line", lang),
        "structure_note": wording.text("structure_note", lang),
        "space_heading": wording.text("step1_space_heading", lang),
        "budget_heading": wording.text("step1_budget_heading", lang),
        "money_heading": wording.text("step1_money_heading", lang),
        "payback_heading": wording.text("step1_payback_heading", lang),
        "restock_heading": wording.text("step1_restock_heading", lang),
        "notes_heading": wording.text("step1_notes_heading", lang),
        "space_line": _ai_line(plan, "space", "standin_space", lang),
        "money_line": _ai_line(plan, "money", "standin_money", lang),
        **_private_link(request, lang, token),
        # TASK-027: the Confirm button (a POST with the token in the body to
        # the fixed per-language address); page context only, never part of
        # step 1's outputs
        "confirm_action": f"/planner/{lang}/confirm/",
        "confirm_note": wording.text("step2.confirm_note", lang),
        "confirm_label": wording.text("step2.confirm_button", lang),
        "token": token,
    }
    context.update(_step1_sections(lang, outputs))
    context.update(_keep_context(lang, plan, token))
    context.update(_notice_context(lang, plan))
    if help_note:
        context["help_note"] = wording.text("help_note", lang)
    return _respond(request, loader.render_to_string(PLAN_TEMPLATE, context))


def _message_page(request, lang, title, body, link_to_form=False, private=None):
    """One fixed visitor answer, always 200 (ADR-005). `body` is one text
    or, for a refusal, the list of its lines."""
    html = loader.render_to_string(PAGE_TEMPLATE, {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": title,
        "paragraphs": [body] if isinstance(body, str) else body,
        "link_href": f"/planner/{lang}/" if link_to_form else "",
        "link_text": wording.text("start_again", lang) if link_to_form else "",
        **(private or {}),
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


def _show_remade(request, lang, token):
    """The page of a result just remade; None when the plan is gone."""
    plan = plans.lookup(token)
    if plan is None:
        return _expired(request)
    if plan.state == plan.STATE_STEP2:
        plans.count_step2(plan)          # counted already: raises nothing
        return _step2_page(request, lang, plan, token)
    return _plan_page(request, lang, plan, token)


def _remake_first(request, lang, plan, token, started):
    """A counted visit starts what the plan's remake needs before anything else
    (TASK-066, ADR-012 (3c)). Returns (the page, or None to go on as the plan
    stands; whether a due remake brought nothing new)."""
    if plans.take_remade(plan):
        return _show_remade(request, lang, token), False
    plan = plans.lookup(token)
    if plan is None:
        return _expired(request), False
    plans.clear_remakes_of(plan)
    step = plans.remake_due(plan)
    if step is None:
        return None, False
    outcome = remake.run(plan, step, lang, started, _settle_step2,
                         lambda made: _wait_for_remade_pictures(made, started))
    if outcome == remake.DONE:
        return _show_remade(request, lang, token), False
    if outcome == remake.PAUSE:
        return _message_page(
            request, lang, wording.text("page_title", lang),
            wording.text("message_pause", lang), private=_private_link(request, lang, token)), False
    if outcome == remake.BUSY:
        return _remake_page(request, lang, token), False
    return None, True


def _wait_for_remade_pictures(plan, started):
    try:
        pictures.release_if_complete(plan.pk)
    except Exception:  # noqa: BLE001 - step 2 stands; the hourly job releases the rest
        logging.getLogger(__name__).exception("the picture rest could not be released")
    if _awaits_pictures(plan.pk):
        _wait_for_pictures(plan.pk, started)


def _kept_step2_waits(plan):
    """A Confirm kept during a harm pause, not withdrawn, on a step 1 that needs
    no remake and carries no notice: after the resume this counted visit makes
    its step 2 (TASK-065)."""
    outputs = plan.outputs or {}
    if plans.REMAKE_DUE in outputs or plans.WITHDRAWN in outputs or harm.paused():
        return False
    if plans.REMADE in outputs and "confirm" not in outputs:
        return False        # TASK-066: only a press on the remade result confirms
    return (claude_money.any_marks()
            and claude_money.kept_confirm_waits(plans.set_aside_of(plan))
            and not findings.noticed(plan.tables_used))


def _shown(request, lang, helping):
    """The plan behind a POSTed token, for "Open my plan" (moves the last
    visit) or "Open for help" (writes nothing at all): step 1 until the
    farmer has confirmed, step 2 after. After a resume (TASK-065) a kept held
    step 2 shows as written, and a counted visit makes the step 2 of a Confirm
    kept during the pause. Before that, a counted visit remakes what is due
    (TASK-066); a removed step 1 it could not remake shows the busy message."""
    started = time.monotonic()
    if not public_on():
        return _not_available(request)
    if request.method != "POST":
        return _expired(request)
    token = _token_of(request)
    plan = plans.lookup(token) if token else None
    if plan is None:
        return _expired(request)
    if plan.state != plan.STATE_WRITING and _held(plan):
        if not helping:                 # "Open my plan" is a visit; help changes nothing
            plans.clear_if_stale(plan)
            plans.record_visit(plan)
        return _held_page(request, lang, token)
    if plan.state not in (plan.STATE_PRELIMINARY, plan.STATE_STEP2):
        # Still writing, or a Confirm attempt running: the busy message and
        # nothing moves. A press (not a help view) also clears an attempt
        # stuck for over 5 minutes.
        if not helping:
            plans.clear_if_stale(plan)
        return _busy(request, lang)
    if not helping:
        if not plans.record_visit(plan):
            return _expired(request)
        opened = plan                   # the object as at base: the count takes this one
        plan = plans.lookup(token)      # read again: the page shows the moved visit
        if plan is None:
            return _expired(request)
    unmade = False
    if helping:
        plan = plans.as_remade(plan)
    else:
        answer, unmade = _remake_first(request, lang, plan, token, started)
        if answer is not None:
            return answer
        plan = plans.lookup(token)
        if plan is None:
            return _expired(request)
    if _removed(plan):
        return _remake_page(request, lang, token)
    if plans.resumed_step2(plan):
        plan = plans.as_step2(plan) if helping else plans.show_held_step2(plan)
        if plan is None:
            return _expired(request)
    if not helping and plan.state == plan.STATE_PRELIMINARY and _kept_step2_waits(plan):
        return _make_step2(request, lang, plan, token, started)
    if plan.state == plan.STATE_STEP2:
        if not helping:
            plans.count_step2(opened)  # a count a crash left unraised is raised once
            if not unmade:             # no picture is asked again from a wrong figure
                pictures.want_at_visit(plan, lang)
        return _step2_page(request, lang, plan, token, help_note=helping)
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


# ------------------------------------------------------ step 2 (TASK-027)

def _money_short(outputs):
    """Case 3 with the money short (the condition of the money part of the
    top line): the farmer asked for more than his budget covers."""
    return (outputs["case"] == 3 and not outputs["money_no_figure"]
            and outputs["money_enough"] is False and outputs["money_more"] is not None)


def _step2_top(lang, outputs, today):
    """Step 2's top block (FR-019, FR-020, ADR-023 (1)): the "not enough"
    top line first, and its money range carrying "Last checked in [month]"
    and, when more than 6 whole months old, the old-range flag, beside it.
    The month is the oldest among the values that range uses. The costs'
    fixed line is not in this block: it opens the money section."""
    top = _top_lines(lang, outputs)[:1]
    checked = old = None
    if top and _money_short(outputs):
        checked, old = _dated(outputs["money_more"].get("month"), lang, today)
    return top, checked, old


def _money_row(label, figure, lang, today, lines_by_case=None):
    """One three-case money item: the figure with its month and the
    old-range flag, or the no-figure line (never a number)."""
    checked, old = _dated(figure.get("month"), lang, today)
    entry = {"label": label, "cases": [], "no_figure": figure["values"] is None,
             "no_figure_text": wording.text("no_figure", lang),
             "checked": checked, "old": old}
    if figure["values"] is not None:
        for case in step1.CASES:
            entry["cases"].append({"name": wording.text("case_" + case, lang),
                                   "value": _kes(figure["values"][case]),
                                   "line": (lines_by_case or {}).get(case)})
    return entry


def _step2_sections(lang, s2):
    """The step 2 blocks in the fixed order of ADR-023 (1): the space check,
    the budget check, the money section (the setup and running items, income
    and profit, the first-year figure, the payback line, the restock lines),
    the materials list with its label, the notes. The first four reuse step
    1's own layout, so every step 1 line, month and flag is the same; the
    items are laid out from the stored step 2 outputs. The count's own lines
    and labels stay English on a Swahili page (`lang="en"`), as on step 1."""
    today = clock.today_eat()
    base = s2["base"]
    t = lambda key, **slots: wording.text(key, lang).format(**slots)  # noqa: E731
    name_of = lambda kind: wording.text("type_" + kind, lang)  # noqa: E731
    one = _step1_sections(lang, base)
    top, top_checked, top_old = _step2_top(lang, base, today)
    # step 1's rows by identity (the outputs' own keys), never by position
    by_key = {(src["key"], src.get("type")): row for src, row in zip(base["rows"], one["rows"])}
    rows = {"setup": by_key[("setup", None)], "running": by_key[("running", None)],
            "profit_total": by_key[("profit_total", None)],
            "first_year": by_key[("first_year", None)],
            "profit": [row for (key, _), row in by_key.items() if key == "profit_type"]
                      + [by_key[("profit_total", None)]]}

    setup = [_money_row(wording.text("step2.item_" + item["key"], lang), item, lang, today)
             for item in s2["setup"]]
    setup.append(rows["setup"])
    first_birds = _money_row(wording.text("step2.item_first_birds", lang), s2["first_birds"],
                             lang, today)

    mix = len(s2["kinds"]) > 1
    running = []
    for group in s2["running"]:
        kind = group["type"]
        entry = {"title": name_of(kind),
                 "rows": [_money_row(wording.text("step2.item_" + item["key"], lang), item,
                                     lang, today) for item in group["items"]],
                 "bags": []}
        for bag in s2["feed_bags"]:
            if bag["type"] == kind:
                checked, old = _dated(bag["month"], lang, today)
                entry["bags"].append({"text": f"{bag['label']} ({bag['phase']})",
                                      "checked": checked, "old": old})
        if mix:
            entry["rows"].append(_money_row(
                t("step2.item_total_running", name=name_of(kind)), group["total"], lang, today))
        running.append(entry)
    shared = None
    if s2["running_shared"] is not None:
        shared = _money_row(wording.text("step2.item_shared", lang), s2["running_shared"],
                            lang, today)

    income = []
    if mix:
        income = [_money_row(t("step2.income_type", name=name_of(item["type"])), item, lang, today)
                  for item in s2["income"]]
    income.append(_money_row(wording.text("step2.income_total", lang), s2["income_total"],
                             lang, today))

    mats = []
    for group in s2["materials"]:
        mats.append({"title": name_of(group["type"]), "items": [
            {"label": wording.text("step2.mat_" + item["key"], lang),
             "quantity": item["quantity"], "no_figure": item["quantity"] is None,
             "no_figure_text": wording.text("no_figure", lang)}
            for item in group["items"]]})

    return {
        "top_lines": top, "top_checked": top_checked, "top_old": top_old,
        "space": one["space"], "type_lines": one["type_lines"], "budget": one["budget"],
        "money_fixed_line": wording.text("fixed_line_money", lang) if _money_short(base) else None,
        "setup": setup, "first_birds": first_birds,
        "first_birds_note": wording.text("step2.first_birds_note", lang),
        "running": running, "running_shared": shared, "running_total": rows["running"],
        "income": income, "profit": rows["profit"],
        "first_year": rows["first_year"],
        "payback": one["payback"], "restocks": one["restocks"], "borrowed": one["borrowed"],
        "materials": mats, "county_note": one["county_note"],
    }


def _comparison_blocks(lang, comp, today):
    """The comparison of renting, leasing and building (TASK-028), laid out
    from the stored ways: for each way the setup, the rent or lease, the
    running cost and the profit per month, each a three-case row with its
    month and flag, or the no-figure line. A loss or setup-loss line sits
    beside the case it belongs to. The count's own lines stay English on a
    Swahili page, as everywhere on step 2."""
    st = lambda key: step2_wording.text(key, lang)  # noqa: E731
    blocks = []
    for way in comp["ways"]:
        key = way["key"]
        rows = [_money_row(st("comparison.row_setup_rent" if key == "rent"
                              else "comparison.row_setup"), way["setup"], lang, today)]
        if way["item"] is not None:
            rows.append(_money_row(st(f"comparison.row_item_{key}"), way["item"], lang, today))
        rows.append(_money_row(st("comparison.row_running" + ("" if key == "build" else f"_{key}")),
                               way["running"], lang, today))
        rows.append(_money_row(
            st(f"comparison.profit_{key}" + ("_mix" if comp["mix"] else "")).format(
                start=comp["start_month"]), way["profit"], lang, today, way["lines"]))
        blocks.append({"title": st(f"comparison.way_{key}"), "rows": rows})
    return blocks


def _roadmap_blocks(lang, roadmap):
    """The roadmap per bird type (TASK-028): each step's number is the
    planner's own, its text the wording entry filled with the table values
    the step carries; a step whose value has no source ends with the
    no-figure line and shows no number."""
    st = lambda key: step2_wording.text(key, lang)  # noqa: E731
    groups = []
    for group in roadmap["types"]:
        steps = []
        for step in group["steps"]:
            text = st("roadmap." + step["key"]).format(**step["values"])
            if step["needs_power"]:
                text += " " + st("roadmap.needs_power")
            if step["no_figure"]:
                text += " " + wording.text("no_figure", lang)
            steps.append({"number": step["number"], "text": text})
        groups.append({"type": group["type"], "title": wording.text("type_" + group["type"], lang),
                       "steps": steps})
    return groups


def _drawing_block(lang, s2, top_lines=()):
    """The drawing block (TASK-029, ADR-011 (4)): the build-from line, the
    site plan to scale, one 3D-style view per bird type's house design, the
    warning, the structure note and the county note (the existing fixed
    texts), and, on a land-short case 3 plan, the drawing line. Drawn only
    from the stored design (shape 3 on): a plan stored under an older shape
    has no layout positions and shows no block and no error. The view draws
    the type's longest house (a type's houses share one design, and their
    lengths differ by a step at most); the site plan carries every house at
    its true size. `top_lines` are step 2's top lines (the "not enough" line on a case 3
    plan): the printed drawing page carries its own copy, because a printed page does not
    repeat the top box in every browser."""
    design, base = s2.get("design"), s2["base"]
    if s2.get("shape", 1) < 3 or not design or "houses" not in design:
        return None
    unit = base["unit"]
    try:
        site = mark_safe(site_plan.render(design, unit, base["land_length"], base["land_width"], lang))
    except ValueError:
        return None      # stored positions that cannot be drawn: no drawing block, the rest of step 2 is shown
    views = []
    for kind in s2["kinds"]:
        laid = design["types"][kind]
        house = max(laid["houses"], key=lambda h: Fraction(h["length_m"]))
        title = wording.text("drawing.house_design", lang).replace(
            "[type]", wording.text("type_" + kind, lang))
        try:
            svg = mark_safe(house_view.render(laid["house_parts"], house["length_m"],
                                              house["width_m"], lang, unit, uid=kind))
        except ValueError:
            # a stored value the view cannot draw: no view for this design, the no-figure line in its place
            svg = None
        views.append({"title": title, "svg": svg, "no_figure": wording.text("no_figure", lang)})
    land_short = base["case"] == 3 and base["land_more"] is not None
    return {
        "heading": wording.text("drawing.heading", lang),
        "top_lines": list(top_lines),
        "build_from": wording.text("drawing.build_from", lang),
        "land_short": wording.text("drawing.land_short", lang) if land_short else None,
        "site": site,
        "views": views,
        "warning": wording.text("warning", lang),
        "structure_note": wording.text("structure_note", lang),
        "county_note": wording.text("county_note", lang),
    }


def _picture_block(lang, plan_id):
    """The step 2 page's pictures (TASK-052, ADR-020 (5)): picture 1 when
    made (above the drawing); below the drawing the other made pictures, the
    fixed line in place of each failed one, and the "being made" notice while
    any is wanted or running. A plan with no picture rows ("no pictures", a
    late confirmer) has the fixed line once."""
    width, height = picture_request.SIZE.split("x")
    rows = pictures.rows_of(plan_id)
    top, below, being_made, made = None, [], False, 0
    for number, state, picture_id, attempt in rows:
        if state == Picture.MADE:
            made += 1
            entry = {"src": f"/planner/pic/{pictures.key_for(picture_id, attempt)}/"}
            if number == 1:
                top = entry
            else:
                below.append(entry)
        elif state == Picture.FAILED:
            below.append({"src": None})
        else:
            being_made = True
    return {
        "top": top,
        "below": below if rows else [{"src": None}],
        "being_made": being_made,
        "all_made": made == len(pictures.NUMBERS),
        "width": width,
        "height": height,
        "band": wording.text("picture.band_not_your_size", lang) if top else "",
        "illustration": wording.text("picture.illustration_only", lang),
        "could_not": wording.text("picture.could_not_make", lang),
        "notice": wording.text("picture.being_made", lang),
        "button": wording.text("picture.show_button", lang),
        "action": f"/planner/{lang}/show/",
    }


def _step2_page(request, lang, plan, token, help_note=False, block=None):
    """Step 2: the full mini business plan of a confirmed plan. Every money
    figure is laid out by the planner from step 2's stored outputs; Claude's
    one section (what the money means) is the checked, slot-only text."""
    s2 = plan.outputs
    base = s2["base"]
    # a plan stored under TASK-027's layout (shape 1) has only the money
    # meaning: it shows its money parts and that text, with no comparison or
    # roadmap block and no error (remaking is SLICE-014)
    grown = s2.get("shape", 1) >= 2 and "comparison" in s2
    layout = check.step2_layout(s2["kinds"]) if grown else ("money_meaning",)
    sections = check.stored_sections(plan.result, layout)

    def explain(name, standin):
        """Claude's checked section, or the made-up stand-in line when the row holds none."""
        if sections is not None:
            return mark_safe(check.escape(sections[name]))
        return plans.fill(standin, base, lang)

    meaning = explain("money_meaning", wording.text("step2.standin_money_meaning", lang))
    context = {
        "lang": lang,
        "page_title": wording.text("page_title", lang),
        "heading": wording.text("step2.title", lang),
        "other_lang": OTHER[lang],
        "other_link_text": wording.text("link_to_" + OTHER[lang], lang),
        "warning": wording.text("warning", lang),
        "money_warning": wording.money_warning(lang, base["oldest_month"]),
        "estimate_line": wording.text("estimate_line", lang),
        "structure_note": wording.text("structure_note", lang),
        "space_heading": wording.text("step1_space_heading", lang),
        "budget_heading": wording.text("step1_budget_heading", lang),
        "setup_heading": wording.text("step2.setup_heading", lang),
        "running_heading": wording.text("step2.running_heading", lang),
        "feed_bag_heading": wording.text("step2.feed_bag_heading", lang),
        "income_heading": wording.text("step2.income_heading", lang),
        "payback_heading": wording.text("step1_payback_heading", lang),
        "restock_heading": wording.text("step1_restock_heading", lang),
        "meaning_heading": wording.text("step2.meaning_heading", lang),
        "meaning_line": meaning,
        "materials_heading": wording.text("step2.materials_heading", lang),
        "materials_label": wording.text("step2.materials_label", lang),
        "notes_heading": wording.text("step1_notes_heading", lang),
        **_private_link(request, lang, token),
    }
    context.update(_step2_sections(lang, s2))
    context.update(_keep_context(lang, plan, token))
    if grown:
        today = clock.today_eat()
        context.update({
            "comparison_heading": step2_wording.text("comparison.heading", lang),
            "comparison_note": step2_wording.text("comparison.note", lang),
            "comparison_meaning": explain(
                "comparison", step2_wording.text("comparison.standin", lang)),
            "comparison_ways": _comparison_blocks(lang, s2["comparison"], today),
            "roadmap_heading": step2_wording.text("roadmap.heading", lang),
            "roadmap_types": _roadmap_blocks(lang, s2["roadmap"]),
        })
        for group in context["roadmap_types"]:
            group["meaning"] = explain("roadmap_" + group["type"],
                                       step2_wording.text("roadmap.standin", lang))
    context["drawing"] = _drawing_block(lang, s2, context["top_lines"])
    context["pictures"] = block if block is not None else _picture_block(lang, plan.pk)
    context.update(_notice_context(lang, plan))
    if help_note:
        context["help_note"] = wording.text("help_note", lang)
    return _respond(request, loader.render_to_string(STEP2_TEMPLATE, context))


def _awaits_pictures(plan_id):
    """Is there a picture to wait for and a loop to make it?"""
    try:
        return pictures.loop_alive() and pictures.waiting(plan_id)
    except Exception:  # noqa: BLE001 - step 2 is never withheld for its pictures
        logging.getLogger(__name__).exception("the pictures could not be read")
        return False


def _wait_for_pictures(plan_id, started):
    """Re-read the picture states until all are made or failed, the loop
    stops beating, or the time after the press is used up. No transaction or
    row lock is held."""
    deadline = started + PICTURE_WAIT_SECONDS
    while _awaits_pictures(plan_id):
        left = deadline - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(PICTURE_READ_SECONDS, left))


def _settle_step2(admission, cost, shown):
    try:
        claude_money.settle_step2(admission, cost, shown=shown)
    except Exception:
        # Never release the draw unrecorded: the hold stays open so
        # the pot keeps counting it, the set-aside is restored.
        try:
            claude_money.keep_draw_open(admission)
        except Exception:  # noqa: BLE001 - the first error is the one to show
            pass
        raise


def _confirm_paused(request, lang, plan, token):
    """Confirm on a step 1 plan during a harm pause (TASK-063, ADR-012 (3)): the
    press counts when pressed. It keeps the plan's set-asides, or makes the
    late check if they were released; no request, no slot, nothing starts."""
    try:
        verdict = plans.confirm_in_pause(plan)
    except Exception:  # noqa: BLE001 - the money step or the plan write failed
        return _failed(request, lang)
    if verdict is None:                 # gone, or another press holds it
        return _expired(request) if plans.lookup(token) is None else _busy(request, lang)
    if verdict == claude_money.HELD:
        return _held_page(request, lang, token)
    if verdict == claude_money.NOTICED:
        return _noticed_page(request, lang, token)
    if verdict == claude_money.REMAKE_DUE:
        return _remake_confirm(request, lang, token)
    if verdict in (claude_money.OK, claude_money.LATE):
        key = "message_pause_confirm" if verdict == claude_money.OK else "message_late"
        return _message_page(
            request, lang, wording.text("page_title", lang), wording.text(key, lang))
    return _busy(request, lang)


def _make_step2(request, lang, plan, token, started):
    """Flow 4: Confirm on a step 1 plan. At most four calls at once across
    the whole site (a fifth is turned away at once, with nothing started),
    the plan row taken by one conditional update, the step 2 outputs built
    by the one computation path, the stand-in asked once inside the budget,
    its text checked, and only a checked text becomes step 2. Every other
    end puts the plan back to step 1 with nothing of step 2 kept, counts
    once as withheld (failed check) or not made (no answer, error,
    refusal), and shows the busy message; a later press may succeed. The
    slot is freed on every exit (ADR-006)."""
    slot = limits.try_acquire()
    if slot is None:
        limits.count(limits.TURNED_AWAY)
        return _busy(request, lang)
    attempt = None
    admission = None
    asked = False
    # What the attempt ends as, once known: (actual cost or None, step 2
    # shown). The one settle runs last, after the slot is freed (TASK-037).
    outcome = None
    try:
        try:
            outputs = step2.build(plan.inputs)
        except Exception:  # noqa: BLE001 - a gap in the shipped tables is not the farmer's input
            tableerror.record(tableerror.GAP)
            return _message_page(
                request, lang, wording.text("page_title", lang),
                wording.text("message_not_planned", lang), link_to_form=True,
            )
        try:
            # pictures left by an earlier attempt: this press is a counted visit
            had_pictures = bool(pictures.rows_of(plan.pk))
            attempt, verdict, admission = plans.begin_confirm_money(plan, lang)
        except Exception:  # noqa: BLE001 - the money step or the plan write failed: nothing is kept
            return _failed(request, lang)
        if attempt is None:
            if verdict == claude_money.HARM_PAUSED:
                return _confirm_paused(request, lang, plan, token)
            if verdict == claude_money.NOTICED:
                # a finding was recorded since the fast check
                return _noticed_page(request, lang, token)
            if verdict == claude_money.REMAKE_DUE:
                return _remake_confirm(request, lang, token)
            if verdict == claude_money.LATE:
                # no room for step 2 at this press: nothing written, the plan
                # stays step 1 with its link; a later press is a new check
                return _message_page(
                    request, lang, wording.text("page_title", lang),
                    wording.text("message_late", lang),
                )
            # another press holds the plan, or it is gone, or the money step
            # cannot run (no rate, settings changed): this one starts nothing
            return _busy(request, lang)
        if had_pictures:
            pictures.want_at_visit(plan, lang)
        limits.count(limits.REQUESTED)
        slots = step1.claude_outputs(outputs["base"])
        layout = check.step2_layout(outputs["kinds"])
        try:
            asked = True
            reply = client.ask(plan.inputs, lang, slots, started, layout="step2",
                               kinds=outputs["kinds"])
        except client.Failure as failure:
            limits.count(limits.NOT_MADE)
            outcome = (None, False)
            claude_alerts.refusal(failure.form)
            return _busy(request, lang)
        cost = getattr(reply, "usd", None)
        try:
            filled = check.check_reply(reply, plan.inputs, slots, lang, layout)
        except (check.Unparsed, check.Withheld):
            limits.count(limits.WITHHELD)
            outcome = (cost, False)
            return _busy(request, lang)
        result = check.result_text(filled, layout)
        outcome = (cost, False)
        if claude_money.settle_held_step2(admission, cost):
            # TASK-063: a harm pause is in force: the result is paid for, held
            # and not shown; the ledger committed first
            held_ref, admission = admission.set_aside, None
            if not plans.hold_step2(plan, attempt, outputs, result, plans.kept_reply(reply, lang)):
                claude_money.drop_held_step2(held_ref)
                return _busy(request, lang)
            attempt = None
            return _held_page(request, lang, token)
        if not plans.finish_step2(plan, attempt, outputs, result):
            return _busy(request, lang)
        attempt = None
        outcome = (cost, True)
        shown = plans.lookup(token)
        if shown is None or shown.state != shown.STATE_STEP2:
            return _busy(request, lang)
        if _awaits_pictures(shown.pk):
            # the text is settled before the wait, so nothing in the wait or
            # the layout can lose it; the request keeps its slot
            pending, admission = admission, None
            _settle_step2(pending, cost, True)
            _wait_for_pictures(shown.pk, started)
            shown = plans.lookup(token)
            if shown is None:
                return _expired(request)
        block = _picture_block(lang, shown.pk)
        response = _step2_page(request, lang, shown, token, block=block)
        try:
            pictures.count_first_showing(shown.pk, block["all_made"], time.monotonic() - started)
        except Exception:  # noqa: BLE001 - a count never withholds the page
            logging.getLogger(__name__).exception("the picture measure could not be counted")
        return response
    finally:
        try:
            try:
                if attempt is not None:
                    plans.abandon_confirm(plan, attempt)
            finally:
                limits.release(slot)
        finally:
            if admission is not None:
                cost, done = outcome or (None if asked else Decimal(0), False)
                _settle_step2(admission, cost, done)


@csrf_exempt
def confirm_plan(request, lang):
    """POST /planner/<lang>/confirm/ with the token in the body (ADR-005):
    always answers 200. With the switch off, the "not available" page; a
    wrong, old or deleted token, the "expired" page. A step 1 plan becomes
    step 2 (Confirm counts as a visit); a plan already step 2 shows step 2
    and counts nothing more; a running attempt gets the busy message."""
    if not public_on():
        return _not_available(request)
    if request.method != "POST":
        return _expired(request)
    started = time.monotonic()
    token = _token_of(request)
    plan = plans.lookup(token) if token else None
    if plan is None:
        return _expired(request)
    if plan.state != plan.STATE_WRITING and _held(plan):
        # a held plan has no Confirm button: a posted one records nothing
        return _held_page(request, lang, token)
    unmade = False
    if plans.remake_wanted(plan):
        # TASK-066: the press starts the remake; it is not a confirmation
        if not plans.record_visit(plan):
            return _expired(request)
        answer, unmade = _remake_first(request, lang, plan, token, started)
        if answer is not None:
            return answer
        plan = plans.lookup(token)
        if plan is None:
            return _expired(request)
    if plan.state == plan.STATE_PRELIMINARY and plans.REMAKE_DUE in plan.outputs:
        return _remake_confirm(request, lang, token)
    if unmade and plan.state == plan.STATE_PRELIMINARY and not plans.resumed_step2(plan):
        return _noticed_page(request, lang, token)     # the press that found a remake due confirms nothing
    if plans.resumed_step2(plan):
        plan = plans.show_held_step2(plan)
        if plan is None:
            return _expired(request)
    if plan.state == plan.STATE_STEP2:
        if not plans.record_visit(plan):
            return _expired(request)
        counted = plan                  # the object as at base: the count takes this one
        plan = plans.lookup(token)      # read again: the page shows the moved visit
        if plan is None:
            return _expired(request)
        plans.count_step2(counted)
        if not unmade:
            pictures.want_at_visit(plan, lang)
        return _step2_page(request, lang, plan, token)
    if plan.state != plan.STATE_PRELIMINARY:
        # writing, or a Confirm attempt running: busy, and a press clears
        # an attempt stuck for over 5 minutes (the next press starts again)
        plans.clear_if_stale(plan)
        return _busy(request, lang)
    if findings.noticed(plan.tables_used):   # no slot, no money step, no request
        return _noticed_page(request, lang, token)
    if harm.paused():       # before a slot is asked for: not the busy message
        return _confirm_paused(request, lang, plan, token)
    return _make_step2(request, lang, plan, token, started)


# ------------------------------------------------------ pictures (TASK-052)

_KEY = re.compile(r"[0-9a-f]{32}")


def _grey_png(width=3, height=2):
    """The fixed placeholder: a plain grey PNG with no words."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = (b"\x00" + b"\xd0" * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


PLACEHOLDER = _grey_png()


class _PictureResponse(_PlannerResponse):
    """A picture keeps its own caching header: the platform's "no-store" on
    every page (apps/core/middleware.py) is dropped for it, as the cookie
    headers are."""

    def __setitem__(self, header, value):
        if header.lower() in ("cache-control", "pragma") and self.has_header("Cache-Control"):
            return
        super().__setitem__(header, value)


def _image(request, content, kind, cache):
    request.session = _FrozenSession(request.session)
    response = _PictureResponse(content, content_type=f"image/{kind}")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = cache
    return response


@csrf_exempt
def picture(request, key):
    """GET /planner/pic/<picture-key>/ (ADR-005): the stored picture, or the
    fixed placeholder for any other text, always 200. It sets no cookie, moves
    no visit, starts no request and takes no call slot. Nothing here logs the
    key."""
    if not public_on():
        return _not_available(request)
    try:
        key = key.removesuffix("/")
        found = pictures.stored(key) if _KEY.fullmatch(key) else None
        if found is not None:
            return _image(request, found[1], found[0], PICTURE_CACHE)
    except Exception:  # noqa: BLE001 - a failure here answers the placeholder, 200
        logging.getLogger("django.request").error(
            "Error on a planner address", exc_info=True, extra={"request": request})
    # not kept: a failure must not hide a picture for days
    return _image(request, PLACEHOLDER, "png", "private, no-store")


# ------------------------------------------------------ delete now (TASK-030)

DELETE_TEMPLATE = "planner/delete.html"


def _failed(request, lang):
    """Something went wrong inside a delete address: the busy page (200),
    never a claim that the plan is deleted or expired. The error is logged
    on Django's request logger with the request, so the planner's own log
    filter keeps only the error's class and where it happened (no address,
    no token, no answer, no error text) and the admin email holds no more."""
    logging.getLogger("django.request").error(
        "Error on a planner address", exc_info=True, extra={"request": request})
    return _busy(request, lang)


def _delete_plan_of(request, lang):
    """The plan behind the POSTed token, or the page that answers instead:
    returns (plan, None) or (None, response)."""
    token = _token_of(request)
    plan = plans.lookup(token) if token else None
    if plan is None:
        return None, _expired(request)
    if plan.state not in (plan.STATE_PRELIMINARY, plan.STATE_CONFIRMING, plan.STATE_STEP2):
        return None, _busy(request, lang)      # a first attempt still running: nothing to delete yet
    return plan, None


@csrf_exempt
def delete_ask(request, lang):
    """POST /planner/<lang>/delete/ with the token in the body: the
    confirmation page. It writes nothing and moves no visit."""
    if not public_on():
        return _not_available(request)
    if request.method != "POST":
        return _expired(request)
    try:
        plan, answer = _delete_plan_of(request, lang)
        if answer is not None:
            return answer
        token = _token_of(request)
        html = loader.render_to_string(DELETE_TEMPLATE, {
            "lang": lang,
            "page_title": wording.text("page_title", lang),
            "heading": wording.text("keep.confirm_heading", lang),
            "text": wording.text("keep.confirm_text", lang),
            "anthropic": wording.text(
                wording.ANTHROPIC_SENTENCE_KEY[plans.arrangement_value()], lang),
            "token": token,
            "yes_action": f"/planner/{lang}/delete/confirm/",
            "yes_label": wording.text("keep.confirm_yes", lang),
            "no_action": f"/planner/{lang}/open/",
            "no_label": wording.text("keep.confirm_no", lang),
        })
        return _respond(request, html)
    except Exception:  # noqa: BLE001 - AC4: a failure here answers the busy page, 200
        return _failed(request, lang)


@csrf_exempt
def delete_confirmed(request, lang):
    """POST /planner/<lang>/delete/confirm/ with the token in the body: the
    plan row is deleted at once and the expired page answers. The delete
    counts nothing and logs nothing about the farmer."""
    if not public_on():
        return _not_available(request)
    if request.method != "POST":
        return _expired(request)
    try:
        plan, answer = _delete_plan_of(request, lang)
        if answer is not None:
            return answer
        plans.delete_now(plan)
        return _expired(request)
    except Exception:  # noqa: BLE001 - AC4: a failure here answers the busy page, 200
        return _failed(request, lang)


@csrf_exempt
def unmatched(request, *args, **kwargs):
    """Every other path under /planner/, any method: the same fixed page
    as an unknown link; with the switch off, the not-available page."""
    if not public_on():
        return _not_available(request)
    return _expired(request)
