"""T-026 (I-002 TASK-011): the planner's models and migration history agree.

Django's own check (makemigrations --check) must find no difference for the
planner app, the plan model included (it lives in the planner module's own
registry; apps.planner.apps.plan_in_migration_state makes migration
commands see it). A fresh build must give exactly the models' columns.
Made-up data only (CON-004).
"""
import io

import pytest
from django.apps import apps as global_apps
from django.core.management import call_command
from django.db import connections, router

from apps.planner.apps import command_name, plan_in_migration_state
from apps.planner.models import (
    Arrangement, InvalidInputCount, OutcomeCount, Plan, PlanTimeBucket)

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])


def _run_check(*labels):
    out = io.StringIO()
    code = 0
    try:
        with plan_in_migration_state():
            call_command("makemigrations", *labels, "--check", "--dry-run", stdout=out)
    except SystemExit as exc:
        code = exc.code if exc.code is not None else 0
    return code, out.getvalue()


def test_planner_migrations_match_the_models():
    code, text = _run_check("planner")
    assert code == 0, f"the planner migrations do not match the models:\n{text}"
    assert "No changes" in text, text


def test_every_app_migrations_match_the_models():
    code, text = _run_check()
    assert code == 0, f"migrations do not match the models:\n{text}"


def test_the_check_sees_a_new_plan_field():
    """The guard has teeth: a plan field without a migration is detected."""
    from django.db import models

    field = models.IntegerField(default=0)
    field.contribute_to_class(Plan, "made_up_field")
    try:
        code, text = _run_check("planner")
    finally:
        Plan._meta.local_fields.remove(field)
        Plan._meta._expire_cache()
        del Plan.made_up_field
    assert code != 0 and "made_up_field" in text, (code, text)
    code, text = _run_check("planner")
    assert code == 0, text


def test_plan_stays_out_of_the_platform_wide_model_list():
    assert Plan not in global_apps.get_models()
    assert Plan not in global_apps.get_models(include_swapped=True)


def _columns(alias, table):
    connection = connections[alias]
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, table)
        constraints = connection.introspection.get_constraints(cursor, table)
    unique = {
        c["columns"][0] for c in constraints.values()
        if c["unique"] and len(c["columns"]) == 1}
    return {
        col.name: (col.null_ok, col.name in unique) for col in description}


@pytest.mark.parametrize("model", [
    Plan, Arrangement, InvalidInputCount, OutcomeCount, PlanTimeBucket])
def test_built_table_has_exactly_the_models_columns(model):
    alias = router.db_for_read(model)
    expected = {}
    for field in model._meta.concrete_fields:
        expected[field.column] = (field.null, field.unique)
    built = _columns(alias, model._meta.db_table)
    assert set(built) == set(expected), (set(built), set(expected))
    connection = connections[alias]
    with connection.cursor() as cursor:
        description = {
            c.name: c for c in connection.introspection.get_table_description(
                cursor, model._meta.db_table)}
    for field in model._meta.concrete_fields:
        # the database holds the column's null flag and uniqueness
        assert description[field.column].null_ok == field.null, field.name
        kind = field.get_internal_type().replace("Positive", "")
        assert connection.introspection.get_field_type(
            description[field.column].type_code, description[field.column]
        ) == kind, (field.name, kind)
        assert built[field.column][1] == (field.unique or field.primary_key), field.name


def test_planner_database_holds_only_the_plan_table_and_the_record():
    connection = connections["planner"]
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    # TASK-048 (ADR-021 (2), (8)): the one-row picture launch record is the only other table
    assert tables == {Plan._meta.db_table, "django_migrations", "planner_picturelaunch", "planner_picture"}, tables


def test_the_command_is_found_the_way_django_finds_it():
    assert command_name(["manage.py", "migrate", "--noinput"]) == "migrate"
    assert command_name(["manage.py", "--settings=config.settings.test", "makemigrations"]) == "makemigrations"
    assert command_name(["manage.py", "--version"]) is None
    assert command_name(["manage.py"]) is None


def test_the_block_restores_django_exactly():
    from django.db.migrations.state import ProjectState

    before = ProjectState.__dict__["from_apps"]
    with plan_in_migration_state():
        assert ProjectState.__dict__["from_apps"] is not before
    assert ProjectState.__dict__["from_apps"] is before
