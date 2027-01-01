# TASK-067 evidence (I-002 SLICE-014): the restore way and three carried fixes

Made-up data only, on test databases with both AI stand-ins on. No key, no
outside request, nothing deployed. The hosted test copy is not changed.

## Main's run at the start

Push run 53125283553 at `c1da516` (attempt 1, job 164509428818), completed
success: 6938 passed, 7 skipped, 0 failed, 1 warning, 3139.81 s. It was read
as green before the first edit.

## The lines the lead gives in a restore

The runbook (`docs/runbooks/restore.md`) is not changed.

Step (4), only when the restore point is today; the value is today's day in
East Africa Time:

    python manage.py set_restore_day_count YEAR-MONTH-DAY

It prints `YEAR-MONTH-DAY: count of new plans was N, now 60.` Any other day is
refused with nothing changed. Running it again prints `was 60, now 60`. It
works with the switch off and needs no rate. There is no command that lowers
the count again: once run, no new plan starts for the rest of that day.

Steps (2) and (3) say the picture commands are not built yet. They are, and the
lines are:

    python manage.py reconcile_picture_pot
    python manage.py record_picture_restore_correction YEAR-MONTH-DAY DOLLARS

## Step (4): what changes

Automated test, a dump of every table of the platform and planner databases
before and after: with today's count at 23, one row differs, in the day-limit
count table, and in it only the count (23 to 60). The turned-away count (4),
yesterday's row, both pots, alerts and per-address counts are the same.
Afterwards a new submit gets the daily-limit message with no request, and a
Confirm on an earlier plan makes its step 2.

## Rehearsal of the planner steps

A platform restore is stood for by taking every row of the planner's platform
tables at the restore point and writing those rows back later. Plan and picture
rows are not touched. Seven made-up plans: not confirmed (two, one made on the
day of the restore), kept, withdrawn, kept during a pause, step 1 held, step 2
held. Restore point at 09:00; after it a kept Confirm, a harm report, two
Confirms during the pause and a finding. Limits on this test copy: Claude KES
100, pictures KES 300.

| Step | Printed or checked | Claude: recorded + open | Pictures: recorded + open |
| --- | --- | --- | --- |
| restore | harm records as at the restore point, no pause | 18 + 36 | 0 + 180 |
| (1) switch off | the form page shows no form | | |
| (2) first run, each pot | re-created 1, kept again 4, released 0, cleared 0 | 18 + 42 | 0 + 210 |
| (2) second run, each pot | 0, 0, 0, 0 | 18 + 42 | 0 + 210 |
| (3) | Claude KES 7 entered (month total 25); picture KES 10 (month total 10) | 25 + 42 | 10 + 210 |
| (4) | count was 1, now 60 | 25 + 42 | 10 + 210 |
| (5) rate, harm report, finding on komy's page | pause in force; one more harm report and one more finding, earlier records unchanged; finding step run again changes nothing | 25 + 42 | 10 + 210 |
| (6) | launch 2027-08-20T09:00:00Z and first sending 2027-08-21T09:00:00Z shown; copied back, no later time written | 25 + 42 | 10 + 210 |
| (7) switch on | new submit gets the pause message, a Confirm is kept, no request; count still 60 | 25 + 42 | 10 + 210 |
| komy's resume, later the same day | new submit gets the daily-limit message, no request; a Confirm makes step 2; count 60 | 28 + 36 | 10 + 210 |

For AC2, the daily-limit message and the Confirm that makes step 2 are both
checked after a resume, which is not a runbook step. A new plan reads the harm
pause before the day's count (`apps/planner/views.py`, line 348 before line
354), so while the pause is in force the pause message shows instead. At step
(7) the pause message and a kept Confirm are what is checked. The lead ratified
this reading of AC2 (T-097 Decisions log, 2027-01-01).

## The reconcile, state by state

One made-up plan per state; each lost as "entry missing" and as "entry restored
in the earlier state"; run after every first start plus 7 days. The second run
prints 0, 0, 0, 0 and changes nothing. Afterwards both pots are open with no
release time.

| State | Marks given back | Before this task |
| --- | --- | --- |
| kept, outside a pause | none needed | given back |
| kept during a pause, naming a version found wrong later | kept in pause; the re-recorded finding then withdraws it | mark lost |
| kept during a pause, not named | kept in pause; step 2 at the first visit after the resume, no room check | mark lost |
| step 1 held | held | given back |
| step 2 held | step 2 held | given back |
| withdrawn | held, withdrawn | given back |
| already dated by a resume | none; not held again | given back |

The only state not given back was "kept during a pause". It is read from the
plan row's confirm choice. The mark alone does not show in the printed counts.
The picture pot needed no change.

## The three fixes

Each test below fails at `c1da516`.

| Fix | Change | Test |
| --- | --- | --- |
| (a) language of new pictures after a remake | they carry the language of the press that made the remake | the two changed-house AC4 cases, ids below |
| (b) a running picture a remake deleted | counted "picture replaced", not "plan deleted"; money settled as before | `test_ac5_a_picture_a_remake_replaced_...[made]` |
| (c) unreadable stored answers at a remake | one log line with fixed words; no table-error count or alert | `test_ac6_...[1]`, `[2]` |

The AC4 tests that fail at `c1da516`, by pytest id:

- `tests/test_planner_task067.py::test_ac4_new_pictures_carry_the_language_of_the_press_that_remade[en-sw-changed]`
- `tests/test_planner_task067.py::test_ac4_new_pictures_carry_the_language_of_the_press_that_remade[sw-en-changed]`

The unchanged-house cases of the same test end `[en-sw-unchanged]` and
`[sw-en-unchanged]`.

The log line: `planner remake not made: the stored answers no longer read`.

Also failing at `c1da516`: both `test_ac3_the_reconcile_gives_every_plan_its_state_back`
cases, the rehearsal, and the step (4) tests.

## K1: lines on komy's page that are new or change meaning (read by komy)

1. New reason in the picture lines, for example "Pictures on 2027-09-01: 6
   requested, 3 made, 3 not made (3 picture replaced); ..." (made-up figures).
   Read by komy: receipt user-turn:2027-01-01/Clear enough (Recommended).
2. "Table errors" (the page's two tables, and the monthly summary alert that
   repeats the count) no longer counts a remake that cannot read the stored
   answers, and no table-error alert is sent for it. It is recorded by a log
   line only. Read by komy: receipt
   user-turn:2027-01-01/Log line only (Recommended).

## Named limits, not fixed

- Money: after a restore, a plan confirmed during a pause gets "kept during a
  pause" back, so its step 2 is made with no room check
  (`apps/planner/claude_money.py`, near lines 811-818). That month can pass its
  AI limit by that plan's cost. komy accepted this money effect on 2027-01-01
  (receipt user-turn:2027-01-01/Accept it (Recommended)).
- T-095 review pass 2 finding 1: a kill between settle and the reply drop can
  leave `held_reply` on a never-held row.
- T-095 review pass 2 finding 4: the picture pot's dated release writes no
  event.
- The PR 78 point: a request admitted before a harm report may still be running
  when a resume ends, and is not held.
- A plan kept in a pause and later remade has no confirm choice on its row, so
  a restore cannot give back its old "kept during a pause" mark. A later
  finding naming it still shows the notice and refuses Confirm.
- A late picture whose row still exists but belongs to a newer attempt is still
  counted "plan deleted", as built.
- Step (4) does not take the money month lock, so that it changes no other row.
  With the switch on (not how the runbook runs it) a start already past the day
  check could take the count to 61.

## Full suite

The building team's local run at the task head (PostgreSQL 16, `--create-db`):
6958 passed, 6 skipped, 0 failed, 0 errors (2887 s; counts from the JUnit
file). 6964 tests collected: main's 6945 and 19 new. Main skipped 7 and the
local run 6, as in TASK-065 and TASK-066. The 6 local skips are the opt-in
timed and server runs and one test that needs `logrotate`. No test was re-run
under the flake rules. No existing test line changed (`git diff c1da516 --
tests/` shows only the new file).
