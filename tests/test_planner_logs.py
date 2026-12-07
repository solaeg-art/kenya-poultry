"""TASK-008 (T-019) AC5 and AC7: no private link and no answer reaches a
log line, an error email or the platform's event log.

In the ordinary build: the redaction filter on records (including records
of child loggers such as django.security.*), the error email of a forced
error through Django's own mail-admins handler into the locmem outbox, the
log levels of the AI library, and the table checks. The server-based run of
AC5 starts the unchanged compose web command locally on the one new
local-only settings module (tests/settings_task008_local.py) and is opt-in:

    NAKURU_PLANNER_LOG_RUN=1 NAKURU_ENV_FILE=... python -m pytest \\
        tests/test_planner_logs.py -k server_run -s --create-db

Made-up data only; the stand-in answers; no outbound connection; Caddy is
not run on a local copy.
"""
import http.client
import io
import logging
import os
import re
import secrets
import subprocess
import time
import urllib.parse
from pathlib import Path

import pytest
from django.core import mail
from django.test import Client

from apps.core import clock, policy
from apps.core.models import AccessLog, EventLog
from apps.planner import jobs, logs, plans, standin
from apps.planner.models import Plan
from tests.planner_plan_fixtures import case_by_name
from tests.test_planner_concurrency import _compose_command, _free_port

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
VALUES = case_by_name("fr002_example")
RUN = os.environ.get("NAKURU_PLANNER_LOG_RUN") == "1"
ADMIN_ADDRESS = "farm-test@example.invalid"
CLIENT_ADDRESS = "203.0.113.77"  # a documentation address, made up


@pytest.fixture(autouse=True)
def planner_on(settings, monkeypatch):
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    _wipe()
    yield
    standin.reset()
    _wipe()


def _wipe():
    with policy.system_scope("planner test cleanup"):
        Plan.objects.all().delete()


def _new_token():
    return secrets.token_hex(32)


def _answers_in(text):
    """Any of the farmer's answers as the POST would spell them (a field
    name with its value in a query string or a dictionary repr), or his
    token."""
    found = []
    for name, value in VALUES.items():
        for pattern in (f"{name}={value}", f"'{name}': ['{value}']", f"'{name}': '{value}'", f'"{name}": "{value}"'):
            if pattern in text:
                found.append(pattern)
    return found


# -------------------------------------------------------- the filter (AC7)

def test_redact_replaces_token_shaped_values_and_link_segments():
    token = _new_token()
    for text in (
        f"Not Found: /planner/en/p/{token}/",
        f"token {token.upper()} seen",
        f"/planner/sw/p/anything-typed-here/ and /planner/en/p/{token}",
        f"{token}{token}",
    ):
        cleaned = logs.redact(text)
        assert token not in cleaned and token.upper() not in cleaned
        assert "anything-typed-here" not in cleaned
    assert logs.redact("Not Found: /learn/x/") == "Not Found: /learn/x/"


def test_the_filter_and_the_library_levels_are_installed_by_the_planner_app_start():
    handlers = list(logging.getLogger().handlers) + list(logging.getLogger("django").handlers)
    assert handlers
    for handler in handlers:
        if type(handler).__module__.startswith("_pytest"):
            continue  # the test runner's own capture handlers, added later
        assert logs.FILTER in handler.filters, handler
    for name in ("django", "django.request", "django.security"):
        assert logs.FILTER in logging.getLogger(name).filters
    for name in logs.AI_LOGGERS:
        assert logging.getLogger(name).level == logging.WARNING
    assert [f for f in logging.getLogger("django").handlers[0].filters].count(logs.FILTER) == 1


def test_records_of_child_loggers_reach_the_console_with_no_token():
    """A filter on the django logger would not see these records; the
    filter on the handlers does (a django.security.* child, a request
    record and the root's own)."""
    token = _new_token()
    stream = io.StringIO()
    console = [h for h in logging.getLogger().handlers if isinstance(h, logging.StreamHandler)
               and logs.FILTER in h.filters and not type(h).__module__.startswith("_pytest")]
    assert console
    saved = [(h, h.stream) for h in console]
    for handler in console:
        handler.setStream(stream)
    try:
        logging.getLogger("django.security.SuspiciousOperation").warning("bad path /planner/en/p/%s/ here", token)
        logging.getLogger("django.security.csrf").warning("token %s refused", token.upper())
        logging.getLogger("django.request").warning("Bad Request: /planner/sw/p/%s", token)
        logging.getLogger().warning("root saw %s", token)
        try:
            raise ValueError(f"oops {token}")
        except ValueError:
            logging.getLogger("django.security.DisallowedHost").exception("failed")
    finally:
        for handler, old in saved:
            handler.setStream(old)
    text = stream.getvalue()
    assert text.count("\n") >= 5 and "[REDACTED]" in text
    assert token not in text and token.upper() not in text


# ------------------------------------------------- the error email (AC5)

def _post_with_error(monkeypatch, settings, where="submit"):
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    settings.DEBUG = False
    token = _new_token()

    def broken(*args, **kwargs):
        raise RuntimeError(f"broken while holding {token} and {VALUES['county']} {VALUES['layers']}")

    if where == "submit":
        monkeypatch.setattr(plans, "claim", broken)
        response = Client(raise_request_exception=False, REMOTE_ADDR=CLIENT_ADDRESS).post(
            "/planner/en/submit/", {**VALUES, "form_token": token})
    else:
        monkeypatch.setattr(plans, "lookup", broken)
        response = Client(raise_request_exception=False, REMOTE_ADDR=CLIENT_ADDRESS).get(f"/planner/en/p/{token}/")
    return token, response


@pytest.mark.parametrize("where", ["submit", "link"])
def test_an_unhandled_error_on_a_planner_request_sends_no_token_and_no_answer(monkeypatch, settings, where):
    mail.outbox.clear()
    token, response = _post_with_error(monkeypatch, settings, where)
    assert response.status_code == 500
    assert len(mail.outbox) == 1, "the error report must be sent (otherwise the outbox was not read)"
    message = mail.outbox[0]
    assert message.to == [ADMIN_ADDRESS]
    everything = "\n".join([message.subject, message.body, str(message.message())])
    assert "details withheld" in everything and "RuntimeError" in everything
    assert token not in everything and token.upper() not in everything
    assert _answers_in(everything) == []
    for answer in (VALUES["county"], VALUES["layers"]):
        assert f"holding {token}" not in everything and f"{answer}" not in everything.split("details withheld")[0]
    assert "form_token" not in everything and "POST" not in everything.replace("POST_", "")
    assert CLIENT_ADDRESS not in everything and "EXTERNAL" not in message.subject


def test_an_error_outside_the_planner_keeps_its_full_report(monkeypatch, settings):
    """The withholding is for planner requests only; the control is that a
    record of any other address keeps its message and request."""
    class Request:
        path = "/health/"

    record = logging.LogRecord("django.request", logging.ERROR, "x", 1, "Internal Server Error: %s", ("/health/",), None)
    record.request = Request()
    logs.FILTER.filter(record)
    assert record.getMessage() == "Internal Server Error: /health/" and record.request is not None


def _record(name, message, args=(), path=None):
    record = logging.LogRecord(name, logging.ERROR, "x", 1, message, args, None)
    record.message = record.getMessage()  # as if a handler had formatted it already
    if path is not None:
        class Request:
            META = {"REMOTE_ADDR": CLIENT_ADDRESS}

        Request.path = path
        record.request = Request()
    return record


@pytest.mark.parametrize("kind", ["planner", "security"])
def test_after_the_filter_the_cached_message_and_the_admin_email_subject_hold_no_token_or_address(settings, kind):
    from django.utils.log import AdminEmailHandler

    token = _new_token()
    if kind == "planner":
        record = _record("django.request", "Bad Request: %s from %s", (f"/planner/en/p/{token}/", CLIENT_ADDRESS),
                         path=f"/planner/en/p/{token}/")
    else:
        record = _record("django.security.DisallowedHost", f"Invalid HTTP_HOST header: '{CLIENT_ADDRESS}' {token}")
    logs.FILTER.filter(record)
    for text in (record.message, record.getMessage()):
        assert token not in text and CLIENT_ADDRESS not in text
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    mail.outbox.clear()
    AdminEmailHandler().emit(record)
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert token not in sent.subject + sent.body and CLIENT_ADDRESS not in sent.subject + sent.body


def test_django_server_records_are_filtered_where_they_pass():
    token = _new_token()
    server = logging.getLogger("django.server")
    assert logs.FILTER in server.filters
    own = [h for h in server.handlers if not type(h).__module__.startswith("_pytest") and "pytest" not in repr(h)]
    own = [h for h in own if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)]
    assert own and all(logs.FILTER in handler.filters for handler in own)
    record = _record("django.server", '"GET /planner/en/p/%s/ HTTP/1.1" 200 12', (token,))
    logs.FILTER.filter(record)
    assert token not in record.message and token not in record.getMessage()
    other = _record("django.server", '"GET /learn/ HTTP/1.1" 200 12')
    logs.FILTER.filter(other)
    assert other.getMessage() == '"GET /learn/ HTTP/1.1" 200 12'


@pytest.mark.parametrize("what", ["open", "help"])
def test_a_planner_database_failure_on_open_is_an_error_not_the_expired_page(monkeypatch, settings, what):
    from django.db import OperationalError

    token = _new_token()
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    mail.outbox.clear()

    def down(*args, **kwargs):
        raise OperationalError(f"planner database down while holding {token}")

    monkeypatch.setattr(plans, "find", down)
    response = Client(raise_request_exception=False, REMOTE_ADDR=CLIENT_ADDRESS).post(
        f"/planner/en/{what}/", {"form_token": token})
    assert response.status_code == 500
    assert b"not valid any more" not in response.content
    assert len(mail.outbox) == 1
    everything = mail.outbox[0].subject + mail.outbox[0].body
    assert "OperationalError" in everything and "details withheld" in everything
    assert token not in everything and CLIENT_ADDRESS not in everything


def test_the_ai_library_loggers_do_not_log_below_warning():
    for name in logs.AI_LOGGERS:
        assert not logging.getLogger(name).isEnabledFor(logging.INFO)


# ------------------------------------- the platform's own logs (AC7), tables

def test_planner_requests_add_no_event_or_access_log_row_and_no_log_line_holds_an_input(caplog, monkeypatch, settings):
    caplog.set_level(logging.DEBUG)
    events, accesses = EventLog.objects.count(), AccessLog.objects.count()
    token = _new_token()
    gone = _new_token()
    client = Client(REMOTE_ADDR="203.0.113.77")
    page = client.post("/planner/en/submit/", {**VALUES, "form_token": token}).content.decode()
    assert token in page
    client.post("/planner/en/submit/", {**VALUES, "form_token": token})
    client.post("/planner/sw/submit/", {**VALUES, "layers": "9999999", "form_token": gone})  # refused input
    client.get(f"/planner/en/p/{token}/")
    client.post("/planner/en/open/", {"form_token": token})
    client.post("/planner/sw/help/", {"form_token": token})
    for path in (f"/planner/en/p/{gone}/", f"/planner/en/p/{token[:-2]}/", f"/planner/fr/p/{token}/",
                 f"/planner/en/p/{token}/x/", "/planner/", "/planner/zz/"):
        client.get(path)
    client.post("/planner/en/open/", {"form_token": gone})
    clock.advance(days=31)
    jobs.sweep()
    assert client.get(f"/planner/en/p/{token}/").status_code == 200
    # the forced error adds its own record; it must hold nothing either
    settings.ADMINS = [("Farm test", ADMIN_ADDRESS)]
    monkeypatch.setattr(plans, "claim", lambda *a, **k: (_ for _ in ()).throw(RuntimeError(token)))
    Client(raise_request_exception=False, REMOTE_ADDR="203.0.113.77").post(
        "/planner/en/submit/", {**VALUES, "form_token": _new_token()})
    assert (EventLog.objects.count(), AccessLog.objects.count()) == (events, accesses)
    lines = "\n".join(
        f"{r.name} {r.levelname} {r.getMessage()} {r.exc_text or ''}" for r in caplog.records)
    for secret in (token, token.upper(), gone, "203.0.113.77"):
        assert secret not in lines
    assert _answers_in(lines) == []
    planner_lines = [r for r in caplog.records if "planner" in r.getMessage().lower()]
    assert all(r.levelno >= logging.WARNING or not _answers_in(r.getMessage()) for r in planner_lines)


def test_no_existing_settings_module_under_config_settings_sets_admins():
    found = []
    for path in sorted((ROOT / "config" / "settings").glob("*.py")):
        if re.search(r"^\s*ADMINS\b|\bADMINS\s*=|\bADMINS\s*\+=", path.read_text(encoding="utf-8"), re.M):
            found.append(path.name)
    assert found == []


def test_the_local_only_settings_module_is_imported_by_no_existing_file():
    this = Path(__file__).name
    for path in list(ROOT.glob("**/*.py")) + list(ROOT.glob("**/*.yaml")) + list(ROOT.glob("**/*.yml")):
        if ".git" in path.parts or "node_modules" in path.parts or path.name in (this, "settings_task008_local.py"):
            continue
        assert "settings_task008_local" not in path.read_text(encoding="utf-8", errors="ignore"), path


# ------------------------------------------------- the opt-in server run

class LoggedServer:
    """The unchanged compose web command started locally on a free port,
    its settings module the local-only one, with its standard output and
    error written to files for the search afterwards. A small class of its
    own: the T-018 harness discards the output and its start probe catches
    only OSError (T-018 renewed review findings 1 and 2); the port always
    comes from _free_port()."""

    def __init__(self, directory, *, public="on", planner_db="test_nakuru_planner"):
        directory.mkdir(parents=True, exist_ok=True)
        self.directory = directory
        self.mail_dir = directory / "mail"
        self.out_path, self.err_path = directory / "stdout.log", directory / "stderr.log"
        self.port = _free_port()
        self.env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "tests.settings_task008_local",
            "NAKURU_TASK008_MAIL_DIR": str(self.mail_dir),
            "NAKURU_DB_NAME": "test_nakuru",
            "NAKURU_DB_PLANNER_NAME": planner_db,
            "NAKURU_PLANNER_PUBLIC": public,
            "GUNICORN_CMD_ARGS": "--threads 8 --timeout 120",
        }
        self.env.pop("NAKURU_PLANNER_STANDIN_MODE", None)

    def __enter__(self):
        self.out, self.err = self.out_path.open("wb"), self.err_path.open("wb")
        self.process = subprocess.Popen(
            _compose_command(self.port), cwd=ROOT, env=self.env, stdout=self.out, stderr=self.err)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if self.request("GET", "/planner/en/")[0] == 200:
                    return self
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(0.5)
        self.__exit__()
        raise AssertionError(f"the server did not start: {self.err_path.read_text(errors='replace')[-1500:]}")

    def __exit__(self, *exc):
        self.process.terminate()
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.out.close()
        self.err.close()

    def request(self, method, path, fields=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            headers = {"Host": "localhost", "Connection": "close"}
            body = None
            if fields is not None:
                body = urllib.parse.urlencode(fields)
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return response.status, response.read().decode()
        finally:
            connection.close()

    def token(self):
        return re.search(r'name="form_token" value="([0-9a-f]{64})"', self.request("GET", "/planner/en/")[1]).group(1)

    def captured(self):
        return (self.out_path.read_text(errors="replace") + "\n" + self.err_path.read_text(errors="replace"))

    def mail_files(self):
        return sorted(self.mail_dir.glob("*")) if self.mail_dir.exists() else []


def _scan(texts, secrets_found):
    """Every made-up token (and its upper case) and every answer pattern
    that appears in any of the texts."""
    hits = []
    for label, text in texts.items():
        for token in secrets_found:
            if token in text or token.upper() in text:
                hits.append((label, "token " + token[:6]))
        for answer in _answers_in(text):
            hits.append((label, answer))
        if "form_token" in text:
            hits.append((label, "form_token"))
    return hits


@pytest.mark.skipif(not RUN, reason="opt-in: set NAKURU_PLANNER_LOG_RUN=1 (a local gunicorn run)")
@pytest.mark.django_db(databases=["default", "audit", "planner"], transaction=True)
def test_server_run_leaves_no_token_or_answer_in_any_log_line_or_email_file(tmp_path):
    clock.reset()  # the server runs on real time; so does this run
    secrets_used, expired_page = [], None
    with LoggedServer(tmp_path / "on") as server:
        tokens = [server.token() for _ in range(4)]
        secrets_used += tokens
        for lang, token in zip(("en", "sw", "en", "sw"), tokens):
            status, page = server.request("POST", f"/planner/{lang}/submit/", {**VALUES, "form_token": token})
            assert status == 200 and token in page
        status, _ = server.request("POST", "/planner/en/submit/", {**VALUES, "form_token": tokens[0]})
        assert status == 200  # a repeat of the same token
        for lang, token in zip(("en", "sw"), tokens):
            assert server.request("GET", f"/planner/{lang}/p/{token}/")[0] == 200
            assert server.request("POST", f"/planner/{lang}/open/", {"form_token": token})[0] == 200
            assert server.request("POST", f"/planner/{lang}/help/", {"form_token": token})[0] == 200
        mistyped = [_new_token() for _ in range(3)]
        secrets_used += mistyped
        for token in mistyped:
            status, expired_page = server.request("GET", f"/planner/en/p/{token}/")
            assert status == 200
        assert server.request("GET", f"/planner/en/p/{tokens[0][:-1]}/")[1] == expired_page
        for path in ("/planner/", "/planner/zz/", f"/planner/en/p/{tokens[1]}/more/", f"/planner/fr/p/{tokens[1]}/",
                     f"/planner/en/p/{tokens[1]}"):
            assert server.request("GET", path)[1] == expired_page
        assert server.request("POST", "/planner/en/zz/", {"form_token": tokens[1]})[1] == expired_page
        # two plans expire: their last visit goes back 31 days and the job runs
        with policy.system_scope("planner test: ageing two plans"):
            for token in tokens[:2]:
                Plan.objects.filter(token_hash=plans.token_hash(token)).update(
                    last_visit=clock.now() - plans.KEEP_FOR - plans.STALE_AFTER)
        assert jobs.sweep()["deleted"] == 2
        for lang, token in zip(("en", "sw"), tokens[:2]):
            assert server.request("GET", f"/planner/{lang}/p/{token}/")[1] == expired_page
            assert server.request("POST", f"/planner/{lang}/open/", {"form_token": token})[1] == expired_page
        assert server.request("GET", f"/planner/en/p/{tokens[2]}/")[0] == 200  # the others stay
        on_mail = server.mail_files()
        on_text = server.captured()
    # the forced error: a second copy whose planner database does not exist
    with LoggedServer(tmp_path / "error", planner_db="test_nakuru_planner_missing") as broken:
        forced = broken.token()
        secrets_used.append(forced)
        status, _ = broken.request("POST", "/planner/en/submit/", {**VALUES, "form_token": forced})
        assert status == 500
        status, _ = broken.request("GET", f"/planner/en/p/{forced}/")
        deadline = time.monotonic() + 10
        while not broken.mail_files() and time.monotonic() < deadline:
            time.sleep(0.5)
        error_mail, error_text = broken.mail_files(), broken.captured()
    # the switch-off repeat, with made-up plans existing (those still in the table)
    with LoggedServer(tmp_path / "off", public="off") as off:
        off_pages = {off.request(method, path, fields)[1] for method, path, fields in (
            ("GET", "/planner/en/", None), ("GET", f"/planner/en/p/{tokens[2]}/", None),
            ("POST", "/planner/en/open/", {"form_token": tokens[2]}),
            ("POST", "/planner/sw/help/", {"form_token": tokens[3]}),
            ("POST", "/planner/en/submit/", {**VALUES, "form_token": tokens[3]}),
            ("GET", "/planner/zz/x/", None), ("GET", "/planner/", None))}
        assert len(off_pages) == 1 and "not available" in next(iter(off_pages)).lower()
        off_mail, off_text = off.mail_files(), off.captured()
    # the search
    all_mail = on_mail + error_mail + off_mail
    texts = {"gunicorn-on": on_text, "gunicorn-error": error_text, "gunicorn-off": off_text}
    # keyed by the full path under the run's directory, so no two files share a key
    texts.update({f"mail:{path.relative_to(tmp_path)}": path.read_text(errors="replace") for path in all_mail})
    scanned = [label for label in texts if label.startswith("mail:")]
    on_disk = [p for p in tmp_path.glob("*/mail/*") if p.is_file()]
    assert len(scanned) == len(all_mail) == len(on_disk), (len(scanned), len(all_mail), len(on_disk))
    reports = [t for label, t in texts.items() if label.startswith("mail:") and "details withheld" in t]
    print("EVIDENCE email files collected:", len(all_mail), "error reports:", len(reports))
    print("EVIDENCE captured lines:", {k: len(v.splitlines()) for k, v in texts.items() if not k.startswith("mail:")})
    print("EVIDENCE token prefixes searched:", sorted({t[:6] for t in secrets_used}))
    assert len(all_mail) >= 1 and len(reports) >= 1, "no error report was collected: the outbox was not read, the run is invalid"
    assert not any(ADMIN_ADDRESS not in t for label, t in texts.items() if label.startswith("mail:"))
    assert _scan(texts, secrets_used) == []
    assert "203.0.113" not in "".join(texts.values())
