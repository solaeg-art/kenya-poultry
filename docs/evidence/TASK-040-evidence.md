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
