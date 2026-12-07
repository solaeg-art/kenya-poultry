"""TASK-009 AC2 and AC7 launcher (stand-alone, outside the Python suite).
Run from the root of a checkout (the working clone, or a clean scratch
checkout of original base 7d076b3) with the project's Python:

    NAKURU_ENV_FILE=... python <clone>/docs/evidence/TASK-009/run_recording.py OUT_DIR on|off [ENGINES]

It creates throwaway test databases, builds the same made-up roles and
data (komy, helper, supplier, pickup agrovet, one farmer and order),
signs them in, starts the unchanged compose web command's app on a free
port with the planner switch on or off, and runs record.js in each engine
(chromium: every page; firefox: the front page; 16 widths from 320 to 1280). Made-up data only; no
outbound connection; nothing is added to the project's dependencies.
"""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
for key in ("NAKURU_PLANNER_PUBLIC", "PLANNER_PUBLIC"):
    os.environ.pop(key, None)

import django  # noqa: E402

django.setup()

import psycopg  # noqa: E402
from django.conf import settings  # noqa: E402
from django.test.utils import setup_databases, setup_test_environment, teardown_databases  # noqa: E402

out_dir = Path(sys.argv[1]).resolve()
mode = sys.argv[2] if len(sys.argv) > 2 else "on"
engines = sys.argv[3].split(",") if len(sys.argv) > 3 else ["chromium", "firefox"]
setup_test_environment()
cfg = settings.LEDGER
admin = psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres", user=cfg["OWNER_USER"],
                        password=cfg["OWNER_PASSWORD"], autocommit=True)
for name in (cfg["PRIMARY_DB"], cfg["COPY_DB"]):
    if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
        admin.execute(f'CREATE DATABASE "{name}"')
admin.close()
config = setup_databases(verbosity=0, interactive=False)
status = 1
try:
    from django.test import Client

    from apps.core import clock
    from apps.core.policy import Actor
    from apps.parties.models import Account
    from tests import factories
    from tests.conftest import synthetic_number
    from tests.test_content_backoffice import komy_client
    from tests.test_task001_access import signed_in_client

    clock.reset()
    account = Account.objects.create_account(synthetic_number(), is_komy=True)
    komy = Actor(account_id=str(account.id), role="komy")
    world = factories.build_world(komy)
    jar = {}
    for role, client in (
        ("komy", komy_client(Client(), komy)),
        ("helper", signed_in_client(Client(), world.helper, "helper")),
        ("supplier", signed_in_client(Client(), world.supplier1, "supplier")),
        ("pickup", signed_in_client(Client(), world.agrovet1, "pickup")),
    ):
        jar[role] = {settings.SESSION_COOKIE_NAME: client.cookies[settings.SESSION_COOKIE_NAME].value}
    out_dir.mkdir(parents=True, exist_ok=True)
    cookie_file = out_dir / "cookies.tmp.json"
    cookie_file.write_text(json.dumps(jar))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test", "NAKURU_DB_NAME": "test_nakuru",
           "NAKURU_DB_PLANNER_NAME": "test_nakuru_planner", "NAKURU_PLANNER_PUBLIC": mode}
    server = subprocess.Popen([str(Path(sys.executable).parent / "gunicorn"), "config.wsgi",
                               "--bind", f"127.0.0.1:{port}", "--workers", "1"],
                              cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        base = f"http://localhost:{port}"
        for _ in range(80):
            try:
                if urllib.request.urlopen(base + "/", timeout=2).status == 200:
                    break
            except OSError:
                time.sleep(0.5)
        else:
            raise SystemExit("the server did not start")
        status = 0
        for engine in engines:
            scope = "all" if engine == "chromium" else "front"
            shots = out_dir / "screenshots" if mode == "on" else None
            command = ["node", str(HERE / "record.js"), base, str(cookie_file), str(out_dir / f"{engine}.json"),
                       engine, scope] + ([str(shots)] if shots else [])
            status |= subprocess.run(command).returncode
    finally:
        server.terminate()
        server.wait(timeout=20)
        cookie_file.unlink(missing_ok=True)
finally:
    teardown_databases(config, verbosity=0)
sys.exit(status)
