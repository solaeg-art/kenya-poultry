# TASK-011 evidence: planner migrations match the planner models

Base-sha 3d1aca6. Made-up data only. Method chosen (owner decision (a)): a
small hook in `apps/planner/apps.py` adds the plan model to the migration
state Django builds for `makemigrations` / `migrate` (the two commands that build a model state; the
command is the first non-option argument, as Django finds it) and, when
the guard test asks explicitly, for that test (`plan_in_migration_state()`).
Nothing else changes: Plan stays in the planner module's own registry and out
of the platform-wide model list. `Arrangement.id` gets `editable=False`, as
0001 declares. No new migration is needed, so no table, column, index or
constraint changes anywhere.

## 1. Check output

Base-sha, `python manage.py makemigrations planner --check --dry-run -v3`
(exit 1):

    Migrations for 'planner':
      apps/planner/migrations/0005_delete_plan_alter_arrangement_id.py
        - Delete model Plan
        ~ Alter field id on arrangement
    operations: DeleteModel(name='Plan'); AlterField(model_name='arrangement', name='id', ...)

Final head (CI settings), both exit 0:

    makemigrations --check --dry-run            -> No changes detected
    makemigrations planner --check --dry-run    -> No changes detected in app 'planner'

Guard: `tests/test_planner_migration_check.py` (new). Against the Base-sha
tree it cannot even start (the hook does not exist; ImportError), and the
base command above shows the disagreement it protects against. At head
`test_the_check_sees_a_new_plan_field` adds a made-up Plan field without a
migration and shows the check reports it, then shows it clean again.

## 2. Statements each new migration runs

No new migration (none needed), so `sqlmigrate` has nothing to print.
`apps/planner/migrations/0001` to `0004` are untouched (see `git diff`).

## 3. Upgrade run (scripted, scratch databases scr_main / scr_planner, dropped afterwards)

Base-sha copy: `migrate`, `create_planner_database`, `migrate --database
planner`; 6 made-up plans and the arrangement row (1, standard_30_day).
Then the head tree: `migrate`, `migrate --database planner`, hourly job.

    before: plan count 6, md5 of all plan rows e8ff90da7b8593bc6d1ca0ab937ee663, arrangement 1|standard_30_day
    after : plan count 6, md5 of all plan rows e8ff90da7b8593bc6d1ca0ab937ee663, arrangement 1|standard_30_day
    "have changes that are not yet reflected in a migration" lines in deploy output: base 1 (control), head 0
    both migrate runs at head: "No migrations to apply."
    job run_due(only planner_sweep): {'planner_sweep': True}; row: planner_sweep|t|{"cleared": 0, "deleted": 0}

## 4. Fresh build (head): `create_planner_database` then `migrate --database planner`

    public | django_migrations | table
    public | planner_plan      | table        (no other table)

    planner_plan columns: id uuid, token_hash varchar(64) unique, state varchar(20), inputs jsonb,
    created_at / updated_at / last_visit timestamptz, outputs jsonb, result text, tables_used jsonb,
    attempt integer (check >= 0), attempt_started_at timestamptz null; all others not null.

Automated: `test_built_table_has_exactly_the_models_columns` (all five planner
models, name, type, null, unique) and
`test_planner_database_holds_only_the_plan_table_and_the_record`. Plans
being made, opened and deleted by the hourly job on the built database is
covered by the existing tests/test_planner_plan.py and tests/test_planner_job.py.
Defaults are Python-side in Django (the database holds none), so the model
default is not a column property; tests/test_planner_plan.py's own check still compares it.

## 5. Suite

Command (full CI command, final head, pass 2):

    NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -p no:cacheprovider

Result: 981 passed, 4 skipped in 244.53s (0:04:04)
(Python 3.13.18, pytest 9.2.0, Django 5.2.19, PostgreSQL 16. Base main CI at
3d1aca6 reported 968 passed, 5 skipped; the difference is the 12 new test ids
plus one environment-dependent test that runs here (981 = 968 + 12 + 1). Branch not pushed, so no
CI run id.)

## 6. Scratch forward-path proof (F-029)

Throwaway copy of the head tree, scratch databases:

    add Plan.made_up_note = CharField(max_length=10, default="")
    makemigrations planner --check --dry-run -> "+ Add field made_up_note to plan", exit 1
    makemigrations planner -n made_up_note   -> 0005_made_up_note.py created
    sqlmigrate planner 0005 --database planner -> ALTER TABLE "planner_plan" ADD COLUMN "made_up_note" varchar(10) DEFAULT '' NOT NULL; ...DROP DEFAULT
    migrate --database planner               -> Applying planner.0005_made_up_note... OK
    makemigrations --check --dry-run         -> No changes detected, exit 0

The copy and the scratch databases were deleted; nothing of it is committed.

## 7. Test changes

Only a new file, tests/test_planner_migration_check.py. No existing test
changed (tests/test_planner_plan.py unchanged and passing). Existing
tests/test_content_reader_trace.py and tests/test_content_backoffice.py
are unchanged and pass: `test_plan_stays_out_of_the_platform_wide_model_list`
also checks Plan is not in the platform-wide list.

Known stale comment in a protected file: tests/test_planner_plan.py:451-454
still says "makemigrations never sees it". It is byte-identical by constraint
and no longer true; models.py's docstring now states the current rule.

## 8. Finished tasks at the final head

`git diff --name-status 3d1aca6 <final head, working tree of branch t-026-i002-task011>`:

    M  apps/planner/apps.py
    M  apps/planner/models.py
    A  docs/evidence/TASK-011-evidence.md
    A  tests/test_planner_migration_check.py

What changed in apps/planner/models.py: only `Arrangement.id` gained
`editable=False` (the state 0001 already declares, no database effect) and
the module docstring was reworded (the sentence that said makemigrations
never sees Plan now says it sees Plan only while migration commands run).
No field, token code, hashing or plan logic changed. Changed in
apps/planner/apps.py: the migration-command-only switch (new code; the
existing `ready()` log install is unchanged and runs first).

Automated criteria: the full CI suite above is the proof (section 5).

Non-automated criteria (evidence held by this implementer's run; the named
capacity records the result):

| Criterion | Relies on | Changed? | Re-check | Who |
| --- | --- | --- | --- | --- |
| TASK-004 AC6 | apps/numreader/forms_set/sw.json, tests/test_numreader_forms.py | no | none, holds | |
| TASK-006 AC2, AC3, AC7 | rule tables and plan code under apps/planner/, templates/planner/, existing wording.json entries | apps/planner/apps.py (app startup only; no rule, table, plan code or wording) and models.py (docstring, Arrangement.id editable flag) | none beyond the suite; no rule file, plan-page template or wording entry changed. The lead decides whether komy re-inspects under a strict reading of "plan code under apps/planner/" | lead decision 2026-12-09: not re-inspected — the handoff's enumerated trigger (wording entry, plan file, rule file, plan-page template) did not fire; verified by reviewer pass 2 |
| TASK-007 AC6 | web process, 4 slots, budget | apps.py is planner code other than models.py and migrations, so rerun once | RERUN DONE, see below | this implementer (tester holds) |
| TASK-007 AC7 | AI client, time budget, stand-in | no (client.py, standin.py untouched) | none; it also ran in the same timed run: p95 54.4s against 60s | |
| TASK-007 AC4 (inspection) | client.py, standin.py, planner entries of config/settings/base.py | no | none, holds | |
| TASK-007 AC5 (inspection) | config/settings/*, tests/settings_task008_local.py, client.py | no | none, holds | |
| TASK-008 AC4 (inspection) | token making in views.py, hashing in plans.py, the plan model in models.py | views.py and plans.py no; models.py yes (exactly: Arrangement.id editable=False and the docstring; the Plan class is byte-identical) | [x] komy (architect) re-inspected the plan model in models.py at this head, 2026-12-09: "Content, no concerns (Recommended)" | komy (product-owner/architect); tester holds evidence |
| TASK-008 AC5 | planner views, redaction filter, logging settings | no (apps.py `ready()` still calls logs.install() unchanged) | none, holds | |

TASK-007 AC6 rerun (once, at this head), command:

    NAKURU_PLANNER_TIMED_RUNS=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_concurrency.py --create-db -v -rA -s

    AC6: 4 running; 8 fifth submits turned away in 0.04s at most
    AC6: a stand-in that never answers ended in the busy message after 90.1s
    AC7: 40 plans; delays 12.7-54.6s; p95 54.4s against NFR-002's 60s (within)
    18 passed in 510.53s

(The hold-and-turn-away and 90-second-end figures match the criterion: 4 held,
fifth turned away at once, end at about 90 seconds against the 95-second limit.)
