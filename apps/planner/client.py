"""The one planner client (ADR-004, ADR-006, ADR-008, DEC-011).

It sends the AI only the allowed answers, the language and the
rule outputs, and reads back one reply text. On every copy, whatever the
environment, the answer comes from the stand-in (apps.planner.standin):
the choice is the constant LIVE below, which is False in this slice and
is not read from any setting or environment variable, so a key set by
mistake on a test copy still never reaches a network. No settings module
holds or defaults a key.

The real path exists behind the same call, for the release that turns it
on: Anthropic's Messages API only, library retries off, no Files, Batch
or Safeguards feature, no Covered Model, no user identifier and no
metadata. In this slice it is never configured with a key and never
reached.

Every call is held to the budget counted from the submit (ADR-006): the
call runs in its own thread and the client stops waiting at the
deadline. Every refusal, error, silence or overrun ends as a Failure and
is never retried. A Failure that came from an HTTP error answer also
carries its form (TASK-058, FR-012): status, type, code and whether
`retry-after` was present; never the message text.
"""
import hashlib
import json
import re
import threading
import time
from typing import NamedTuple

from django.conf import settings

from apps.planner import fields, standin

# The one switch between the stand-in and the real path. False on every
# copy of this slice; only a later release's reviewed change turns it on.
LIVE = False

SERVICE = "anthropic-messages"
BUDGET_SECONDS = 90.0

# The real path's client options: no library retries (ADR-006).
REAL_CLIENT_OPTIONS = {"max_retries": 0}
# The only fields the real Messages request carries (no metadata, no user
# identifier, no tools, no Files, Batch or Safeguards feature).
REAL_REQUEST_KEYS = ("model", "max_tokens", "system", "messages")
# The reply cap per step: the written limits of the approved design
# (Capacity): 2,500 word-pieces for step 1 and 5,000 for step 2. The
# most-costs in claude_money are sized at exactly these limits.
STEP1_REPLY_CAP = 2500
STEP2_REPLY_CAP = 5000
REPLY_CAPS = {"step1": STEP1_REPLY_CAP, "step2": STEP2_REPLY_CAP}

# The one instruction text the real path sends (ADR-023 (2), ADR-006): no
# number outside a slot and no ordinal in any sense, in English and in
# Swahili. A test reads this constant and the evidence quotes it.
AI_INSTRUCTIONS = (
    "Write the space and the money sections in the fixed layout, in the "
    "language the request names (English or Swahili). "
    "Write no number outside a named slot: no figure, no number word and no "
    "amount word, in English or in Swahili. "
    "Write no ordinal in any sense: not first, second, third and so on, not "
    "first aid, at first or first of all, not kwanza, pili, wa tano or ya "
    "sita. Use only the slots you are given. "
    "Everyday words that hide a number count as numbers: the planner "
    "checks every sentence, and one slip anywhere withholds the whole "
    "reply and nothing is shown to the farmer. So write none of these, "
    "not even inside a common expression: once, twice, thrice, double or "
    "half; the word one in any use, such as one another, one by one, for "
    "one thing, one day or in one place; think twice or double-check; "
    "and, in Swahili, moja in moja kwa moja, kila moja or moja moja, and "
    "mara mbili. The same holds for ordinals inside idioms: not first "
    "aid, second hand, second opinion, third party or the eleventh hour, "
    "and not kwanza meaning to begin with. Say it another way: each "
    "other, separately, directly, carefully, when or as soon as, and, to "
    "put things in order, then, next, after that, later, or in Swahili "
    "kisha, halafu, baadaye. Write no year and no step number either. "
    "The reply is exactly these sections, in this order: a line [space]"
    " and its text, then a line [money] and its text. Write each marker"
    " alone on its own line, in square brackets, in lower case with the"
    " underscore, exactly as shown here: no bold, no heading mark, no "
    "code fence, no colon, and no translation of the name, also when "
    "the reply is in Swahili. Write nothing before the first marker: no"
    " greeting and no opening sentence. Write some text under each "
    "marker. Do not repeat, add or leave out a section. Write a number "
    "only as a slot in braces, exactly one of {land_length}, "
    "{land_width}, {asked}, {birds} or {budget}. In the request, "
    "{asked} stands for asked_total and {birds} stands for birds_total;"
    " {land_length}, {land_width} and {budget} stand for the request "
    "values of the same name. Use no other slot name, no format part, "
    "no empty braces and no numbered braces."
)

# TASK-027 and TASK-028: the instruction text of the step 2 request (the real
# path stays unreachable on every copy of this slice). A new constant:
# AI_INSTRUCTIONS above stays word for word. The same two rules, as T-047 set
# them: no number outside a slot, no ordinal in any sense; and, for the
# comparison and the roadmap, the rules of ADR-004 (4) in plain words.
STEP2_INSTRUCTIONS = (
    "Write the section on what the money means, the section on renting, "
    "leasing and building, and one roadmap section for each bird type, in "
    "the fixed layout, in the language the request names (English or "
    "Swahili). "
    "Write no number outside a named slot: no figure, no number word and no "
    "amount word, in English or in Swahili. "
    "Write no money figure at all; the planner lays out every money figure "
    "and every step of the roadmap. "
    "Write no ordinal in any sense: not first, second, third and so on, not "
    "first aid, at first or first of all, not kwanza, pili, wa tano or ya "
    "sita. "
    "For the health of the birds, only say to ask a registered vet or "
    "para-professional. Name no medicine, no vaccine product, no dose, no "
    "schedule and no illness. "
    "Name no way of keeping young birds warm, no part of a building and no "
    "distance between buildings. "
    "Promise no profit, and do not say the budget covers new chicks. "
    "Use only the slots you are given. "
    "Everyday words that hide a number count as numbers: the planner "
    "checks every sentence, and one slip anywhere withholds the whole "
    "reply and nothing is shown to the farmer. So write none of these, "
    "not even inside a common expression: once, twice, thrice, double or "
    "half; the word one in any use, such as one another, one by one, for "
    "one thing, one day or in one place; think twice or double-check; "
    "and, in Swahili, moja in moja kwa moja, kila moja or moja moja, and "
    "mara mbili. The same holds for ordinals inside idioms: not first "
    "aid, second hand, second opinion, third party or the eleventh hour, "
    "and not kwanza meaning to begin with. Say it another way: each "
    "other, separately, directly, carefully, when or as soon as, and, to "
    "put things in order, then, next, after that, later, or in Swahili "
    "kisha, halafu, baadaye. Write no year and no step number either. "
    "The reply is exactly these sections, in this order: a line "
    "[money_meaning] and its text, then a line [comparison] and its "
    "text, then one roadmap section for each bird type the request's "
    "inputs choose, in this order: a line [roadmap_layers], then a line"
    " [roadmap_broilers], then a line [roadmap_kienyeji], each with its"
    " text. Write a roadmap section only for the bird types the "
    "request's inputs choose. Write each marker alone on its own line, "
    "in square brackets, in lower case with the underscore, exactly as "
    "shown here: no bold, no heading mark, no code fence, no colon, and"
    " no translation of the name, also when the reply is in Swahili. "
    "Write nothing before the first marker: no greeting and no opening "
    "sentence. Write some text under each marker. Do not repeat, add or"
    " leave out a section. Write a number only as a slot in braces, "
    "exactly one of {land_length}, {land_width}, {asked}, {birds} or "
    "{budget}. In the request, {asked} stands for asked_total and "
    "{birds} stands for birds_total; {land_length}, {land_width} and "
    "{budget} stand for the request values of the same name. Use no "
    "other slot name, no format part, no empty braces and no numbered "
    "braces."
)
INSTRUCTIONS = {"step1": AI_INSTRUCTIONS, "step2": STEP2_INSTRUCTIONS}

NO_ANSWER = "no_answer"
ERROR = "error"
REFUSAL = "refusal"


# An error type or code is a short identifier; anything else an answer puts
# there is replaced, so free text can never reach an alert.
_IDENTIFIER = re.compile(r"[A-Za-z0-9_.-]{1,40}")
UNREADABLE = "unreadable"


class Form(NamedTuple):
    """One HTTP error answer, by the four things it is classed by. `digest`
    stands for the raw type and code, which `type` and `code` may not show."""

    status: int
    type: str | None
    code: str | None
    retry_after: bool
    digest: str | None = None


def raw_digest(type_, code):
    """A fixed-length stand-in for a raw type and code of any JSON kind: equal
    values give equal digests, and no text of either can be read in it."""
    return hashlib.sha256(json.dumps([type_, code], sort_keys=True).encode()).hexdigest()


def _body_code(body):
    """`error.details.error_code` as the answer holds it, of any JSON kind
    (the library's `error_code` drops all but text)."""
    for key in ("error", "details", "error_code"):
        if not isinstance(body, dict):
            return None
        body = body.get(key)
    return body


def _identifier(value):
    if value is None:
        return None
    if isinstance(value, str) and _IDENTIFIER.fullmatch(value):
        return value
    return UNREADABLE


def _form(status, type_, code, retry_after):
    return Form(int(status), _identifier(type_), _identifier(code), bool(retry_after),
                raw_digest(type_, code))


class Failure(Exception):
    """No usable answer: kind is NO_ANSWER (silence or the budget), ERROR
    or REFUSAL. All three end in the busy message and count as not made.
    `form` is the Form of an HTTP error answer, or None when there was none."""

    def __init__(self, kind, form=None):
        super().__init__(kind)
        self.kind = kind
        self.form = form


def budget_seconds():
    """The 90-second budget; a test copy may shorten it by the setting
    PLANNER_BUDGET_SECONDS."""
    value = getattr(settings, "PLANNER_BUDGET_SECONDS", None)
    return BUDGET_SECONDS if value is None else float(value)


def ai_key():
    """The Claude key the real path uses; empty when missing. The production
    check reads it here too (TASK-070)."""
    return str(getattr(settings, "PLANNER_AI_CREDENTIAL", None) or "").strip()


def ai_model():
    """The Claude model the real path asks for; empty when missing. The
    production check reads it here too (TASK-070)."""
    return str(getattr(settings, "PLANNER_MODEL", None) or "").strip()


def build_request(inputs, lang, rules):
    """The request: only the allowed inputs (the form's own fields, those
    of the bird types chosen), the language and the rule outputs. Nothing
    else (no token, address, account, session, user identifier or
    metadata) can enter it."""
    return {
        "lang": lang,
        "inputs": {name: inputs[name] for name in allowed_names(inputs)},
        "rules": dict(rules),
    }


def allowed_names(inputs):
    """The form's own field names present in these inputs: the land, the
    budget, the county, each chosen bird type with its number and, for
    layers and kienyeji, its flock start, and the other choices."""
    names = [fields.UNIT, fields.LENGTH, fields.WIDTH, fields.BUDGET, fields.COUNTY]
    for kind in fields.BIRD_TYPES:
        if fields.type_flag(kind) in inputs:
            names += [fields.type_flag(kind), kind]
    names += [fields.WATER_SOURCE, fields.POWER]
    names += [fields.start_name(kind) for kind in fields.START_TYPES
              if fields.start_name(kind) in inputs]
    names += [fields.WARMTH, fields.GROUND, fields.EXPERIENCE]
    return [name for name in names if name in inputs]


def _real_messages_kwargs(request, layout="step1"):
    """The real path's Messages request for one built request."""
    model = ai_model()
    if not model:
        raise Failure(ERROR)
    return {
        "model": model,
        "max_tokens": REPLY_CAPS[layout],
        "system": INSTRUCTIONS[layout],
        "messages": [{"role": "user", "content": repr(request)}],
    }


def _real_answer(request, timeout, layout="step1"):
    """The real Messages call. No key is configured on any copy of this
    slice, so this ends as an error before any connection is made."""
    api_key = ai_key()
    if not api_key:
        raise Failure(ERROR)
    import anthropic

    client = anthropic.Anthropic(api_key=api_key, timeout=timeout, **REAL_CLIENT_OPTIONS)
    try:
        message = client.messages.create(**_real_messages_kwargs(request, layout))
    except anthropic.APIStatusError as error:
        raise Failure(ERROR, _form(error.status_code, error.type, _body_code(error.body),
                                   "retry-after" in error.response.headers)) from None
    return "".join(block.text for block in message.content if block.type == "text")


def _answer(request, timeout, layout="step1", kinds=None):
    if LIVE:
        return _real_answer(request, timeout, layout)
    return standin.record(request["inputs"], request["lang"], request["rules"], layout, kinds)


def ask(inputs, lang, rules, started, layout="step1", kinds=None):
    """Ask the AI once and return its reply text; `started` is the
    submit's time.monotonic() start (the Confirm press's, for step 2). `kinds`
    is the plan's bird types for step 2's layout (the one source, the plan).
    Raises Failure for every way of not
    getting a reply: a refusal, an error, silence, the budget."""
    request = build_request(inputs, lang, rules)
    remaining = budget_seconds() - (time.monotonic() - started)
    if remaining <= 0:
        raise Failure(NO_ANSWER)
    box = {}

    def run():
        try:
            box["reply"] = _answer(request, remaining, layout, kinds)
        except standin.Refused:
            box["failure"] = REFUSAL
        except Failure as failure:
            box["failure"], box["form"] = failure.kind, failure.form
        except standin.Answered as answered:
            box["failure"] = ERROR
            box["form"] = _form(answered.status, answered.type, answered.code, answered.retry_after)
        except Exception:  # noqa: BLE001 - every error ends the same way
            box["failure"] = ERROR

    thread = threading.Thread(target=run, daemon=True, name="planner-ai-call")
    thread.start()
    thread.join(remaining)
    if thread.is_alive():
        raise Failure(NO_ANSWER)
    if "failure" in box:
        raise Failure(box["failure"], box.get("form"))
    reply = box.get("reply")
    if not isinstance(reply, str) or not reply.strip():
        raise Failure(NO_ANSWER)
    return reply
