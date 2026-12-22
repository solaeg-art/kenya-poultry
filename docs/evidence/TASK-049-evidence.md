# TASK-049 (I-002 SLICE-012): the picture pot

Base 501bff4. Test copy, made-up data, moved clock, both stand-ins, no key,
no network beyond this machine. The implementer's own run, not independent
test evidence.

## Test run

`python -m pytest --create-db -rs` (local PostgreSQL 16, Python 3.13), after
the review pass 1 fixes: **6416 passed, 6 skipped, 0 failed** (1:01:28). CI
base: 6368 passed, 7 skipped. The 47 new tests are in
`tests/test_planner_task049_*.py`.

The 6 skips: two timed runs in `test_planner_concurrency.py`, one in
`test_planner_task023.py`, the opt-in runs in `test_planner_logs.py` and
`test_planner_threads.py`, and the logrotate check.

Why 6 here and 7 at the CI base: the browser test
`tests/test_planner_house_view.py::test_ac3_no_two_labels_overlap_none_clipped_at_360_pixels_and_a_screenshot_of_each`
runs on this machine (Node, Playwright and Chromium are here; run again on its
own for this note: passed) and skips in CI, where
`.github/workflows/check.yml` installs only `requirements.txt`, which holds no
Playwright (the same skip as recorded in `TASK-025-evidence.md`, accepted by
komy on 2026-12-13). The other six match; the logrotate check skips here
because there is no logrotate program, and by its code would skip in CI too,
which does not run as root. This is read from the test code and the workflow;
the CI log itself was not read (no network). The tester's CI run decides the
count.

## Criteria and tests

| AC | Tests |
| --- | --- |
| AC1 | `_pot.py` `test_ac1_*`, the cost and tidy-up tests after them |
| AC2, AC5 | `_pot.py` `test_ac2_and_ac5_*`, `test_ac5_*` |
| AC3 | `_confirm.py` |
| AC4 | `_concurrency.py` (the worker's picture admission is TASK-051's; a test helper takes a set-aside row under the same lock and room check) |
| AC6 | `_settings_restore.py`; `git diff 501bff4 -- docs/runbooks/restore.md` is empty |
| AC7 | the full run above |

## AC2: the 7-day fixture (KES)

Budget 300, per-plan 30. Picture costs written by the test helper `pay`
(records the cost, then releases the rest), standing in for TASK-051. Every
line is asserted by the test.

| 2027, EAT | Step | Recorded | Set aside | Free |
| --- | --- | --- | --- | --- |
| 1 Mar 10:00 | recorded on the month | 180 | 0 | 120 |
| 2 Mar 10:00 | A, B, C, D start | 180 | 120 | 0 |
| 2 Mar 11:00 | fifth start: pause message (330) | 180 | 120 | 0 |
| 4 Mar | A confirms (kept, step 2 shown) | 180 | 120 | 0 |
| 4 Mar | A's pictures, cost 24, rest released | 204 | 90 | 6 |
| 5 Mar | B opened | 204 | 90 | 6 |
| 7 Mar | D confirms, cost 24 | 228 | 60 | 12 |
| 8 Mar | B opened | 228 | 60 | 12 |
| 9 Mar 11:00 | hourly job: B and C released | 228 | 0 | 72 |
| 10 Mar | F starts | 228 | 30 | 42 |
| 11 Mar | B confirms late: 288, passes | 228 | 60 | 12 |
| 11 Mar | B's pictures, cost 24 | 252 | 30 | 18 |
| 12 Mar | C confirms late: 312, "no pictures" | 252 | 30 | 18 |
| 13 Mar | C opens and presses again | 252 | 30 | 18 |

komy's page ends with: 1 late confirmation given pictures, 1 with no room.

## Budget pass (AC1, KES)

Recorded 180, four set-asides of 30. A test cost of 70 on one plan takes 30
from its rest, finds no free room, and passes by 40: recorded 250, open 90,
one pass row, one "picture budget passed" alert, new starts paused. Deleting
the other three plans gives 250 + 0, and a new plan starts (250 + 30). By
month change: the new month records 0, the open 90 carries, a plan starts.

## Restore rehearsal (AC6)

Made-up restore at 2027-06-14 12:00 EAT, budget 300, per-plan 30. Printed by
`test_ac6_the_restore_steps_put_the_picture_pot_right`; both limits are
asserted after every step.

```
restored state, before the steps: picture recorded 0.00, open 90.00, budget 300; Claude recorded 0.00, open 0.00, cap 100
reconcile_claude_pot said: Set-asides re-created: 3. Set-asides kept again: 0. Set-asides released: 0. Running attempts cleared: 1.
  after it: picture recorded 0.00, open 90.00, budget 300; Claude recorded 0.00, open 18.00, cap 100
reconcile_picture_pot said: Picture set-asides re-created: 1. Set-asides kept again: 2. Set-asides released: 1. Running attempts cleared: 0.
  after it: picture recorded 0.00, open 90.00, budget 300; Claude recorded 0.00, open 18.00, cap 100
reconcile_picture_pot said: Picture set-asides re-created: 0. Set-asides kept again: 0. Set-asides released: 0. Running attempts cleared: 0.
  after it: picture recorded 0.00, open 90.00, budget 300; Claude recorded 0.00, open 18.00, cap 100
record_picture_restore_correction said: Recorded KES 35 for 2027-06-14 in the month starting 2027-06-01. Recorded picture cost for that month is now KES 35.
  after it: picture recorded 35.00, open 90.00, budget 300; Claude recorded 0.00, open 18.00, cap 100
```

The runbook says "its own command" and "once its command exists"; the commands
are `reconcile_picture_pot` and
`record_picture_restore_correction YEAR-MONTH-DAY DOLLARS`. The runbook file
is not edited.

## Migrations

`apps/planner/migrations/0018_picture_pot.py`: platform database only, five
new tables (`PictureMonth`, `PictureEntry`, `PicturePass`, `PictureDay`,
`PictureSettings`), additive, reversible. No planner-database migration.

## Changed existing test line

`tests/test_planner_task023.py` line 208: `FINAL = "0017_plan_no_pictures"`
to `FINAL = "0018_picture_pot"`. Property: the upgrade walk ends at the newest
planner migration before a new plan is submitted. Allowance: komy,
2026-12-22, "Allow it (Recommended)", that line only.

## Notes for the next tasks

- Free room and due set-asides: `picture_money.free_room()` leaves out a
  set-aside whose release time has passed, so every locked step that uses it
  releases those first (step (0)): the new step 1, the Confirm, the re-sizing
  step, `record_cost` (TASK-051's settle) and the picture restore correction.
  The recorded and alerted pass is then the real overrun.
- The gate and T-077's pin: `fast_verdict` (form page and pre-check) asks the
  picture gate when the picture pot is full, because under a closed gate the
  form must not show the pause message. So
  `test_ac1_every_new_step_1_asks_the_gate_once_and_a_repeat_does_not`
  (`tests/test_planner_task048_gate.py`) holds only while the pot has room at
  its form GET. It passes today. A later task or test that leaves a full
  picture pot there would see a second call; changing that test needs komy's
  allowance (S1). The test file is not edited.
- The month's budget: `PictureMonth.budget_kes` is written when the month's
  row is made and again only by the re-sizing step
  (`resize_claude_money`); every check and komy's page read it. A changed
  budget setting therefore has no effect on a month already started until
  that step runs. komy's "Free picture room" counts every open entry, so it
  can differ from `free_room()` for up to an hour after a release time passes,
  until a locked step or the hourly job releases the entry.
- Settings alerts: one a day for each pot, under separate keys.
- The holds' dollar figure serves the rate warning only and is not part of the
  money-settings fingerprint; a change to it needs no re-sizing step.
- The only picture entry kind is the set-aside. TASK-051 adds what its
  admissions need.

## Limits of this build

- The picture settle (`record_cost`) and the picture restore correction release
  due Claude set-asides with the release fact `ClaudeEvent.BY_LOCKED_STEP`, so
  komy's "released by the locked step" figure also counts those releases,
  though no Claude locked step made them. Counts, amounts and lateness are not
  affected. `BY_JOB` is the honest available kind (the precedent is T-059
  review finding 5); TASK-051 should switch to it when it adds the production
  caller of `record_cost`.
- Those two paths release the Claude pot's due set-asides as well as the
  picture ones (step (0), so the two never part). The base's Claude restore
  correction (`record_restore_correction`) releases nothing.

- A kept picture set-aside of a plan showing step 2 is released only by
  deleting the plan until TASK-051 releases it.
- Restore: a plan made before this release has no "no pictures" mark, so the
  picture reconcile gives one still inside its release time (or kept, not yet
  step 2) a set-aside without a room check. This counts more, not less.
- A late Confirm while the gate is closed marks the plan "no pictures" and is
  not counted among the page's late outcomes (no room check was made).
- The money settings hold alias, version, `complexity`, KES hold and the KES
  per-plan limit (with the hold's dollar figure beside them). Token prices and picture size are not
  settings yet (they come with the request and settle, TASK-050/051).
