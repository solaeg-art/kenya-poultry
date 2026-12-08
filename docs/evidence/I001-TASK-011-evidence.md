# I-001 TASK-011 (T-021) — evidence

Log limits on server copies: journald for all four containers, 5-day journal
with a daily rotate-then-vacuum run, firewall logging off, daily text-log
rotation keeping 5, a status file, and a daily `log_age` job that alerts komy.

- Date: 2026-12-08
- Repository: `solaeg-art/kenya-poultry`, clone `/home/user/nakuru-poultry-platform`
- Base: `5c2df1c33439b992c7eb8421dfcf0308b7bd21fc` (main)
- Branch: `t-021-i001-task011`
- Head tested: `95fcdf99d77333a6c56c3a7d2349f5bf5f88ca69` (lead commit)
- Scope note: nothing here ran on a real server; all host trees and lines in
  the tests are made up. The real-host steps are TASK-012.

## Result per acceptance criterion

| AC | Result | Evidence |
| --- | --- | --- |
| AC1 | MET | `tests/test_log_limits_deploy.py::test_all_four_services_use_the_journald_driver_and_no_other_driver`, `::test_the_status_folder_is_mounted_read_only_into_the_worker_only`, `::test_the_pins_of_the_existing_deploy_tests_still_hold`, `::test_the_web_command_line_is_the_one_from_the_base_commit`; all pass. |
| AC2 | MET | `tests/test_log_limits_deploy.py` static and run tests (journal 5 days/daily files; rotate then vacuum then status; four text logs daily rotate 5; setup order and second-run refusal; update reaches the step; idempotent second run; reverse restores; all naming forms rewritten; wildcard stops fail-safe; no size cap; check never prints a negative age); all pass. |
| AC3 | MET | `tests/test_log_cleanup.py` (7 tests) on a made-up host tree; all pass. |
| AC4 | MET | `tests/test_log_age_job.py` (11 tests) with the existing test clock; all pass. |
| AC5 | MET | `tests/test_log_limits_deploy.py` Base-sha tests plus `git diff 5c2df1c HEAD` of the three files (empty); all pass. |
| AC6 | MET | Full suite `963 passed, 4 skipped in 326.79s`; `git diff --name-status 5c2df1c HEAD` changes no existing test file and no prohibited path; GitHub CI run for the head passed. |
| AC7 | MET (documentation review) | Read `docs/runbooks/hosted-staging.md`, both routes of `docs/runbooks/droplet-deploy.md` and `docs/runbooks/README.md`; every required item is present. Real-host following is TASK-012. |

### AC1 — deploy files (4 of 4, one mount, command line)

What the covering tests assert:

- `test_all_four_services_use_the_journald_driver_and_no_other_driver`: the
  service list is exactly `db, web, worker, caddy`; every service has exactly
  `logging:` / `driver: journald` at four-space indent; no `json-file` or
  `driver: local` anywhere; exactly four `driver:` lines.
- `test_the_status_folder_is_mounted_read_only_into_the_worker_only`: the only
  `nakuru-logs` line is the worker mount
  `- /var/lib/nakuru-logs:/var/lib/nakuru-logs:ro` and it appears once; no
  other service mounts it; the worker `command:` precedes `volumes:` which
  precedes `logging:`.
- `test_the_pins_of_the_existing_deploy_tests_still_hold`: `postgres:16`, one
  `ports:` with 80/443, the web/worker anchors and commands, one `volumes:`
  and one `services:`, no `--threads`/`--timeout`/`GUNICORN_CMD_ARGS`; the
  setup pins (`DJANGO_SETTINGS_MODULE=config.settings.hosted_staging`,
  `NAKURU_DB_HOST=db`) still hold.
- `test_the_web_command_line_is_the_one_from_the_base_commit`: the Base-sha
  web `command:` string occurs exactly once.
- Cross-check: `git diff 5c2df1c HEAD -- deploy/server/compose.yaml` adds only
  the journald `logging:` blocks and the worker status-folder mount; the web
  `command:` line is unchanged.

### AC2 — host settings on both routes

Static: `nakuru-logs.conf` has exactly `MaxRetentionSec=5day` and
`MaxFileSec=1day` (and deliberately no `SystemMaxUse`); `log-age.sh` runs
`journalctl --rotate`, then `journalctl --vacuum-time=5d`, then writes
`oldest_entry_age_seconds=` and `run_at=`; the service runs
`/usr/local/lib/nakuru/log-age.sh`; the timer is daily UTC; the
`nakuru-logs.logrotate` names exactly `/var/log/syslog`, `kern.log`, `ufw.log`
and `messages` with `daily` and `rotate 5`; `setup.sh` calls the host settings
after `ufw --force enable` and after its "already set up" exit; `apply-host.sh`
turns firewall logging off; `update.sh` reaches settings and cleanup; every
script passes `bash -n`.

Runs (made-up host tree, stand-in commands): the repeatable step installs the
drop-in, the logrotate config, the timer/service and the copied scripts, keeps
the first ufw state, and a second run produces an identical snapshot; the
reverse step restores the host's own logrotate files byte-for-byte, removes the
nakuru units/config and runs `ufw logging low`; the daily run records the
rotate/vacuum order and writes `oldest_entry_age_seconds=345605` with a UTC
`run_at` at mode 644; `unlist` rewrites every tested form of naming the four
logs (one-line, several on a line, continuations, quotes), leaves comments and
`postrotate` bodies alone, saves the originals for the reverse step, is
idempotent, and a wildcard stops the job with exit 1 without installing
`nakuru-logs`; the oldest journal entry is read without walking the journal;
the check clamps a future time to `0 days 0 hours`.

### AC3 — one-time clean-up

`tests/test_log_cleanup.py` builds `syslog`, `kern.log` and `ufw.log` with
active lines up to 1 day old and rotated copies at 3, 6 and 20 days, plus
`auth.log`, `dpkg.log` and `cloud-init.log` at 20 days, and a stand-in
container list with two `exited` and eight other-state containers. It asserts:
only the 6-day and 20-day copies of the three named logs are gone (`syslog`,
`kern.log`, `ufw.log`); all other files are byte-identical; exactly `c2` and
`c5` are removed with `rm c2 c5` and never `-v`; a second run changes nothing;
a tree with nothing old is unchanged; in-limit logs are never rotated however
often it runs; a mixed active file is force-rotated first so no line is lost;
New Year and leap-day year-less lines are dated from the line's month against
now (file mtime explicitly neutralised); `trim` and `report` never rotate or
touch containers and print only the age.

### AC4 — daily job and alert

`tests/test_log_age_job.py` uses a made-up status file and the existing test
clock. It asserts: `log_age` is one daily `JOBS` entry at offset 4 h reading
`apps.content.logage.check`; no alert at exactly 6 days old or exactly 2 days
run age; exactly one `Alert(kind="log_age")` at 6 days + 1 s, at 2 days + 1 s
run age, when the file is missing, and when it is unreadable; both problems at
once still raise one alert; the alert text contains ages only and no address,
phone or `@`; each run keeps its own `JobRun` row with
`{oldest_entry_age_seconds, timer_run_at, alerted}` (or `"missing"`), previous
rows are not removed (3 runs, first id unchanged); `recent_runs_text()` prints
the last 10 in plain words; after a run and then no completion for a day plus
2 hours the existing heartbeat alert appears for `log_age`.

### AC5 — protected places

`tests/test_log_limits_deploy.py` asserts SHA-256 equality with Base-sha for
`deploy/server/Caddyfile`, `Dockerfile` and `apps/planner/logs.py`; the
`LOGGING` dictionary evaluates equal to the Base-sha dictionary (only the
comment above it may differ); and none of the Caddyfile, Dockerfile, compose,
`apps/planner/logs.py` or the `LOGGING` value configures an access log or a
client-address field.

Direct `git diff 5c2df1c HEAD -- deploy/server/Caddyfile Dockerfile
apps/planner/logs.py` is empty. `git diff 5c2df1c HEAD -- config/settings/base.py`
changes one comment line only ("Kept at most 5 days by the host journal
(ADR-005)"); the `LOGGING` value is unchanged. The web `command:` line in
`deploy/server/compose.yaml` is unchanged.

### AC6 — full suite and untouched existing tests

Local command:

```
NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -rA -p no:cacheprovider
```

Result: **963 passed, 4 skipped in 326.79s (0:05:26)**. The 4 skips are the
pre-existing opt-ins (`NAKURU_PLANNER_TIMED_RUNS=1` twice,
`NAKURU_PLANNER_LOG_RUN=1`, `NAKURU_PLANNER_MIXED_RUN=1`).

`git diff --name-status 5c2df1c HEAD` lists 21 files: 18 added, 3 modified.
The only `tests/` entries are the three new files (`A`);
`tests/test_server_deploy_files.py`, `tests/test_planner_concurrency.py` and
`tests/test_planner_threads.py` are not in the list. No prohibited path is
touched: no existing test, no `.github/workflows/`, no `initdb/`, no
`deploy/server/Caddyfile`, no `Dockerfile`, no `apps/planner/`, no
`apps/core/alerts.py`, no `apps/core/models.py`, no migration, no template or
page. `config/settings/base.py` differs by one comment only and
`apps/core/jobs.py` by one `JOBS` line only.

GitHub CI for the head:

- Run `47964673989`, workflow `check`, event `push`, branch
  `t-021-i001-task011`, head SHA `95fcdf9...`, conclusion **success**,
  4m36s (job `test` 4m32s), created 2026-12-08T01:41:31Z.
- The AC6 "once on main after the merge" run is post-merge and was not part of
  this testing pass.

### AC7 — runbook review (documentation)

Read in full: the "Log limits on a server copy (7-day promise)" section of
`hosted-staging.md` (lines 196–289), both routes of `droplet-deploy.md`
(browser console lines 103–135; PC/SSH lines 195–211), and `README.md`
(lines 25–28).

Present for an already set-up copy, in plain words:

- limits: all four containers to journald; journal 5 days in daily files;
  nightly 03:30 Nairobi run; firewall logging off; four text logs daily rotate
  keeping 5; 04:00 Nairobi job and its three alert cases;
- apply step: `bash deploy/server/host/apply-host.sh`, safe to run twice, no
  `setup.sh` rerun;
- one-command check: `bash deploy/server/host/check-logs.sh`, and that it
  prints nothing secret and no address;
- good result: `journald` for all four, journal and text-log oldest entry 6
  days or less (with which line the alert watches), last run within a day,
  `Firewall logging: off`, last 10 runs one per day;
- what the apply deletes and that it deletes nothing else: journal entries over
  5 days, whole text-log copies holding a line over 5 days, stopped
  `nakuru-test` containers with their log files; never the database, volumes,
  backups or other `/var/log` files; later runs change nothing;
- what to do if not good: rerun apply/check, what each bad line means, the
  timer status/start commands, and stop-and-tell-lead;
- reverse step: `bash deploy/server/host/reverse-host.sh`, plus the note that
  containers keep journaling until a redeploy;
- forced run for TASK-012 AC5: move the status file aside, run
  `jobs.run_now('log_age')` through `docker compose exec -T worker`, move it
  back;
- no step asks komy to paste server output into a chat; both runbooks say not
  to.

Judgement: a non-technical person can follow the steps, the check and the
reverse by copying the given lines; the few technical words ("journal",
"driver") are explained in the same sentence. The PC route's good-result and
not-good paragraphs point back to the browser route on the same page rather
than repeating them; that is a readability choice, not a missing item.

## Commits

| Commit | Meaning |
| --- | --- |
| `5c2df1c` | Base-sha on main (merge of PR #20, T-020/TASK-009) |
| `95fcdf9` | Lead commit on `t-021-i001-task011`: all TASK-011 code, tests and runbooks; head tested here |

## Local and CI results (summary)

- Targeted collection of the new files: `test_log_age_job.py` 11,
  `test_log_cleanup.py` 7, `test_log_limits_deploy.py` 18 (36 new tests).
- Full suite on the head: 963 passed, 4 skipped (326.79s), matching the lead's
  963/4 expectation (base 927 + 36 new).
- GitHub CI on the head: success (run 47964673989).

## What TASK-012 and TASK-013 receive

1. **Repeatable step** for a set-up copy: `bash deploy/server/host/apply-host.sh`
   (settings + one-time clean-up; safe to run twice). `update.sh` runs
   `apply-host.sh settings` before the build and `apply-host.sh cleanup` after
   the services start; `SKIP_HOST=1` skips it.
2. **One-command check**: `bash deploy/server/host/check-logs.sh` — prints the
   journal's oldest-entry age, the text logs' oldest-entry age, the last run
   time, `journald`/other per container (`db`, `web`, `worker`, `caddy`),
   firewall logging state and the job's last 10 run records; exit 2 if an
   active text log still holds old lines after rotation.
3. **Job run records**: one `JobRun(job="log_age")` per run in
   `JobRun.counts`, holding `oldest_entry_age_seconds` (or `"missing"`),
   `timer_run_at` (or `"missing"`) and `alerted`; earlier records are never
   deleted; `apps.content.logage.recent_runs_text()` renders the last 10.
4. **Forced run with the status file out of reach** (TASK-012 AC5):
   `mv /var/lib/nakuru-logs/status /var/lib/nakuru-logs/status.off`, then
   `cd deploy/server && docker compose exec -T worker python manage.py shell -c
   "from apps.core import jobs; print(jobs.run_now('log_age'))"`, then move it
   back; the recipe is in `hosted-staging.md` lines 281–289.
5. **Reverse step**: `bash deploy/server/host/reverse-host.sh` restores the
   host's logrotate files and earlier firewall logging level and removes the
   timer/service, drop-in and logrotate config; containers keep journaling
   until an earlier version is redeployed.

## Known limits carried forward

- **Reviewer finding 9 (info, pass 1; carried to TASK-012 AC3 tester).**
  (a) `docker rm` without `-v` cannot remove the named `dbdata` volume by
  construction, but the hosted copy should still be observed once; (b)
  `logrotate --force /etc/logrotate.d/nakuru-logs` against the real Ubuntu
  `rsyslog`/`ufw` files after the `unlist` rewrite still needs one observation
  on the hosted copy.
- **Partial-rewrite note (reviewer pass 2, note to lead).** `clean_logs.py`
  evaluates `unlist` over the logrotate files as a list comprehension, so a
  file processed before an offending one is already rewritten when a later
  file fails and the step exits 1. It fails safe (no duplicate entry, originals
  saved under `/var/lib/nakuru-host-state/logrotate-original`, fully
  reversible) and the mixed case is not covered by a test; carried to
  TASK-012's guided sitting.
- **readiness-018 F-038 (sending machine's address kept only as a plain hash
  prefix) to TASK-012 AC4 and TASK-013 AC1.** TASK-011 reads, records and
  writes no sending address. Recommended for TASK-012: record the sending
  address only through a keyed hash whose key never enters the repository, a
  chat or evidence (kept 8 days, then deleted), or use only the building
  session's own cloud address; the tester must still be able to match it on
  day 8.
- **readiness-018 F-039 split.** The clean-up's year-less syslog handling
  belongs to TASK-011 and is covered by `test_log_cleanup.py` (New Year and
  leap day; year from the line's month against now, never the file mtime
  alone). The day-8 reading rule (store c) belongs to TASK-013 AC1; recommend
  inferring the year from the line's month against the inspection date.
- **Not on a real server.** Every result above is from made-up host trees,
  stand-in `docker`/`logrotate`/`journalctl`/`ufw`/`systemctl` commands and the
  test clock. Deployment and the real-host observations are TASK-012.
