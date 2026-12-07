# TASK-008 evidence — private link, last visit, deletion and log controls (I-002, T-019)

Tester record, T-019 pass 3 (passes 1–2 in the same session). The tester
did not build this; nothing in source, tests or expected values was changed.
All people, plans, tokens, addresses and answers here are made up. Tokens
appear only as short hash prefixes (6 hex characters), never in full. Settings
secrets never appear (they are written `[REDACTED:secrets]`).

Repository: `/home/user/nakuru-poultry-platform`
Branch: `t-019-task008`
Base/main: `0b9c090c27ebb45e86b991f5c4ff5d7718359fcf`
Previous head: `fa75ca386416c952273ff2664c56ddefecc30c7f`
Current head: `eb6a7ad9021a1c21d015cc1701ce745e3e495872` (parent `fa75ca3`,
test-fix 1; the only change from `fa75ca3` is `tests/test_planner_logs.py`)

## Result per criterion

| AC | Result | Basis |
| --- | --- | --- |
| AC1 | **Met** | Link/plan/open/help/expired/unmatched/cookie-free tests below; 200 statuses and the one fixed expired page are asserted byte for byte. |
| AC2 | **Met** | Moved-clock tests assert exact `last_visit` values after each step; the restore point is argued structurally (see AC2). |
| AC3 | **Met** | Moved-clock job tests assert the 30-day and 5-minute edges, one count only, the run row in both switch states, and the 3-hour heartbeat. |
| AC4 | **Met** | 256-bit form tokens, SHA-256 hash-only storage and no clear token in any field; 100,000 random links find no plan and all get the expired page. |
| AC5 | **Met** | In-process tests plus the independent local server run below: zero token/answer/address matches in captured output and **both** collected email files (the test now scans every file); switch-off repeat is one not-available page. |
| AC6 | **Met** | Both languages: link, plan, help and expired pages are far under 100 KiB with no external reference. |
| AC7 | **Met** | Zero event/access rows for the whole AC1–AC5 sequence; no token, upper-case token, client address or answer in any captured record; planner warning/log lines hold no input. |

**ACs with no covering test: none.**

## Local results

### Full suite

Command (foreground):

    NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -rA

**898 collected: 895 passed, 3 skipped, 0 failed in 314.75 s (0:05:14).**
The three skips are the two T-018 timed runs and the opt-in AC5 server run.

This full-suite result is from `fa75ca3`. Pass 3 also ran the full suite at
`eb6a7ad`: **895 passed, 3 skipped, 0 failed in 303.69 s (0:05:03)**; the
test-fix changes only `tests/test_planner_logs.py`, so the AC1–AC4, AC6 and
AC7 coverage is unaffected. Pass 3 re-ran the AC5 file separately (16 passed,
below), and CI runs the ordinary full build on `eb6a7ad`.

The long test
`tests/test_planner_link.py::test_100000_random_links_find_no_plan_and_get_the_expired_page`
ran alone with `--durations=0`: **121.57 s call** (0.27 s setup, 0.01 s
teardown). That is under the task's "about two minutes" ordinary-build rule.
`NAKURU_PLANNER_LINK_COUNT` (default 100,000) lowers the count for rehearsal.

Test authorship: the implementer of this task wrote `tests/test_planner_link.py`
(22 tests), `tests/test_planner_job.py` (16), `tests/test_planner_logs.py` (16)
and the logged three-line helper edit in `tests/test_planner_plan.py`
(`_page_numbers` ignores runs of 32+ letters/digits so the 64-character token
is not counted as a number). The other 844 tests are pre-existing. The tester
authored none.

### Page weights and `/planner` without a slash (evidence run)

Command:

    NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_link.py -s -q -k "light or slash"

`/planner` (no trailing slash) answers **301**, `Location: /planner/`. It lies
outside `/planner/`, so no planner address is involved; recorded for the lead,
not changed (planner question 10).

Page weight in bytes (limit 102,400):

| Page | sw | en |
| --- | --- | --- |
| link | 930 | 907 |
| plan | 4,962 | 4,964 |
| help | 5,035 | 5,033 |
| expired | 675 | 675 |

### Scope

`git diff --name-status 0b9c090 fa75ca3` shows exactly the 15 files in the
task's scope: 8 modified and 7 added, all under `apps/planner/**`,
`templates/planner/**`, `apps/core/jobs.py` (one added `JOBS` line only),
`tests/settings_task008_local.py`, the three new `tests/test_planner_{link,job,logs}.py`,
and the logged helper edit in `tests/test_planner_plan.py`. No `config/**`,
`deploy/**`, `.github/workflows/**`, `Dockerfile`, `pyproject.toml` or
`requirements.txt` change; no migration.

Test-fix 1 (`git diff --name-status fa75ca3 eb6a7ad`) changes **only**
`tests/test_planner_logs.py` (5 insertions, 1 deletion); no product file, no
other test and no scope change.

## GitHub CI

Run **47869907055** on `t-019-task008`: **success**, head
`fa75ca386416c952273ff2664c56ddefecc30c7f`, **4m15s** (created
2026-12-07T16:43:13Z, updated 16:47:28Z).
<https://github.com/solaeg-art/kenya-poultry/actions/runs/47869907055>

Run **47875551203** on `t-019-task008` (test-fix 1): **success**, head
`eb6a7ad9021a1c21d015cc1701ce745e3e495872`, **5m20s** (created
2026-12-07T17:10:40Z, updated 17:16:00Z).
<https://github.com/solaeg-art/kenya-poultry/actions/runs/47875551203>

CI runs the ordinary build only; the server-based AC5 run is local evidence
(CI cannot start gunicorn on a free port with a collected mail directory under
the unchanged workflow).

## AC5 server run (opt-in, independent)

Command (foreground):

    NAKURU_PLANNER_LOG_RUN=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_logs.py --create-db -v -rA -s

Result: **16 passed in 6.44 s** (pass 3; the pass 2 run was 16 passed in
7.06 s).

- **Email files collected: 2; error reports: 2.** Both are in the
  forced-error copy's mail directory (`tests.settings_task008_local` with
  `NAKURU_DB_PLANNER_NAME=test_nakuru_planner_missing`). Both are reports of
  the forced error: the planner submit (`views.py:201` → `plans.py:56`) and
  the link GET (`views.py:413` → `plans.py:109`). Both subject and body start
  "Error on a planner address; details withheld" with `OperationalError`;
  neither holds a token, an answer, a form field or a client address.
- **Captured lines:** gunicorn-on **7**, gunicorn-error **52**, gunicorn-off
  **7**.
- **Made-up token prefixes searched (pass 3 run):** `00b76c`, `6723ca`,
  `745f81`, `7f4158`, `88a36c`, `8b08ac`, `c00b25`, `ddf79d`. **Zero
  matches** for every token and its upper case, every made-up answer in the
  fixture's spellings, `form_token`, and the documentation client address.
  The test's count assertion `len(scanned) == len(all_mail) == len(on_disk)`
  passes with 2 of 2 files scanned, so this is an automated scan of both, not
  a manual reconstruction.
- **Switch-off repeat:** 7 addresses/methods, after made-up plans existed,
  returned one identical 200 page containing "not available"; zero mail and
  zero log matches.
- **Caddy is not run** on the local copy: the harness starts only the
  unchanged compose web command (gunicorn). Caddy output therefore does not
  exist locally, and the Caddy/hosted-log question stays with TASK-010 and
  SPIKE-005. Gunicorn's access log stays off (the compose web command passes
  no access-log option); the captured output is startup/error output only.

### Capture method and search terms

`tests/test_planner_logs.py`'s `LoggedServer` starts the unchanged compose web
command on a port from `_free_port()` with
`GUNICORN_CMD_ARGS="--threads 8 --timeout 120"`, the switch on (and a second,
switch-off copy), and `DJANGO_SETTINGS_MODULE=tests.settings_task008_local`.
It writes the server's standard output and standard error to `stdout.log` and
`stderr.log` and gives Django's file-based email backend a mail directory
(`NAKURU_TASK008_MAIL_DIR`), collected after each copy ends. The forced error
is a second copy whose planner database name does not exist.

The search (`_scan`, `_answers_in`) is applied to all three captured server
texts and to every collected email file:
- each made-up token and its upper case (recorded only as the 6-hex prefixes
  above);
- every answer value of the made-up fixture `fr002_example`, in `name=value`,
  Python dict/list repr and JSON spellings (values not reproduced here);
- the literal `form_token`;
- the documentation client address `203.0.113` (a made-up range).

In-process tests additionally use Django's locmem outbox and `caplog` for the
same spellings, and call Django's real `AdminEmailHandler` for an email subject
and body check.

### Local-only settings module (full text)

`tests/settings_task008_local.py` (one committed new file, outside
`config/settings/`; imported by no existing file):

```python
"""The one local-only settings module of TASK-008's AC5 (T-019). It is used
only by the opt-in server run of tests/test_planner_logs.py: DEBUG off, a
made-up ADMINS address, and Django's file-based email backend writing to a
directory the run reads after the server ends. No key, no real address.
No existing file imports it; CI, the hosted copy and production never use
it. It lives outside config/settings/, so no settings module there sets
ADMINS.
"""
import os

from config.settings.test import *  # noqa: F401,F403

DEBUG = False
ADMINS = [("Farm test", "farm-test@example.invalid")]
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = os.environ["NAKURU_TASK008_MAIL_DIR"]
```

### No `ADMINS` under `config/settings/`

A search of `config/settings/*.py` for `ADMINS` finds **no match**; the test
`test_no_existing_settings_module_under_config_settings_sets_admins` passes.
The local module lives under `tests/`, and
`test_the_local_only_settings_module_is_imported_by_no_existing_file` confirms
no existing `.py`, `.yaml` or `.yml` file imports it.

## AC1–AC7 covering tests and what they assert

### AC1

`tests/test_planner_link.py`
- `test_the_shown_plan_carries_one_clickable_private_link_to_the_link_page`
  (both languages): first submit, repeat submit and "Open my plan" each carry
  exactly `[("a", "href", "/planner/<lang>/p/<token>/")]`; the address also
  appears as text with the made-up unapproved line; same-origin referrer.
- `test_the_link_page_names_only_the_planner_and_two_buttons_and_records_nothing`:
  status 200; visible text is exactly the planner title and the two button
  labels; no token in any address attribute; the two POST forms are
  `/planner/<lang>/open/` and `/help/`; token only in their hidden body field
  (twice); `last_visit`, `updated_at`, `state`, `EventLog`, `AccessLog` and
  the outcome counts are unchanged.
- `test_open_my_plan_shows_the_plan_and_open_for_help_shows_what_the_farmer_sees`:
  open shows the plan; help is the same page plus the help note; no redirect
  and no `Location`; only the one link-page href holds the token.
- `test_every_wrong_old_mistyped_or_deleted_link_and_unmatched_path_gets_the_same_expired_page`:
  33 method/path pairs (unknown, short, 5,000-character, NUL/percent/Unicode,
  upper-case, truncated, extra-suffix, wrong language, `/planner/` itself,
  wrong method on submit/open/help, etc.) all answer 200 with the
  byte-identical expired page; unknown/empty/odd body tokens for both open and
  help do the same; a plan deleted by the job gives the same page for its own
  link, open and help.
- `test_the_busy_and_expired_pages_carry_no_token`; the switch-off test
  (every address/method returns the one not-available page, zero planner
  queries, nothing read, last visit unchanged); the cookie-free test with
  three visitor states.

### AC2

`tests/test_planner_link.py`
- `test_last_visit_moves_only_for_the_submit_and_each_open_my_plan_press`:
  submit sets `last_visit == attempt_started_at == submit moment`; a link GET,
  five messaging-app preview user agents (GET and HEAD), two help presses and
  a repeat submit move nothing (and `updated_at` does not move); each open
  press moves `last_visit` to that press's exact moment.
- `test_nothing_after_deletion_keeps_or_brings_back_a_plan`;
  `test_a_press_on_a_plan_still_writing_shows_busy_and_moves_nothing`;
  `test_a_restore_of_the_platform_database_does_not_move_a_last_visit`.
- `tests/test_planner_job.py::test_a_visit_keeps_a_plan_alive_for_30_more_days_and_a_link_preview_does_not`.

Restore argument (review pass 1 finding 6): the automated test runs the restore
drill's replay step (`apps.ledger.replay.replay`) with a plan present. The
conclusion is structural: plan rows live in the planner database alias
(`config/settings/base.py:110-116`, ADR-002) which has no backup, and the drill
recreates only the platform database (`apps/ledger/drill.py:169`), so a
platform restore can neither restore nor change plan rows. The full restore
drill itself runs and passes in the suite
(`tests/test_task006_restore_drill.py`).

### AC3

`tests/test_planner_job.py`
- One JOBS entry `("planner_sweep", HOUR, 0, "apps.planner.jobs.sweep")`.
- 30-day edge: one minute past is deleted, one minute inside stays, the job is
  idempotent, and a later run deletes the edge plan once it passes.
- A visit (open press) keeps a plan 30 more days; a link preview and help do
  not.
- Batch deletion (batch size patched to 2; 5 plans).
- 5-minute edge: 5.5 minutes is cleared and counted once, a repeat run does not
  count again, 2.5 minutes stays; 4:59 stays.
- A repeat submit that meets a stale row clears it, counts one not made, makes
  no stand-in request, and shows busy; the next submit makes the plan. A
  younger writing row is untouched. An open press clears and shows busy; help
  writes nothing even on a stale row. Job/press race counts once.
- Switch-off: `run_due(only=["planner_sweep"])` completes; the run row stores
  `{"deleted": 1, "cleared": 1}`.
- The job never reads the switch and takes no call slot (both made to raise).
- One run per hourly slot, catch-up later.
- The existing heartbeat alerts once at 3 hours (1-hour interval + 2-hour
  grace), not one minute before.

### AC4

`tests/test_planner_link.py`
- 50 distinct 64-hex form tokens; each plan stores only its SHA-256 hash; no
  concrete field of any row holds the token; the outcome counts do not; the
  lookup uses hashes only (upper-case token and the hash itself both miss).
- `lookup` returns None for empty, whitespace, NUL, a lone surrogate, 10,000
  accented characters, SQL text, `%s%s` and a 70-character string, and never
  raises.
- 1,000 and 100,000 random 256-bit made-up links against 5 made-up plans: all
  answer 200 with the byte-identical expired page and no plan is found; the 5
  plans remain.
- Token generation is the existing form generator `secrets.token_hex(32)` =
  256 random bits (`apps/planner/views.py:149`); storage hashes only
  (`apps/planner/plans.py:36-40`). Inspection only; no second generator.

### AC5

In-process (`tests/test_planner_logs.py`): redaction of token-shaped values
and link segments; the filter installed on Django's loggers and handlers and
the AI library at warning; child `django.security.*` records reach the console
redacted; an unhandled submit or link error sends exactly one email to the
made-up ADMINS address with no token, answer, `form_token`, `POST` or client
address; a non-planner record keeps its report; the cached record message and
the real `AdminEmailHandler` subject/body hold no token or address; a
`django.server` planner line is withheld and a non-planner line keeps its
text; a planner-database failure on open/help is a 500, not the expired page,
with a withheld email; the AI loggers are above INFO; zero event/access rows
and no input in any captured line; no `config/settings/*.py` sets `ADMINS`;
no existing file imports the local module. The opt-in server run is described
above.

### AC6

`tests/test_planner_link.py::test_the_link_page_and_the_plan_page_are_light`
(both languages): link, plan, help and expired pages are ≤ 100 KiB,
same-origin, no `http` or `//` outside the style block, no
script/image/iframe/link/object/embed/video/audio or `url(`/`@import`, and
every `src`/`action`/`href` starts `/planner/`. Measured weights are in the
table above.

### AC7

`tests/test_planner_logs.py::test_planner_requests_add_no_event_or_access_log_row_and_no_log_line_holds_an_input`:
after a submit, repeat, refused input, link GET, open, help, six unmatched
paths, a deleted plan, the job and a forced error, `EventLog` and `AccessLog`
counts are unchanged, and no token, upper-case token, second token, client
address or answer appears in any captured record; planner lines that are below
warning hold no answer. `test_the_link_page_..._records_nothing` also checks
the link GET adds no event/access row and no count; the redaction tests cover
the record text. No planner code logs anything outside `apps/planner/logs.py`.

## Owner's answers (recorded in the task's Decisions log)

- Question 1: **"Clickable link"** — the plan page carries one clickable
  `<a href>` to the farmer's own link page plus the address as text; the
  Constraints reading of AC1's "no page after the link page carries the token
  in an address" applies.
- Question 2: **"Leave as is"** — the submit keeps accepting any non-empty
  form token.

## Test-fix 1: the pass-2 tester finding and its fix (closed)

**Finding (pass 2, test-side):** `tests/test_planner_logs.py` built the search
dictionary with `path.name[:12]`. Two mail files collected in the same second
shared that prefix, so the second overwrote the first under one key: only one
file entered `_scan`, and the print said `error reports: 1`, although both
files were forced-error reports. The product result was unaffected (both files
had been read by hand and were clean), but AC5's automated "every email file"
coverage was incomplete.

**Fix (implementer, test-fix 1; commit `eb6a7ad`, parent `fa75ca3`):** the key
is now `f"mail:{path.relative_to(tmp_path)}"` (unique per copy and file), and
the test asserts
`len(scanned) == len(all_mail) == len(on_disk)` before searching
(`tests/test_planner_logs.py:472-476`). The only changed file from `fa75ca3`
is `tests/test_planner_logs.py` (5 insertions, 1 deletion).

**Verification (pass 3, independent):** 16 passed in 6.44 s; print
`EVIDENCE email files collected: 2 error reports: 2`; the count assertion
passed with 2 of 2 files scanned; zero matches for the 8 made-up token
prefixes, the answers, `form_token` and the client address in both files and
all captured output. The fix is accepted.

**Renewed review (reviewer-3, MiniMax, PASS; task record "Renewed review
after test-fix 1"):** only the test file changed; unique keys cover both
files; the count assertion cannot pass vacuously because line 481 still
requires at least one collected error report; the error-report count is now
correct. Three info findings were carried (listed under Known limits).

## Known limits and carried findings

### Review pass 1 findings 5–10 (carried)

5. [info] `apps/planner/plans.py` `delete_expired()`'s `while True` can in
   principle re-select once more if a concurrent transaction changes
   `last_visit`; no AC affected and it terminates.
6. [info] The AC2 restore check runs the drill's replay step, not a full
   database restore; the structural argument is stated under AC2.
7. [info] The 100,000-link test is an ordinary build test; measured 121.57 s
   alone locally, and CI's observed job duration is 4m15s.
   `NAKURU_PLANNER_LINK_COUNT` lowers the count for rehearsal.
8. [info] A HEAD/non-GET on a valid link address answers the expired page
   (the link is GET-only, ADR-005); preview-style HEAD moves no last visit.
9. [info] The one token-holding href also appears on the "Open for help" page,
   because help is the plan page plus one note line; read as the same plan
   page, it complies.
10. [info] `find()`'s scope-purpose label still says "a repeated submit", though
    it now also serves the link/open/help lookups; the scope itself is what the
    guard checks. The reviewer withdrew this as a defect in pass 2.

### Review pass 2 new findings 1–3 (carried)

1. [low] The filter's own `except` branch
   (`apps/planner/logs.py:95-97`) does not refresh the cached `record.message`
   (nor clear `record.request`); the token-bearing planner path returns before
   this branch, so no token reaches an email by this route. Optional one-line
   fix.
2. [low] The IPv6 alternative of the `ADDRESS` pattern
   (`apps/planner/logs.py:28-29`) over-matches ordinary colon-separated text
   (for example `12:34:56`), so some non-planner `django*` messages are
   over-redacted; over-redaction, never a leak.
3. [info] Address redaction applies to every `django*` record; a non-planner
   `django.server` request line keeps its path and status but loses the
   address. A planner request line is withheld entirely. Recorded so the rule
   is explicit.

Pass 1 findings 1–4 were fixed in `senior-dev-2` and re-checked by review pass
2: cached message/subject redaction; a planner-database failure is a 500, not
the expired page; `django.server` filtered; unused `limits` import removed.
Their tests are in the passing suite above.

### Renewed review after test-fix 1 — info findings 1–3 (carried)

1. [info] `tests/test_planner_logs.py:476` — the new count assertion
   `len(scanned) == len(all_mail) == len(on_disk)` passes on zero files; the
   run is not vacuous because line 481 still requires at least one collected
   error report. Optional fix: add `and len(all_mail) >= 1`.
2. [info] `tests/test_planner_logs.py:475` vs `:391` — `on_disk` counts only
   regular files (`p.is_file()`) while `mail_files()` returns every glob entry;
   a directory inside a mail directory would make the counts differ and fail
   the assertion. Django's filebased backend writes only regular files, so
   this would be a false alarm, never a missed file.
3. [info] `tests/test_planner_logs.py:472-473` — the printed evidence line
   still reports only counts, not the per-file keys; a reader cannot see which
   files were scanned from the print alone. Optional fix: extend the print to
   list the `mail:` keys.

The renewed review also confirmed: only the test file changed; every collected
file is scanned under a unique key (`on/mail/...`, `error/mail/...`,
`off/mail/...`); the count assertion cannot pass vacuously because line 481 is
unchanged; the error-report count now counts every file; the search terms and
tolerances are untouched.

### T-018 review pass 2 findings 1–10 (carried)

1. [info] A wrong equipment count or open-kind number equal to a rule output is
   shown (ADR-004's literal rule); carried to komy as risk-owner through the
   lead. Not this task (check/rules).
2. [minor] `_make_plan`'s `finally` block skips slot release if row cleanup
   raises; no criterion needs it and the block is unchanged.
3. [minor] An abandoned stand-in call thread can hold a worker thread up to an
   hour in silent mode; stand-in/drill copies only. AC5's server run uses the
   normal stand-in.
4. [minor] The timed run's 95th percentile is one rank high; T-018's test;
   TASK-007's AC7 evidence stands.
5. [minor] "kideri" in two made-up Swahili lists; carried to the word-list
   sign-off (SLICE-007).
6. [info] Migration 0004 completeness is not pinned by a build test; this task
   adds no migration.
7. [info] Unlock result unchecked and dependence on `CONN_MAX_AGE = 0`
   (`limits.py`, not touched).
8. [info] Timed runs evidenced only by the implementer — closed by T-018's
   tester runs.
9. [info] The stand-in choice is a module constant; AC5/AC7 again assume it (no
   key, no outbound).
10. [info] The evidence file was missing at review time — closed; this file is
    the tester's deliverable.

### T-018 renewed review findings 1–3 (harness-only, carried)

The new AC5 class avoids them without editing
`tests/test_planner_concurrency.py`: (1) the port always comes from
`_free_port()`, never an explicit "0"; (2) the start probe catches `OSError`
and `http.client.HTTPException`; (3) a failed start reports the server's error
output, so a free-port race stays diagnosable.

### T-017 final review findings 1–7 (carried; none needed by this task)

1. `density.csv` vs `house.csv` (rule tables).
2. Far/upslope placement not drawn (sketch).
3. Smallest plannable land stricter than the ranges table (engine).
4. Empty band under the drawing (plan-page layout); this task adds a line to
   `templates/planner/plan.html` and does not change the drawing area.
5. "1 metres" (wording).
6. Scale-bar number outside the digit audit (T-017's page audit; different
   from this task's token digit-audit edit).
7. `water_storage` excluded in a table-set assertion (T-017's test).

### TASK-004 reader gap (carried)

`apps/numreader/reader.py` reads "one hundred and thirty-three" as 100, 30 and
3, so two English good texts are withheld (7.4%). The reader is TASK-004's, the
check is TASK-007's, and no TASK-008 criterion uses either; not touched here.

### Planner questions 8 and 10

- **Question 8 (hosted logs / Caddy):** out of scope here. Gunicorn's access
  log is off in the compose command, but a reverse proxy in front of the hosted
  copy may log the request address, which holds the token for a GET of the link.
  The hosted log inventory is TASK-010; Caddy is not run locally. Carried to
  TASK-010 and SPIKE-005.
- **Question 10 (`/planner` without a trailing slash):** outside `/planner/`;
  Django answers **301** to `/planner/`, recorded here; no change is made.

Planner questions 3–7 are answered by the implementation and Decisions log
(5-minute repeat-submit behaviour; ±1-minute 30-day tests and no exact edge;
the logged digit-audit helper edit; the 100,000-link ordinary test; opt-in
server evidence), and review pass 2 confirmed them.

## Environment note

An earlier opt-in run (pass 2) printed "database already exists" for
`test_nakuru` and `test_nakuru_planner` (left by the suite) and reused them;
the test's own fixtures wipe plan rows, and the run still passed. Pass 3
created the databases normally. No product or test setting was changed.

## Conclusion

On `eb6a7ad` (test-fix 1; only `tests/test_planner_logs.py` changed from
`fa75ca3`), the local suite is green (**895 passed, 3 skipped in 303.69 s**),
the independent opt-in AC5 run is green (16 passed; **2 of 2** email files
scanned; zero token/answer/address matches; switch-off repeat one page), the
page weights are far under 100 KiB, the scope from Base-sha is exactly the 15
allowed paths plus this one test-file fix, CI run 47875551203 succeeded on
`eb6a7ad`, and the earlier `fa75ca3` run also succeeded. All seven criteria
have covering tests and are met. The pass-2 tester finding is fixed and
verified; the renewed review's three info findings are carried.
