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
  (an unexpected error settles in `finally`).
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
| `planner_clauderate` | `ref` (uuid, key), `kes_per_usd` (numeric), `set_at` (timestamp) |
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
| AC2 | `test_ac2_a_start_with_no_reply_...` (refusing, error, no answer), `..._a_text_that_fails_the_check_after_costing_three_...` (63 recorded, 12 set aside), `..._an_unexpected_error_...` |
| AC3 | `test_ac3_komy_sets_the_rate_...`, `..._without_a_valid_form_protection_token_...`, `..._another_role_or_without_the_second_factor_...`, `..._a_rate_that_cannot_be_used_...`, `..._a_rate_change_re_values_every_open_amount_...` (130, 160), `..._straight_after_a_raise_...`, `..._with_no_rate_set_...` (busy, one alert a day), `..._with_a_rate_set_the_sweep_sends_no_rate_alert_...` |
| AC4 | `test_ac4_the_first_check_after_midnight_...`, `..._new_plans_resume_at_the_month_change_...`, `..._open_set_asides_carry_into_the_new_month_...`, `..._resume_earlier_when_a_release_frees_room`, `..._the_pause_message_names_no_end_date_...`, `..._two_first_requests_of_a_month_racing_make_one_month_row` |
| AC5 | `test_ac5_two_submits_for_the_last_room_...` (threads, a watcher reads recorded plus open all the time), `..._one_form_token_...`, `..._many_locked_steps_together_...`, `..._two_web_processes_against_one_platform_database_...` (the unchanged compose command, two gunicorn workers, four submits for the last room: one start, three pauses), `test_the_fast_check_and_the_locked_step_give_the_same_message_...` |
| AC6 | `test_ac6_the_new_platform_tables_hold_no_plan_linked_column`, `..._are_on_the_platform_database_only_...`, `..._a_settled_run_leaves_no_token_hash_or_plan_id_...`, `..._the_pause_message_is_one_unapproved_wording_entry_...`; the no-fee and money-path build checks (`tests/test_build_checks.py`) run unchanged |
| AC7 | the full suite, below |

## 6. Runs

`tests/test_planner_task023.py` with the two allowed lines: 18 passed, 1 skipped (the same skip as at Base-sha).

Full suite at the implementer's head (pass 1 continued), local test copy (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db -o addopts=""`):
**3774 passed, 1 failed, 5 skipped** in 20 min 20 s. The one failure is `tests/test_planner_concurrency.py::test_a_slot_is_freed_when_the_holder_dies_without_releasing`
(a kept, unchanged test of the four-call slot, `limits.in_use()` read 1 instead of 0 straight after a thread's connection closed). It passed in the earlier full run of this
task and passed 3 of 3 runs of its own file alone straight afterwards (16 passed, 2 skipped each), so it looks timing-dependent, not caused by this task; the lead may want a re-run at the task head.
The base CI run (49443710216) had 3725 passed and 7 skipped; the local skip count is 2 lower than CI's 7 (an environment difference; the task adds no skip).
The 48 new tests of `tests/test_planner_task036.py` all pass, including the two-worker run.
