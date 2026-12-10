# TASK-015 evidence (T-033, I-002 TASK-015)

Made-up data only (CON-004). Branch t-033-i002-task015 from 593bcaf. Pass 1 by senior-dev. The suite line and the
patch name are in section 11. Nothing here is a tester's or the lead's verdict.

## 1. The engine is untouched (AC3, VER-212 (0))

`git diff 593bcaf --stat -- apps/planner/engine.py apps/planner/tables.py apps/planner/ranges apps/planner/rules
tests/test_planner_plan.py tests/test_planner_rules.py tests/planner_plan_fixtures.py tests/conftest.py apps/core deploy
config .github templates/web` and the five migrations 0001 to 0005 shows no change (empty output). In
apps/planner/fields.py the `BUDGET_BANDS` line is byte-identical; the only changes are a new separate list
`OFFERED_BUDGET_BANDS` (the form's two bands), the form's budget field reading that list, and `step` "any" on length
and width. `Q057` in tests/test_planner_form.py is untouched. tests/test_planner_drift_build.py also pins the sha256 of
engine.py, tables.py and the four tables the copy reads.

## 2. The answer-limits copy and its made-up sign-off record (AC6)

apps/planner/answer_limits/answer_limits.csv, in its own folder, outside apps/planner/rules/ and apps/planner/ranges/.
Table file format, name `answer_limits`, version 1, checked `no`. It holds, in metres: length 3 to 30, width 2 to 12,
layers 20 to 5000, smallest land (longer by shorter) 8 by 4 for flat dry and not sure, 9 by 4 for sloping and wet after
rain, lowest band `k200k_to_500k`; and four `checked_against` rows (table, version, fingerprint) for house_ranges,
sketch_sizes, placement and house, plus the made-up sign-off rows (list LP-P1, status unchecked, made-up test checker,
date, note). An `unaffected` row (table, version, fingerprint) is how a later table version states that the copy is
unaffected; none ships.

## 3. New lines for komy's reading (16 English, 16 Swahili; AC6)

The Swahili is made up and not approved by any test. Slots in braces are filled only from the copy or the engine's
recomputation. The old "Under KES 200,000" choice label (`choice_under_200k`) and the general message
(`message_inputs_do_not_fit`) are removed from wording.json. The lines live in apps/planner/refusal_wording.json, apart
from `wording.ENTRIES`.

| No. | Key | English | Swahili |
| --- | --- | --- | --- |
| 1 | `fr009_heading` | Some answers do not fit the rules, so the planner makes no plan: | Baadhi ya majibu hayafai kwa sheria, hivyo mpangaji hautoi mpango: |
| 2 | `fr009_length_metres` | Length: must be from {low} to {high} metres. | Urefu: lazima uwe kuanzia mita {low} hadi mita {high}. |
| 3 | `fr009_length_feet` | Length: must be from {low} to {high} feet. | Urefu: lazima uwe kuanzia futi {low} hadi futi {high}. |
| 4 | `fr009_width_metres` | Width: must be from {low} to {high} metres. | Upana: lazima uwe kuanzia mita {low} hadi mita {high}. |
| 5 | `fr009_width_feet` | Width: must be from {low} to {high} feet. | Upana: lazima uwe kuanzia futi {low} hadi futi {high}. |
| 6 | `fr009_land_metres` | Land size: too small for the house and the other places the plan needs. The smallest land the planner can plan for here is about {longer} by {shorter} metres. | Ukubwa wa eneo: ni dogo mno kwa nyumba na sehemu nyingine ambazo mpango unahitaji. Eneo dogo zaidi ambalo mpangaji anaweza kupanga hapa ni takriban mita {longer} kwa {shorter}. |
| 7 | `fr009_land_feet` | Land size: too small for the house and the other places the plan needs. The smallest land the planner can plan for here is about {longer} by {shorter} feet. | Ukubwa wa eneo: ni dogo mno kwa nyumba na sehemu nyingine ambazo mpango unahitaji. Eneo dogo zaidi ambalo mpangaji anaweza kupanga hapa ni takriban futi {longer} kwa {shorter}. |
| 8 | `fr009_budget_choice` | Budget: choose one of the listed budgets. | Bajeti: chagua moja ya bajeti zilizoorodheshwa. |
| 9 | `fr009_budget_band` | Budget: the planner cannot plan for this budget. The smallest budget it can plan for is {band}. | Bajeti: mpangaji hawezi kupanga kwa bajeti hii. Bajeti ndogo zaidi anayoweza kupanga ni {band}. |
| 10 | `fr009_layers` | Number of layers: must be a whole number from {low} to {high}. | Idadi ya tabaka: lazima iwe namba nzima kuanzia {low} hadi {high}. |
| 11 | `fr009_length_no_range` | Length: this answer does not fit the rules. | Urefu: jibu hili haliendani na sheria. |
| 12 | `fr009_width_no_range` | Width: this answer does not fit the rules. | Upana: jibu hili haliendani na sheria. |
| 13 | `fr009_land_no_range` | Land size: too small for the house and the other places the plan needs. | Ukubwa wa eneo: ni dogo mno kwa nyumba na sehemu nyingine ambazo mpango unahitaji. |
| 14 | `fr009_budget_band_no_range` | Budget: the planner cannot plan for this budget. | Bajeti: mpangaji hawezi kupanga kwa bajeti hii. |
| 15 | `fr009_layers_no_range` | Number of layers: this answer does not fit the rules. | Idadi ya tabaka: jibu hili haliendani na sheria. |
| 16 | `fr009_form_unreadable` | The form could not be read, so the planner makes no plan. Please open the form again and try again. | Fomu haikuweza kusomwa, hivyo mpangaji hautoi mpango. Tafadhali fungua fomu tena na ujaribu tena. |

Reading record (komy or a Swahili speaker he trusts; the Q-090 practice): not yet read. To be recorded by the lead.

## 4. Each criterion's run

AC3 submit coverage: the 32 combinations (about 52 to 56 submits each, with NaN, Infinity, -Infinity, 1e2 and 3e0 added
to the length, width and layers values) and, for each of the other 520 combinations, one fit-set submit (makes a plan)
and one land-too-small submit (heading plus exactly the land line), 1,040 submits in about 10 seconds.

| AC | Where | What |
| --- | --- | --- |
| AC1 | tests/test_planner_refusals.py `test_ac1_*`; browser check below | fields, two budget choices, `step` "any", removed labels gone |
| AC2 | tests/test_planner_refusals.py `test_ac2_*` | fixtures 1 to 19 in both languages, fixture 20 on a raised lowest band, each shown limit and smallest land |
| AC3 | tests/test_planner_refusals.py `test_ac3_*`; tests/test_planner_drift_build.py (engine pins) | 32 combinations (unit x ground x band value), validator list equals the engine's asks, 520 other combinations, 20 by 4 order, combined refusals, no token and no slot |
| AC4 | tests/test_planner_drift_build.py (build), tests/test_planner_limits_runtime.py (runtime) | drift cases, gate, fallback, ready step decision, errors, daily run, alert dedupe, komy page |
| AC5 | tests/test_planner_refusals.py `test_ac5_*` | looser, stricter, no-range, gaps, form could not be read, once-a-day alert |
| AC6 | tests/test_planner_refusal_wording.py | slots, unapproved marking, removed entries, no echo in body, log or rows, composing step inspection |
| AC7 | tests/test_planner_limits_migrations.py and the full suite | pinned old migrations, sqlmigrate on both databases, makemigrations checks |

Browser check (AC1, VER-212 (7)): the rendered English and Swahili forms were opened in headless Google Chrome for
Testing 158.0.8127.88 on a local copy; a script set the length and width inputs and read `checkValidity()`: length
10.55 true, width 6.25 true, length 10.555 true (type number, step any); layers 300 true and 300.5 false (step 1).

AC3 call counts (printed by the test with `-s`): per combination about 52 to 56 submits (both languages), `rule_plan`
runs 94 to 143 and `inputs_out_of_range` runs 394 to 537 in all, for example metres/flat_dry/offered band: 56 submits,
101 `rule_plan` runs, 435 `inputs_out_of_range` runs. A submit that makes a plan makes one rule run before the token is
claimed; a refused submit makes the single run plus the asks, takes no concurrency slot (the test counts `try_acquire`
calls) and claims no token (`plans.claim` never called).

## 5. How the carried findings were handled

- F-050 (design-009): the "list is empty exactly when the engine makes a plan" check is made only for the two offered
  bands; for the removed band and a second off-list value the expected page is the budget-choice line plus the
  engine-refused answers (the budget answer is not asked of the engine for an off-list value). The grid is 2 x 4 x 4 =
  32 combinations.
- F-051: the build drift test and the runtime check share `apps/planner/driftcheck.py`; section 7.
- F-052: a table gap in the single run or in the land ask gives the neutral "not planned" message, uncounted, no plan
  row (tests `test_ac5_a_table_gap_*`); the probe set is the 536 combinations.
- F-073 (readiness-023): the new entries are in their own file; tests/test_planner_rules.py, tests/test_planner_plan.py,
  tests/planner_plan_fixtures.py and `plans._SLOTS` are unchanged.
- F-074: the drift check runs at the worker's start and daily (section 7).
- Readiness-028 F-092: after a caught error in the check or the record write, the alert is still attempted once with the
  same dedupe key and window; an error in that attempt is caught too (tests `test_an_error_in_*`); the daily run does
  the same.
- Readiness-028 F-093: one line through the module logger `apps.planner.limitsgate` (under the planner's own name):
  "limits check step <step> failed: <exception class>"; no change to logging configuration, loggers or the redaction
  filter.

## 6. The runtime drift check (AC4)

Process: only the background worker runs it. At worker start it runs in the planner app's ready step, only with
`NAKURU_PROCESS` "worker" and the "worker" command together (`apps.startup_decision`); once per EAT day inside
`planner_sweep` on the first sweep of the day, after the plan deletion and the stale-attempt clearing, with every error
caught. One status record per fingerprint (the copy's fingerprint with the fingerprints of the ranges, sketch_sizes,
placement and house tables) is kept in the platform database (`LimitsCheckStatus`); on a fail or a run stopped at the
5-minute limit the worker sends "limits list check failed" through `alerts.send` with the dedupe key "limits list
check failed:<EAT date>" and a 24-hour window. Web processes only read the record. The release shown is read from the
environment variable `NAKURU_RELEASE`, or shows "unknown" (no deploy file may change).
Time limit and measured length on the made-up tables: the limit is 300 seconds; the check, the record write and the
decision measured 0.23 seconds in `test_the_measured_run_on_the_made_up_tables_is_far_inside_five_minutes`; the
check alone is 15,544 engine runs in 0.23 seconds. An interrupted run (limit reached) writes a fail record with reason
"time limit" and sends the alert; the next worker start or daily run tries again.
Jobs delayed: the worker runs its jobs one after another, so a run holds the loop for its length: on these tables a
fraction of a second, at most 5 minutes at worker start and once a day. Minute jobs whose slots fall in that time
(SMS sending, ledger probe, chick evening check, SMS health) are not run for those slots and resume at the next slot;
heartbeats (2-hour grace) are not affected.
Recorded run on a database where TASK-015's migration is still pending: a throwaway database with planner migrations up
to 0005 applied was migrated with the test settings (`manage.py migrate`), `showmigrations`, `sqlmigrate planner 0006`
and `makemigrations --check --dry-run`; a counter on `driftcheck.run` showed 0 runs for each command, and the pending
migration then applied cleanly.
Which errors attempt the alert: an error in the check, a failed check, and an error in the record write after a passing
check each attempt "limits list check failed" once (same dedupe key and window); an error in the alert itself is caught
and logged. `execute` returns "pass" (pass record written), "fail" (fail record written) or "no record" (none could be
written, so new submits stay closed); the daily run reports the same word.
Test fallback: only `ENVIRONMENT` "test" inside a pytest session that is not a management command; with any other
`ENVIRONMENT` (staging, production, local) no record means closed. In the plain run tests/conftest.py,
tests/test_planner_plan.py and tests/test_planner_rules.py are unchanged and pass. The daily run is skipped under the
fallback so the existing job tests (for example `{"deleted": 1, "cleared": 0}` in tests/test_planner_rights.py) stay
unchanged.

## 7. The build drift test (AC4)

tests/test_planner_drift_build.py: the shipped copy against the tables, 536 combinations plus the grid: 21,956 engine
runs in 0.41 seconds on this machine (about 22,000; bound 5 minutes). The runtime check without the grid: 15,544 runs.

## 8. Migration (AC7)

`0006_limits_check_and_counts` creates two platform-database tables, `planner_limitscheckstatus` and
`planner_limitscount` (the two new counts, "limits list check failed" and "validator and engine disagree", as columns of
a table of their own so the outcome count keeps its shape), both added to the router's platform list. 0001 to 0005 and
apps/core/migrations are byte-identical.

`sqlmigrate planner 0006_limits_check_and_counts --database default`:

```
BEGIN;
-- Create model LimitsCheckStatus
CREATE TABLE "planner_limitscheckstatus" ("fingerprint" varchar(64) NOT NULL PRIMARY KEY, "passed" boolean NOT NULL, "checked_at" timestamp with time zone NOT NULL, "reason" varchar(200) NOT NULL, "release" varchar(64) NOT NULL);
-- Create model LimitsCount
CREATE TABLE "planner_limitscount" ("day" date NOT NULL PRIMARY KEY, "limits_check_failed" integer NOT NULL CHECK ("limits_check_failed" >= 0), "disagree" integer NOT NULL CHECK ("disagree" >= 0));
CREATE INDEX "planner_limitscheckstatus_fingerprint_4357f652_like" ON "planner_limitscheckstatus" ("fingerprint" varchar_pattern_ops);
COMMIT;
```

`--database planner`: `BEGIN;`, two `-- (no-op)` comment lines under the two "Create model" headings, `COMMIT;`.
No ADD COLUMN and no DROP DEFAULT occur because no column is added to an existing table.
`makemigrations --check --dry-run` and `makemigrations planner --check --dry-run`: "No changes detected".

## 9. Changed I-002 tests and why

- tests/test_planner_form.py: `test_fields_match_fr001_exactly` asserts the two v014 budget choices instead of three
  (FR-001 v014). The nine refusal cases of `test_ac3_inputs_that_do_not_fit_get_the_plain_message` now assert the
  heading line plus exactly the expected lines in each language instead of the removed general message (FR-009 v014;
  stronger than before: exact lines, not a contained message); the "land cannot fit the smallest house" case, a 2.5 m
  length, now expects the length line because 2.5 m is shorter than the smallest house; the no-form-token test asserts
  the "form could not be read" message. A helper `_paragraphs` and a table `EXPECTED_LINES` were added. `Q057` and
  every other test are unchanged.
- tests/test_planner_counts.py: the two new counts are added to the page's columns and to the expected numbers (zeros in
  the scripted run).
- New files: tests/planner_limits_helpers.py, tests/test_planner_refusals.py, tests/test_planner_drift_build.py,
  tests/test_planner_limits_runtime.py, tests/test_planner_refusal_wording.py, tests/test_planner_limits_migrations.py.
- Not changed: tests/test_planner_plan.py, tests/test_planner_rules.py, tests/planner_plan_fixtures.py,
  tests/conftest.py and every test that is not I-002's own.

## 10. Finished tasks at the final head (for the tester to confirm)

Per task, read for this head (changed paths are listed below; `git diff --name-status 593bcaf` is the source):

| Task | Trigger read for this head | Result |
| --- | --- | --- |
| TASK-004 | AC6 (the Swahili reading) relies on apps/numreader/forms_set/sw.json and tests/test_numreader_forms.py; neither changed, and apps/numreader is untouched | holds; no new reading |
| TASK-005 | three-band list and general message superseded by v014 | re-proven by AC1 and AC2 |
| TASK-006 | rule tables, plan code, plan, form-result and link page templates, plan-page wording entries unchanged | trigger does not fire |
| TASK-007 | AC6 rerun once (submit path and views changed); AC4, AC5 inspections and AC7 not triggered (client, stand-in, token code, planner settings unchanged) | AC6 rerun left to the tester |
| TASK-008 | AC5 rerun once (views changed); AC4 inspection not triggered (token making in views.py, plans.py hashing and the plan model unchanged) | AC5 rerun left to the tester |
| TASK-009 | AC2, AC7 rely on templates/web and planner partials; none changed | not rerun |
| TASK-010 | changed no repository file | nothing to show |
| TASK-011 | its AC4 (models match migrations) with the new models and migration 0006 | `makemigrations --check --dry-run` clean, tests/test_planner_migration_check.py passes; the new models are in the router's platform list |
| TASK-012 | rights on the planner database: only new platform-database tables, no planner-database change; migration 0005 byte-identical | no trigger; tests/test_planner_rights.py passes unchanged |
| TASK-013 and TASK-014 | rely on deploy/server/compose.yaml, unchanged | hold |

Changed files are only apps/planner (fields, wording, views, validate, apps, jobs, models, routers, backoffice and new
modules and files), two I-002 tests and new tests, one new migration and this file. Triggers read for this head:
TASK-005's three-band list and general message are superseded (re-proven by AC1 and AC2); TASK-006's trigger does not
fire (no rule table, plan code, plan, form-result or link page template or plan-page wording entry changed; the removed
band label and general message leave by design); TASK-007 AC6 and TASK-008 AC5 need one rerun by the tester because the
submit path and views changed; TASK-007 AC4 and AC5 inspections and TASK-008 AC4's are not triggered (client, stand-in,
token code and planner settings unchanged); TASK-009's width and look criteria are not triggered (templates/web and the
planner partials unchanged); TASK-013 and TASK-014 rely on deploy/server/compose.yaml, unchanged.

## 11. The suite

Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest
/home/user/nakuru-poultry-platform/tests --create-db -p no:cacheprovider` (local PostgreSQL 16) at the working tree of
pass 2: `1212 passed, 4 skipped in 286.41s (0:04:46)` (pass 1 gave 1213 passed, 4 skipped). At 593bcaf the same command gave 997 passed, 4 skipped. The new
test files fail on 593bcaf (they cannot even be imported there: the validator, the status models and the new wording do
not exist), and the changed assertions of tests/test_planner_form.py and tests/test_planner_counts.py fail there too.
These are the implementer's checks, not independent test evidence.
