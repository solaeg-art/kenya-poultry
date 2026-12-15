# TASK-038 evidence (T-057, I-002 SLICE-011): stopped attempts, deletions during a request, a lost planner database and a money-settings change

Made-up data only (CON-004). Base is main at f088577 (the packet's Base-sha 6e2c3a8 plus TASK-036 and TASK-037's own merges). Work by the implementer; every
figure here is from the implementer's own run and is informational. The tester runs the measurements fresh at the task head, and only the lead ticks outcomes.

Made-up settings of the new tests (as in TASK-036 and TASK-037): cap KES 100, step 1 most-cost KES 4, step 2 most-cost KES 6, rate KES 100 for one US dollar,
stand-in cost USD 0.03 (KES 3). A killed process is built as the state it leaves behind; a slowed request is a stand-in call that moves the clock and runs the job
or a delete before it answers; the unreachable planner database is a planner connection that refuses to open.

## 1. What was built

* `claude_money.record_stopped_holds()` (hourly job): every hold still open after its budget plus 10 minutes (`client.budget_seconds()` + 10 minutes) is recorded at
  its most-cost, once, valued as `settle` values it and charged to the month of the hold's own admission (komy, 2026-12-15). It is the only thing that records a
  stopped attempt's hold (open question 1, confirmed): the 5-minute clearing changes the plan row and, for a "writing" row, its set-aside; the hold is found by age
  because the ledger holds no plan reference (RISK-211) and a plan-row column is not available (kept `tests/test_planner_task023.py` line 208, S1).
* `plans.clear_if_stale()`: a stale "writing" row is deleted together with its set-aside, under the row lock (set-aside first, so a failure leaves the row). The
  "confirming" row going back to step 1 with its set-aside kept is unchanged. The NOT_MADE count is still taken once, by the call whose change took effect.
* `plans.finish()` is now one conditional update (state writing, same attempt): a row cleared or deleted while the request ran is never revived, and `_make_plan`
  then stores and shows nothing, counts nothing more, and settles only its own hold (before, `save()` on a missing row raised). `finish_step2` was already conditional.
* Komy's answer to question 9: `claude_money.keep_hold_open()` replaces `claude_money.release()` in `_make_plan`'s settle-failure path. A failed step 1 settle no
  longer releases the hold unrecorded: the hold stays open (the pot keeps counting it, as for step 2) and the hourly job records it at its most-cost; the set-aside
  goes back at once when no plan was made. `claude_money.release()` had no other user and was removed.
* The hourly job (`apps/planner/jobs.sweep`, same job, job list and deploy files untouched): first the steps that need no planner read (rate alert, due set-asides,
  holds past budget plus 10 minutes), then the planner-reading steps (stopped-attempt clearing, 30-day deletion, `release_without_plan`, `release_shown`, kept-time
  copy-back), then deleting released entries. If the planner database cannot be read the planner steps are skipped, the run records the failed reach, and the error
  is raised again, so the job's own failure record and the 3-hour heartbeat alert still fire (open question 4). Return and run row stay exactly `{"deleted","cleared"}`.
  * `release_without_plan`: an open set-aside older than 2 hours that no plan names is released (`plans.set_asides_with_a_plan` reads the plan table).
  * `release_shown`: an open set-aside whose plan shows step 2 is released (kind "released once step 2 was shown").
  * `delete_released`: a released entry is deleted by the first run that finds it closed at least 1 hour earlier (open question 5). Costs and release facts stay.
    Reading of AC3's "no released entry is left": after the run that released it, the next hourly run deletes it (the tests run the job twice, an hour apart).
* New platform table `ClaudeTidyRun` (migration `0013_claude_tidy_run`, additive; 0001 to 0012 untouched; registered in `routers.py`): a random reference, the
  run time, the yes/no "planner reached" and seven counts. No plan data, no pruning in this task. Only the job writes it; nothing on the submit, open or Confirm
  path reads or writes it (so the kept TASK-023 upgrade walk, which stops at migration 0012, is unaffected).
* `claude_money.resize()` and the management command `resize_claude_money` (open questions 2 and 7): in one locked step, when the recorded fingerprint differs from
  the running one, every untouched set-aside (open and still carrying a release time, so never drawn on) is sized to the new step 2 most-cost; a set-aside drawn
  on (kept: no release time) and every hold stay as they are. Higher most-costs must fit (recorded plus open plus the increase at the current rate) or nothing
  changes, the old fingerprint stays and the command stops with an error. On success the new fingerprint is recorded. **No automatic trigger exists**: it is run by hand at
  a release before the new web process starts (no deploy file or runbook was changed).
* `claude_money.settings_alert()`: a settings mismatch (at the fast check, the locked step for a new start, or the Confirm's locked step) sends one alert a day to
  komy through the existing alert function (kind `planner_settings_changed`, dedupe 24 hours); the text holds no count, no plan data and no fee or payment word, and
  an alert that fails to send never changes the farmer's busy message. `fingerprint()` is unchanged (open question 6: it covers the two most-costs only).

## 2. Cases (VER-206, VER-210) and covering tests (`tests/test_planner_task038.py`)

All amounts KES, cap 100; "total" is recorded cost plus every open amount.

| AC | Case | Amounts | Covering test |
| --- | --- | --- | --- |
| AC1 | first attempt killed before or during the call; cleared by a press or by the job | open 10 (hold 4, set-aside 6); after 6 minutes row gone, not made 1, set-aside released, hold open 4; after 12 minutes hold recorded: one cost of 4, open 0; two more runs add nothing; the same token then makes a plan | `test_ac1_a_stopped_first_attempt_is_cleared_and_its_hold_recorded_at_its_most_cost_once` (press, job) |
| AC1 | Confirm killed before or during the call | row confirming, hold 6; cleared after 6 minutes to step 1, set-aside kept, not made 1; hold recorded as a cost of 6 after 12 minutes, once; a further confirm shows step 2 | `test_ac1_a_stopped_confirm_goes_back_to_step_1_with_its_set_aside_kept_and_a_further_confirm_runs` (press, job) |
| AC1 | killed between the reply and the settle (step 1, step 2) | hold 4 (or 6) open until 12 minutes, then recorded at the most-cost once, not made 0 | `test_ac1_a_process_killed_between_the_reply_and_the_settle_leaves_a_hold_the_job_records_once`, `test_ac1_a_confirm_killed_between_the_reply_and_the_settle_is_recorded_and_released_by_the_job` |
| AC1 | slowed step 1 past 5 minutes, and past the job | result not stored or shown, not made 1; its own hold settled at the actual cost 3 (or, if the job recorded it first, the job's 4 and nothing more) | `test_ac1_a_slowed_first_request_past_5_minutes_settles_only_its_own_hold_and_its_result_is_never_shown`, `test_ac1_a_request_slowed_past_the_job_settles_nothing_more` |
| AC1 | slowed Confirm past 5 minutes | plan back at step 1, no step 2 count, own hold settled at 3, set-aside kept; a further confirm runs | `test_ac1_a_slowed_confirm_past_5_minutes_settles_only_its_own_hold_and_stores_nothing` |
| AC2 | delete now during a step 2 request | row and set-aside gone at once (one release fact), set-aside 0 and not given anything back, own hold settled at 3, no step 2 count | `test_ac2_delete_now_during_a_step_2_request_releases_at_once_and_the_request_settles_its_own_hold` |
| AC2 | 30-day deletion during a step 2 request; during a step 1 request | the same; step 1: nothing stored or shown, one release fact, own hold settled at 3 | `test_ac2_the_30_day_deletion_during_a_step_2_request_does_the_same`, `test_ac2_the_30_day_deletion_during_a_step_1_request_stores_and_shows_nothing_and_settles_its_own_hold` |
| AC3 | killed between the money step and the plan step | at 1 hour hold recorded (4), set-aside open (younger than 2 hours); at 3 hours released; next run deletes the released entry; nothing open or released left | `test_ac3_a_kill_between_the_money_step_and_the_plan_step_leaves_nothing_after_the_next_runs` |
| AC3 | killed between deletion and release | set-aside released by the first run after 2 hours, one fact; deleted by the next | `test_ac3_a_kill_between_the_deletion_and_the_release_leaves_no_open_set_aside` |
| AC3 | killed after step 2 is shown, before its release | set-aside released by the first run (shown); after 12 minutes hold recorded at 6; nothing open; costs 3 and 6 | `test_ac3_a_kill_after_step_2_is_shown_and_before_its_release_is_repaired_by_the_job` |
| AC3 | hard-kill orphan (TASK-037): a Confirm killed between the platform commit and the plan write; a late press's new set-aside | both holds recorded, the new set-aside released, nothing open | `test_ac3_a_kill_between_a_confirms_money_step_and_its_plan_write_is_repaired_by_the_job` |
| AC3 / question 9 | step 1 settle failed (finding A, step 1 side) | open 10 (hold 4, set-aside 6) until 12 minutes, then a cost of 4 once and open 6 (the shown plan's set-aside) | `test_a_settle_that_failed_leaves_a_hold_the_job_records_at_its_most_cost` |
| AC3 | month of admission | a hold admitted 31 January 23:55 and recorded on 1 February is a cost in January | `test_the_hold_of_a_stopped_attempt_is_recorded_in_the_month_of_its_admission` |
| AC4 | planner database unreachable for 3 hourly runs | each run raises and records "not reached" (3 rows); set-aside no plan names stays open; live one stays open; hold recorded; a due set-aside released | `test_ac4_a_lost_planner_database_releases_nothing_for_lack_of_a_plan_but_holds_and_due_set_asides_still_go` |
| AC4 | recreated empty | at 1 hour and at exactly 2 hours still open; released by the run at 3 hours (within about 3 hours of recreation) | `test_ac4_recreated_empty_its_set_asides_are_released_by_the_first_run_older_than_2_hours` |
| AC5 | higher most-costs that fit (step 2 KES 6 to 8): 3 untouched set-asides (two waiting plans and a running start's), one drawn on, one running hold | untouched set-asides 8; drawn one and hold unchanged; fingerprint recorded; second call unchanged; each waiting plan's confirm then shows step 2, total at most 100 | `test_ac5_higher_most_costs_that_fit_resize_untouched_set_asides_and_each_waiting_plans_confirm_then_starts` |
| AC5 | higher that would not fit (KES 30) | nothing changes, old fingerprint stays, the command errors, old settings still confirm | `test_ac5_higher_most_costs_that_would_not_fit_change_nothing_and_the_step_refuses` |
| AC5 | lower (KES 3) | untouched set-asides 3; drawn one and hold unchanged; command output names the count | `test_ac5_lower_most_costs_shrink_untouched_set_asides` |
| AC5 | no rate | nothing changes | `test_the_resizing_step_with_no_rate_changes_nothing` |
| AC6 | process with other settings | busy message, no plan, nothing written, one alert for two presses | `test_ac6_a_process_with_other_settings_gives_the_busy_message_starts_nothing_and_alerts_komy` |
| AC6 | old process after the re-sizing step | refused at the locked step (new start and Confirm), no entry at old amounts, new process then runs the Confirm | `test_ac6_a_process_still_on_the_old_settings_is_refused_after_the_resizing_step_and_writes_nothing_at_old_amounts` |

Every case above asserts `total <= 100` after each step (AC6's last sentence), including the two delete-during-request step 2 cases (assertion added in pass 2, review finding 4); the pass-2 cases below assert the cap of their own made-up setting. The job's own return and counts: `test_the_job_keeps_its_return_and_writes_its_counts_to_the_platform_database_without_plan_data`.

### Pass 2 cases (review findings 1 to 3)

| Finding | Case | Amounts | Covering test |
| --- | --- | --- | --- |
| 1 | failed step 2 settle, plan back at step 1 | before the tidy-up: open hold 6 and restored set-aside 6; recorded 3 plus open 12 = **15**. After the run (hold older than 12 minutes): hold recorded at 6, set-aside 0; recorded 9 plus open 0 = **9** (the step 1 cost 3 plus one step 2 most-cost 6); a second run changes nothing | `test_finding_1_a_failed_step_2_settle_is_not_over_reserved_after_the_tidy_up_the_plan_back_in_step_1` |
| 1 | the same with step 2 shown (the kept TASK-037 test's state) | 15 before; 9 after (hold recorded 6, shown plan's set-aside released) | `test_finding_1_the_same_state_with_step_2_shown_is_9_after_the_tidy_up` |
| 1 | the set-aside gave only part of the draw (3 of 6, free room 3) | before: recorded 6, open 3 + 6; after: recorded 12, set-aside 0, open 0 | `test_finding_1_a_set_aside_drawn_only_in_part_gives_back_only_what_it_gave` |
| 1 | plan deleted before the tidy-up | set-aside already released, link removed, nothing open | `test_finding_1_a_link_left_by_a_released_hold_is_removed_and_a_released_set_aside_is_left_alone` |
| 2 | platform-database error inside a planner step | the run raises, the run record says the planner database was reached | `test_finding_2_a_platform_database_error_is_not_recorded_as_a_failed_planner_reach` |
| 3 | re-sizing step with a due set-aside (cap 18, step 2 KES 6 to 8) | due one released first; recorded 6 plus open 8 = 14 fits (counting the due one would give 20 and refuse); one re-sized | `test_finding_3_a_set_aside_already_due_is_not_counted_when_the_resizing_step_checks_the_fit` |

Finding 1 (TASK-037 finding A, repaired in pass 2): after a failed `settle_step2`, `keep_draw_open` leaves the draw's hold open at the step 2 most-cost and restores
the set-aside, so recorded plus open is one most-cost more than the true commitment (15 against 9 above). The fix is platform-only and changes no kept test line:
`keep_draw_open` also writes one row in the new platform table `ClaudeDrawLink` (migration `0014_claude_draw_link`, additive; a hold reference, a set-aside
reference and an amount, RISK-211: no plan data), in the same transaction as the restore. The hourly `record_stopped_holds` records the hold at its most-cost and,
in the same locked step, takes the linked amount off the restored set-aside if it is still open (never below zero), then removes the link; a link whose hold is
no longer open is removed too. The table is written only on that failure path and read only by the hourly job, so a normal submit, open or Confirm never touches it
(the kept TASK-023 upgrade walk stops at 0012). The over-reserve lasts until the first run after the hold is older than budget plus 10 minutes (at most about 71
minutes, the safe side), and the hold is recorded at its most-cost, not the actual cost.

Meaning of `_open_usd(now, include_due=True)` (finding 3): `include_due` only decides whether open set-asides whose release time has passed are counted. In `_admit`,
`_confirm_admit` and `resize()` it is called right after `_release_due` has closed every set-aside due at that same `now`, and a closed entry is never counted, so
it never re-adds a released entry; the count after the release is the open total. The new test proves it with a due set-aside.

Finding 5, callers of the removed `claude_money.release()` (whole repository searched at the working tree, all file types, `grep -rn` for `claude_money.release`, `release(`,
`from apps.planner.claude_money import` and every `claude_money` import): the only call was `apps/planner/views.py` `_make_plan` (replaced by `keep_hold_open` in pass 1).
`apps/planner/jobs.py`, `plans.py`, `backoffice.py`, the new management command and the three planner test files import the module and call other functions only
(`release_refs`, `release_due`, `history`, `set_rate`, `resize`, ...). The remaining text mentions of `claude_money.release()` are in `docs/evidence/TASK-036-evidence.md`
(existing, byte-identical, a record of pass 2 of TASK-036) and this file. No other caller exists.

Reading of AC3's "no released entry is left": after the next hourly run (a released entry is deleted by the first run that finds it closed an hour earlier). One run
may still leave a set-aside no plan names that is younger than 2 hours: the design's rule.

### Known deviation for the next design reopen (review finding 6)

`ClaudeTidyRun` rows are not pruned in this task (about 8 760 rows a year); design v024 keeps other planner records 3 years and deletes them in the daily job, which is
in `apps/core` (prohibited here). Recorded for komy's next design reopen; no code change.

### For the tester (review finding 7)

Please verify at the task head: `tests/test_planner_task023.py` line 208 (`FINAL = "0012_..."`) against migrations 0013 and 0014 (the walk stops at 0012; neither new
table is touched by a submit); migrations match the models (`tests/test_planner_migration_check.py`); `plans.finish` uses a conditional `QuerySet.update()` instead of `save()`
(no `save()` override or signal on `Plan` is relied on); the build checks (no-fee, money-path) over the alert text.

## 3. Changed lines in existing tests (komy's question 9 allowance, `tests/test_planner_task036.py`)

Only the hold and set-aside state assertions of the two named tests changed; each keeps its other properties (the error raised, no slot kept, total at most 100 / plan rows 0).

| Test (line at f088577) | Old line | New line | Property |
| --- | --- | --- | --- |
| `test_a_failing_settle_gives_the_hold_back_and_keeps_no_slot` (737) | `assert not ClaudeEntry.objects.filter(kind=HOLD, state=OPEN).exists()` | `assert ... .count() == 1` | the hold stays open, so the pot keeps counting a billed request |
| same (738) | `assert open_kes() == 12 + 6` | `assert open_kes() == 12 + 6 + 4` | recorded plus open is not lower: the earlier set-aside, the shown plan's set-aside and the open hold |
| `test_a_failing_settle_on_a_start_that_shows_nothing_gives_back_hold_and_set_aside` (753) | `assert open_kes() == 12 and plan_rows() == 0` | `assert open_kes() == 12 + 4 and plan_rows() == 0` | the set-aside goes back, the hold stays open |

Covering tests of the new state: `test_a_settle_that_failed_leaves_a_hold_the_job_records_at_its_most_cost` (tidy-up records it). No `tests/conftest.py` line changed. No other existing test line changed.

## 4. Not changed or not covered here

* The fingerprint covers the two most-costs only (open question 6); AC5 and AC6 use changed most-costs as "the money settings".
* "Held until resume" and the harm pause are SLICE-014's; a late-refused Confirm counting as a visit and `undo_confirm` writing no release fact are for later tasks.
* No `docs/runbooks` or deploy file was touched; the re-sizing command has no automatic trigger (S5: none needed).

## 5. Figures from the implementer's run

Full suite at the working tree on f088577 (`pytest tests -q --create-db`, about 27 minutes): **3833 passed, 5 skipped, 0 failed** (1633.86 s). The new file
`tests/test_planner_task038.py` holds 27 tests and no skip. The kept files named in the spec (`test_planner_task036.py` with the three lines above,
`test_planner_task037.py`, `test_planner_job.py`, `test_planner_task030.py`, `test_planner_task023.py`, `test_planner_migration_check.py`) pass.

Pass 2 (working tree on 1253e9c): `tests/test_planner_task038.py` now holds 31 test functions; the three planner task files together 112 passed; full suite
(`pytest tests -q --create-db`, no other pytest running): **3839 passed, 5 skipped, 0 failed** (1670.82 s). No existing test line changed in pass 2 and no new skip.

## Test run (tester)

Tester pass 1, 2026-12-15, at head `26b679b2e86acb898d105a42767dd9b5d9a4ded1` (branch `t-057-money-tidy`; base `f088577`); `git status --porcelain` clean.

- Task tests (foreground, `--create-db`, `-v -rA`): `test_planner_task038.py`, `test_planner_task037.py`, `test_planner_task036.py`,
  `test_planner_task023.py`, `test_planner_job.py`, `test_planner_migration_check.py`, `test_build_checks.py`:
  **177 passed, 1 skipped, 0 failed, 0 errors** (35.17 s). The one skip is the pre-existing long timed run
  `test_planner_task023.py::test_timed_ac7_100_step1_submits_with_the_standin_delayed_like_the_service` (needs `NAKURU_PLANNER_TIMED_RUNS=1`).
  A second run of `test_planner_task038.py` alone: **33 passed**.
- CI at the head: run `49658245214` (job `152949461348`, conclusion `success`, completed 2026-12-15T22:31:32Z); pytest summary from the job log:
  **3837 passed, 7 skipped** in 1771.45 s, 0 failed. Base-sha skips were 7; head skips are 7 — no new skipped test.
  The full suite locally is the lead's run (not run by the tester).
- Diff scope: `git diff --stat f088577 HEAD` touches only the spec's files (12 files): `apps/planner/{claude_money,jobs,models,plans,routers,views}.py`,
  new `apps/planner/management/commands/resize_claude_money.py`, new migrations `0013_claude_tidy_run.py` and `0014_claude_draw_link.py`,
  new `docs/evidence/TASK-038-evidence.md`, new `tests/test_planner_task038.py`, and `tests/test_planner_task036.py` (only lines 737, 738, 753 —
  komy's allowance). Migrations 0001 to 0012 are byte-identical; 0013 and 0014 are additive `CreateModel` new tables only. `config/`, `apps/core`,
  `apps/numreader`, `templates/`, `deploy/`, `docs/runbooks/` untouched; no key, token, password or address in the diff.
- Routed checks (pass 1 finding 7): `test_planner_task023.py` line 208 `FINAL = "0012_plan_set_aside_link_and_release_facts"` and its upgrade walk
  (walk to 0012, then a real submit) PASSED against migrations 0013 and 0014; a normal submit/open/Confirm never touches `ClaudeTidyRun`
  (only `jobs.sweep` writes it) or `ClaudeDrawLink` (only the Confirm path's step-2 settle-failure branch writes it, which the walk never reaches).
  Migration/model parity: `test_planner_migrations_match_the_models` and `test_every_app_migrations_match_the_models` PASSED.
  `plans.finish` now uses a conditional `QuerySet.update()`: `Plan` has no `save()` override in `apps/planner` (the only `save()` in `views.py`
  is `_FrozenSession`) and the only `post_save` signal in `apps/` is on `LogEntry` in `apps/web/admin_apps.py`, so no override or signal is bypassed.
  Build checks over the new alert text: `test_build_checks.py` all PASSED, including `test_no_fee_commission_or_subscription_anywhere` and
  `test_no_money_path_or_payment_integration`.
- Pass 2 new finding 2 recorded: after a failed step 2 settle, `_take_back_draw` leaves the restored set-aside OPEN at 0 (kept, no release time);
  no tidy-up step releases it until the plan shows step 2 or is deleted. Harmless for the cap; komy's page (TASK-039) will show a 0 set-aside.
- Pass 2 new finding 3 recorded: a `ClaudeDrawLink` is pruned only when its hold is no longer open; `record_stopped_holds` returns early while
  no exchange rate is set, so a link can wait while no ratio is set. No cap effect.
- Tests authored by: implementer this task (`tests/test_planner_task038.py`; the three allowed assertion lines in `tests/test_planner_task036.py`);
  all other kept tests pre-existing and unchanged.
- Acceptance-criteria coverage:
  - AC1 — `test_planner_task038.py`: `test_ac1_a_stopped_first_attempt_is_cleared_and_its_hold_recorded_at_its_most_cost_once[press,job]`,
    `test_ac1_a_stopped_confirm_goes_back_to_step_1_with_its_set_aside_kept_and_a_further_confirm_runs[press,job]`,
    `test_ac1_a_process_killed_between_the_reply_and_the_settle_leaves_a_hold_the_job_records_once`,
    `test_ac1_a_confirm_killed_between_the_reply_and_the_settle_is_recorded_and_released_by_the_job`,
    `test_ac1_a_slowed_first_request_past_5_minutes_settles_only_its_own_hold_and_its_result_is_never_shown`,
    `test_ac1_a_request_slowed_past_the_job_settles_nothing_more`,
    `test_ac1_a_slowed_confirm_past_5_minutes_settles_only_its_own_hold_and_stores_nothing` — all PASSED.
  - AC2 — `test_ac2_delete_now_during_a_step_2_request_releases_at_once_and_the_request_settles_its_own_hold`,
    `test_ac2_the_30_day_deletion_during_a_step_2_request_does_the_same`,
    `test_ac2_the_30_day_deletion_during_a_step_1_request_stores_and_shows_nothing_and_settles_its_own_hold` — PASSED.
  - AC3 — `test_ac3_a_kill_between_the_money_step_and_the_plan_step_leaves_nothing_after_the_next_runs`,
    `test_ac3_a_kill_between_the_deletion_and_the_release_leaves_no_open_set_aside`,
    `test_ac3_a_kill_after_step_2_is_shown_and_before_its_release_is_repaired_by_the_job`,
    `test_ac3_a_kill_between_a_confirms_money_step_and_its_plan_write_is_repaired_by_the_job`,
    `test_a_settle_that_failed_leaves_a_hold_the_job_records_at_its_most_cost`,
    `test_the_hold_of_a_stopped_attempt_is_recorded_in_the_month_of_its_admission`, and the four
    `test_finding_1_*` cases (over-reserve repaired: 15 before, 9 after) — PASSED.
  - AC4 — `test_ac4_a_lost_planner_database_releases_nothing_for_lack_of_a_plan_but_holds_and_due_set_asides_still_go`,
    `test_ac4_recreated_empty_its_set_asides_are_released_by_the_first_run_older_than_2_hours`,
    `test_finding_2_a_platform_database_error_is_not_recorded_as_a_failed_planner_reach` — PASSED.
  - AC5 — `test_ac5_higher_most_costs_that_fit_resize_untouched_set_asides_and_each_waiting_plans_confirm_then_starts`,
    `test_ac5_higher_most_costs_that_would_not_fit_change_nothing_and_the_step_refuses`,
    `test_ac5_lower_most_costs_shrink_untouched_set_asides`, `test_the_resizing_step_with_no_rate_changes_nothing`,
    `test_finding_3_a_set_aside_already_due_is_not_counted_when_the_resizing_step_checks_the_fit` — PASSED.
  - AC6 — `test_ac6_a_process_with_other_settings_gives_the_busy_message_starts_nothing_and_alerts_komy`,
    `test_ac6_a_process_still_on_the_old_settings_is_refused_after_the_resizing_step_and_writes_nothing_at_old_amounts` — PASSED;
    `total_kes() <= 100` asserted after every case of AC1 to AC6.
  - AC7 — diff scope verified above; CI run `49658245214` success with 3837 passed, 7 skipped (same 7 as base); `test_build_checks.py`
    PASSED; full suite locally: lead's run (pending).
