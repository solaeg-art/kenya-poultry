# TASK-037 evidence (T-056, I-002 SLICE-011): the Confirm side of komy's Claude money limit

Made-up data only (CON-004). Base is main at 077ba04 (the packet's Base-sha 6e2c3a8 plus TASK-036's own merge). Work by the implementer; every figure
here is from the implementer's own run and is informational. The tester runs the measurements fresh at the task head, and only the lead ticks outcomes.

## 1. What was built

* `claude_money.confirm_admit(set_aside_ref)`: the locked step for a Confirm, one transaction on the current East Africa Time month row, taken after the
  plan-row lock. (0) every due set-aside is released first; the settings are checked; then
  * the plan's own set-aside is open and not due: it is **kept** (its release time is cleared, a "kept" fact is noted);
  * it is already kept (an earlier press, or a press whose plan-row write failed): it stays kept and the press continues as a confirmation;
  * there is none usable (a late confirmer, a plan made before the ledger, or a plan started before TASK-037's link existed): a new kept set-aside is
    written, and only if recorded cost plus open amounts plus the step 2 most-cost fit the cap (design v024, not step 1's most-cost). If not, nothing is
    written, no request is made, and the late-confirmer message is shown; each press is a new check.
  The attempt then holds a draw of the step 2 most-cost: the set-aside gives what it has and any shortfall comes from free room (a shortfall that does not fit
  is the same late check). A Confirm is never turned away because new plans are paused.
* `claude_money.settle_step2()`: records the actual cost in the month of the Confirm press that admitted it (komy, 2026-12-15); when step 2 was written as shown the
  set-aside's rest is released ("released once step 2 was shown"); otherwise the set-aside stays kept and gets back what the draw held beyond the cost.
  A request that may have gone out and gave no usable cost counts its most-cost, as in TASK-036.
* `claude_money.release_due()`, called from the hourly `planner_sweep`: releases every set-aside past its release time with no planner-database read. The sweep's
  return and run record stay exactly `{"deleted", "cleared"}`. The locked steps (new start and Confirm) release due set-asides too.
* `plans.begin_confirm_money()`: plan-row lock, then the platform transaction (commits first), then the plan row records the confirming state, the set-aside
  link and the kept time. If that write fails the draw is given back; a set-aside already kept stays kept, one this press made is released (nothing links it).
  `plans.copy_back_kept_times()` (hourly, in the sweep) copies a missing kept time back to its plan from the ledger's kept facts of the last 31 days.
* `plans.record_first_start` now takes the plan-row lock (T-055 review finding 10) and records the set-aside's random reference. `plans.delete_now` and
  `plans.delete_expired` release the plan's set-aside before the row goes (a failure leaves the plan, never an unreleasable entry).
* New platform table `ClaudeEvent` (release facts: random reference, entry reference, kind, time, seconds past the release time). It is the lead's confirmed
  replacement for open question 4's column on the ledger entry, because `tests/test_planner_task036.py` pins the entry's exact column list. Kinds: kept,
  released by a locked step, by the job, by a delete, once step 2 was shown. Lateness is read from `late_seconds`. It holds no plan data.
* New plan-row columns (planner database, additive, migration `0012_plan_set_aside_link_and_release_facts`; 0001 to 0011 untouched): `set_aside_ref` (a random
  reference with no meaning outside the ledger) and `kept_at` (the copy of the kept time). Both are left out of `plans.find`'s read.
* Views: `_make_step2` takes the money step before the request, shows `message_late` for a late check that fails (plan stays step 1, nothing written), keeps the busy
  message for a second press, and settles on every exit after the slot is freed.

Known residual (design note): a process killed in the instant between the platform commit and the plan-row write of a Confirm press leaves what that press
wrote: the draw's hold (open, at the step 2 most-cost, KES 6 in the fixture; it has no release time) and, for a late press, a new kept set-aside that rests at KES 0
after the draw. So the stranded money is the hold, not the set-aside. An exception there is handled (the draw is given back, a late press's new set-aside is
released); only a hard kill is not. The hold stays counted by the cap, so the cap is never under-counted; TASK-038's tidy-up of stopped attempts is expected to
record or release it. Production holds no plans, and no ledger record can name the plan (RISK-211).

Pass 2 (review findings):
* Finding 1: if `settle_step2` itself fails, the draw is never released unrecorded. `claude_money.keep_draw_open()` leaves the hold OPEN (the pot keeps counting its
  most-cost) and restores the set-aside to its pre-draw amount; the error then goes on. Test: `test_ac1_a_settle_that_fails_never_lowers_what_the_pot_counts`
  (recorded plus open after is not less than before). What this leaves for TASK-038's tidy-up: one open hold with no release time, at the step 2 most-cost, and a
  set-aside back at its pre-draw amount (released when the plan is deleted); neither is recorded as a cost until that tidy-up does so.
* Finding 2: the give-back is bounded to what the set-aside itself gave (`drew = min(have, most)`; give back `drew - min(cost, drew)`; `undo_confirm` gives back `drew`).
  Test: `test_ac1_a_repeat_failure_credits_the_set_aside_only_with_what_it_gave` (set-aside 3, most 6, cost 4 ends at 0).
* Finding 3: a late press writes its new kept set-aside at the step 2 most-cost before the draw (open question 5). Test:
  `test_ac4_a_late_press_writes_its_new_kept_set_aside_at_the_step_2_most_cost_before_the_draw`. For the tester: check the cap amounts (recorded plus open at every
  step) and that the entry made by a late press that fails after the draw holds the most-cost minus the cost; at rest after a successful step 2 it is released.
* Finding 4 (for the next design reopen): a late-refused Confirm writes nothing, so it does not move the plan's last visit, while design v024 flow 4 says a Confirm counts
  as a visit. The packet's AC2 says "nothing is written", so the code follows the criterion.
* Finding 5 (for TASK-039): releases made by `undo_confirm` (a draw given back after a failed plan-row write, a late press's new set-aside released) write no release fact,
  so the "by path" counts do not show them.
* Finding 7: `apps/planner/plans.py` imports `datetime as dt` (line 15, unchanged since the base); `copy_back_kept_times` uses it.

## 2. The one changed kept-test line

| File and line | Change | Property it keeps | Covering test |
| --- | --- | --- | --- |
| `tests/test_planner_task023.py` line 208 | `FINAL = "0011_claude_money_ledger"` becomes `FINAL = "0012_plan_set_aside_link_and_release_facts"` | the upgrade walk (planner and platform databases back to the old release and forward to the head) still makes old links answer the expired page, leaves no old-shape plan, and a real submit works on the walked database | `test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan` (allowed by komy as sponsor on 2026-12-15, "Allow line 208"; a new plan-row column makes the submit's insert name a column the 0011 database lacks) |

`tests/conftest.py`: no new line. Every other existing test file is byte-identical (checked by `git status`: only the one line above and the new test file differ).

## 3. The 7-day fixture (AC2), amounts in KES at the made-up rate 100

Cap 100, most-costs 4 and 6; step 1 costs 3, step 2 costs 5. R's Confirm is on 7 June outside any harm pause (SLICE-014's part is not built here).

| Moment | Event | Recorded | Open | Check |
| --- | --- | --- | --- | --- |
| 2 June 10:00 | P, Q, R start | 79 | 18 | 80, 89, 98 |
| 2 June 11:00 | fourth start | 79 | 18 | 107: pause message |
| 4 June | P confirms | 84 | 12 | |
| 7 June | R confirms | 89 | 6 | |
| 9 June 11:00 | the job releases Q's 6 | 89 | 0 | |
| 10 June 10:00 | T starts | 92 | 6 | 99 passes |
| 11 June | Q confirms | 92 | 6 | 104 fails: late message, nothing written |
| 12 June | T confirms | 97 | 0 | |
| 13 June | Q confirms | 97 | 0 | 103 fails |
| 2 July | Q confirms | June 97, July 5 | 0 | 6 passes, step 2 made |

Test: `test_ac2_the_7_day_fixture_amounts_at_every_step` (recorded plus open is at most 100 at every step in the test).

## 4. Reading table for komy (AC7)

A new made-up wording entry, `message_late`, marked unapproved like the rest of the file. Please read the Swahili beside its English line and say whether it reads
naturally and means the same; record "natural and the same" or name the line.

| Key | English (FR-008's own words) | Swahili (made up) | Natural and the same? |
| --- | --- | --- | --- |
| `message_late` | Your full plan cannot be made just now. Please press Confirm again in a few days; if it still cannot be made, press it again early next month. | Mpango wako kamili hauwezi kutengenezwa kwa sasa. Tafadhali bonyeza Thibitisha tena baada ya siku chache; kama bado hauwezi kutengenezwa, ubonyeze tena mapema mwezi ujao. | (komy to fill in) |

The no-fee and money-path build checks (`tests/test_build_checks.py`) run unchanged over the new text.

## 5. Criteria and covering tests (`tests/test_planner_task037.py`, 24 tests)

| AC | Tests |
| --- | --- |
| AC1 | `test_ac1_the_first_confirm_keeps_...`, `..._a_failed_attempt_keeps_the_set_aside_kept_...`, `..._another_attempt_starts_only_when_its_check_passes`, `..._delete_now_releases_...`, `..._a_cost_belongs_to_the_month_of_the_confirm_press_...` |
| AC2 | `test_ac2_the_7_day_fixture_amounts_at_every_step` |
| AC3 | `test_ac3_a_release_time_belongs_to_the_entry_not_the_plans_state`, `..._a_new_start_just_after_the_release_time_...`, `..._the_sweep_return_and_run_record_...` |
| AC4 | `test_ac4_on_day_8_with_room_...`, `..._without_room_a_late_confirm_writes_nothing_...`, `..._a_plan_with_no_ledger_entry_...`, `..._just_before_the_release_time_...`, `..._a_confirm_racing_the_release_...` |
| AC5 | `test_ac5_a_failed_plan_row_write_...`, `..._the_next_press_continues_even_before_the_tidy_up_...`, `..._a_late_set_aside_made_by_a_press_whose_plan_write_failed_...` |
| AC6 | `test_ac6_a_second_confirm_while_one_runs_...`, `..._a_confirm_and_a_new_submit_competing_for_the_last_room_...` (a second web process is modelled by threads on separate connections, as in TASK-036) |
| AC7 | `test_ac7_the_late_confirmer_line_...`, `..._the_new_platform_table_holds_only_references_...` and the existing build-check tests |

The write-order failure is injected by replacing `plans._write_confirm` (the plan row's side of a Confirm) with a function that raises, after the platform commit.

## 6. Runs by the implementer

See the task file's latest handoff for the full-suite figures.

## Test run (tester)

Tester pass 1 (fresh conversation), 2026-12-15. Head `376077a105f0e24cca73d5657bf72a128301ca74` (376077a) on `t-056-confirm-money`, base 077ba04; `git status --porcelain` clean at start.

- Task tests command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_task037.py /home/user/nakuru-poultry-platform/tests/test_planner_task036.py /home/user/nakuru-poultry-platform/tests/test_planner_task023.py /home/user/nakuru-poultry-platform/tests/test_planner_job.py /home/user/nakuru-poultry-platform/tests/test_planner_migration_check.py -v -rA --create-db -o addopts=""`
- Result: **125 passed, 1 skipped, 0 failed, 0 errors** (126 collected, 26.00s). The skip is the existing `tests/test_planner_task023.py::test_timed_ac7_100_step1_submits_with_the_standin_delayed_like_the_service` (needs `NAKURU_PLANNER_TIMED_RUNS=1`), not a new skip. New `tests/test_planner_task037.py`: 24/24 passed; kept files: test_planner_task036.py 62/62, test_planner_task023.py 17 passed + 1 skipped, test_planner_job.py 16/16, test_planner_migration_check.py 12/12.
- **Tests authored by:** implementer this task (24 tests in `tests/test_planner_task037.py`); kept tests pre-existing.
- Diff: `git diff --stat 077ba04 HEAD` = 11 files changed, +1151/-41: `apps/planner/` files (claude_money.py, jobs.py, models.py, plans.py, routers.py [registers `claudeevent` in the platform set], views.py, wording.json, new additive migration 0012), new `docs/evidence/TASK-037-evidence.md`, `tests/test_planner_task023.py` line 208 only (komy's allowance), new `tests/test_planner_task037.py`. Migrations 0001-0011 byte-identical; `tests/conftest.py` and every other existing test byte-identical; `config/`, `apps/core/`, `apps/numreader/`, `templates/` and shared templates untouched; no key, token, password or address added.
- CI at head: run 49623366615 on `t-056-confirm-money` (head 376077a), conclusion **success**; job 152824412860 (`test`) step `Run python -m pytest --create-db` success; pytest summary **3804 passed, 7 skipped in 1417.10s (0:23:37)**; head skips 7 = base skips 7 (no new skipped test).

Acceptance-criteria coverage (task tests; all passed):

| AC | Covering test(s) / evidence | Result |
| --- | --- | --- |
| AC1 | `test_ac1_the_first_confirm_keeps_the_set_aside_and_step_2_draws_on_it_while_new_plans_are_paused`; `test_ac1_a_failed_attempt_keeps_the_set_aside_kept_and_gives_back_what_it_drew_beyond_its_cost`; `test_ac1_a_settle_that_fails_never_lowers_what_the_pot_counts`; `test_ac1_a_repeat_failure_credits_the_set_aside_only_with_what_it_gave`; `test_ac1_another_attempt_starts_only_when_its_check_passes`; `test_ac1_delete_now_releases_the_set_aside_at_once_and_so_does_the_30_day_deletion`; `test_ac1_a_cost_belongs_to_the_month_of_the_confirm_press_that_admitted_it` | pass |
| AC2 | `test_ac2_the_7_day_fixture_amounts_at_every_step` (all VER-008 amounts/checks, every step <= 100) | pass |
| AC3 | `test_ac3_a_release_time_belongs_to_the_entry_not_the_plans_state`; `test_ac3_a_new_start_just_after_the_release_time_finds_the_due_set_asides_released_with_the_job_stopped`; `test_ac3_the_sweep_return_and_run_record_keep_exactly_the_two_numbers` | pass |
| AC4 | `test_ac4_a_late_press_writes_its_new_kept_set_aside_at_the_step_2_most_cost_before_the_draw`; `test_ac4_on_day_8_with_room_a_confirm_writes_a_new_kept_set_aside_and_step_2_is_made`; `test_ac4_without_room_a_late_confirm_writes_nothing_makes_no_request_and_a_later_press_passes`; `test_ac4_a_plan_with_no_ledger_entry_is_checked_the_same_way_at_its_press`; `test_ac4_a_confirm_just_before_the_release_time_is_kept_and_at_it_is_late_checked`; `test_ac4_a_confirm_racing_the_release_is_either_kept_or_late_checked_never_both` | pass |
| AC5 | `test_ac5_a_failed_plan_row_write_leaves_the_entries_kept_and_the_next_press_continues`; `test_ac5_the_next_press_continues_even_before_the_tidy_up_has_run`; `test_ac5_a_late_set_aside_made_by_a_press_whose_plan_write_failed_is_released` | pass |
| AC6 | `test_ac6_a_second_confirm_while_one_runs_gets_the_busy_message_and_touches_no_money`; `test_ac6_a_confirm_and_a_new_submit_competing_for_the_last_room_never_pass_the_cap` (two connections modelled by threads with barrier, as in TASK-036) | pass |
| AC7 | `test_ac7_the_late_confirmer_line_is_a_new_unapproved_entry_in_both_languages`; `test_ac7_the_new_platform_table_holds_only_references_kinds_times_and_numbers`; owner komy's reading recorded 2026-12-15 ("All good"); diff checks above; CI run 49623366615 success (3804 passed, 7 skipped); full suite is the lead's run | pass (reading done by owner; CI summary above) |

Reviewer routings:
- Pass 1 finding 7 confirmed: `apps/planner/plans.py` line 15 is `import datetime as dt` (unchanged from base); `copy_back_kept_times` uses `dt.timedelta`.
- Pass 2 finding A (known behaviour, routed to TASK-038): `keep_draw_open` leaves the draw's hold OPEN (KES 6 in the fixture) and restores the set-aside to its pre-draw amount (KES 6), so after a failed `settle_step2` the pot over-reserves one step 2 most-cost (test: 3 recorded + 12 open = 15 vs true commitment 9). It is in the safe direction (money is neither lost nor double-spent; the cap cannot be exceeded) and is repaired by TASK-038's tidy-up. Covered by `test_ac1_a_settle_that_fails_never_lowers_what_the_pot_counts` (asserts after >= before and after <= 100, one open hold of KES 6, set-aside restored to KES 6, plan in STEP2).
- Pass 2 docs note 1 (known behaviour, routed to TASK-038): TASK-038's tidy-up releases the set-aside of a plan whose step 2 is shown (not only when the plan is deleted); in the failed-settle case step 2 may already be written as shown.
- Pass 2 docs note 2 (known behaviour, routed to TASK-038): finding A is unfixed at this head; the over-count (one step 2 most-cost), its safe direction and repair by TASK-038's tidy-up are named above.

AC7 reading: komy read `message_late` Swahili beside its English line on 2026-12-15 and said "All good" (natural and the same), as recorded in the task's Decisions log; done by the owner, not re-read by the tester. Full suite: lead's run (tester ran only the task test files above). No failures; no isolation rerun needed.
