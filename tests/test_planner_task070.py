"""TASK-070 (I-002 SLICE-015, ADR-014): production keeps the planner closed
when the Claude key, the Claude model setting or the front-door setting is
missing, and names only the setting on komy's page.

The page cases run in this process with the environment setting set to
production; the log line and the restart run in new processes under
`config.settings.production`. Made-up data only; no network, no key.

The three made-up values put a mark such as ~ ^ | in every run of 4
characters, so no run of them can occur in ordinary page or log text.
"""
import datetime as dt
import logging
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

import anthropic
import pytest
from django.test import Client

from apps.core import clock, jobs, policy
from apps.planner import client, launch_checks, plans, standin, wording
from apps.planner.models import Plan
from tests.planner_plan_fixtures import case_by_name
from tests.test_content_backoffice import komy_client

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
VALUES = case_by_name("fr002_example")

KEY, MODEL, DOOR = "PLANNER_AI_CREDENTIAL", "PLANNER_MODEL", "NAKURU_PLANNER_FRONT_DOOR"
NAMES = {KEY: "Claude key missing", MODEL: "Claude model missing", DOOR: "front-door setting missing"}
MADE_UP = {KEY: "q~7^z|x~9^j|k~4^w", MODEL: "v~2^h|y~5^g|m~8^d", DOOR: "u~3^f|t~6^b|n~1^r"}
RUNS = {value[i:i + 4] for value in MADE_UP.values() for i in range(len(value) - 3)}
UNSET = None
STATES = {"unset": UNSET, "empty": "", "spaces": "   "}


def line(setting):
    return f"Planner closed: {NAMES[setting]}. Setting: {setting}."


def no_made_up_value(*texts):
    for text in texts:
        assert not [run for run in RUNS if run in text]


def supply(settings, monkeypatch, values):
    """Each setting where the code reads it: the key and the model in the
    settings, the front door in the environment. UNSET leaves it out."""
    for name in (KEY, MODEL, "PLANNER_FRONT_DOOR"):
        if hasattr(settings, name):
            delattr(settings, name)
    monkeypatch.delenv(DOOR, raising=False)
    for name, value in values.items():
        if value is UNSET:
            continue
        if name == DOOR:
            monkeypatch.setenv(name, value)
        else:
            setattr(settings, name, value)


def switch(settings, monkeypatch, on):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    settings.PLANNER_PUBLIC = on


@pytest.fixture(autouse=True)
def clean_standin():
    standin.reset()
    yield
    standin.reset()


def planner_addresses(token):
    paths = ["/planner/", "/planner/zz/x/y", "/planner/pic/" + "ab" * 16]
    for lang in ("en", "sw"):
        paths += [f"/planner/{lang}/", f"/planner/{lang}/p/{token}/"]
        paths += [f"/planner/{lang}/{end}/" for end in
                  ("submit", "open", "help", "confirm", "delete", "delete/confirm", "show")]
    return paths


def plan_rows():
    with policy.system_scope("planner test: counting plan rows"):
        return Plan.objects.count()


def aged_plan(settings, monkeypatch):
    switch(settings, monkeypatch, True)
    page = Client().get("/planner/en/").content.decode()
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    with policy.system_scope("planner test: ageing a plan"):
        assert Plan.objects.filter(token_hash=plans.token_hash(token)).update(
            last_visit=clock.now() - dt.timedelta(days=31)) == 1
    return token


# ------------------------------------------------------------ AC1 and AC2

@pytest.mark.parametrize("switch_on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("missing", NAMES, ids=["key", "model", "front-door"])
def test_ac1_ac2_one_missing_setting_keeps_the_planner_closed_and_only_its_name_shows(
        missing, state, switch_on, settings, monkeypatch, komy, caplog):
    caplog.set_level(logging.DEBUG)
    token = aged_plan(settings, monkeypatch)
    standin.reset()
    supply(settings, monkeypatch, {**MADE_UP, missing: STATES[state]})
    settings.ENVIRONMENT = "production"
    switch(settings, monkeypatch, switch_on)

    page = komy_client(Client(), komy).get("/komy/planner/")
    assert page.status_code == 200
    komy_page = page.content.decode()
    assert line(missing) in komy_page
    for other in set(NAMES) - {missing}:
        assert other not in komy_page and NAMES[other] not in komy_page

    pages = set()
    for path in planner_addresses(token):
        for method in (Client().get, Client().post):
            response = method(path)
            assert response.status_code == 200, path
            pages.add(response.content.decode())
    [closed] = pages
    assert wording.text("not_available_text", "en") in closed

    front = Client().get("/")
    assert front.status_code == 200 and "/planner/" not in front.content.decode()
    home = komy_client(Client(), komy).get("/komy/")
    assert home.status_code == 200 and 'href="/komy/planner/"' not in home.content.decode()
    signin = Client().get("/signin/")
    assert signin.status_code == 200 and "<form" in signin.content.decode()
    assert standin.requests() == [] and plan_rows() == 1

    assert jobs.run_now("planner_sweep")["deleted"] == 1
    assert plan_rows() == 0
    no_made_up_value(komy_page, closed, caplog.text)


def test_ac1_all_three_missing_are_all_named(settings, monkeypatch, komy):
    supply(settings, monkeypatch, {})
    settings.ENVIRONMENT = "production"
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    assert all(line(setting) in page for setting in NAMES)


# ------------------------------------------------------------------ AC3

def test_ac3_with_all_three_set_production_serves_the_form_and_komys_page_has_no_refusal(
        settings, monkeypatch, komy, caplog):
    caplog.set_level(logging.DEBUG)
    supply(settings, monkeypatch, MADE_UP)
    settings.ENVIRONMENT = "production"
    switch(settings, monkeypatch, True)
    form = Client().get("/planner/en/").content.decode()
    assert 'name="form_token"' in form
    assert 'href="/planner/sw/"' in Client().get("/").content.decode()
    page = komy_client(Client(), komy).get("/komy/planner/").content.decode()
    assert "Planner closed" not in page
    no_made_up_value(form, page, caplog.text)


def test_ac3_the_real_request_is_built_with_the_key_and_model_the_check_read(settings, monkeypatch):
    supply(settings, monkeypatch, MADE_UP)
    settings.ENVIRONMENT = "production"
    assert launch_checks.refusals() == []
    built = {}

    class Replaced:
        def __init__(self, **kwargs):
            built.update(kwargs)
            self.messages = self

        def create(self, **kwargs):
            built.update(kwargs)
            return type("Message", (), {"content": []})()

    def no_connection(*args, **kwargs):
        raise AssertionError("no connection may be made")

    monkeypatch.setattr(anthropic, "Anthropic", Replaced)
    monkeypatch.setattr(client, "LIVE", True)
    monkeypatch.setattr(socket.socket, "connect", no_connection)
    monkeypatch.setattr(socket, "getaddrinfo", no_connection)
    client._answer(client.build_request(VALUES, "en", {}), 5.0)
    assert built["api_key"] == MADE_UP[KEY] == client.ai_key()
    assert built["model"] == MADE_UP[MODEL] == client.ai_model()


@pytest.mark.parametrize("environment", ["test", "staging", "local"])
def test_ac3_off_production_no_refusal_applies_with_none_of_the_three_set(
        environment, settings, monkeypatch, komy):
    supply(settings, monkeypatch, {})
    settings.ENVIRONMENT = environment
    switch(settings, monkeypatch, True)
    assert launch_checks.refusals() == []
    assert 'name="form_token"' in Client().get("/planner/en/").content.decode()
    assert "Planner closed" not in komy_client(Client(), komy).get("/komy/planner/").content.decode()


# ------------------------------------------- new processes (AC2 and AC3)

STARTED = (
    "import django; django.setup(); "
    "from apps.planner import launch_checks, views; from django.test import Client; "
    "r = Client().get('/planner/pic/x', secure=True, HTTP_HOST='test.example.org'); "
    "print(views.public_on(), launch_checks.refusals(), r.status_code)"
)


def start_web_process(directory, values):
    """A new web process under the production settings with the switch on.
    No settings file supplies the key or the model, so a made-up module on
    top of the production settings does."""
    module = ["from config.settings.production import *  # noqa"]
    module += [f"{name} = {value!r}" for name, value in values.items() if name != DOOR and value is not UNSET]
    (directory / "made_up_production.py").write_text("\n".join(module) + "\n", encoding="utf-8")
    env = {key: value for key, value in os.environ.items()
           if "PLANNER" not in key}
    env.update({
        "DJANGO_SETTINGS_MODULE": "made_up_production", "NAKURU_PROCESS": "web",
        "PYTHONPATH": os.pathsep.join([str(directory), str(ROOT)]), "PYTHONDONTWRITEBYTECODE": "1",
        "NAKURU_ENV_FILE": "/nonexistent", "NAKURU_SECRET_KEY": "made-up-test-key",
        "NAKURU_ALLOWED_HOSTS": "test.example.org", "NAKURU_SMS_ADAPTER": "apps.sms.madeup.Adapter",
        "NAKURU_LEDGER_ADAPTER": "apps.ledger.madeup.Adapter",
        "NAKURU_SMS_WEBHOOK_ALLOWED_IPS": "203.0.113.9", "NAKURU_PLANNER_PUBLIC": "on"})
    if values.get(DOOR) is not UNSET:
        env[DOOR] = values[DOOR]
    proc = subprocess.run([sys.executable, "-c", STARTED], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-2000:]
    return proc.stdout.strip().splitlines()[-1], proc.stdout + proc.stderr


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("missing", NAMES, ids=["key", "model", "front-door"])
def test_ac2_a_production_process_starts_and_logs_the_refusal_and_the_setting_only(missing, state, tmp_path):
    result, output = start_web_process(tmp_path, {**MADE_UP, missing: STATES[state]})
    assert result == f"False {[(NAMES[missing], missing)]} 200"
    assert f"planner: closed: {NAMES[missing]}; setting {missing}" in output
    assert output.count("planner: closed:") == 1
    no_made_up_value(output)


def test_ac3_a_new_web_process_with_the_value_set_clears_the_refusal(tmp_path):
    before, _ = start_web_process(tmp_path, {**MADE_UP, DOOR: UNSET})
    assert before == f"False {[(NAMES[DOOR], DOOR)]} 200"
    after, output = start_web_process(tmp_path, MADE_UP)
    assert after == "True [] 200"
    assert "planner: closed:" not in output
    no_made_up_value(output)
