# TASK-036 evidence (T-055, I-002 SLICE-011): komy's Claude money limit

Made-up data only (CON-004). Base-sha 6e2c3a8 (main's own CI run 49443710216: success, 3725 passed, 7 skipped).
Work by the implementer; every figure here is from the implementer's own run and is informational. The tester runs the
measurements fresh at the task head, and only the lead ticks outcomes.

## 1. What was built

The Claude money limit of FR-008 and ADR-007 (DEC-017 Option A), in the platform database only:

* `apps/planner/claude_money.py` holds the whole step: the fast check (no lock), the locked step `admit()`, `settle()`, the rate action
  `set_rate()`, the rate history and the daily rate alert.
* Locked step (one transaction on the current East Africa Time month row, made by the first check of the month, a racing loser re-reads):
  (0) release every open set-aside whose release time has passed; (1) the money-settings fingerprint (recorded on first use, compared at every
  admission); (4) recorded KES plus every open amount at the current rate plus the new hold and set-aside within the cap; then write one hold
  (the most a step 1 can cost) and one set-aside (the most its step 2 can cost) whose release time is the start plus 7 days.
* `settle()` records the actual cost with its rate (the hold's most-cost when there is no reply), releases the hold, and, for a start that
  shows nothing, releases the whole set-aside at once. The recorded cost is never above the hold (the most-cost is the most a request can cost).
* `views._make_plan`: the fast check first (same arithmetic as the locked step), then the slot, the token claim, the locked step, the plan row's copy of
  the first start (`Plan.first_start_at`, written after the ledger transaction commits, ADR-007 (6)), the request, the check, and `settle()` on every exit
  (an unexpected error settles in `finally`, after the slot is freed; if settle itself fails the hold, and the set-aside unless a plan was made, is given back and the error goes on).
* A submit with no room shows the shared pause message, calls nothing, leaves no plan row and no entry. The form shows the same message in place of
  the submit button while the pot is full. With no rate (or a changed money setting) no plan starts and the farmer sees the busy message.
* The rate action is a form on komy's existing planner page (same address, no `config/` change), behind the existing komy role, second factor and
  the platform's form protection. The rate is stored with its time (history); open amounts are kept in US dollars and converted at the latest rate at
  every check, so a rate change re-values every open amount at once.
* The hourly `planner_sweep` calls the existing alert function once a day while no rate is set (`dedupe_hours=24`); its return stays exactly
  `{"deleted", "cleared"}`.
* The stand-in reports a made-up cost for every reply (USD 0.01 by default, `standin.usage()` sets another); a test copy has no bill.
* Not built (other tasks): Confirm, step 2, the 7-day release job, stopped attempts, deletions, the re-sizing step, the page's money sections.

Money settings (made up, in `claude_money.py`; a copy's settings may override them for tests): cap KES 25,000, most-cost of a step 1 USD 0.04,
most-cost of a step 2 USD 0.07. The fingerprint is a hash of the two most-costs.

## 2. Platform-database column list (RISK-211, AC6)

Migration `apps/planner/migrations/0011_claude_money_ledger.py` (additive; 0001 to 0010 untouched). The five new tables are in the platform database
only (the router lists them); the planner database still holds only the plan table.

| Table | Columns (type) |
| --- | --- |
| `planner_claudemonth` | `month` (date, key), `recorded_kes` (numeric) |
| `planner_clauderate` | `id` (bigint, key, counted up by the database), `kes_per_usd` (numeric), `set_at` (timestamp) |
| `planner_claudesettings` | `id` (smallint, key), `fingerprint` (varchar 64), `recorded_at` (timestamp) |
| `planner_claudeentry` | `ref` (uuid, key), `kind` (varchar), `state` (varchar), `usd` (numeric), `release_at` (timestamp, may be empty), `created_at` (timestamp), `closed_at` (timestamp, may be empty) |
| `planner_claudecost` | `ref` (uuid, key), `month` (date), `usd` (numeric), `kes_per_usd` (numeric), `kes` (numeric), `recorded_at` (timestamp) |

No column holds a token, a token hash, a plan id, an answer, an address or a text. The planner database gains one nullable column on the plan row,
`first_start_at` (the copy of the first start time).

## 3. Reading table for komy (AC6)

Every line below is made up and unapproved. komy, or a Swahili speaker komy trusts, reads each Swahili line beside its English line before merge and records
natural and the same, or what to change. The pause message is the one shared pause message of FR-008 and FR-025; it names no end date.

| Where it shows | English line | Swahili line | Natural and the same? (komy records) |
| --- | --- | --- | --- |
| Public form (in place of the submit button) and the page after a refused submit: `message_pause` in `apps/planner/wording.json` | New plans are paused for now, so the planner cannot make yours just yet. Please try again later. | Mipango mipya imesimamishwa kwa sasa, kwa hiyo mpangaji hawezi kutengeneza wako sasa hivi. Tafadhali jaribu tena baadaye. | not yet read |

Lines for komy only (English only, komy's back office and alert; no Swahili needed, shown for reading):

| Where it shows | English line |
| --- | --- |
| komy's planner page, no rate set | No exchange rate is set yet, so no new plan starts. Set it below. |
| komy's planner page, a rate set | Exchange rate now: [rate] KES for one US dollar (set [time]). / Earlier rates: [rate] on [time]; ... |
| The rate form | Set the exchange rate; field: KES for one US dollar |
| After saving | The exchange rate is saved; every open amount is re-valued at it. |
| A rate that cannot be used | Type the rate as a number, for example 130. / The rate must be above 0 and at most 10,000. / Use at most 4 digits after the point. |
| The daily alert while no rate is set | No exchange rate is set for the planner's Claude limit, so no new plan starts. Set it on the planner page in the back office. |

## 4. Changed lines in `tests/conftest.py` (AC7, the sponsor's allowance)

Added lines only, appended at the end; no existing line changed or moved. One autouse fixture, `planner_made_up_exchange_rate`:

| Added lines | Property they serve |
| --- | --- |
| the fixture (marker and fixture-name check, `request.getfixturevalue("db")`, one `ClaudeRate` row of KES 100 for one US dollar, `yield`) | every kept test that can reach the database starts with a made-up exchange rate, so kept tests that submit a plan start as at Base-sha; tests of the unset-rate behaviour delete it inside themselves. It sets nothing else, holds no key and makes no outbound connection. The money-settings fingerprint is recorded by the first admission itself, so no fingerprint line is needed. |

## 4b. Changed lines in `tests/test_planner_task023.py` (AC7, the sponsor's second allowance)

komy as sponsor allowed exactly two lines in this file ("Allow the 2 lines", 2026-12-15). What the test checks is unchanged.

| Line | Change | Property it serves | Covering test |
| --- | --- | --- | --- |
| 208 | `FINAL = "0011_claude_money_ledger"` (was `"0009_drop_limits_models"`) | a copy upgraded from the old release is walked forward to the head migration, so the ledger tables a submit now needs exist | `test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan` |
| added before `new_token = _token("en")` | `from apps.planner.models import ClaudeRate` and `ClaudeRate.objects.create(kes_per_usd=100)` (one made-up rate; the walk back removes the conftest rate) | the new-plan submit after the upgrade can start (a rate is set), so the test still proves that an upgraded copy holds no old-shape plan | same test |

(The added text is two source lines: the import and the rate creation.)

Every other kept test file is byte-identical to Base-sha.

## 5. Tests per criterion (`tests/test_planner_task036.py`, new)

| AC | Tests |
| --- | --- |
| AC1 | `test_ac1_a_new_submit_with_no_room_...`, `..._the_form_shows_the_pause_message_in_place_of_submit_...`, `..._keeps_its_submit_button_...`, `..._a_start_that_fits_holds_four_and_sets_six_aside_...` (60 + 12 + 10 = 82; 63 recorded; release time start + 7 days; the cost kept with its rate), `..._exactly_at_the_cap_passes_...`, `..._a_repeat_of_a_token_...` |
| AC2 | `test_ac2_a_start_with_no_reply_...` (refusing, error, no answer), `test_ac2_a_start_turned_away_because_the_stand_in_is_busy_...` (the fourth kind: no plan row, no entry, no cost), `..._a_text_that_fails_the_check_after_costing_three_...` (63 recorded, 12 set aside), `..._an_unexpected_error_...` |
| AC3 | `test_ac3_komy_sets_the_rate_...`, `..._without_a_valid_form_protection_token_...`, `..._another_role_or_without_the_second_factor_...`, `..._a_rate_that_cannot_be_used_...`, `..._a_rate_change_re_values_every_open_amount_...` (130, 160), `..._straight_after_a_raise_...`, `..._with_no_rate_set_...` (busy, one alert a day), `..._with_a_rate_set_the_sweep_sends_no_rate_alert_...` |
| AC4 | `test_ac4_the_first_check_after_midnight_...`, `..._new_plans_resume_at_the_month_change_...`, `..._open_set_asides_carry_into_the_new_month_...`, `..._resume_earlier_when_a_release_frees_room`, `..._the_pause_message_names_no_end_date_...`, `..._two_first_requests_of_a_month_racing_make_one_month_row` |
| AC5 | `test_ac5_two_submits_for_the_last_room_...` (threads, a watcher reads recorded plus open all the time), `..._one_form_token_...`, `..._many_locked_steps_together_...`, `..._two_web_processes_against_one_platform_database_...` (the unchanged compose command, two gunicorn workers, four submits for the last room: one start, three pauses), `test_the_fast_check_and_the_locked_step_give_the_same_message_...` |
| AC6 | `test_ac6_the_new_platform_tables_hold_no_plan_linked_column`, `..._are_on_the_platform_database_only_...`, `..._a_settled_run_leaves_no_token_hash_or_plan_id_...`, `..._the_pause_message_is_one_unapproved_wording_entry_...`; the no-fee and money-path build checks (`tests/test_build_checks.py`) run unchanged |
| AC7 | the full suite, below |

## 5b. Pass 2: answers to the review findings (pass 1, CHANGES_REQUESTED)

* Finding 1 (concurrency test). Real cause found by reading the code: `settle()` ran in the `finally` before `limits.release(slot)`, so a settle that raised
  skipped the release, and the slot stayed on the request's connection. Now the order is: discard the claimed row, free the slot, then settle (the slot is freed
  no later than before, and earlier than at pass 1; a settle failure can no longer keep it). `test_a_failing_settle_gives_the_hold_back_and_keeps_no_slot` checks
  `limits.in_use() == 0` after a failing settle. Full suite: see section 6.
* Finding 2 (latest rate). `ClaudeRate` now has an auto-counted `id` key instead of a random reference; "latest" is the highest `id`, in `current_rate()` and in `history()`
  alike (the rate action writes under the month lock, so ids follow set order). `test_the_latest_rate_is_one_row_and_the_history_agrees_...` makes 30 rows with one `set_at`;
  it fails at pass 1 and passes now. Migration 0011 (not yet released) was edited in place for this column.
* Finding 3 (money lost on a failing settle). The admission is no longer cleared before settle; one settle runs in `finally`, and if it raises the hold (and the set-aside,
  unless a plan was shown) is given back by `claude_money.release()` before the error goes on. Tests: `test_a_failing_settle_gives_the_hold_back_...` and
  `test_a_failing_settle_on_a_start_that_shows_nothing_...` (both fail at pass 1).
* Finding 4. `test_ac2_a_start_turned_away_because_the_stand_in_is_busy_...` holds all four slots and shows the busy message, no plan row, no entry added, no cost.
* Finding 5 (plan row deferral). The global `PlanManager` is gone; the plan row is a plain guarded manager again. `plans.find` (the one read the kept upgrade test
  `test_planner_task023.py` makes while the planner database is at the old migration) defers `first_start_at` explicitly; the field loads on first access. The kept test passes
  with komy's two allowed lines only. Later readers of the copy (TASK-037 Confirm, TASK-038, TASK-040 restore block) read `plan.first_start_at` normally; any new read made at an
  old migration state must defer it the same way.
* Finding 6 (cap and fingerprint). The fingerprint stays the two most-costs only. Design v024 "Money settings" (the design's settings table, line "Money settings") lists "Claude
  model, prices and step limits" with the fingerprint and the re-sizing step; the KES 25,000 cap is BR-006's fixed figure, not a money setting. The cap is also compared afresh at
  every check against the open dollars, so a changed cap needs no re-sizing. (A test copy may override it with `PLANNER_CLAUDE_CAP_KES`; that is for tests only.)
* Finding 7 (month of a recorded cost). Design v024 did not say which month a start admitted before 00:00 EAT on the 1st and settled after it belongs to (stop S9). komy, as
  product owner, answered "The month it started (Recommended)" (2026-12-15, open question 7). Rule built: a recorded cost belongs to the month whose cap admitted the start;
  the admission carries its time (`Admission.at`) and `settle()` locks and charges that month's row, so the old month's row is updated and no new-month row is made by the
  settle. The cost is valued at the rate current when it is recorded (DEC-017: "stored in KES with your rate"), as before. To be recorded for the next design reopen of the
  money rules. `test_a_cost_belongs_to_the_month_whose_cap_admitted_the_start` (admit 23:59 on 31 January, settle 00:01 on 1 February: January holds KES 3, the cost row says
  January) fails without the change (February would hold it).
* Finding 8. `test_a_paused_page_is_never_read_as_busy_and_the_reverse` (English and Swahili).
* Finding 9 (for the tester). `apps/web/backoffice.py` (`page`, `form`, `field`, `_post`), `_message_page(link_to_form=True)`, `request.actor`, `policy.system_scope` and the
  `request.getfixturevalue("db")` handling of `tests/conftest.py` for transaction tests are used as read in pass 1; read them against the code and confirm.
* Finding 10 (for TASK-037). `plans.record_first_start` writes `Plan.first_start_at` with a plain `.update()` and no plan-row lock (design "Write order" says under the plan-row
  lock); harmless for a fresh claim, which no other request can touch. TASK-037 must write it under the lock when it touches the copy.

## 6. Runs

`tests/test_planner_task023.py` with the two allowed lines: 18 passed, 1 skipped (the same skip as at Base-sha).

Full suite at the implementer's head (pass 1 continued), local test copy (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db -o addopts=""`):
**3774 passed, 1 failed, 5 skipped** in 20 min 20 s. The one failure is `tests/test_planner_concurrency.py::test_a_slot_is_freed_when_the_holder_dies_without_releasing`
(a kept, unchanged test of the four-call slot, `limits.in_use()` read 1 instead of 0 straight after a thread's connection closed). It passed in the earlier full run of this
task and passed 3 of 3 runs of its own file alone straight afterwards (16 passed, 2 skipped each), so it looks timing-dependent, not caused by this task; the lead may want a re-run at the task head.
The base CI run (49443710216) had 3725 passed and 7 skipped; the local skip count is 2 lower than CI's 7 (an environment difference; the task adds no skip).
The 48 new tests of `tests/test_planner_task036.py` all pass, including the two-worker run.

Pass 2 head, same command: **3781 passed, 0 failed, 5 skipped** in 22 min 42 s (the kept concurrency slot test passed in the full run; 5 skips, none added by this task). `test_planner_task036.py` now holds 55 tests.

Pass 2 continued head (finding 7 built, komy's answer to open question 7): same command, **3782 passed, 0 failed, 5 skipped** in 21 min 40 s; `test_planner_task036.py` now runs 55 tests (including the added month-of-a-cost test).

## Test run (tester)

Tester pass 1 (fresh conversation), 2026-12-15. Head `8e749266a59f58ffb7175cba4e537c197332ec92`
(t-055-claude-money), base `6e2c3a8`; `git rev-parse HEAD` returned that head and
`git status --porcelain` was empty (clean).

### Local runs — BLOCKED by the environment (PostgreSQL refused connections)

PostgreSQL was not accepting connections in this session: every database test
errored at setup of the session fixture `ledger_databases` (tests/conftest.py:26)
with `psycopg.OperationalError: connection failed: connection to server at
"127.0.0.1", port 5432 failed: Connection refused`. I did not stop PostgreSQL; it
was unreachable on the first run, and the tester's allowed commands do not include
starting it. The implementation's own runs above are the only local figures; the
fresh local run at the head could not be obtained.

- Full suite (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""`):
  `65 passed, 5 skipped, 3717 errors in 90.35s`, exit 1. All 3717 errors are the
  connection refused at `ledger_databases`; the 65 passes are non-database tests.
- Task tests (`... -v -rA -o addopts=""` on tests/test_planner_task036.py,
  test_planner_task023.py, test_planner_concurrency.py, test_planner_job.py,
  test_planner_counts.py, test_planner_migration_check.py):
  `3 skipped, 122 errors in 1.30s`, exit 1 (0 passed; all errors the same
  connection refused at `ledger_databases`).
- `tests/test_planner_migration_check.py` alone, retried: 12 errors, same cause.

### CI at the head

Run `49492258117` (check, t-055-claude-money): conclusion **success**; head_sha
`8e749266a59f58ffb7175cba4e537c197332ec92`; job `152361548002` "test" success;
step "Run python -m pytest --create-db" success. Job log:
`3780 passed, 7 skipped in 1389.89s (0:23:09)`. Base run `49443710216` (6e2c3a8):
success, `3725 passed, 7 skipped`. Head passed +55 = the 55 tests of
tests/test_planner_task036.py; skips 7 = base 7, so no new skipped test. (The
implementer's local skip count of 5 is 2 below CI's 7 as recorded above; that
difference is an environment matter present at the base too.)

### Diff and scope (6e2c3a8..8e74926)

15 files changed (1548 insertions, 18 deletions): apps/planner/{backoffice.py,
claude_money.py (new), jobs.py, migrations/0011_claude_money_ledger.py (new),
models.py, plans.py, routers.py, standin.py, views.py, wording.json},
templates/planner/form.html, tests/conftest.py, tests/test_planner_task023.py,
tests/test_planner_task036.py (new), docs/evidence/TASK-036-evidence.md (new).
All are within the spec's Files in scope plus the allowance komy gave for
tests/test_planner_task023.py ("Allow the 2 lines", recorded in the task's
Decisions log). config/, apps/core, apps/numreader, apps/ledger and the shared
templates are untouched (only templates/planner/form.html changes among
templates); migrations 0001 to 0010 are byte-identical (only 0011 is added).
tests/conftest.py has added lines only (the autouse
`planner_made_up_exchange_rate` fixture, 22 added lines, no line changed or
moved). tests/test_planner_task023.py changes only line 208 `FINAL` ->
`"0011_claude_money_ledger"` and the two added source lines allowed for the
made-up rate (`from apps.planner.models import ClaudeRate` and
`ClaudeRate.objects.create(kes_per_usd=100)`); every other kept test is
byte-identical. No key, token, password or address was added; made-up data only.

### Reviewer routings

- **Pass 1 finding 9 (info), confirmed by reading:** apps/web/backoffice.py has
  `page` (32), `form` (41), `field` (45) and `_post` (53), all used by
  apps/planner/backoffice.py; `request.actor` is set by
  apps/parties/middleware.py and used by the page; `policy.system_scope` is at
  apps/core/policy.py:56; `_message_page(request, lang, title, body,
  link_to_form=False)` is at apps/planner/views.py:640 and called with
  `link_to_form=True`; `clock` is imported in tests/conftest.py:10; pytest-django's
  `_django_db_helper` (pytest_django/fixtures.py:207) takes transactionality from
  the `django_db` marker and `transactional_db`, and both `db` (380) and
  `transactional_db` (397) depend on it, so `request.getfixturevalue("db")` is
  valid for transaction=True tests too (also exercised green in CI).
- **Pass 2 findings 1 to 5, known behaviour (recorded for the risk owner where
  noted):**
  1. A settle failure on a shown plan releases the hold and writes no ClaudeCost
     row, so that one billed request is not in the ledger; this is the deliberate
     trade-off that keeps the cap exact and never leaves a hold open (holds have
     no release time).
  2. `set_rate` does not force `set_at` later than the previous row, so with a
     clock moved backwards the displayed history times can be non-monotonic
     although the order by `id` is the set order (cosmetic).
  3. RISK-211 wording: the rate table's key is the counted `id`, not a random
     reference (unlike the other four money tables); it links to nothing. Passed
     to komy as risk owner via the lead's end list.
  4. A settle failure inside `finally` re-raises the settle error and can mask an
     original exception when both fail; the money stays safe and the request
     still fails.
  5. A cost admitted in one month and settled in the next is charged to the
     admitting month, so that month's recorded_kes can rise after the month
     ended (narrow); the cap is checked only at admission, so no admission is
     refused wrongly.

### AC coverage (tester)

Tests are the 55 in tests/test_planner_task036.py (authored by the implementer
this task). Local execution of every row below was blocked by the PostgreSQL
connection refusal; the CI run at the head is green and includes all 55.

| AC | Covering test or evidence | Result |
| --- | --- | --- |
| AC1 | test_ac1_a_new_submit_with_no_room_..., test_ac1_the_form_shows_the_pause_message_..., test_ac1_the_form_keeps_its_submit_button_..., test_ac1_a_start_that_fits_holds_four_and_sets_six_aside_..., test_ac1_exactly_at_the_cap_passes_..., test_ac1_a_repeat_of_a_token_... | Local run blocked (DB refused); CI head passed |
| AC2 | test_ac2_a_start_with_no_reply_...[refusing,error,no answer], test_ac2_a_text_that_fails_the_check_..., test_ac2_a_start_that_ends_in_an_unexpected_error_..., test_ac2_a_start_turned_away_because_the_stand_in_is_busy_... | Local run blocked; CI head passed |
| AC3 | test_ac3_komy_sets_the_rate_..., ..._without_a_valid_form_protection_token_..., ..._by_another_role_or_without_the_second_factor_..., ..._a_rate_that_cannot_be_used_... (9 cases), ..._a_rate_change_re_values_..., ..._straight_after_a_raise_..., ..._with_no_rate_set_..., ..._with_a_rate_set_the_sweep_sends_no_rate_alert_... | Local run blocked; CI head passed |
| AC4 | test_ac4_the_first_check_after_midnight_..., test_a_cost_belongs_to_the_month_whose_cap_admitted_the_start, test_ac4_new_plans_resume_at_the_month_change_..., test_ac4_open_set_asides_carry_..., test_ac4_new_plans_resume_earlier_..., test_ac4_the_pause_message_names_no_end_date_..., test_the_fast_check_and_the_locked_step_... (5 cases), test_ac4_two_first_requests_of_a_month_racing_make_one_month_row | Local run blocked; CI head passed |
| AC5 | test_ac5_two_submits_for_the_last_room_give_exactly_one_start, test_ac5_two_submits_with_one_form_token_..., test_ac5_many_locked_steps_together_never_pass_the_cap, test_ac5_two_web_processes_against_one_platform_database_... | Local run blocked; CI head passed |
| AC6 | test_ac6_the_new_platform_tables_hold_no_plan_linked_column, ..._are_on_the_platform_database_only_..., ..._a_settled_run_leaves_no_token_hash_or_plan_id_..., ..._the_pause_message_is_one_unapproved_wording_entry_..., test_the_money_step_uses_no_network_...; tests/test_build_checks.py unchanged; komy read the Swahili line on 2026-12-15 and recorded "All good" (task Decisions log) | Local run blocked; CI head passed; reading done by the owner |
| AC7 | CI head run 49492258117 success, 3780 passed, 7 skipped (base 49443710216: 3725 passed, 7 skipped; no new skipped test); diff scope and kept tests checked | CI head passed; local full suite blocked by PostgreSQL |

Tester verdict for T-055 pass 1: **BLOCKED** — the fresh local full suite and
task tests could not run because PostgreSQL was not accepting connections on
127.0.0.1:5432. No product or test failure was observed, CI at the head is green,
and the diff/scope checks above pass; a re-run of the local suite is needed once
PostgreSQL is running.

