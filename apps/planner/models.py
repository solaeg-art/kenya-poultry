"""Planner models (ADR-002, ADR-008).

The plan row lives in the planner database; the arrangement record and
the daily invalid-input count live in the platform database and hold
nothing about any farmer. The router (apps.planner.routers) sends each
model to its own database, and the migration files follow the same
split. No identity column: every primary key is explicit.

The plan model registers in the planner module's own model registry, not
the platform-wide one. Why: the existing build tests enumerate every
registered model and every database alias that has migrations (for
example tests/test_content_reader_trace.py's snapshot of every table, and
the makemigrations --check of tests/test_content_backoffice.py), and the
existing tests never change (CON-001, S3). A plan model on the planner
database would make those tests read the planner alias, which they do
not allow. The plan model is therefore a real model on the planner
database that the platform-wide enumeration does not see; its table is
created by its migration exactly like any other planner model, and the
router treats it exactly like any other planner model.

Django's migration check sees this model only while migration commands
run (makemigrations, migrate; apps.planner.apps, owner decision (a),
T-026), so a change to it is written as a normal "makemigrations planner"
migration. tests/test_planner_migration_check.py fails when the migrations
and this model disagree, and tests/test_planner_plan.py's
test_plan_migrations_build_exactly_the_plan_models_columns also compares
every column.
"""
import uuid

from django.apps.registry import Apps
from django.db import models

from apps.core import clock
from apps.core.guard import GuardedManager

# The planner module's own model registry: the plan model registers here.
PLANNER_MODELS = Apps()


class Plan(models.Model):
    """One planner plan row: the farmer's inputs and the state of the
    request, identified only by the SHA-256 hash of the form token. The
    token itself is never stored or logged. TASK-006 extends this shape
    with the rule outputs, the result text and its table versions."""

    STATE_WRITING = "writing"
    STATE_PRELIMINARY = "preliminary"
    # TASK-027: "confirming" is a step 2 attempt running on a step 1 plan;
    # "step2" is the full plan. Step 1's own state keeps its stored value.
    # Step 2 adds no column: once a plan is step 2, `outputs` holds step 2's
    # outputs (apps/planner/step2.py, which carries step 1's recomputed
    # outputs as "base"), `result` its checked text and `tables_used` the
    # table versions it used; until then they hold step 1's, so an existing
    # plan reads as step 1 (the plan stays one row, S10).
    STATE_CONFIRMING = "confirming"
    STATE_STEP2 = "step2"
    STATES = [(STATE_WRITING, "writing"), (STATE_PRELIMINARY, "preliminary"),
              (STATE_CONFIRMING, "confirming"), (STATE_STEP2, "step2")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    token_hash = models.CharField(max_length=64, unique=True)
    state = models.CharField(max_length=20, choices=STATES)
    inputs = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=clock.now)
    updated_at = models.DateTimeField(default=clock.now)
    last_visit = models.DateTimeField(default=clock.now)
    # TASK-006 (packet Migration line): the rule outputs, the result text
    # with the version and fingerprint of every table used, and the
    # running attempt with its start. Still no identity column and no
    # account, party, phone, role or session id (FR-013).
    outputs = models.JSONField(default=dict)
    result = models.TextField(default="")
    tables_used = models.JSONField(default=list)
    attempt = models.PositiveIntegerField(default=1)
    attempt_started_at = models.DateTimeField(null=True)
    objects = GuardedManager()

    class Meta:
        app_label = "planner"
        apps = PLANNER_MODELS


class Arrangement(models.Model):
    """The recorded Anthropic keeping arrangement (ADR-008): one row, one
    of two values. The form's notice shows the sentence of this value.
    Platform database; set by a release that carries komy's record."""

    STANDARD = "standard_30_day"
    ZERO = "zero_retention"
    VALUES = [(STANDARD, "standard 30-day keeping"), (ZERO, "zero data retention")]

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    value = models.CharField(max_length=20, choices=VALUES)


class InvalidInputCount(models.Model):
    """How many submits a day were refused because their inputs did not
    fit the rules (FR-009, AC3). Shared with TASK-009's counters page.
    Platform database; holds a day and a number, nothing else."""

    day = models.DateField(primary_key=True)
    count = models.PositiveIntegerField(default=0)


class OutcomeCount(models.Model):
    """How many plans a day were asked for (requested), withheld by the
    check, not made (no answer, error or refusal) and turned away by the
    four-calls limit (TASK-007; TASK-009 shows them). Platform database;
    a day and four numbers, nothing about any farmer or plan."""

    day = models.DateField(primary_key=True)
    requested = models.PositiveIntegerField(default=0)
    withheld = models.PositiveIntegerField(default=0)
    not_made = models.PositiveIntegerField(default=0)
    turned_away = models.PositiveIntegerField(default=0)


class Step2Count(models.Model):
    """How many plans a day first became step 2 (TASK-027, FR-010): raised
    once for each plan when its Confirm attempt ends in step 2, never again
    for a second press or a reopened plan, and kept when the plan is
    deleted. Platform database; a day and a number, nothing about any
    farmer or plan."""

    day = models.DateField(primary_key=True)
    count = models.PositiveIntegerField(default=0)


class TableErrorCount(models.Model):
    """How many times a day a plan hit a table problem (TASK-022, ADR-017
    (10)): a gap in a table, or the three cases out of order at run time.
    Kept apart from the four outcome kinds, which keep their shape.
    Platform database; a day and a number, nothing about any farmer."""

    day = models.DateField(primary_key=True)
    count = models.PositiveIntegerField(default=0)


class PlanTimeBucket(models.Model):
    """The plan-time histogram: how many plans took this many whole
    seconds from submit to page (TASK-007). Platform database; no plan
    id, no date, no input."""

    second = models.PositiveIntegerField(primary_key=True)
    count = models.PositiveIntegerField(default=0)
