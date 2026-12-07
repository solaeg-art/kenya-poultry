"""TASK-007 AC4 and AC5: what the AI is sent, which service is configured,
and that no key and no outbound connection exists on any copy.

Settings are inspected by name only: no key value is ever printed or
recorded here.
"""
import json
import re
import socket
from importlib import metadata
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.test import Client

from apps.core import policy
from apps.planner import client, engine, fields, limits, plans, standin
from apps.planner.models import Plan
from tests.planner_plan_fixtures import (
    AC1_FIXTURES, AC2_FIXTURES, AC3_FIXTURES, case_by_name,
)

ALL_FIXTURES = AC1_FIXTURES + AC2_FIXTURES + AC3_FIXTURES

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "sw")

# requirements.txt at Base-sha: the new file differs by exactly one line.
BASE_REQUIREMENTS = [
    "Django==5.2.19",
    "django-otp==1.7.5",
    "gunicorn==27.0.1",
    "psycopg[binary]==3.3.9",
    "pytest==9.2.0",
    "pytest-django==4.14.0",
    "qrcode==8.2",
]


@pytest.fixture(autouse=True)
def clean(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()
    yield
    standin.reset()
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


def _token():
    page = Client().get("/planner/en/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _post(lang, values, token=None):
    token = token or _token()
    return Client().post(f"/planner/{lang}/submit/", {**values, "form_token": token}), token


# --------------------------------------------------------------- AC4

def _keys(value, found=None):
    found = set() if found is None else found
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key))
            _keys(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _keys(item, found)
    return found


def test_ac4_every_recorded_request_holds_only_the_allowed_fields():
    allowed_inputs = {field["name"] for field in fields.FIELDS}
    assert len(allowed_inputs) == 12
    tokens = []
    for lang in LANGS:
        for case in ALL_FIXTURES:
            response, token = _post(lang, case["values"])
            assert response.status_code == 200
            tokens.append(token)
    recorded = standin.requests()
    assert len(recorded) == 2 * len(ALL_FIXTURES)
    for request in recorded:
        assert set(request) == {"lang", "inputs", "rules"}
        assert request["lang"] in LANGS
        assert set(request["inputs"]) == allowed_inputs
        outputs = plans.jsonify(engine.rule_plan(request["inputs"]))
        assert request["rules"] == outputs
        assert not [n for n in _keys(request) if re.search(
            r"token|address|account|session|user|meta|cookie|^ip$|^ip_", n, re.I)], _keys(request)
        text = json.dumps(request, default=str)
        for token in tokens:
            assert token not in text


def test_ac4_the_built_request_ignores_anything_but_the_twelve_inputs():
    values = {**case_by_name("fr002_example"), "form_token": "x" * 64, "session": "s"}
    built = client.build_request(values, "en", {"birds": 1})
    assert set(built) == {"lang", "inputs", "rules"}
    assert set(built["inputs"]) == {field["name"] for field in fields.FIELDS}


def test_ac4_the_configured_service_is_the_messages_api_only(settings):
    assert client.SERVICE == "anthropic-messages"
    assert client.LIVE is False
    assert client.REAL_CLIENT_OPTIONS == {"max_retries": 0}
    assert client.REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")
    settings.PLANNER_MODEL = "made-up-model-name"
    kwargs = client._real_messages_kwargs(client.build_request(
        case_by_name("fr002_example"), "en", {}))
    assert tuple(kwargs) == client.REAL_REQUEST_KEYS
    source = (ROOT / "apps/planner/client.py").read_text(encoding="utf-8")
    assert source.count("messages.create(") == 1
    assert not re.search(r"\.(files|batches|beta|safeguards)\b", source, re.I)
    assert not re.search(r"\b(metadata|user_id|betas|tools)\s*=", source)
    # one configured service: no other service name in the client
    assert source.count("anthropic.Anthropic(") == 1
    # the library is installed at the pinned version
    pinned = re.search(r"^anthropic==(\S+)$", (ROOT / "requirements.txt").read_text(
        encoding="utf-8"), re.M).group(1)
    assert metadata.version("anthropic") == pinned


def test_ac4_no_covered_model_is_configured_in_any_settings_module():
    for path in (ROOT / "config/settings").glob("*.py"):
        assert "PLANNER_MODEL" not in path.read_text(encoding="utf-8"), path.name
    assert not hasattr(django_settings, "PLANNER_MODEL")


# --------------------------------------------------------------- AC5

KEY_NAME = re.compile(r"(anthropic|claude|api[_-]?key|ai[_-]?key|ai[_-]?credential)", re.I)
KEY_VALUE = re.compile(r"sk-[A-Za-z0-9_-]{8,}")


def test_ac5_no_settings_module_holds_or_defaults_a_key():
    paths = sorted((ROOT / "config/settings").glob("*.py")) + [ROOT / "config/envfile.py"]
    for path in paths:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        assert not KEY_VALUE.search(text), f"{path.name}: a key-shaped value [REDACTED:secrets]"
        assert not KEY_NAME.search(text), f"{path.name}: a key-like setting name"


def test_ac5_the_test_settings_hold_no_key_and_the_client_uses_the_stand_in():
    names = [name for name in dir(django_settings) if name.isupper() and KEY_NAME.search(name)]
    assert names == [], names
    assert client.LIVE is False


def test_ac5_requirements_differ_from_base_by_exactly_the_one_pinned_line():
    lines = [line for line in (ROOT / "requirements.txt").read_text(
        encoding="utf-8").splitlines() if line.strip()]
    assert [line for line in lines if line not in BASE_REQUIREMENTS] and \
        all(line in lines for line in BASE_REQUIREMENTS)
    added = [line for line in lines if line not in BASE_REQUIREMENTS]
    assert len(added) == 1 and re.fullmatch(r"anthropic==\d+(\.\d+)+", added[0]), added
    assert len(lines) == len(BASE_REQUIREMENTS) + 1


@pytest.fixture
def blocked_network(monkeypatch):
    """Blocks and records every Python-level outbound connection attempt
    (the database's own driver does not use these calls)."""
    attempts = []

    def record(kind):
        def blocked(*args, **kwargs):
            attempts.append(kind)
            raise OSError("outbound connection blocked by the test")
        return blocked

    monkeypatch.setattr(socket.socket, "connect", record("connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", record("connect_ex"))
    monkeypatch.setattr(socket, "create_connection", record("create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", record("getaddrinfo"))
    monkeypatch.setattr(socket, "gethostbyname", record("gethostbyname"))
    return attempts


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("mode", ["good", "silent", "error", "refuse", "bad_text", "key_set"])
def test_ac5_the_full_flow_makes_no_outbound_connection(
        settings, monkeypatch, blocked_network, lang, mode):
    settings.PLANNER_BUDGET_SECONDS = 0.3
    if mode == "silent":
        standin.behave("silent")
    elif mode == "error":
        standin.behave("error")
    elif mode == "refuse":
        standin.behave("refuse")
    elif mode == "bad_text":
        standin.script("[house]\nThe house holds 999 birds.\n[feed_water]\nFeed.")
    elif mode == "key_set":
        # a key set by mistake on a test copy still reaches nothing
        monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
        settings.PLANNER_AI_CREDENTIAL = "not-a-real-key"
        settings.PLANNER_MODEL = "made-up-model-name"
    response, _ = _post(lang, case_by_name("fr002_example"))
    assert response.status_code == 200
    assert standin.count() == 1, mode
    assert blocked_network == [], mode


def test_ac5_a_key_set_by_mistake_still_gets_a_plan_from_the_stand_in(
        settings, monkeypatch, blocked_network):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    settings.PLANNER_AI_CREDENTIAL = "not-a-real-key"
    response, _ = _post("en", case_by_name("fr002_example"))
    assert "Farm planner" in response.content.decode()
    assert standin.count() == 1
    assert limits.totals()["requested"] >= 1
    assert blocked_network == []
