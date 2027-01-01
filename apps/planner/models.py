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
    # TASK-036 (ADR-007 (6)): the plan's first step 1 start, a copy of the
    # fact the Claude money ledger holds as the set-aside's release time
    # (the ledger is the source of truth for money; this copy serves the
    # restore runbook). Nullable: a plan made before this column has none.
    first_start_at = models.DateTimeField(null=True)
    # TASK-037 (ADR-007 (6), komy's answer to open question 1): the random
    # reference of the plan's own set-aside entry (it means nothing outside
    # the ledger) and a copy of the time the plan's first Confirm kept it.
    # The ledger is the source of truth; the hourly tidy-up copies a missing
    # kept time back. Both are left out of `plans.find`'s read.
    set_aside_ref = models.UUIDField(null=True)
    kept_at = models.DateTimeField(null=True)
    # TASK-048 (ADR-021 (4), AC1): set at a new step 1 when the picture gate
    # says no key, not yet allowed or stopped, and never cleared: the plan
    # has no pictures for good and sets nothing aside for them. A flag, no
    # farmer data.
    no_pictures = models.BooleanField(default=False)
    objects = GuardedManager()

    class Meta:
        app_label = "planner"
        apps = PLANNER_MODELS


class Picture(models.Model):
    """One of a confirmed plan's 3 pictures (TASK-051, ADR-020): its state,
    attempt and, once made, its bytes. Planner database, registered like
    Plan so the platform-wide model list never sees it. It holds the hash of
    the picture key, never the key. It goes with its plan."""

    WANTED = "wanted"
    RUNNING = "running"
    MADE = "made"
    FAILED = "failed"
    STATES = [(WANTED, "wanted"), (RUNNING, "running"), (MADE, "made"), (FAILED, "failed")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan_id = models.UUIDField(db_index=True)
    number = models.PositiveSmallIntegerField()
    lang = models.CharField(max_length=2)
    state = models.CharField(max_length=10, choices=STATES)
    reason = models.CharField(max_length=20, blank=True, default="")
    attempt = models.PositiveIntegerField(default=1)
    # wanted again at a counted visit: only such an attempt may be paid from free room
    from_visit = models.BooleanField(default=False)
    attempt_ref = models.UUIDField(null=True)     # the running attempt's money hold
    generation = models.PositiveIntegerField(null=True)
    wanted_at = models.DateTimeField(default=clock.now)
    started_at = models.DateTimeField(null=True)
    ended_at = models.DateTimeField(null=True)
    key_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    image_format = models.CharField(max_length=10, blank=True, default="")
    size = models.PositiveIntegerField(default=0)
    data = models.BinaryField(null=True)
    model = models.CharField(max_length=100, blank=True, default="")
    # TASK-066: the hash of the house details sent for this picture, and whether
    # it is a remade step 2's new picture (paid under ADR-019's remake rule)
    details = models.CharField(max_length=64, blank=True, default="")
    remake = models.BooleanField(default=False)

    class Meta:
        app_label = "planner"
        apps = PLANNER_MODELS
        constraints = [models.UniqueConstraint(fields=["plan_id", "number"], name="planner_picture_one_each")]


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


class DailyLimitCount(models.Model):
    """The day's overall limit of new plans (TASK-056, FR-018, ADR-013), one
    row per East Africa Time day: how many new step 1 starts the locked money
    step let through to Claude (`starts`, never a Confirm) and how many new
    submits were turned away because the limit was reached. Platform database;
    a day and two numbers, nothing about any farmer, plan or address."""

    day = models.DateField(primary_key=True)
    starts = models.PositiveIntegerField(default=0)
    turned_away = models.PositiveIntegerField(default=0)


class AddressTurnAwayCount(models.Model):
    """New submits turned away by the limit of new plans a day from one
    internet address (TASK-057, DEC-015), one row per East Africa Time day.
    Platform database; a day and a number, no address. The per-address counts
    themselves are never stored."""

    day = models.DateField(primary_key=True)
    turned_away = models.PositiveIntegerField(default=0)


class ReportCount(models.Model):
    """komy's wrong-plan and harm reports (TASK-062, FR-013, FR-014), one row
    per East Africa Time month. Platform database; a month and two numbers,
    nothing about any farmer, plan or address."""

    month = models.DateField(primary_key=True)
    wrong_plan = models.PositiveIntegerField(default=0)
    harm = models.PositiveIntegerField(default=0)


class HarmPause(models.Model):
    """The harm pause (TASK-062, ADR-012): one row, made by the first harm
    report, with the time it opened. Open or resuming, no new plan, step 2 or
    picture starts. Platform database; a state and a time, no plan data."""

    OPEN = "open"
    RESUMING = "resuming"
    STATES = [(OPEN, "open"), (RESUMING, "resuming")]

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    state = models.CharField(max_length=10, choices=STATES)
    opened_at = models.DateTimeField()


class HarmTurnAwayCount(models.Model):
    """New submits turned away by the harm pause (TASK-062), one row per East
    Africa Time day. Platform database; a day and a number."""

    day = models.DateField(primary_key=True)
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


# ------------------------------------------------- the Claude money ledger
# TASK-036 (ADR-007, DEC-017 Option A). Every model below lives in the
# platform database (the router) and holds only random references, kinds,
# amounts, times, states and rates: never a token, a token hash, a plan id,
# an answer, an address or a text (RISK-211). The planner database keeps
# only the plan table. Amounts of open entries are US dollars and are
# converted at komy's current rate at every check, so a rate change
# re-values every open amount at once.

class ClaudeMonth(models.Model):
    """One East Africa Time month of Claude cost: the first day of the
    month and the Claude cost recorded so far in KES. The row is made by
    the first check after 00:00 on the 1st and locked by every admission
    (the one lock of ADR-007 (1))."""

    month = models.DateField(primary_key=True)
    recorded_kes = models.DecimalField(max_digits=18, decimal_places=6, default=0)


class ClaudeRate(models.Model):
    """The exchange rate history: komy's rate in KES for one US dollar and
    when it was set. The latest row is the rate: the row with the highest
    `id`, a number the database counts up on every insert, so "latest" is
    one row even when several rows share one `set_at`."""

    id = models.BigAutoField(primary_key=True)
    kes_per_usd = models.DecimalField(max_digits=12, decimal_places=4)
    set_at = models.DateTimeField(default=clock.now)


class ClaudeSettings(models.Model):
    """The recorded money-settings fingerprint (ADR-007 (1) step (1)): one
    row. Every admission compares the running process's fingerprint with
    it; the re-sizing step that changes it is a later task."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    fingerprint = models.CharField(max_length=64)
    recorded_at = models.DateTimeField(default=clock.now)


class ClaudeEntry(models.Model):
    """One hold or set-aside of the Claude pot, in US dollars, under a
    random reference. `release_at` is the set-aside's release time (the
    plan's first start plus 7 days); a hold has none."""

    HOLD = "hold"
    SET_ASIDE = "set_aside"
    KINDS = [(HOLD, "hold"), (SET_ASIDE, "set aside")]
    OPEN = "open"
    SETTLED = "settled"
    RELEASED = "released"
    STATES = [(OPEN, "open"), (SETTLED, "settled"), (RELEASED, "released")]

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=12, choices=KINDS)
    state = models.CharField(max_length=12, choices=STATES, default=OPEN)
    usd = models.DecimalField(max_digits=14, decimal_places=6)
    release_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=clock.now)
    closed_at = models.DateTimeField(null=True)


class ClaudeCost(models.Model):
    """One recorded Claude cost, kept with the rate it was converted at
    (FR-008 oracle (8)): dollars, rate, KES, the month it was recorded in
    and when."""

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    month = models.DateField()
    usd = models.DecimalField(max_digits=14, decimal_places=6)
    kes_per_usd = models.DecimalField(max_digits=12, decimal_places=4)
    kes = models.DecimalField(max_digits=18, decimal_places=6)
    recorded_at = models.DateTimeField(default=clock.now)


class ClaudeEvent(models.Model):
    """One release fact of a set-aside (TASK-037): that it was kept by a
    Confirm, or released by the locked step, the hourly job, a delete or a
    shown step 2, with the time and how many seconds past its release time
    the release came (a kept set-aside has none). Platform database; random
    references, a kind, a time and a number only (RISK-211): no plan data.
    It is the source of the kept time the plan row copies, and of the
    building team's release counts and latest lateness."""

    KEPT = "kept"
    BY_LOCKED_STEP = "released_locked_step"
    BY_JOB = "released_job"
    BY_DELETE = "released_delete"
    BY_SHOWN = "released_shown"
    KINDS = [(KEPT, "kept"), (BY_LOCKED_STEP, "released by a locked step"),
             (BY_JOB, "released by the hourly job"), (BY_DELETE, "released by a delete"),
             (BY_SHOWN, "released once step 2 was shown")]

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry_ref = models.UUIDField(db_index=True)
    kind = models.CharField(max_length=24, choices=KINDS)
    at = models.DateTimeField(default=clock.now)
    late_seconds = models.PositiveIntegerField(null=True)


class ClaudeTidyRun(models.Model):
    """One hourly run's money tidy-up counts and whether the planner database
    answered (TASK-038, ADR-007 (6), design flow 7). Platform database; a
    random reference, a time, numbers and a yes/no only (RISK-211): no plan
    data. Written only by the hourly job; no pruning in this task."""

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    at = models.DateTimeField(default=clock.now)
    planner_reached = models.BooleanField(default=True)
    due_released = models.PositiveIntegerField(default=0)
    holds_recorded = models.PositiveIntegerField(default=0)
    orphans_released = models.PositiveIntegerField(default=0)
    shown_released = models.PositiveIntegerField(default=0)
    entries_deleted = models.PositiveIntegerField(default=0)
    cleared = models.PositiveIntegerField(default=0)
    deleted = models.PositiveIntegerField(default=0)


class ClaudeDrawLink(models.Model):
    """The draw of a step 2 attempt whose settle failed (TASK-038 pass 2,
    review finding 1): from the hold left open to the set-aside it drew from,
    and what the set-aside itself gave (dollars). Written only when
    `keep_draw_open` restores the set-aside, read and removed only by the
    hourly tidy-up, which takes the drawn amount off the restored set-aside
    when it records the hold, so the pot is not over-reserved. Platform
    database; two random references and an amount (RISK-211): no plan data."""

    hold_ref = models.UUIDField(primary_key=True, editable=False)
    set_aside_ref = models.UUIDField(editable=False)
    usd = models.DecimalField(max_digits=14, decimal_places=6)


class ClaudeDay(models.Model):
    """One East Africa Time day of the Claude pot's two facts that nothing
    else records (TASK-039, FR-008, design "Observability"): whether the pot
    paused new plans that day, by set-asides or by recorded cost (a day can
    carry both), and how many late confirmations passed (a new kept
    set-aside was made) or were turned away. Platform database; a day, two
    yes/no flags and two numbers only (RISK-211): no plan data. Written only
    on the pause path and the late-check path, never on an ordinary start,
    open or Confirm."""

    day = models.DateField(primary_key=True)
    paused_by_set_asides = models.BooleanField(default=False)
    paused_by_cost = models.BooleanField(default=False)
    late_passed = models.PositiveIntegerField(default=0)
    late_turned_away = models.PositiveIntegerField(default=0)


class PictureCompany(models.Model):
    """The picture company's one platform-database row (TASK-048, ADR-021
    (2), (7), (8)): the launch time (written by SLICE-015, never here), the
    first real sending time (written once, in whole seconds UTC, by the first
    admission under "allowed"), and the time each of the two alerts was sent,
    so each fires once. Times and nothing else: no plan, farmer or picture
    data (RISK-211). The planner database's own launch record is a plain table
    made by migration 0016 and read by apps.planner.picture_status."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    launch_time = models.DateTimeField(null=True)
    first_sending_time = models.DateTimeField(null=True)
    near_alert_at = models.DateTimeField(null=True)
    stopped_alert_at = models.DateTimeField(null=True)


class ResultMark(models.Model):
    """TASK-063 (ADR-007 (3), (4), (6)): what a harm pause did to one plan's
    set-asides, under their own random reference. `pending`: a step 1 start
    whose result is not settled yet (removed by its settle); `held`: a step 1
    result held until the resume (its set-asides carry no release time, and are
    not kept by a Confirm); `held_step2`: a step 2 result held (its set-aside
    stays kept); `kept_in_pause`: a Confirm pressed during a pause kept the
    set-asides. TASK-064: `withdrawn`, a finding withdrew a Confirm kept during
    a pause; written with `held`, which the resume clears, and staying after it.
    The ledger side is the truth; the plan row holds a copy.
    Platform database; a random reference, a kind and a time only
    (RISK-211): no plan data."""

    PENDING = "pending"
    HELD = "held"
    HELD_STEP2 = "held_step2"
    KEPT_IN_PAUSE = "kept_in_pause"
    WITHDRAWN = "withdrawn"
    KINDS = [(PENDING, "not settled yet"), (HELD, "held until resume"),
             (HELD_STEP2, "step 2 held"), (KEPT_IN_PAUSE, "kept during a pause"),
             (WITHDRAWN, "Confirm withdrawn by a finding")]

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry_ref = models.UUIDField(db_index=True)
    kind = models.CharField(max_length=16, choices=KINDS)
    at = models.DateTimeField(default=clock.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entry_ref", "kind"], name="planner_resultmark_one_each")]


class HarmFinding(models.Model):
    """TASK-064 (FR-014, ADR-012 (3b)): what komy found after a harm report,
    a record of its own that ends no pause. `versions` holds the table versions
    found wrong, each {table, version, fingerprint}; empty means no table value
    was found wrong. A version once named stays found wrong. Platform database;
    a time and table versions only: no plan or farmer data."""

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(default=clock.now)
    versions = models.JSONField(default=list)


class ResumeRun(models.Model):
    """TASK-065 (ADR-012, design flow 9): the latest resume's progress: one row
    with the table versions recorded when its steps started, as
    [table, version, fingerprint] lists, and when the pause ended (empty while
    it is not finished). Platform database; table versions and times only."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    versions = models.JSONField(default=list)
    admitted_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True)


# ------------------------------------------------------- the picture pot
# TASK-049 (ADR-019). Platform database (the router). Random references,
# kinds, KES amounts, times and states only (RISK-211): no plan data. Every
# write takes the Claude pot's month-row lock (apps.planner.claude_money).

class PictureMonth(models.Model):
    """One East Africa Time month of the picture pot: the budget in force and
    the picture cost recorded so far, in KES."""

    month = models.DateField(primary_key=True)
    budget_kes = models.DecimalField(max_digits=18, decimal_places=6)
    recorded_kes = models.DecimalField(max_digits=18, decimal_places=6, default=0)


class PictureEntry(models.Model):
    """One picture set-aside, in KES. A set-aside carries the same
    random reference and release time as the plan's Claude set-aside; a kept
    one has no release time; `shown_at` is set once its plan showed step 2."""

    SET_ASIDE = "set_aside"
    KINDS = [(SET_ASIDE, "set aside")]
    OPEN = "open"
    RELEASED = "released"
    STATES = [(OPEN, "open"), (RELEASED, "released")]

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=12, choices=KINDS)
    state = models.CharField(max_length=12, choices=STATES, default=OPEN)
    kes = models.DecimalField(max_digits=18, decimal_places=6)
    release_at = models.DateTimeField(null=True)
    shown_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=clock.now)
    closed_at = models.DateTimeField(null=True)


class PicturePass(models.Model):
    """One pass of the picture budget: the month, by how much, and when."""

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    month = models.DateField()
    kes = models.DecimalField(max_digits=18, decimal_places=6)
    at = models.DateTimeField(default=clock.now)


class PictureDay(models.Model):
    """One East Africa Time day of the picture pot: whether it paused new
    plans, and the late picture checks by outcome."""

    day = models.DateField(primary_key=True)
    paused = models.BooleanField(default=False)
    late_pictures = models.PositiveIntegerField(default=0)
    late_no_room = models.PositiveIntegerField(default=0)


class PictureSettings(models.Model):
    """The recorded picture money-settings fingerprint: one row, compared at
    every locked step and changed by the re-sizing step."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    fingerprint = models.CharField(max_length=64)
    recorded_at = models.DateTimeField(default=clock.now)


# ------------------------------------------------- making the pictures
# TASK-051 (ADR-019 (5), ADR-020 (1)). Platform database (the router).
# Random references, KES amounts, times, states, days and numbers only
# (RISK-211): no plan data.

class PictureHold(models.Model):
    """The hold of one picture attempt, in KES, drawn from the plan's
    set-aside rest (`from_rest`) or from free room. Open while the attempt
    runs; whoever closes it owns the attempt, so it is paid once."""

    OPEN = "open"
    CLOSED = "closed"
    STATES = [(OPEN, "open"), (CLOSED, "closed")]

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    set_aside_ref = models.UUIDField(null=True)
    from_rest = models.BooleanField(default=False)
    # TASK-066: the part of a remake's hold taken from the rest, the other part
    # from free room; empty for every other hold (all rest or all free room)
    rest_kes = models.DecimalField(max_digits=18, decimal_places=6, null=True)
    state = models.CharField(max_length=8, choices=STATES, default=OPEN)
    # set just before the request goes: an open hold without it paid for nothing
    started = models.BooleanField(default=False)
    kes = models.DecimalField(max_digits=18, decimal_places=6)
    cost_kes = models.DecimalField(max_digits=18, decimal_places=6, null=True)
    estimated = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=clock.now)
    closed_at = models.DateTimeField(null=True)


class PictureLease(models.Model):
    """One taken call slot: its hold, the worker start and loop generation
    that took it, and when it expires."""

    hold_ref = models.UUIDField(primary_key=True, editable=False)
    worker = models.UUIDField()
    generation = models.PositiveIntegerField()
    started_at = models.DateTimeField()
    expires_at = models.DateTimeField()


class PictureLoop(models.Model):
    """The one picture loop: its current generation, the generation that
    last wrote the heartbeat, the heartbeat, and until when a lasting
    refusal stops new admissions."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    generation = models.PositiveIntegerField(default=0)
    beaten = models.PositiveIntegerField(default=0)
    heartbeat_at = models.DateTimeField(default=clock.now)
    lasting_until = models.DateTimeField(null=True)


class PictureCount(models.Model):
    """How many pictures of one East Africa Time day had one outcome."""

    ref = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    day = models.DateField()
    outcome = models.CharField(max_length=20)
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["day", "outcome"], name="planner_picturecount_day")]


class RemakeCount(models.Model):
    """Remake attempts a day that reached the AI (TASK-066, FR-012), one row
    per East Africa Time day. Platform database; a day and a number, nothing
    about any farmer or plan."""

    day = models.DateField(primary_key=True)
    count = models.PositiveIntegerField(default=0)
