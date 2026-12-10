# TASK-014 (T-030) evidence: the database log keeps no error or warning lines

Made-up data and made-up passwords only. Secrets are [REDACTED:secrets]; submitted values
appear only as counts or 8-character SHA-256 prefixes (written `#xxxxxxxx`). This file is the
implementer's run (informational). The tester repeats AC1 to AC5.

## 1. The change

`git diff 246c188 -- deploy/` (db service `command` line and its comment block only):

```
-    # Start-up settings, logging only (T-029): when a statement fails the
-    # server writes the error line but never the statement's text
-    # (log_min_error_statement=panic) nor the DETAIL, HINT, QUERY and CONTEXT
-    # lines that can print row values (log_error_verbosity=terse), so a
-    # failing statement leaves no submitted answer in the database log.
-    command: ["postgres", "-c", "log_min_error_statement=panic", "-c", "log_error_verbosity=terse"]
+    # Start-up settings, logging only (T-029, T-030): when a statement fails
+    # the server writes no statement text (log_min_error_statement=panic) and
+    # no DETAIL, HINT, QUERY or CONTEXT lines that can print row values
+    # (log_error_verbosity=terse), and, because log_min_messages=log keeps
+    # notes but drops errors and warnings, no ERROR or WARNING line either,
+    # so a failing statement leaves no submitted answer in the database log.
+    # Routine LOG notes, FATAL and PANIC lines are still written.
+    command: ["postgres", "-c", "log_min_error_statement=panic", "-c", "log_error_verbosity=terse", "-c", "log_min_messages=log"]
```

Test file `tests/test_planner_db_error_log.py`, each change and its reason (Constraints, test allowance):

| Change | Reason |
| --- | --- |
| module docstring and one comment reworded (TASK-014, three settings, TASK-014 evidence named) | describes the pins as they now are |
| `CHOSEN` gains `"log_min_messages": "log"` | the new pin; the first test then checks exact value and no setting given twice |
| test renamed `test_db_command_sets_only_the_two_logging_settings` -> `..._three_...`; its comment reworded | the name and comment named two settings |
| `assert "log_min_messages" not in COMPOSE` replaced by: the word appears exactly once on the command line plus once per comment line of the db service's block, nowhere else in the file, and the command holds exactly `log_min_messages=log` | the allowance: once on the db command at `log`, nowhere else except the db comment block |

Every other assertion is as merged (no setting given twice, no other `-c`, no ALTER SYSTEM,
`command:` count 3, all other pins). No other test file changed.

## 2. Value chosen and what it was confirmed against

`log_min_messages = log`, fixed by komy ("Gentler: keep notes (Recommended)", 2026-12-10); no
delegated choice. Read from the server's own `pg_settings` as nakuru_web (PostgreSQL 16.16, raw:
`out/pg_settings_base.txt`, `out/pg_settings_final.txt`):

```
log_min_messages  boot_val=warning  context=superuser  vartype=enum
  enumvals=[debug5, debug4, debug3, debug2, debug1, info, notice, warning, error, log, fatal, panic]
  "Sets the message levels that are logged."
```

`log` is an enum value, ranked above `error` and below `fatal` in the server-log order, context
`superuser` (so no role or database setting is possible for the app logins, which read back
`is_superuser=off`). Statement-logging parameters as read (default = boot value, unchanged):
log_statement=none, log_duration=off, log_min_duration_statement=-1, log_min_duration_sample=-1,
log_statement_sample_rate=1, log_transaction_sample_rate=0, log_parameter_max_length=-1,
log_parameter_max_length_on_error=0, log_connections=off, log_disconnections=off,
log_lock_waits=off, log_temp_files=-1, log_replication_commands=off; log_checkpoints=on and
log_autovacuum_min_duration=600000 are the defaults too. `log_min_error_statement` (panic) and
`log_error_verbosity` (terse) read back as merged. Nothing differs from what Constraints expected: no S9.

## 3. Local environment as run

- Docker daemon running (lead restarted it), `docker compose version`: Docker Compose version v5.7.1.
  Images present already: postgres:16 (16.16), python:3.12-slim, caddy:2, nakuru-platform:local
  (rebuilt by these runs, local only, never pushed). No pull was needed.
- Journald driver cannot start here, so the override sets `json-file` for the four services and
  the db output is read with `docker logs -t <db container>`.
- Scratch copies only, never the clone: `t030/base` = `git archive 246c188`; `t030/final` = that
  plus the final compose.yaml; `t030/upg` = scratch git repo (tag `base` = the 246c188 tree, tag
  `final` = one local commit of the compose change; `git checkout final` there, then update.sh with
  `SKIP_PULL=1`). Scratch root /tmp/claude-0/s/258303653202/scratchpad/t030 (scripts in `scripts/`,
  raw output in `out/`; session-temporary). Project names t030base, t030fresh, t030up set by
  `COMPOSE_PROJECT_NAME` inside the untracked `.env` (nothing typed on the update.sh line).
- Start: the same file discovery as update.sh (`--project-directory deploy/server`, no `-f`).
  `.env` and `app.env` hold made-up random values; `SITE_ADDRESS=localhost`,
  `CADDY_GLOBAL=local_certs`. setup.sh was never run; the first start repeats its post-secrets
  steps by hand (build web, `up -d --wait db`, migrate, ledger_install, createcachetable,
  `create_planner_database`, `migrate --database planner`). No create_komy, so no login link or
  authenticator was ever produced.
- Untracked local files (identical in all three copies, never committed):
  - CA file copy `<copy>/ccr-ca.crt` from /root/.ccr/ca-bundle.crt (contents not shown).
  - `<copy>/Dockerfile.local`, diff against the tracked Dockerfile:
    ```
    6a7,8
    > COPY ccr-ca.crt /etc/ssl/certs/ccr-ca.crt
    > ENV PIP_CERT=/etc/ssl/certs/ccr-ca.crt
    ```
  - `<copy>/deploy/server/compose.override.yaml` in full (proxy only as a variable):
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
    Build network `host`; build argument name `HTTPS_PROXY` (value [REDACTED:secrets]). The build
    ran through `docker compose build web` and update.sh's own build step; it succeeded.
- Databases on the db service (as read from `pg_database`, non-template): `nakuru` (platform),
  `nakuru_planner`, `nakuru_ledger`, `nakuru_ledger_copy`, and `postgres` (the maintenance
  database). The setting is server-wide, so it applies to all five.
- Cleanup: `docker compose down -v` for t030base, t030fresh, t030up (no container or volume
  of mine remains; images left). The untracked local files (CA file copy, Dockerfile.local,
  compose.override.yaml, .env, app.env) lived only in the scratch copies under the scratchpad;
  the scratch copies (base, final, upg, with the scratch git repository) were deleted after the runs, leaving only `scripts/` and `out/`. None was ever in the clone.
- The clone was never switched, committed or reset; branch t-030-i002-task014 at 246c188 plus
  the working-tree changes below.

## 4. AC1: the three settings are in effect (fresh and upgrade)

Reads as new sessions, each login on each database (`current_setting`; raw `out/`):

Fresh path (project t030fresh, final-head compose, empty volume, roles by 01-roles.sh,
`create_planner_database` + `migrate --database planner`):

```
nakuru_web    nakuru          log_min_messages=log log_min_error_statement=panic log_error_verbosity=terse log_statement=none is_superuser=off
nakuru_web    nakuru_planner  log_min_messages=log log_min_error_statement=panic log_error_verbosity=terse log_statement=none is_superuser=off
nakuru_worker nakuru          log_min_messages=log log_min_error_statement=panic log_error_verbosity=terse log_statement=none is_superuser=off
nakuru_worker nakuru_planner  log_min_messages=log log_min_error_statement=panic log_error_verbosity=terse log_statement=none is_superuser=off
```

Upgrade path (project t030up): started at tag `base` (246c188), web, worker and caddy running, 6
made-up plans and made-up platform rows seeded as nakuru_owner. Before, same four reads:
`log_min_messages=warning` (others panic / terse / none) on all four. Then `git checkout final`
in the scratch repo and exactly `SKIP_HOST=1 SKIP_PULL=1 bash update.sh`: exit status 0, ended with
"Updated."; build step, `up -d --wait db`, migrate ("No migrations to apply.") and the web/worker/caddy
start completed; 12.5 s in all. After, same four reads: `log` / `panic` / `terse` / `none` on all four,
identical to the fresh output. `docker compose ps` after: caddy, web, worker up, db healthy (no
service failed; Caddy started too).

| Item | Before | After |
| --- | --- | --- |
| plan rows (planner db) | 6, content hash 873c2ecd7c931916 | same |
| parties_party / parties_group / orders_product / orders_grouporder / core_accesslog | 2 / 1 / 1 / 1 / 1 rows (hashes 6faf3c2a2a512d3c, 6b9b2df6b4f49cfb, 84e334feac5982d3, 5d9a750f308d6e49, abb3384465247f47) | same counts, same hashes |
| table rights listing planner db / platform db | b383e40186980e8e / 33497286d689eb07 | same |
| roles (7) and memberships (6) listing | 833f08787da4030f / cbfbd09f437acd4e | same |

(`diff` of the full before and after snapshot: identical.) Data volume kept (`t030up_dbdata`).
Every acting step ran as nakuru_owner, nakuru_web or nakuru_worker; no superuser login (the
healthcheck's `pg_isready -U postgres` needs none).

- db container id before `f7ded1c81d36...` (Cmd `["postgres","-c","log_min_error_statement=panic","-c","log_error_verbosity=terse"]`),
  after `5f5cd3ec1923...` (same plus `"-c","log_min_messages=log"`).
- Recreate cause: `docker compose config --hash db` changed `828370f67960...` -> `3676f39c6957...`;
  `docker compose config db` before/after differs only by the two added lines `- -c` and
  `- log_min_messages=log` (TASK-014's compose change only).
- Restart duration: `pg_isready` sampled every ~0.1 s inside the container name; one `down` sample;
  last answer before and first after are 0.58 s apart, so the database was unavailable about 0.6 s
  (resolution about 0.1 to 0.2 s). The db log of the new container after the upgrade
  (15 s with the worker running): 6 lines, all `LOG`; 0 ERROR, WARNING, STATEMENT, DETAIL
  (before the change the same worker wrote about 62 `one_run_per_slot` ERROR lines in 15 s, T-029 evidence).

## 5. AC2: no line at all for a failing statement

Method (as TASK-013, extended): web login (Django test client, hosted_staging settings, AI
stand-in) with INSERT taken away from `nakuru_app` on the plan table on the scratch copy only
(given back afterwards), a submit with FR-002's made-up answers (borehole, ready to lay, KES 200,000
to 500,000, flat and dry, first time, metres, solar), HTTP 500; then every other failure through
psycopg with values inlined (`ClientCursor`, as Django does) so that a before-state STATEMENT line
holds the values. Each failure carries made-up markers (`MVAL-...`, the token and its hash). Right
after each failure, inside the same capture window, the script forces one FATAL line (a login as
nakuru_web with a wrong made-up password). The window is the failure's start minus 0.5 s to its end
plus 1.2 s of `docker logs -t` output of the db container. Raw: `out/t030base_analysis.txt`,
`out/t030fresh_analysis.txt`, `out/*_db.log`. Counts per case: lines in window / ERROR / forbidden
(STATEMENT, DETAIL, HINT, QUERY, CONTEXT, INSERT INTO) / lines holding a marker / FATAL.

| Case (16 forced failures) | At 246c188 (t030base) | At the final head (t030fresh) |
| --- | --- | --- |
| AC2 i planner submit, no INSERT right | 2 / 1 / 0 / 0 / 1: `ERROR:  permission denied for table planner_plan` | 1 / 0 / 0 / 0 / 1 |
| AC2 ii platform unique violation | 2 / 1 / 0 / 0 / 1: `duplicate key value violates unique constraint "core_switch_pkey"` | 1 / 0 / 0 / 0 / 1 |
| planner unique | 2 / 1 / 0 / 0 / 1 (`planner_plan_token_hash_key`) | 1 / 0 / 0 / 0 / 1 |
| planner not-null | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| planner check (`attempt >= 0`; no foreign key on the plan table) | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| planner invalid input integer | 2 / 1 / 0 / **1** / 1: `invalid input syntax for type integer: "#c6ae8c86"` | 1 / 0 / 0 / 0 / 1 |
| planner invalid input uuid | 2 / 1 / 0 / **1** / 1: `... type uuid: "#12fe812b"` | 1 / 0 / 0 / 0 / 1 |
| planner invalid input timestamp | 2 / 1 / 0 / **1** / 1: `... timestamp with time zone: "#499e7266"` | 1 / 0 / 0 / 0 / 1 |
| planner invalid input json | 2 / 1 / 0 / 0 / 1: `invalid input syntax for type json at character 264` (this message does not quote the value) | 1 / 0 / 0 / 0 / 1 |
| planner value too long | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| planner permission denied (django_migrations) | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| platform unique | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| platform not-null | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| platform invalid input timestamp | 2 / 1 / 0 / **1** / 1: `... "#2ca16e25"` | 1 / 0 / 0 / 0 / 1 |
| platform check (`product_class_known`) | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |
| platform foreign key | 2 / 1 / 0 / 0 / 1 | 1 / 0 / 0 / 0 / 1 |

Totals: at the final head 16 of 16 windows hold exactly one line, the forced FATAL
(`FATAL:  password authentication failed for user "nakuru_web"`), so the capture was read; 0 ERROR,
0 STATEMENT/DETAIL/HINT/QUERY/CONTEXT, 0 marker lines, no other line. At 246c188 (already with
TASK-013's two settings): 16 ERROR lines, one per class, 0 STATEMENT/DETAIL, and the marker in the
four invalid-input ERROR lines that quote the value (integer, uuid, timestamp on the planner
database; timestamp on the platform database). The planner json message does not quote the value
even at 246c188, so "the invalid-input ERROR line quoting the marker" holds for 4 of the 5
invalid-input classes; the json class shows the ERROR line only. Whole fresh log scan (every
line since the first start, 49 lines): 19 FATAL, 30 LOG, 0 ERROR, 0 WARNING, 0 STATEMENT, 0 DETAIL.

## 6. AC3: what is still written

Forced cases at the final head (t030fresh, `out/final_fatal_client.txt`; db log lines):

```
FATAL:  password authentication failed for user "nakuru_web"          (wrong made-up password)
FATAL:  database "madeup_no_such_db_7731" does not exist              (made-up database name)
FATAL:  password authentication failed for user "madeup_no_such_role_5512"  (made-up role name)
```

Restart of the db service (`docker compose restart db`) wrote its routine LOG lines: `received fast
shutdown request`, `aborting any active transactions`, `background worker "logical replication
launcher" ... exited`, `shutting down`, `checkpoint starting: shutdown immediate`, `checkpoint
complete: wrote N buffers ...`, `database system is shut down`, then `starting PostgreSQL 16.16 ...`,
`listening on IPv4 address ...`, `could not create IPv6 socket for address "::" ...`, `listening on
Unix socket ...`, `database system was shut down at <time>`, `database system is ready to accept
connections`.

Classes still written at `log_min_messages = log` (reading of PostgreSQL 16's own messages and
the runs; the online page is not reachable from this session, so this is the server's behaviour and
my reading of its source messages, to be checked by the tester):

| Level | Class (message) | Seen in runs | Can carry a submitted value? |
| --- | --- | --- | --- |
| LOG | start-up and shutdown notes, `listening on ...`, `database system is ready/shut down`, WAL/recovery notes, crash recovery (`database system was interrupted`, `redo starts at`, `redo done at`, `invalid record length` at WAL end) | yes (start-up, shutdown) | no (addresses, times, WAL positions) |
| LOG | `checkpoint starting/complete` | yes (shutdown) | no (counts and times) |
| LOG | autovacuum / auto-analyze (only above 600 s) | no (short runs) | no (table names, counts; no row values) |
| LOG | `could not receive data from client`, `unexpected EOF on client connection with an open transaction`, `could not send data to client` (client vanishes; written at LOG) | not forced | no (no statement text, no values) |
| LOG | `received SIGHUP, reloading configuration files`, `parameter "x" changed to "y"` | no | settings values only, not submitted values |
| LOG | statement text, duration, connection, lock-wait and temp-file lines | no | not written: log_statement=none, log_duration=off, log_min_duration_statement=-1, log_connections/disconnections=off, log_lock_waits=off, log_temp_files=-1 (all read back above) |
| LOG | messages raised by SQL code (`RAISE LOG`) | no | none exist: the only `RAISE` in apps/ are `RAISE EXCEPTION 'constant text'` (ERROR level, now not written) |
| FATAL | `password authentication failed for user "X"` | yes | role name as the client sent it; the app logins are fixed names from the environment, so no farmer or platform-user value reaches it; a network client choosing another name is possible only through a published database port, and the compose file publishes none for db (caddy only) |
| FATAL | `database "X" does not exist`, `role "X" does not exist` | yes (database) | same: names the client chose; the app uses fixed names |
| FATAL | `no pg_hba.conf entry for host ..., user ..., database ...`, `sorry, too many clients already`, `the database system is starting up/shutting down`, `terminating connection due to administrator command / idle-in-transaction timeout / conflict`, `connection to client lost` | not forced | host/role/database names only; no statement text (FATAL carries none at log_min_error_statement=panic) |
| PANIC | WAL or data-file write failure (`could not write to file ... No space left on device`), `could not locate a valid checkpoint record`, corrupted page or shared-memory failures | not forced (a PANIC cannot be forced safely) | message text no; but see the PANIC residual: the failing statement is attached |

Other classes found that can carry a submitted value: none beyond the PANIC residual. Remaining
exposure list for komy: none new. (The earlier TASK-013 exposure, invalid-input ERROR lines
quoting a value, is closed by this change: 4 such lines before, 0 now.)

PANIC residual (readiness-021 F-066), recorded on the true basis: `log_min_error_statement = panic`
cannot go higher, so a PANIC during a statement is written with that statement's text. A PANIC
during a planner save would put that save with its answers into the db log. komy accepted this in
a direct user turn on 2026-12-10 ("Accept it (Recommended)"); it is not the 2026-12-01 pex
acceptance of RISK-201. It is rare; nobody reads the db container's log and no task searches it
after TASK-010; a single journal line cannot be deleted without wiping older journal files (the
packet's older phrase "the line could be deleted" is not the basis); the line ages out with log
retention, about 5 to 6 days on the copy. No log line was deleted or edited by this task.
Gap flagged, not fixed: the packet still files this residual "within RISK-201"; the lead and komy
settle that record (task Open questions).

## 7. AC4: no change to the website's own logging, nothing new on success

- `git diff 246c188 -- config/ apps/` shows no change (changed paths: section 9). TASK-008's log
  tests are in the suite run (section 8) and pass unchanged.
- Scripted run on t030fresh at the final head, with the web and worker services running (worker
  job loop included; both up and healthy per `docker compose ps`): as web, GET form, POST submit
  with FR-002's answers (200), GET plan link (200), "Open my plan" (200), "Open for help" (200); as
  worker, one sweep run (deleted 0, cleared 0). Db log from before the run to 20 s after (about 35 s
  with the worker looping): 0 lines of any kind: no ERROR or WARNING (the worker's `one_run_per_slot`
  lines included), no STATEMENT or DETAIL, no line with a value. Routine lines seen by type
  (whole fresh log): the LOG start-up/shutdown/checkpoint lines of section 6 and the forced FATAL
  lines; no autovacuum line.

## 8. AC5: what the build can show; the suite

- CI starts its own `postgres:16` service container (password and health check), not compose.yaml,
  so it cannot show the effective settings or the server log (AC1 to AC4 here, TASK-010 AC7 on the
  copy). `tests/test_planner_db_error_log.py` reads compose.yaml: the db command is `postgres` plus
  exactly the three `-c` settings at their values, `log_min_messages` once on the command line and
  elsewhere only in the db comment block, no other `-c`, no ALTER SYSTEM, and the other pins.
- At 246c188 (`git show 246c188:deploy/server/compose.yaml` with the new test file, outside the
  clone): 2 failed, 1 passed (the two changed tests fail; the unchanged pins test passes); at the
  final head all 3 pass.
- Full suite (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env .../python -m pytest
  /home/user/nakuru-poultry-platform/tests --create-db -p no:cacheprovider`):
  `991 passed, 4 skipped in 388.69s (0:06:28)` (246c188: 991 passed, 4 skipped; test count unchanged,
  one test renamed). I-001's compose-reading tests pass unchanged.
- `makemigrations --check --dry-run`: "No changes detected"; `makemigrations planner --check
  --dry-run`: "No changes detected in app 'planner'". No path under apps/ changed.

## 9. git state and finished tasks

`git status --short` (clone, before any commit; the CA file, Dockerfile.local, override, .env and
app.env exist only in the scratch copies):

```
 M deploy/server/compose.yaml
 M tests/test_planner_db_error_log.py
?? docs/evidence/TASK-014-evidence.md   (this file, once written)
```

`git diff --name-status 246c188`: `M deploy/server/compose.yaml`, `M tests/test_planner_db_error_log.py`
(plus the new evidence file, `A`/untracked until the lead commits). Nothing committed by me. `git diff 246c188 -- deploy/` touches only the
db service's comment block and command line.

"Finished tasks at the final head" (TASK-004 to TASK-009, TASK-011 to TASK-013): their tests are in
the full suite above, unchanged and passing; no source file they cover changed (only compose.yaml
and the one test file). TASK-011's and TASK-012's criteria stay on their own tests and evidence
(TASK-011-evidence.md, TASK-012-evidence.md); TASK-013's AC2 to AC4 are read as TASK-014's Outcome
states: where TASK-013 expected the ERROR line, there is now no line at all (section 5), and the
invalid-input exposure TASK-013 left for komy is closed. TASK-007 AC6 and TASK-008 AC5 triggers read
for this head: only compose.yaml and a test change, the web command line is byte-identical, so no
trigger fires. The tester records the formal result.

## 10. What is lost

ERROR and WARNING lines of the database server, for both databases: constraint, permission and
invalid-input failures, deadlocks, the worker's `one_run_per_slot` duplicate-slot lines, and any
WARNING. Database errors are visible only through the website's own logs. The db service restarts
for about 0.6 s on upgrade.
