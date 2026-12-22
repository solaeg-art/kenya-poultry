"""TASK-050 (I-002 SLICE-012): the picture connector and stand-in.

AC4 against a local fake endpoint inside the test process: what is posted, `model` and
`usage` passed back, the model-change alert, the answer classes, the lasting-refusal
alert and the logs (VER-216); AC5 the stand-in, no key, and the one service (VER-205).
Made-up answers, records and key; nothing leaves the process.
"""
import base64
import http.client
import json
import logging
import re
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from apps.core import clock
from apps.core.models import Alert
from apps.planner import picture_client as pc
from apps.planner import picture_provider, picture_standin, picture_status
from apps.planner import picture_request as pr

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

MADE_UP_KEY = "made-up-not-a-real-key"
ALLOWED_RECORD = {
    "company": "Made-Up Picture Co",
    "risk_017_acceptance": {"reference": "MADE-UP-ACCEPTANCE", "date": "2026-12-11"},
    "lawyer_view": {"reference": "MADE-UP-VIEW", "date": "2026-12-20"},
    "rule_months": 1,
    "keeping_terms": {"reference": "", "date": ""},
    "terms_accepted": {"reference": "", "date": ""},
    "exception_check": {"reference": "", "date": "", "finding": ""},
    "keeping_line_key": "",
    "launch_time": "",
    "first_sending_time": "",
}
PICTURE = b"\xff\xd8\xff made-up picture bytes"
USAGE = {"input_tokens": 7, "output_tokens": 11, "input_tokens_details": {"image_tokens": 0}}
VERSION = "gpt-image-2.6-flare"


def good(model=VERSION, usage=USAGE):
    reply = {"data": [{"b64_json": base64.b64encode(PICTURE).decode()}]}
    if model is not None:
        reply["model"] = model
    if usage is not None:
        reply["usage"] = usage
    return 200, {}, reply


def refused(status, code=None, kind=None, headers=None):
    return status, headers or {}, {"error": {"code": code, "type": kind, "message": "made-up message text"}}


class Fake:
    """The local endpoint: scripted answers, every post recorded."""

    def __init__(self):
        self.posts = []
        self.answer = good()
        self.delay = 0
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                fake.posts.append((self.path, dict(self.headers), body))
                if fake.answer is None:  # no answer: the connection is dropped
                    self.close_connection = True
                    return
                time.sleep(fake.delay)
                status, headers, reply = fake.answer
                data = json.dumps(reply).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def fake(settings, monkeypatch):
    """The real connector, its connection replaced by one to the local fake."""
    endpoint = Fake()
    settings.ENVIRONMENT = "production"
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: json.loads(json.dumps(ALLOWED_RECORD)))
    monkeypatch.setattr(pc, "_connect", lambda: http.client.HTTPConnection(
        "127.0.0.1", endpoint.server.server_port, timeout=10))
    yield endpoint
    endpoint.close()


def request():
    return pr.build({"layers": 300}, "Nakuru", "en")[0]


def model_alerts():
    return [a.message for a in Alert.objects.filter(kind=pc.ALERT_MODEL).order_by("at")]


def lasting_alerts():
    return Alert.objects.filter(kind=pc.ALERT_LASTING).count()


# ------------------------------------------------------------------- AC4


def test_ac4_what_is_posted(fake, settings):
    result = pc.send(request())
    assert (result.outcome, result.status, result.picture) == (pc.SUCCESS, 200, PICTURE)
    path, headers, body = fake.posts[0]
    assert path == "/v1/images/generations"
    assert headers["Content-Type"] == "application/json"
    assert headers["Authorization"] == f"Bearer {MADE_UP_KEY}"
    posted = json.loads(body)
    assert posted == {"model": VERSION, "prompt": request()["prompt"], "n": 1, "size": "1536x1024",
                      "quality": "medium", "complexity": "medium", "output_format": "jpeg",
                      "output_compression": 40}
    settings.PLANNER_PICTURE_COMPLEXITY = "made-up-other"
    settings.PLANNER_PICTURE_MODEL = "made-up-alias"
    pc.send(request())
    posted = json.loads(fake.posts[1][2])
    assert (posted["complexity"], posted["model"]) == ("made-up-other", "made-up-alias")


@pytest.mark.parametrize("model, usage", [
    (VERSION, USAGE), ("made-up-model-9", {"anything": [1, {"x": None}]}), (None, None)])
def test_ac4_model_and_usage_come_back_as_received(fake, model, usage):
    fake.answer = good(model, usage)
    result = pc.send(request())
    assert (result.model, result.usage) == (model, usage)


def test_ac4_the_model_change_alert(fake):
    pc.send(request())
    assert model_alerts() == []
    fake.answer = good("made-up-2027")
    clock.advance(minutes=1)
    assert pc.send(request()).picture == PICTURE  # pictures go on
    assert model_alerts() == [f"Picture model version changed: {VERSION} to made-up-2027."]
    clock.advance(hours=7)
    assert pc.send(request()).outcome == pc.SUCCESS
    assert len(model_alerts()) == 1
    fake.answer = good(None)
    clock.advance(minutes=1)
    pc.send(request())
    assert model_alerts()[-1] == "Picture model version changed: made-up-2027 to none."
    clock.advance(minutes=1)
    pc.send(request())
    assert len(model_alerts()) == 2


def test_ac4_a_first_answer_with_no_model_alerts(fake):
    fake.answer = good(None)
    pc.send(request())
    assert model_alerts() == [f"Picture model version changed: {VERSION} to none."]


LASTING = [
    refused(401, "invalid_api_key"), refused(403), refused(429, "rate_limit_exceeded"),
    refused(429, "insufficient_quota", headers={"Retry-After": "5"}),
    refused(429, "billing_hard_limit_reached", headers={"Retry-After": "5"}),
    refused(429, "usage_limit_reached", headers={"Retry-After": "5"}),
    refused(400, "billing_not_active"), refused(400, "made_up_code"), refused(404), refused(418),
    refused(302, headers={"Location": "http://example.invalid/"}),
]
NO_PICTURE = [
    (200, {}, {"data": [], "model": VERSION, "usage": USAGE}),
    (200, {}, {"data": [{"b64_json": "not base64!"}], "model": VERSION, "usage": USAGE}),
    (200, {}, {"data": [{"b64_json": ""}], "model": VERSION, "usage": USAGE}),
]
SHORT = [refused(429, "rate_limit_exceeded", headers={"Retry-After": "2"}), refused(500), refused(502),
         refused(503), refused(504), None]
CONTENT = [refused(400, "moderation_blocked"), refused(400, "content_policy_violation"),
           # a money word elsewhere in the error does not change a content refusal
           refused(400, "moderation_blocked", "usage_policy_error"),
           refused(400, "content_policy_violation", "billing_quota_spend")]


@pytest.mark.parametrize("answer", LASTING)
def test_ac4_lasting_answers_alert_once(fake, answer):
    fake.answer = answer
    assert pc.send(request()).outcome == pc.LASTING
    assert pc.send(request()).outcome == pc.LASTING
    assert lasting_alerts() == 1
    assert len(fake.posts) == 2  # no retry, no redirect followed
    clock.advance(hours=7)
    pc.send(request())
    assert lasting_alerts() == 2


@pytest.mark.parametrize("answer", SHORT)
def test_ac4_short_answers(fake, answer):
    fake.answer = answer
    result = pc.send(request())
    assert (result.outcome, result.picture) == (pc.SHORT, None)
    assert len(fake.posts) == 1
    assert lasting_alerts() == 0 and model_alerts() == []


def test_ac4_an_answer_after_the_call_limit_is_short(fake, monkeypatch):
    monkeypatch.setattr(pc, "CALL_LIMIT_SECONDS", 0.2)
    fake.delay = 1
    result = pc.send(request())
    assert (result.outcome, result.status) == (pc.SHORT, None)


@pytest.mark.parametrize("answer", CONTENT)
def test_ac4_a_content_refusal_is_its_own_reason(fake, answer):
    fake.answer = answer
    assert pc.send(request()).outcome == pc.CONTENT
    assert lasting_alerts() == 0 and model_alerts() == []


def test_ac4_logs_and_alerts_hold_only_class_status_and_code(fake, caplog):
    caplog.set_level(logging.DEBUG)
    for answer in (refused(401, "invalid_api_key"), refused(400, "moderation_blocked"),
                   refused(503, "made up text with spaces"), None):
        fake.answer = answer
        pc.send(request())
    lines = [r.getMessage() for r in caplog.records if r.name == pc.__name__]
    assert lines == [
        "picture call: class=lasting status=401 code=invalid_api_key",
        "picture call: class=content_refusal status=400 code=moderation_blocked",
        "picture call: class=short status=503 code=",
        "picture call: class=short status=None code=",
    ]
    everything = " ".join(r.getMessage() + (r.exc_text or "") for r in caplog.records)
    everything += " ".join(a.message for a in Alert.objects.all())
    for never in ("Nakuru", "photo-like", "made-up message text", "made up text", MADE_UP_KEY):
        assert never not in everything, never


@pytest.mark.parametrize("answer", NO_PICTURE)
def test_ac4_a_200_with_no_picture_is_its_own_class_with_no_alert(fake, answer):
    fake.answer = answer
    result = pc.send(request())
    assert (result.outcome, result.picture) == (pc.NO_PICTURE, None)
    assert (result.model, result.usage) == (VERSION, USAGE)
    assert len(fake.posts) == 1
    assert Alert.objects.count() == 0


@pytest.fixture
def broken_alerts(monkeypatch):
    calls = []

    def raising(*args, **kwargs):
        calls.append(args)
        raise OSError("made-up mail failure")

    monkeypatch.setattr(pc.alerts, "send", raising)
    return calls


def test_ac4_an_alert_that_raises_never_loses_the_answer(fake, broken_alerts, caplog):
    fake.answer = good("made-up-2027")
    result = pc.send(request())
    assert (result.outcome, result.picture, result.model, result.usage) == (
        pc.SUCCESS, PICTURE, "made-up-2027", USAGE)
    fake.answer = refused(401, "invalid_api_key")
    assert pc.send(request()).outcome == pc.LASTING
    assert len(broken_alerts) == 2
    assert [r.getMessage() for r in caplog.records if r.name == pc.__name__ and r.exc_info] == [
        "picture call: class=success status=200 code= alert not raised",
        "picture call: class=lasting status=401 code=invalid_api_key alert not raised"]
    # nothing was recorded, so the next answer raises the model alert again
    fake.answer = good("made-up-2027")
    pc.send(request())
    assert len(broken_alerts) == 3


def test_ac4_every_change_is_recorded_also_back_to_an_earlier_value(fake):
    """No `dedupe_hours` on the model alert, on purpose: with it, the third
    change below would be dropped."""
    for model in ("made-up-b", VERSION, "made-up-b"):
        fake.answer = good(model)
        clock.advance(minutes=1)
        pc.send(request())
    assert model_alerts() == [
        f"Picture model version changed: {VERSION} to made-up-b.",
        f"Picture model version changed: made-up-b to {VERSION}.",
        f"Picture model version changed: {VERSION} to made-up-b."]


def test_ac4_the_alert_is_sent_outside_the_lock_and_only_once(monkeypatch):
    seen = []

    def send(kind, message, **kwargs):
        seen.append((message, pc._MODEL_LOCK.locked()))
        if len(seen) == 1:
            pc._check_model("made-up-c")  # a second answer while the first is being sent

    monkeypatch.setattr(pc.alerts, "send", send)
    pc._check_model("made-up-c")
    assert seen == [(f"Picture model version changed: {VERSION} to made-up-c.", False)]
    assert pc._sending is None


# ------------------------------------------------------------------- AC5


@pytest.fixture
def no_network(monkeypatch):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append(args)
        raise OSError("blocked in the test")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    return attempts


@pytest.fixture
def fresh_standin():
    picture_standin.reset()
    yield
    picture_standin.reset()


def test_ac5_the_stand_in_answers_on_test_settings(no_network, fresh_standin, settings):
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY  # even with a key set by mistake
    for one in pr.build({"layers": 300}, "Nakuru", "en"):
        result = pc.send(one)
        assert (result.outcome, result.picture) == (pc.SUCCESS, picture_standin.PICTURE)
        assert (result.model, result.usage) == (VERSION, picture_standin.USAGE)
    assert picture_standin.PICTURE.startswith(b"\xff\xd8\xff") and len(picture_standin.PICTURE) < 300_000
    assert len(picture_standin.requests()) == 3
    assert no_network == [] and model_alerts() == []


def test_ac5_the_stand_in_model_and_usage_can_be_set_or_left_out(fresh_standin):
    picture_standin.configure(model="made-up-next", usage={"output_tokens": 9})
    result = pc.send(request())
    assert (result.model, result.usage) == ("made-up-next", {"output_tokens": 9})
    assert model_alerts() == [f"Picture model version changed: {VERSION} to made-up-next."]
    picture_standin.configure(model=None, usage=None)
    result = pc.send(request())
    assert (result.model, result.usage) == (None, None)


def test_ac5_only_the_test_runner_can_change_the_stand_in(settings):
    settings.ENVIRONMENT = "production"
    with pytest.raises(picture_provider.SeamRefused):
        picture_standin.configure(model="made-up")
    with pytest.raises(picture_provider.SeamRefused):
        picture_standin.reset()


def test_ac5_production_with_no_key_makes_no_request(no_network, fresh_standin, settings, monkeypatch):
    settings.ENVIRONMENT = "production"
    settings.PLANNER_PICTURE_CREDENTIAL = ""
    made = []
    monkeypatch.setattr(pc, "_connect", lambda: made.append(1))
    assert picture_status.gate() == picture_status.NO_KEY
    assert pc.send(request()).outcome == pc.NOT_SENT
    assert made == [] and no_network == [] and picture_standin.requests() == []


def test_ac5_production_with_a_key_but_no_allowing_record_makes_no_request(no_network, settings, monkeypatch):
    settings.ENVIRONMENT = "production"
    settings.PLANNER_PICTURE_CREDENTIAL = MADE_UP_KEY
    empty = {"reference": "", "date": ""}
    monkeypatch.setattr(picture_status, "load_record", lambda path=None: {
        **ALLOWED_RECORD, "risk_017_acceptance": empty, "lawyer_view": empty})
    assert pc.send(request()).outcome == pc.NOT_SENT
    assert no_network == []


def test_ac5_the_only_picture_service_is_openais_images_endpoint():
    assert pc.ENDPOINT == "https://api.openai.com/v1/images/generations"
    assert pc.CALL_LIMIT_SECONDS == 150
    connection = pc._connect()  # building it opens nothing
    assert isinstance(connection, http.client.HTTPSConnection)
    assert (connection.host, connection.port, connection.sock) == ("api.openai.com", 443, None)
    planner = Path(pc.__file__).parent
    urls = set()
    for path in planner.glob("picture_*.py"):
        urls |= set(re.findall(r"https?://[^\s\"']+", path.read_text(encoding="utf-8")))
    assert urls == {"https://{HOST}{PATH}"}
    source = Path(pc.__file__).read_text(encoding="utf-8")
    assert "os.environ" not in source and "getenv" not in source
    assert re.findall(r"settings\.[A-Z_]+", source) == ["settings.PLANNER_PICTURE_CREDENTIAL"]  # the key alone
