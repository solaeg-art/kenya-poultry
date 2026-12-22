"""The one picture connector (TASK-050, ADR-022 (1) and (4), ADR-020 (3)).

It posts a request built by `picture_request` to OpenAI's images endpoint
with the standard library's HTTPS client and sorts the answer into success, a
short failure, a lasting refusal, a content refusal or a 200 that holds no
picture. On every copy but
production the answer comes from the stand-in (`picture_standin`): the choice
is `picture_provider.connector()`, and the endpoint is the constant below, so
no setting, environment variable, database value or URL can select another
service. In production nothing is sent unless the gate says "allowed".

There is no automatic retry and no redirect is followed. Logs hold only the
class, status and code of a failure: never a request, an answer or the key.
An alert that cannot be raised is logged with its error and never loses the
answer.
"""
import base64
import binascii
import http.client
import json
import logging
import re
import threading
from dataclasses import dataclass

from django.conf import settings

from apps.core import alerts
from apps.core.models import Alert
from apps.planner import picture_money, picture_provider, picture_request, picture_standin, picture_status

log = logging.getLogger(__name__)

HOST = "api.openai.com"
PATH = "/v1/images/generations"
ENDPOINT = f"https://{HOST}{PATH}"
CALL_LIMIT_SECONDS = 150.0

# The classes of an answer (ADR-022 (4)).
SUCCESS = "success"
SHORT = "short"
LASTING = "lasting"
CONTENT = "content_refusal"
NO_PICTURE = "no_picture"  # a 200 with no readable picture: not made, no alert
NOT_SENT = "not_sent"  # the gate does not allow sending

# How a content refusal and a quota or billing refusal are marked is from
# general knowledge of OpenAI's API, not verified; anything unmatched is
# lasting.
CONTENT_CODES = ("moderation_blocked", "content_policy_violation")
MONEY_WORDS = ("quota", "billing", "usage", "hard_limit", "spend")
SHORT_STATUSES = (500, 502, 503, 504)

ALERT_LASTING = "picture_lasting_refusal"
ALERT_MODEL = "picture_model_version_changed"
LASTING_REPEAT_HOURS = 6
NO_MODEL = "none"

_MODEL_LOCK = threading.Lock()
_sending = None  # the new model value whose alert is being raised now


@dataclass(frozen=True)
class Result:
    """One call's end. `model` and `usage` are exactly as the answer held
    them (None when it held none)."""

    outcome: str
    status: int | None = None
    code: str = ""
    picture: bytes | None = None
    model: object = None
    usage: object = None


def send(request):
    """Ask for one picture. Returns a Result; raises only for a request that
    holds other fields than the fixed ones."""
    if set(request) != set(picture_request.REQUEST_FIELDS):
        raise ValueError("a picture request holds only the fixed fields")
    body = json.dumps(request).encode("utf-8")
    if picture_provider.connector() == picture_provider.STAND_IN:
        answer = picture_standin.answer(body)
    else:
        if picture_status.gate() != picture_status.ALLOWED:
            log.warning("picture call: class=%s", NOT_SENT)
            return Result(NOT_SENT)
        answer = _post(body)
    result = classify(*answer)
    if result.outcome != SUCCESS:
        log.warning("picture call: class=%s status=%s code=%s",
                    result.outcome, result.status, result.code)
    if result.outcome == LASTING:
        _guarded(_alert_lasting, result, result)
    if result.status == 200:
        _guarded(_check_model, result.model, result)
    return result


def _guarded(alert, value, result):
    """Raise an alert; its failure never loses the answer."""
    try:
        alert(value)
    except Exception:  # noqa: BLE001 - a made picture and its result are returned whatever the alert does
        log.exception("picture call: class=%s status=%s code=%s alert not raised",
                      result.outcome, result.status, result.code)


def _connect():
    return http.client.HTTPSConnection(HOST, timeout=CALL_LIMIT_SECONDS)


def _post(body):
    """(status, retry-after, answer bytes) of one call, or (None, None, b"")
    when no whole answer came inside the call limit."""
    headers = {
        "Authorization": f"Bearer {settings.PLANNER_PICTURE_CREDENTIAL.strip()}",
        "Content-Type": "application/json",
    }
    held = []

    def call():
        connection = None
        try:
            connection = _connect()
            connection.request("POST", PATH, body=body, headers=headers)
            response = connection.getresponse()
            held.append((response.status, response.getheader("Retry-After"), response.read()))
        except Exception:  # noqa: BLE001 - any failure to get an answer is "no answer"; its text is never logged
            pass
        finally:
            if connection is not None:
                connection.close()

    thread = threading.Thread(target=call, daemon=True)
    thread.start()
    thread.join(CALL_LIMIT_SECONDS)
    return held[0] if held else (None, None, b"")


def _code(error):
    """The answer's error code (or type), kept only if it is a plain word."""
    for name in ("code", "type"):
        value = error.get(name)
        if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,60}", value):
            return value
    return ""


def classify(status, retry_after, payload):
    """The Result of one raw answer."""
    if status is None:
        return Result(SHORT)
    try:
        reply = json.loads(payload)
    except ValueError:
        reply = None
    if not isinstance(reply, dict):
        reply = {}
    error = reply.get("error") if isinstance(reply.get("error"), dict) else {}
    code = _code(error)
    picture = None
    if status == 200:
        try:
            picture = base64.b64decode(reply["data"][0]["b64_json"], validate=True) or None
        except (KeyError, IndexError, TypeError, binascii.Error, ValueError):
            picture = None
    words = f"{error.get('code')} {error.get('type')}".lower()
    if status == 200:
        outcome = SUCCESS if picture else NO_PICTURE
    elif status == 400 and code in CONTENT_CODES:
        outcome = CONTENT
    elif any(word in words for word in MONEY_WORDS):
        outcome = LASTING
    elif status in SHORT_STATUSES or (status == 429 and retry_after):
        outcome = SHORT
    else:
        outcome = LASTING
    return Result(outcome, status, code, picture, reply.get("model"), reply.get("usage"))


def _alert_lasting(result):
    """komy's alert, once per status and code, then at most once in 6 hours."""
    alerts.send(
        ALERT_LASTING,
        f"Pictures: lasting refusal by the picture company (status {result.status}, "
        f"code {result.code or 'none'}). Check the key, billing and usage limit.",
        dedupe_key=f"{result.status}:{result.code}", dedupe_hours=LASTING_REPEAT_HOURS)


def _shown(model):
    """A model value as an alert names it."""
    if model is None or model == "":
        return NO_MODEL
    return re.sub(r"[^A-Za-z0-9._:-]", "?", str(model))[:100]


def _check_model(model):
    """Alert once when the answer's `model` differs from the last recorded
    one: the newest model alert's new value, else the version SPIKE-012
    recorded in the money settings. Pictures go on.

    The comparison is made under the lock and the alert is sent outside it;
    a value being sent counts as recorded, so two call threads raise it once."""
    global _sending
    new = _shown(model)
    with _MODEL_LOCK:
        old = _sending
        if old is None:
            last = Alert.objects.filter(kind=ALERT_MODEL).order_by("-at").first()
            old = last.dedupe_key if last else _shown(picture_money.model_version())
        if new == old:
            return
        _sending = new
    try:
        # No `dedupe_hours`, on purpose: `dedupe_key` here only records the
        # value. With hours, a change back to an earlier value would be
        # dropped and the recorded value would stay behind.
        alerts.send(ALERT_MODEL, f"Picture model version changed: {old} to {new}.", dedupe_key=new)
    finally:
        with _MODEL_LOCK:
            if _sending == new:
                _sending = None
