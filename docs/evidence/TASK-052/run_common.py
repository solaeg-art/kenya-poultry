"""Shared set-up of the two local TASK-052 runs (not pytest tests; CI has no Chromium): databases of their own,
a gunicorn server with the planner switched on, and made-up plans made through the public addresses. Made-up
data only (CON-004); the picture and AI stand-ins; no key and no outbound connection.

Run from the repository root with NAKURU_ENV_FILE naming a local env file with synthetic credentials."""
import os
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from decimal import Decimal
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
os.environ["NAKURU_DB_NAME"] = "nakuru_t052_run"
os.environ["NAKURU_DB_PLANNER_NAME"] = "nakuru_t052_run_planner"
os.environ["NAKURU_PLANNER_PUBLIC"] = "on"

from config import envfile  # noqa: E402

envfile.load()


def _databases():
    import psycopg

    admin = psycopg.connect(
        host=os.environ.get("NAKURU_DB_HOST", "localhost"), port=os.environ.get("NAKURU_DB_PORT", "5432"),
        dbname="postgres", user=os.environ["NAKURU_DB_OWNER_USER"], password=os.environ["NAKURU_DB_OWNER_PASSWORD"],
        autocommit=True)
    for name in (os.environ["NAKURU_DB_NAME"], os.environ["NAKURU_DB_PLANNER_NAME"]):
        admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()


def setup():
    _databases()
    import django

    django.setup()
    from django.core.management import call_command

    from apps.core import clock
    from apps.planner.models import ClaudeRate

    call_command("migrate", database="default", verbosity=0)
    call_command("migrate", database="planner", verbosity=0)
    ClaudeRate.objects.create(kes_per_usd=Decimal("100"), set_at=clock.now())


def serve(log_path, app="config.wsgi:application"):
    with socket.socket() as found:
        found.bind(("127.0.0.1", 0))
        port = found.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": f"{ROOT}{os.pathsep}{HERE}"}
    log = open(log_path, "wb")
    server = subprocess.Popen(
        [sys.executable, "-m", "gunicorn", app, "--bind", f"127.0.0.1:{port}", "--threads", "4",
         "--timeout", "120", "--log-level", "debug"], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://localhost:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/planner/en/", timeout=2)
            return server, base
        except OSError:
            time.sleep(0.2)
    raise SystemExit("gunicorn did not start")


def fetch(base, path, data=None, headers=None):
    """(status, headers, body)."""
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    request = urllib.request.Request(base + path, data=body, headers=headers or {})
    with urllib.request.urlopen(request, timeout=130) as answer:
        return answer.status, dict(answer.headers), answer.read()


def make_plan(base, lang):
    """A made-up plan through the form and submit addresses: its token."""
    from tests.planner_plan_fixtures import BASE

    page = fetch(base, f"/planner/{lang}/")[2].decode()
    token = re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)
    fetch(base, f"/planner/{lang}/submit/", {**BASE, "form_token": token})
    return token


def pictures_in(page):
    return re.findall(r'<img src="(/planner/pic/[0-9a-f]{32}/)"', page)
