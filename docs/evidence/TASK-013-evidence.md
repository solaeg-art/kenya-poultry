# TASK-013 (T-029) evidence: the database log keeps out statement text and detail lines

Made-up data and made-up passwords only. Secrets are [REDACTED:secrets]; submitted
values appear only as counts or 8-character SHA-256 prefixes (written `#xxxxxxxx`).
This file is the implementer's run (informational). The tester repeats AC1 to AC5.

## 1. The change (compose diff)

`git diff b7fd1c8 -- deploy/` (6 added lines, db service only, nothing removed):

```
@@ db:
     image: postgres:16
+    # Start-up settings, logging only (T-029): when a statement fails the
+    # server writes the error line but never the statement's text
+    # (log_min_error_statement=panic) nor the DETAIL, HINT, QUERY and CONTEXT
+    # lines that can print row values (log_error_verbosity=terse), so a
+    # failing statement leaves no submitted answer in the database log.
+    command: ["postgres", "-c", "log_min_error_statement=panic", "-c", "log_error_verbosity=terse"]
     restart: unless-stopped
```

New files: `tests/test_planner_db_error_log.py`, this file. Nothing else changed.

## 2. Settings chosen and what each was confirmed against

| Setting | Value | Why | Confirmed against |
| --- | --- | --- | --- |
| log_min_error_statement | panic | the statement text is logged only for errors at or above this level; `panic` is above `error` and `fatal`, so no failing statement is written | PostgreSQL 16.15 `pg_settings` (enum values `debug5 ... error, log, fatal, panic`, default `error`, "Causes all statements generating error at or above this level to be logged"); the AC2/AC3 runs below (STATEMENT lines gone) |
| log_error_verbosity | terse | `terse` leaves out DETAIL, HINT, QUERY and CONTEXT | `pg_settings` (enum `terse, default, verbose`, default `default`); the AC3 runs below (DETAIL gone) |

Not changed: `log_min_messages` stays `warning` (read back on all four sessions, so the
error line itself is kept, F-053). No other `log_*` parameter and no non-logging
parameter. Both parameters have context `superuser` in `pg_settings`, which is why no
per-role or per-database setting is possible for the app logins (they are not superusers;
read back `is_superuser=off`).
The online PostgreSQL 16 documentation page could not be fetched here (host not allowed
by this session's proxy), so the documentation reference is the server's own
`pg_settings` text and the observed behaviour, not the web page.

## 3. Local environment as run

- Docker client and daemon 29.9.3 (daemon started by the lead earlier in this session; I did
  not need to start it), `docker compose version`: Docker Compose version v5.7.1. Images
  postgres:16 (PostgreSQL 16.16) and python:3.12-slim already present; `docker compose up`
  also pulled `caddy:2` (one pull, worked).
- Journald logging driver cannot start here ("journald is not enabled on this host"), so the
  override (below) sets `json-file` for the four services and the database server's output
  is read with `docker compose logs -t db`.
- Every start used the same file discovery as update.sh (`--project-directory
  deploy/server`, no `-f`), project names t029base, t029fresh, t029up (set by
  `COMPOSE_PROJECT_NAME` inside the untracked `.env`, nothing typed on the update.sh
  line). `.env` and `app.env` hold made-up random values. `SITE_ADDRESS=localhost`,
  `CADDY_GLOBAL=local_certs`. setup.sh was never run; the first start repeats its
  post-secrets steps by hand (build web, `up -d --wait db`, `migrate`, `ledger_install`,
  `createcachetable`, `create_planner_database`, `migrate --database planner`); no
  create_komy, so no login link or authenticator was ever produced.
- Scratch copies (never the clone): `t029/base` = `git archive b7fd1c8`; `t029/final` =
  that plus the final compose.yaml; `t029/upg` = a scratch git repo (tag `base` = the
  b7fd1c8 tree, tag `final` = one local commit of the compose change), so update.sh could run
  with `SKIP_PULL=1` after `git checkout final` in that scratch repo only.
  Scratch root: /tmp/claude-0/s/258303653202/scratchpad/t029 (scripts in `scripts/`, raw
  output in `out/`; session-temporary).
- Untracked local files (identical in all three copies, never committed):
  - CA file copy: source /root/.ccr/ca-bundle.crt, copied to `<copy>/ccr-ca.crt` (contents not shown).
  - `<copy>/Dockerfile.local`, its diff against the tracked Dockerfile:
    ```
    6a7,8
    > COPY ccr-ca.crt /etc/ssl/certs/ccr-ca.crt
    > ENV PIP_CERT=/etc/ssl/certs/ccr-ca.crt
    ```
  - `<copy>/deploy/server/compose.override.yaml` in full (the proxy only as a variable):
    ```
    services:
      db:
        logging:
          driver: json-file
      web:
        build:
          dockerfile: Dockerfile.local
          network: host
          args:
            HTTPS_PROXY: ${HTTPS_PROXY}
        logging:
          driver: json-file
      worker:
        logging:
          driver: json-file
      caddy:
        logging:
          driver: json-file
    ```
    Build network `host`; build argument name `HTTPS_PROXY` (value [REDACTED:secrets], read
    from the session environment). The build ran inside `docker compose build web` and
    inside update.sh's own build step; it succeeded each time (layers cached after the
    first).
- `git status` of the clone, now: ` M deploy/server/compose.yaml`, `?? tests/test_planner_db_error_log.py`
  (plus this evidence file once written); the CA file, Dockerfile.local and override live only
  in the scratch copies. `main` still at b7fd1c8 (`git ls-remote origin main`).
- The image tag `nakuru-platform:local` was rebuilt by these runs (same tag the lead's probe used);
  no image was pushed. Worker's bind path /var/lib/nakuru-logs did not exist; Docker created it
  empty when the worker started, and I removed it afterwards. The host's journald, logrotate,
  firewall, swap and fstab were not touched. Caddy started fine (ports free); no service failed.
- Cleanup: `docker compose down -v` for t029base, t029fresh, t029up; no container or volume of
  mine remains.

## 4. AC1: the settings are in effect (fresh and upgrade)

Reads as new sessions, each login to each database, `current_setting` (is_superuser read too):

Fresh path (project t029fresh, final-head compose.yaml, empty volume, roles by 01-roles.sh,
`create_planner_database` + `migrate --database planner`):

```
nakuru_web    nakuru          log_min_error_statement=panic log_error_verbosity=terse log_min_messages=warning is_superuser=off
nakuru_web    nakuru_planner  log_min_error_statement=panic log_error_verbosity=terse log_min_messages=warning is_superuser=off
nakuru_worker nakuru          log_min_error_statement=panic log_error_verbosity=terse log_min_messages=warning is_superuser=off
nakuru_worker nakuru_planner  log_min_error_statement=panic log_error_verbosity=terse log_min_messages=warning is_superuser=off
```

Upgrade path (project t029up): started at the `base` tree (b7fd1c8), web, worker and caddy running,
6 made-up plans and made-up platform rows seeded as nakuru_owner. Before, same four reads:
`log_min_error_statement=error log_error_verbosity=default log_min_messages=warning` on all four.
Then `git checkout final` (scratch repo) and exactly `SKIP_HOST=1 SKIP_PULL=1 bash update.sh`:
exit status 0, ended with "Updated."; the build step, `up -d --wait db`, migrate ("No
migrations to apply"), and `up -d web worker caddy` all completed. After, same four reads:
`panic / terse / warning` on all four (identical to the fresh output above).

| Item | Before | After |
| --- | --- | --- |
| plan rows (planner db) | 6, content hash b65f5be988e4e2a2 | 6, same hash |
| parties_party / parties_group / orders_product / orders_grouporder / core_accesslog | 2 / 1 / 1 / 1 / 1 rows, hashes 0f26d5ef9763f4d4, fabfbbdc24ed5713, 56a97e35eaf92b84, bda2d40f5f66042f, 647b797ea2fb633a | same counts, same hashes |
| table rights listing (planner db / platform db) | b383e40186980e8e / 33497286d689eb07 | same |
| roles (7) and memberships (6) listing | 833f08787da4030f / cbfbd09f437acd4e | same |

(`diff` of the full before and after snapshot output: identical.) The data volume was kept
(`t029up_dbdata`). Every acting step ran as nakuru_owner, nakuru_web or nakuru_worker; no
superuser login was used (the db healthcheck's `pg_isready -U postgres` needs no login).

- db container id before `854a4240cf58...` (Cmd `["postgres"]`), after `9d31aa127180...`
  (Cmd `["postgres","-c","log_min_error_statement=panic","-c","log_error_verbosity=terse"]`).
  Recreate cause: `docker compose config --hash db` changed from `69055c8b7032...` to
  `977318c58743...`; `docker compose config db` before/after differs only by the added
  `command:` block (the six compose lines' effect). web and worker were recreated by update.sh as
  well (their `depends_on` db); `docker compose ps` after: caddy, web, worker up, db healthy.
- db restart duration: sampled every ~0.2 s with `pg_isready` inside the container name:
  one unavailable sample, last answer before at :58.27 and first answer after at :58.72, so the
  database was unavailable for about 0.4 s (sampling resolution about 0.2 s); update.sh took 21 s
  in all.

## 5. AC2: the hosted copy's case plus one platform statement

Method: web login (Django test client, hosted_staging settings, the AI stand-in) with
`INSERT` taken away from `nakuru_app` on the plan table (scratch copy only; given back
afterwards), a submit carrying FR-002's made-up answers (borehole, ready to lay, KES 200,000 to
500,000, flat and dry, first time, metres, solar). It returned HTTP 500 as expected. (ii) One
failing platform statement, builder's choice, recorded: a unique-key break on `core_switch`'s primary
key as nakuru_web with made-up values. The server log of each (docker logs of the db service)
was searched for the submitted values, the token and its hash, and for STATEMENT, DETAIL, HINT,
QUERY, CONTEXT and `INSERT INTO`.

| Run | At b7fd1c8 (t029base): lines with a label or INSERT INTO / lines holding a value | At final head (t029fresh) |
| --- | --- | --- |
| (i) planner submit, no INSERT right | 1 / 1 (the STATEMENT line holds the whole INSERT with the answers and the token hash) | 0 / 0 |
| (ii) platform unique break | 2 / 2 (DETAIL `Key (key)=(#71c6c1ef) already exists.` and the STATEMENT) | 0 / 0 |

Error line kept at the final head: `ERROR:  permission denied for table planner_plan`, and `ERROR:
duplicate key value violates unique constraint "core_switch_pkey"`. The before-state matches
at Base-sha for both, so the log output was read.

## 6. AC3: other classes, both databases

Each statement was sent with values inlined (psycopg `ClientCursor`, as Django does) so
that the base copy's STATEMENT carried the values, as on the hosted copy. Counts are per
class; base = b7fd1c8, final = this change. "Primary message" is the ERROR line the server still
writes, a made-up value shown as `#hash`. Raw output: `out/base_db.log`, `out/fresh_db.log`.

| DB | Class | Primary message still written | Lines with label / INSERT INTO: base -> final | Can the message carry a submitted value? |
| --- | --- | --- | --- | --- |
| planner | unique violation | `duplicate key value violates unique constraint "planner_plan_token_hash_key"` | 2 -> 0 | no (constraint name only) |
| planner | not-null | `null value in column "state" of relation "planner_plan" violates not-null constraint` | 2 -> 0 | no |
| planner | check (`attempt >= 0`; no foreign key on the plan table, 0 found) | `new row for relation "planner_plan" violates check constraint "planner_plan_attempt_check"` | 2 -> 0 | no |
| planner | invalid input, integer | `invalid input syntax for type integer: "#c6ae8c86" at character 413` | 1 -> 0 | yes, quotes the value |
| planner | invalid input, uuid | `invalid input syntax for type uuid: "#12fe812b" at character 141` | 1 -> 0 | yes |
| planner | invalid input, timestamp | `invalid input syntax for type timestamp with time zone: "#499e7266" at character 297` | 1 -> 0 | yes |
| planner | invalid input, json | `invalid input syntax for type json at character 264` | 3 -> 0 | no (the detail line named the token; it is gone) |
| planner | value too long | `value too long for type character varying(64)` | 1 -> 0 | no |
| planner | permission denied | `permission denied for table django_migrations` | 1 -> 0 | no |
| platform | unique violation | `duplicate key value violates unique constraint "core_switch_pkey"` | 2 -> 0 | no |
| platform | not-null | `null value in column "on" of relation "core_switch" violates not-null constraint` | 2 -> 0 | no |
| platform | check | `new row for relation "orders_product" violates check constraint "product_class_known"` | 2 -> 0 | no |
| platform | foreign key | `insert or update on table "parties_group" violates foreign key constraint "parties_group_pickup_agrovet_id_4b6f7704_fk_parties_party_id"` | 2 -> 0 | no |
| platform | invalid input, timestamp | `invalid input syntax for type timestamp with time zone: "#2ca16e25" at character 82` | 1 -> 0 | yes |

Totals: 16 forced failures (2 AC2 + 14 AC3 classes, both databases); at the final head 16 ERROR lines,
0 STATEMENT/DETAIL/HINT/QUERY/CONTEXT/INSERT INTO lines; at b7fd1c8 26 such lines (every class
showed at least one). Four final-head lines still hold the made-up value: exactly the
four invalid-input messages above (integer, uuid, timestamp on the planner database;
timestamp on the platform database).

Can validation stop a submitted value from reaching such a statement (code reading, named)?

- Planner: the only statements of the form paths are on `planner_plan` through
  `apps/planner/plans.py` (`claim`, `find`, `lookup`, `record_visit`, `finish`, `discard`,
  `delete_expired`, `clear_stale_attempts`). A submitted value reaches them only as (a)
  `token_hash`, the SHA-256 hex of the token (`plans.token_hash`, any text hashes, so never an
  invalid-input case), or (b) a field of the `inputs` JSON after `validate.invalid` (a number
  must read as a Decimal and pass the engine's ranges; every other field must be one of its
  fixed choices; refused inputs make no statement, shown by
  `tests/test_planner_form.py::test_ac3_inputs_that_do_not_fit_get_the_plain_message`).
  The uuid, integer and timestamp columns are filled by code (uuid4, constants, the clock),
  never by a submitted value. So the three planner invalid-input messages cannot be reached with a
  submitted value. Remaining exposure for the planner: none found.
- Platform: the raw SQL sites (`apps/ops/views.py`, `apps/planner/limits.py`,
  `apps/privacy/deletion.py`, `apps/privacy/retention.py`) pass only constants or
  `SET LOCAL ROLE`; everything else goes through Django model fields, which convert values
  to the column's type (uuid, integer, date) before any statement, so a malformed value
  raises in Python, not in the database. I read these sites; I did not test every platform view with a
  malformed value. Listed for komy as the class the primary message could quote a value for:
  invalid input syntax for a typed column on the platform database (here: timestamp). Remaining
  exposure as read: none found, but not exhaustively shown for every platform view. komy decides at
  the merge approval (open question in the task); a refusal is S9.

## 7. AC4: no change to the planner's own logging, nothing new on success

- `git diff b7fd1c8 -- config/ apps/planner/logs.py apps/ ` shows no change (the clone's only
  changed paths are the three listed in section 9); TASK-008's log tests are in the suite run
  (section 8) and pass unchanged.
- Scripted run on t029fresh (final head), after the first start: as web: GET form, POST submit with
  FR-002's answers (200), GET plan link (200), "Open my plan" POST (200), "Open for help" POST
  (200); as worker: one sweep run (`apps.planner.jobs.sweep()`: deleted 0, cleared 0). The db
  server log from just before to just after added 0 lines: no ERROR, no STATEMENT or DETAIL, no
  line holding a value (0 lines of any kind in that window).
- Routine server lines seen in the whole fresh log, by type only: initdb start-up messages,
  `CREATE ROLE`, `CREATE DATABASE`, `GRANT ROLE` (init script), `LOG: starting PostgreSQL`,
  `LOG: listening on ...`, `LOG: database system is ready to accept connections`, fast
  shutdown and `server stopped` of the init server. No checkpoint or autovacuum line appeared in the short runs.
- Finding for the tester (not a defect of this change): a running worker service writes ERROR lines
  by design: on t029up, after update.sh restarted the worker, the db log held 62
  `ERROR:  duplicate key value violates unique constraint "one_run_per_slot"` lines in about
  15 seconds (no other ERROR, STATEMENT or DETAIL line). `apps/core/jobs.py` claims a job slot by
  an insert and catches the IntegrityError. At the final head those lines carry the error
  only, no values. AC4's "no ERROR line" run therefore has to run without the worker service
  (as I did, via one-off `docker compose run` containers) or list these lines by name.

## 8. AC5: what the build can show; the suite

- CI starts its own `postgres:16` service container with a password and a health check, not the
  compose file, so CI cannot show the effective settings or the server log (AC1 to AC4 here,
  TASK-010 AC7 on the copy). `tests/test_planner_db_error_log.py` (3 tests) reads compose.yaml:
  the db command is `postgres` plus exactly the two `-c` settings at their values, no other
  `-c`, no `log_min_messages`, no ALTER SYSTEM, and the file's other pins (service order,
  image, restart, db environment lines, volumes, health check, four journald drivers, web
  command, volumes section, `command:` count 3). It fails at b7fd1c8 (run in a `git archive
  b7fd1c8` copy with only the test added: 3 failed) and passes at the final head.
- Full suite, `NAKURU_ENV_FILE=/home/user/nakuru-ci.env .../python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -p no:cacheprovider`:
  `991 passed, 4 skipped in 272.52s` (b7fd1c8: 988 passed, 4 skipped; +3 new). I-001's
  tests/test_log_limits_deploy.py and tests/test_server_deploy_files.py pass unchanged.
- `makemigrations --check --dry-run`: "No changes detected"; `makemigrations planner --check
  --dry-run`: "No changes detected in app 'planner'". Migrations 0001 to 0005 untouched
  (no path under apps/ changed).
- `git diff --name-status b7fd1c8` (working tree): `M deploy/server/compose.yaml`; new files
  `tests/test_planner_db_error_log.py`, `docs/evidence/TASK-013-evidence.md`. The commit's name-status
  is the lead's to show (the CA file, Dockerfile.local and override are not in the clone).
- "Finished tasks at the final head" (TASK-004 to TASK-009, TASK-011, TASK-012): their tests are
  part of the full suite above, unchanged and passing; no source file they cover changed (only
  compose.yaml). TASK-011's and TASK-012's criteria are by their own test files and evidence
  (docs/evidence/TASK-011-evidence.md, TASK-012-evidence.md); their re-run triggers (a change to
  deploy/server/compose.yaml's logging lines, update.sh, host scripts, the planner migrations or
  the plan model) are read against this head: compose.yaml's four journald `logging:` lines
  and every other line are unchanged, update.sh, host/, migrations and models are
  unchanged, so no re-run trigger fires. The tester records the formal result.

## 9. Remaining exposure for komy (data-owner decision at the merge approval)

1. Planner database: none found (section 6 reading).
2. Platform database: the invalid-input message for a typed column (timestamp shown) quotes the
   value; no path found that sends a user value to such a column unconverted, but not shown for every view.
3. Not in the criteria but worth knowing: the unique-violation, check, not-null, permission and
   foreign-key messages carry no value after this change; `at character N` is a position, not a value.
