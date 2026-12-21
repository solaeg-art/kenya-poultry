# TASK-040 evidence (pass 1, implementer; made-up data only)

## Runbook block (AC3, AC4): the text komy reads

Added lines in docs/runbooks/restore.md, after step 4 and before step 5's line, nothing else changed:

   - Planner step (1), before step 5: turn the planner switch off, or confirm it is off, and leave it off until planner step (7). komy turns it off at once, without a release, whatever state the reader hold is in; on the tablet, open the host's console, set `NAKURU_PLANNER_PUBLIC` to off and check the planner address shows the switch-off page.
   - Planner steps (2) to (7) are done once step 5 has started the worker and the web process. The switch off closes the planner's pages but not the hourly background jobs, so they run against the restored database first; step (2) repairs whatever they leave.
   - Planner step (2), put the Claude pot right (komy, guided; the planner database must be up, since the plans are read from it). In the shell run `python manage.py reconcile_claude_pot`. It clears every running text attempt and rebuilds the pot's set-asides from what each plan row holds, and prints only counts: set-asides re-created, kept again and released, and attempts cleared. Run it again and read the counts: all four must be 0. If it says no rate is set, record the rate on komy's planner page first (see planner step (5)) and run it again. If it warns the pot is over the cap, say so to the building-team session before going on: no confirmed plan was dropped and new plans stay paused. Holds still open and their draw links are left alone; the hourly tidy-up records each at its most-cost after its budget plus 10 minutes. The picture pot is put right the same way by its own command, built with the picture work; until that exists, skip this part and tell the lead. If the planner database was lost too, skip this step's plan-dependent part, tell the lead and record the lead's instruction: the hourly tidy-up then releases set-asides that no plan names after 2 hours.
   - Planner step (3), enter the restore correction (komy, guided). Open Anthropic's usage page and read the whole figure in US dollars for each UTC day from the restore point's day to today, and for the picture pot read OpenAI's usage page the same way. For each UTC day run `python manage.py record_restore_correction YEAR-MONTH-DAY DOLLARS`, for example `python manage.py record_restore_correction 2027-06-14 0.35`. Enter each day in full, even the part the restore did not lose: counting more is the safe side. It prints the amount and the month's new recorded total. Type each day once; running it again for the same day adds again. The picture pot's entries are made the same way once its command exists; until then tell the lead.
   - Planner step (4), when the restore point is today: set the day's overall count to 60 (a later task builds the way to do it; until it exists, ask the lead for the exact line and run only that).
   - Planner step (5), record again what was made after the restore point (komy, guided): on komy's planner page record the rate again (type the rate and press the button; with no rate no plan starts) and record again any harm report or finding made since the restore point.
   - Planner step (6), check on komy's planner page that the launch time and the first real sending time shown equal the ones in komy's launch record. The platform copies them back from the planner database's launch record or the status record and never writes a new, later time. If both databases and the status record have lost the launch time, leave the switch off and tell the lead before anything else.
   - Planner step (7), komy turns the planner switch on (set `NAKURU_PLANNER_PUBLIC` to on in the host's console, then open the planner address and check the farmer page shows). This is a separate act of komy's from releasing the reader hold.

`git diff -U0 e08a873 -- docs/runbooks/restore.md`: one hunk `@@ -29,0 +30,8 @@`, 8 added lines, 0 removed.

## Rehearsal record (AC2), test_rehearsal_of_the_runbook_block, cap KES 100, rate 100

after the database restore (steps 1 to 4 of Restore): recorded KES 30.000000, open KES 0.0000, total KES 30.000000, cap KES 100
block step (1): switch off, web started: recorded KES 30.000000, open KES 0.0000, total KES 30.000000, cap KES 100
runbook step 5: worker running, planner closed: recorded KES 30.000000, open KES 0.0000, total KES 30.000000, cap KES 100
reconcile_claude_pot said: Set-asides re-created: 5. Set-asides kept again: 0. Set-asides released: 0. Running attempts cleared: 1.
block step (2): reconciliation: recorded KES 30.000000, open KES 30.0000000000, total KES 60.0000000000, cap KES 100
record_restore_correction said: Recorded KES 35 for 2027-06-14 in the month starting 2027-06-01. Recorded Claude cost for that month is now KES 65.
block step (3): restore correction: recorded KES 65.000000, open KES 30.0000000000, total KES 95.0000000000, cap KES 100
block step (5): rate re-recorded: recorded KES 65.000000, open KES 30.0000000000, total KES 95.0000000000, cap KES 100
block step (7): switch on: recorded KES 65.000000, open KES 30.0000000000, total KES 95.0000000000, cap KES 100

Before step (7) every planner address answered the same switch-off page and no ledger or plan row changed.

## Slice proof (AC5, AC6)

Full suite at this head: 3888 passed, 5 skipped in 20:20. tests/test_planner_task040.py: 25 passed.
Changed existing tests: none. komy's read (AC4) and the I-001 end record: not yet recorded (lead).

## Test run (tester)

Tester pass 1 at head 64d1ee1eb9cac652f52bade129611fabb6e9a8a2 (branch t-059-restore-steps); `git status --porcelain` clean.

- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest tests/test_planner_task040.py tests/test_planner_task039.py tests/test_planner_task038.py tests/test_planner_task037.py tests/test_planner_task036.py tests/test_planner_task023.py tests/test_planner_job.py tests/test_planner_migration_check.py tests/test_build_checks.py -v -rA --create-db -o addopts=""`
- Result: **226 passed, 1 skipped** in 26.72s; tests/test_planner_task040.py: **25 passed**. The skip is the pre-existing timed run (`tests/test_planner_task023.py:346`, set `NAKURU_PLANNER_TIMED_RUNS=1`).
- **Tests authored by:** implementer this task (`tests/test_planner_task040.py`, new); all other test files pre-existing and byte-identical.

**CI head:** run 49709036816 (job 153124726385, "test"), conclusion **success**, **3886 passed, 7 skipped** in 2295.45s (38:15). Base e08a873 skips: 7; head skips: 7 -> no new skip. Note: the implementer line above records 3888 passed, 5 skipped locally; CI at the same head reports 3886 passed, 7 skipped (same 3893 total tests); CI is authoritative for AC6 and matches Base-sha's 7 skips.

**Diff e08a873..HEAD:** 7 files, +753/-1: `apps/planner/claude_money.py` (M, docstring line updated and additions), `apps/planner/plans.py` (M, additions), `apps/planner/management/commands/reconcile_claude_pot.py` (new), `apps/planner/management/commands/record_restore_correction.py` (new), `tests/test_planner_task040.py` (new), `docs/evidence/TASK-040-evidence.md` (new), `docs/runbooks/restore.md` (+8). Only the spec's files; no migration; `config/`, `apps/core/`, `templates/`, `apps/ledger/`, `deploy/` untouched; every existing test file byte-identical; no key, token, password or address added. Runbook diff: one hunk `@@ -27,6 +27,14 @@`, 8 added and 0 removed; sits after step 4 and directly before step 5's line; first line is the switch-off-or-confirm act; next line says steps (2) to (7) follow step 5; existing steps keep their numbers.

**Reviewer routings (finding 10 verified in the code at 64d1ee1; findings 1, 2, 5 stated):**
- Finding 10 names: `Plan.STATE_STEP2 = "step2"` (models.py:57); `RELEASE_AFTER = dt.timedelta(days=7)` (claude_money.py:73); `NO_RATE = "no_rate"` (:64); `_kes` (:125); `_lock_month` (:166); `_open_usd(now, include_due=False)` (:138), called with `include_due=True` in `reconcile`; `step2_most_usd` (:102); `Decimal`/`InvalidOperation` imports (:45); `release_refs` drops a `None` ref (:543); `ClaudeCost.ref` defaults to `uuid.uuid4` (models.py:228). The literal `"step2"` matches `Plan.STATE_STEP2` (finding 3 confirmed as the lead recorded).
- Confirming-row clearing: `clear_every_running_attempt` (plans.py:219) updates `state` to `PRELIMINARY` in place and leaves `attempt`/`attempt_started_at` as `clear_if_stale` does (plans.py:138) and counts once via `limits.count(NOT_MADE)`; the only difference from `clear_if_stale` is age/attempt-start filtering (no 5-minute cutoff), as intended.
- Finding 1 limit: the release time is `first_start_at + 7 days` only. The design's "held" mark has no column at this head; when the harm-pause slice adds it, a held plan's Claude set-aside would be released at first start + 7 instead of pause end + 7. Routed to that slice / design reopen.
- Finding 2 limit: a re-opened RELEASED entry is mutated in place and re-created at the full step 2 most-cost even if it was drawn down; the hourly tidy-up repairs it (safe side).
- Finding 5 limit: a release by the reconciliation is recorded as `ClaudeEvent.BY_JOB` (no new kind/migration allowed).

**AC2 rehearsal figures:** the record above (lines 20-28) matches `test_rehearsal_of_the_runbook_block`: recorded KES 30, open KES 0, total 30 at cap KES 100; switch off before step 5, 0 planner requests, worker/web closed; reconcile re-created 5 set-asides -> open KES 30, total 60; correction 0.35 USD = KES 35 (>= the made-up 0.30 USD console figure) -> recorded KES 65, total 95; rate re-recorded; step (7) switch on; asserted recorded + open <= cap 100 at every step (max 95).

**Acceptance-criteria coverage:**

| AC | Covering test / evidence | Result |
| --- | --- | --- |
| AC1 | `test_planner_task040.py`: `test_reconciliation_after_a_restore`, `test_counts_of_the_first_run_are_exact`, `test_a_second_run_changes_nothing`, `test_a_released_entry_of_a_live_plan_inside_its_time_is_reopened`, `test_the_moved_clock_decides_the_release_time`, `test_open_holds_and_draw_links_are_left_to_the_hourly_tidy_up`, `test_the_run_before_the_sweep_and_after_it_agree`, `test_over_the_cap_is_reported_and_no_confirmed_plan_is_dropped`, `test_no_rate_changes_nothing`, `test_no_plan_data_reaches_the_platform_database`, `test_the_commands_run_with_the_switch_off_and_change_no_planner_page` | pass |
| AC2 | `test_rehearsal_of_the_runbook_block` and the rehearsal record above (30 -> 60 -> 95, cap 100) | pass |
| AC3 | `git diff e08a873 HEAD -- docs/runbooks/restore.md`: one hunk, 8 added / 0 removed, placement after step 4 and directly before step 5, first line the switch-off act, no step renumbered | pass |
| AC4 | komy's read of the block on their tablet | pending (lead/komy; not yet recorded) |
| AC5 | slice proof run 226 passed / 1 skipped across test_planner_task040/039/038/037/036/023, job, migration_check, build_checks; test_planner_task040.py 25 passed | pass |
| AC6 | CI run 49709036816 success, 3886 passed / 7 skipped (= base 7); existing tests byte-identical; no migration; full local suite is the lead's run; I-001 end-record citation is the lead's | pass (tester part); pending lead's I-001 citation |

**Failures:** none. Full local suite not run by tester (lead's run).

