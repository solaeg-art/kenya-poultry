"""TASK-015 (T-033) AC7, the migration half: the new migration only adds
(two platform-database tables, nothing existing changed), the planner
database sees no schema statement, the earlier migrations are byte for
byte what they were at 593bcaf, and the models match the migrations.
Made-up data only (CON-004).
"""
import hashlib
import io
import re
from pathlib import Path

import pytest
from django.core.management import call_command
from django.db import connections, migrations

from apps.planner.apps import plan_in_migration_state
from apps.planner.models import LimitsCheckStatus, LimitsCount
from apps.planner.routers import PlannerRouter

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

ROOT = Path(__file__).resolve().parent.parent
PINNED = {
    "apps/planner/migrations/0001_arrangement_and_counts.py":
        "fcdd7cc588a4845d28dcba1276d4b6a4f67159e5d27d409aebc9225de3d1ec8d",
    "apps/planner/migrations/0002_plan.py":
        "3a2c958037e18a401d8834d8742c3ca2e4678198a2e3fd1d08dabdd8d5a6c287",
    "apps/planner/migrations/0003_plan_outputs.py":
        "7e2eb4b9949d643c205b2d1b3122b2a7d8ee5fa5b542d7b2578f0207ec877daa",
    "apps/planner/migrations/0004_outcome_counts_and_plan_times.py":
        "5f48017366a0c94729ce244d83012ca4ea0b2616c136603d06db8a9b4c782871",
    "apps/planner/migrations/0005_planner_database_rights.py":
        "705fd96ed35a20eecc3267ad7087ceb3282f839aa95eabdfda11c0e9c6fcde18",
}
NEW = "0006_limits_check_and_counts"


def test_the_earlier_migrations_are_byte_for_byte_unchanged():
    for name, digest in PINNED.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    core = b"".join((ROOT / f"apps/core/migrations/{n}").read_bytes()
                    for n in ("0001_initial.py", "0002_protections_and_release1.py", "__init__.py"))
    # the platform's own two migrations, in file order
    assert hashlib.sha256(core).hexdigest() == (
        "1fe0ab9d1a21bea32aea4d24d58075ff8806296dcd0cdc89cbcacbac06a6fe5b")
    assert sorted(p.name for p in (ROOT / "apps/core/migrations").glob("*.py")) == [
        "0001_initial.py", "0002_protections_and_release1.py", "__init__.py"]


def test_the_new_migration_only_creates_the_two_platform_tables():
    from importlib import import_module

    module = import_module(f"apps.planner.migrations.{NEW}")
    operations = module.Migration.operations
    assert [type(op) for op in operations] == [migrations.CreateModel, migrations.CreateModel]
    assert sorted(op.name for op in operations) == ["LimitsCheckStatus", "LimitsCount"]
    assert module.Migration.dependencies == [("planner", "0005_planner_database_rights")]
    router = PlannerRouter()
    assert router.allow_migrate("default", "planner", model_name="LimitsCheckStatus") is True
    assert router.allow_migrate("planner", "planner", model_name="LimitsCheckStatus") is False
    assert router.allow_migrate("default", "planner", model_name="LimitsCount") is True
    assert router.allow_migrate("planner", "planner", model_name="LimitsCount") is False
    assert router.db_for_write(LimitsCheckStatus) == router.db_for_read(LimitsCount) == "default"


def _sqlmigrate(database):
    out = io.StringIO()
    call_command("sqlmigrate", "planner", NEW, database=database, stdout=out)
    return out.getvalue()


def test_sqlmigrate_on_the_platform_database_shows_only_create_table_statements():
    text = _sqlmigrate("default")
    statements = [line.strip() for line in text.splitlines() if line.strip()
                  and not line.strip().startswith("--")]
    assert statements[0] == "BEGIN;" and statements[-1] == "COMMIT;"
    body = " ".join(statements[1:-1])
    assert len(re.findall(r"\bCREATE TABLE\b", body)) == 2
    for word in ("DROP", "RENAME", "UPDATE", "DELETE", "INSERT", "ALTER TABLE", "TRUNCATE"):
        assert word not in body, word
    assert '"planner_limitscheckstatus"' in body and '"planner_limitscount"' in body
    print("sqlmigrate planner", NEW, "--database default\n" + text)


def test_sqlmigrate_on_the_planner_database_shows_only_the_transaction_wrapper():
    text = _sqlmigrate("planner")
    statements = [line.strip() for line in text.splitlines() if line.strip()]
    schema = [s for s in statements if not s.startswith("--") and s not in ("BEGIN;", "COMMIT;")]
    assert schema == [], schema
    print("sqlmigrate planner", NEW, "--database planner\n" + text)


def _check(*labels):
    out = io.StringIO()
    code = 0
    try:
        with plan_in_migration_state():
            call_command("makemigrations", *labels, "--check", "--dry-run", stdout=out)
    except SystemExit as exc:
        code = exc.code if exc.code is not None else 0
    return code, out.getvalue()


def test_makemigrations_check_reports_no_changes():
    assert _check()[0] == 0
    code, text = _check("planner")
    assert code == 0 and "No changes" in text


@pytest.mark.parametrize("model", [LimitsCheckStatus, LimitsCount])
def test_the_new_tables_exist_on_the_platform_database_only_and_match_the_models(model):
    table = model._meta.db_table
    with connections["default"].cursor() as cursor:
        columns = {c.name for c in connections["default"].introspection.get_table_description(cursor, table)}
        assert columns == {f.column for f in model._meta.fields}
    with connections["planner"].cursor() as cursor:
        assert table not in connections["planner"].introspection.table_names(cursor)
