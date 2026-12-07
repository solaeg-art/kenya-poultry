"""TASK-009 AC2 launcher (stand-alone, outside the Python suite): starts a
local copy with the planner switch on, signs made-up roles in, and runs
width_check.js in the machine's own Chrome through Playwright. Run it with
the project's Python from the repository root, with nothing else using the
test databases:

    NAKURU_ENV_FILE=... python docs/evidence/TASK-009/run_width_check.py OUT_DIR [off]

Made-up data only (CON-004); no outbound connection; nothing is added to
the project's dependencies.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
os.environ.pop("NAKURU_PLANNER_PUBLIC", None)

import django  # noqa: E402

django.setup()

import psycopg  # noqa: E402
from django.conf import settings  # noqa: E402
from django.test.utils import setup_databases, setup_test_environment, teardown_databases  # noqa: E402

out_dir = Path(sys.argv[1]).resolve()
mode = sys.argv[2] if len(sys.argv) > 2 else "on"  # "off": the same pages with the switch off, for comparison
setup_test_environment()
cfg = settings.LEDGER
admin = psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres", user=cfg["OWNER_USER"],
                        password=cfg["OWNER_PASSWORD"], autocommit=True)
for name in (cfg["PRIMARY_DB"], cfg["COPY_DB"]):
    if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
        admin.execute(f'CREATE DATABASE "{name}"')
admin.close()
connections_config = setup_databases(verbosity=0, interactive=False)
status = 1
try:
    from django.conf import settings as live
    from django.test import Client

    from apps.core import clock
    from apps.parties.models import Account
    from tests import factories
    from tests.conftest import synthetic_number
    from tests.test_content_backoffice import komy_client
    from tests.test_planner_concurrency import Server
    from tests.test_task001_access import signed_in_client

    clock.reset()
    from apps.core.policy import Actor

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
        jar[role] = {live.SESSION_COOKIE_NAME: client.cookies[live.SESSION_COOKIE_NAME].value}
    cookie_file = out_dir / "cookies.tmp.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    cookie_file.write_text(json.dumps(jar))
    try:
        # transaction-free data is committed by autocommit here: the server sees it
        with Server(NAKURU_PLANNER_PUBLIC=mode) as server:
            base = f"http://localhost:{server.port}"
            status = subprocess.run(["node", str(Path(__file__).with_name("width_check.js")),
                                     base, str(cookie_file), str(out_dir), mode]).returncode
    finally:
        cookie_file.unlink(missing_ok=True)
finally:
    teardown_databases(connections_config, verbosity=0)
sys.exit(status)
