# TASK-012 evidence (T-028): database rights on the planner database

Base-sha 1edc74c. Branch t-028-i002-task012. Implementer's run, informational
(the tester's run is the independent evidence). Made-up data and made-up
passwords only; passwords are written as [REDACTED:secrets].

## 1. What changed

Three new files, nothing else:

- `apps/planner/migrations/0005_planner_database_rights.py`: one `RunSQL`, grants only.
- `tests/test_planner_rights.py`: 7 tests.
- `docs/evidence/TASK-012-evidence.md`: this file.

Statements run by the migration (`sqlmigrate planner 0005 --database planner`):

```
GRANT SELECT, INSERT, UPDATE, DELETE ON planner_plan TO nakuru_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO nakuru_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO nakuru_app;
```

`sqlmigrate planner 0005 --database default` shows `-- (no-op)` only: the router
sends a model-less migration to the planner database; on the platform database it
is recorded and runs nothing. No drop, rename, alter of a table, column, index or
constraint; no role created or changed (AC5). The planner table is named in the
grant (no "ALL TABLES"). The migration-record table `django_migrations` gets no
right for nakuru_app, by deliberate statement (F-038: no planner code reads it).
Sequences: `django_migrations_id_seq` is the only one; the default for future
sequences (USAGE, SELECT) is inside the ceiling and matches the platform database.

## 2. Tests (AC1, AC2)

New file run at the final head: `7 passed`.

Same file against a clean export of 1edc74c (`git archive 1edc74c`, test file
copied in, `--create-db`): `3 failed, 4 passed`:

- `test_the_planner_works_and_deletes_after_30_days_with_the_app_roles_rights_only`:
  `permission denied for table planner_plan` (InsufficientPrivilege).
- `test_the_app_role_holds_exactly_the_four_rights_on_the_planner_plan_table`:
  `set() == {'DELETE','INSERT','SELECT','UPDATE'}` fails.
- `test_the_owners_default_rights_give_tables_made_later_the_same_four_rights`:
  `KeyError: ('r', 'nakuru_app')`.

The four passing at base are the checks that hold either way (nothing beyond the
ceiling, no right on `django_migrations`, retention holds nothing, no platform
excess).

AC1 test: `SET ROLE nakuru_app` on the platform and planner connections of the
owner's test login; asserts `current_user = nakuru_app` and that it does not own
`planner_plan`; makes plans through the form, reads one back, presses "Open my
plan" (last visit moves), moves the clock to 30 days and a minute after that
plan's last visit and runs the hourly sweep: one deleted, the plan 10 days after
its last visit stays.

Planner database listing at the final head in the CI build is read by
`listing()` in the test: `planner_plan` nakuru_app = SELECT, INSERT, UPDATE,
DELETE; `django_migrations` and its sequence have no access list (owner only);
PUBLIC and every other grantee hold nothing; no grant option; nakuru_retention
holds nothing on any planner table; a throwaway table made in the transaction
gets the same four rights for nakuru_app and nothing for PUBLIC or retention;
nakuru_app's rights on every planner table are inside its union on the platform
database, and the platform default for tables is the same four rights.

## 3. Local run on the deploy roles (AC3, AC4, AC5), F-037 equivalent

PostgreSQL 16 on this machine. Deviations from the compose file (no Docker here,
journald logging cannot start):

1. Roles: `nakuru_app`, `nakuru_retention`, `nakuru_owner` and the ledger roles
   already existed from the CI setup with the same definitions as 01-roles.sh.
   Only the two missing statements were run, verbatim, with made-up passwords:
   `CREATE ROLE nakuru_web LOGIN PASSWORD [REDACTED:secrets] IN ROLE nakuru_app;`
   and `CREATE ROLE nakuru_worker LOGIN PASSWORD [REDACTED:secrets] IN ROLE nakuru_app, nakuru_retention;`
   (created through the postgres superuser, as the container's init does).
2. Databases named `nakuru_t028` (owner nakuru_owner, as the script makes
   `nakuru`) and `nakuru_t028_planner`, so the machine's CI databases stay
   untouched.
3. Settings and variables as setup.sh writes app.env (hosted_staging settings,
   same variable names), host localhost; `NAKURU_PLANNER_PUBLIC=on`. Web process:
   `NAKURU_PROCESS=web gunicorn config.wsgi --workers 2` on 127.0.0.1:8123, requests sent
   with `X-Forwarded-Proto: https` as Caddy does. No ledger install and no
   cache table (the planner does not use them).
4. Worker: not the endless `manage.py worker` (it would also start the ledger and
   SMS jobs, not set up here) but `NAKURU_PROCESS=worker`, `jobs.run_due(only=["planner_sweep"])`,
   connected as nakuru_worker (printed `db user nakuru_worker`).
5. The stand-in answers the plan text (no AI key, no outbound call). One plan was
   aged by an owner SQL `UPDATE planner_plan SET last_visit = now() - 31 days`
   as test set-up only, before the worker run; no acting step used the owner login.

### AC3 upgrade path

At 1edc74c (export of the commit): owner `migrate`, `create_planner_database`,
`migrate --database planner`; 6 made-up plans made through the form. Before:

```
nakuru_web SELECT/INSERT/UPDATE/DELETE planner_plan: f f f f
nakuru_worker SELECT/INSERT/UPDATE/DELETE planner_plan: f f f f
plan count: 6
plan content md5: 57407497fda2062a5f07d5ea207343fc
```

Then at the final head, only `migrate --noinput` (default database) and
`migrate --database planner --noinput` as the owner, as update.sh runs them.
Output: `Applying planner.0005_planner_database_rights... OK` on each; the only
warning line is `staticfiles.W004` (the repository has no `static/` directory in
this checkout; the same line appears at 1edc74c), no planner migration warning.
After:

```
nakuru_web SELECT/INSERT/UPDATE/DELETE planner_plan: t t t t
nakuru_worker SELECT/INSERT/UPDATE/DELETE planner_plan: t t t t
plan count: 6
plan content md5: 57407497fda2062a5f07d5ea207343fc
```

### AC4 web and worker

As nakuru_web: GET form 200; submit 200 with a plan and its link; link page 200;
"Open my plan" 200 (page title "Your preliminary plan (draft)"); "Open for help" 200;
7 plans in the planner database, all `preliminary`; gunicorn log: zero errors,
tracebacks or permission denied.
As nakuru_worker: `{'planner_sweep': True}`; job run row:
`planner_sweep | ok t | counts {"cleared": 0, "deleted": 1} | started and finished set`;
plans 7 to 6.

### AC5 rights listing (owner's read, `relacl` of public tables and sequences, plus default rights)

Platform database `nakuru_t028`: listing hash identical before and after
(`bc3048021558f6ec147e2c4dbe1f729c`, including all `core_*` and `django_migrations`
lines; default rights `r` and `S` unchanged). Planner database, before:

```
django_migrations|-   django_migrations_id_seq|-   planner_plan|-   (no default rights)
```

After:

```
django_migrations|-
django_migrations_id_seq|-
planner_plan|{nakuru_owner=arwdDxt/nakuru_owner,nakuru_app=arwd/nakuru_owner}
default tables:    {nakuru_app=arwd/nakuru_owner}
default sequences: {nakuru_app=rU/nakuru_owner}
```

Platform default rights for comparison: tables `nakuru_app=arwd`, `nakuru_retention=arwd`;
sequences `rU` for both. The planner gives nakuru_app the same and nakuru_retention nothing.

## 4. Suite and checks (AC6)

`NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests --create-db -p no:cacheprovider`:
`988 passed, 4 skipped in 296.87s` (main: 981 passed, 4 skipped; plus 7 new).

`makemigrations --check --dry-run`: `No changes detected`;
`makemigrations planner --check --dry-run`: `No changes detected in app 'planner'`.

`git status --short` (working tree, not committed by the implementer): only
`?? apps/planner/migrations/0005_planner_database_rights.py` and
`?? tests/test_planner_rights.py` (plus this file); no existing file is modified,
so apps/planner/migrations/0001 to 0004, apps/core/migrations, deploy/,
.github/workflows/, config/settings/ and every existing test are byte-identical
to 1edc74c. The tester repeats `git diff --name-status 1edc74c <final head>` on the
committed head.

### Finished tasks at the final head (handoff lines 570 to 583, triggers read for this head)

Files changed: one new migration, one new test file, this evidence file.
- TASK-004 AC6: forms_set/sw.json and tests/test_numreader_forms.py unchanged: holds.
- TASK-006 AC2, AC3, AC7: no rule table, plan code, template or existing wording entry changed: holds.
- TASK-007 AC6: no planner code other than a new migration changed: no rerun needed, holds.
- TASK-007 AC7, AC4 inspection, AC5 inspection: client.py, standin.py, config/settings and base.py unchanged: hold.
- TASK-008 AC4 inspection: views.py token code, plans.py, models.py unchanged: holds.
- TASK-008 AC5: planner views, redaction filter, logging settings unchanged: holds.
- TASK-009 AC2, AC7: templates/web/, templates/planner/ and the switch reading unchanged: hold.
- TASK-011: its criteria are in the full suite above, which passes.
These are the implementer's reading of the triggers; the tester shows them independently.
