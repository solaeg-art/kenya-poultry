"""TASK-031 stand-alone runs: shared start-up (throwaway test databases, made-up data only).
Run from the repository root with the project's Python:
    NAKURU_ENV_FILE=... python docs/evidence/TASK-031/<script>.py
Nothing here is imported by the test suite; no outbound connection; no AI key."""
import json
import os
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
for key in ("NAKURU_PLANNER_PUBLIC", "PLANNER_PUBLIC", "NAKURU_PLANNER_STANDIN_DELAY",
            "NAKURU_PLANNER_STANDIN_MODE", "NAKURU_PLANNER_STANDIN_SEED"):
    os.environ.pop(key, None)

import django  # noqa: E402

django.setup()

import psycopg  # noqa: E402
from django.conf import settings  # noqa: E402
from django.test.utils import setup_databases, setup_test_environment, teardown_databases  # noqa: E402


def boot():
    """Create the throwaway test databases (as docs/evidence/TASK-009/run_recording.py does)."""
    setup_test_environment()
    cfg = settings.LEDGER
    admin = psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres", user=cfg["OWNER_USER"],
                            password=cfg["OWNER_PASSWORD"], autocommit=True)
    for name in (cfg["PRIMARY_DB"], cfg["COPY_DB"]):
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()
    config = setup_databases(verbosity=0, interactive=False)
    settings.PLANNER_PUBLIC = True
    return config


def finish(config):
    teardown_databases(config, verbosity=0)


def p95(values):
    ordered = sorted(values)
    return ordered[max(0, -(-95 * len(ordered) // 100) - 1)]


def summary(times):
    within = sum(1 for t in times if t <= 60)
    return {"count": len(times), "within_60s": within,
            "share_within_60s": round(within / len(times), 4) if times else None,
            "slowest_s": round(max(times), 1) if times else None,
            "p95_s": round(p95(times), 1) if times else None}


def emit(name, report):
    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    (Path(__file__).resolve().parent / name).write_text(text + "\n", encoding="utf-8")
