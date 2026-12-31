# TASK-062 evidence: wrong-plan and harm reports, and the harm pause

I-002 SLICE-014. Made-up data only; both AI stand-ins on; no AI key and no
request to an AI company. Tests: `tests/test_planner_task062.py` (27 tests).

## Main's run at the base

Push run 52920483364 on `main` at `4370515`, attempt 1: completed, success,
6761 passed, 7 skipped, 0 failed (read before any code change).

## Order table (AC4)

A new submit, in each limit state. "Counts moved" lists the turn-away counts
and the invalid-input count. In every row no request, plan row or money entry
was made and the day's count of new starts did not move.

| State | Submit | Message shown | Counts moved |
| --- | --- | --- | --- |
| pause, day at 60, address at 5 | valid | pause | harm pause +1 |
| no pause, day at 60 | valid | daily limit | day limit +1 |
| no pause, day at 60, address at 5 | valid | daily limit | day limit +1 |
| no pause, address at 5 | valid | daily limit | address limit +1 |
| no pause, day at 60 | invalid form | FR-009 heading and lines | invalid input +1 |
| pause | invalid form | FR-009 heading and lines | invalid input +1 |
| pause, four calls running | valid | pause | harm pause +1 |
| pause, money pot full | valid | pause | harm pause +1 (no pot-full pause day) |

A second tap with the same form token during a pause shows its plan and counts
nothing.

## A report landing mid-way, and two processes (AC3)

| Run | Result |
| --- | --- |
| Report just before step 1's locked step | pause message; 0 requests, 0 plan rows, 0 entries, day count unchanged; same page as the fast turn-away |
| Report just before a Confirm's locked step | pause confirm message; 0 requests, 0 entries; plan stays step 1; visit recorded |
| Report between a wanted picture and its admission | picture failed "paused"; no hold, no request |
| Two web processes: report posted through one while a submit in the other waits at the locked step | submit gets the pause message; 0 plan rows, 0 entries; both processes then show the same page |
| Then the worker is started with 3 pictures wanted | all 3 failed "paused"; 0 holds |

## The pause (AC2)

With 3 pictures running and 3 wanted at the report: the 3 running ones
finished, were stored and were settled; the 3 wanted ones were failed "paused"
with no hold. Stand-in requests (Claude, picture): (6, 3) at the report and
still (6, 3) on 1 July.

## Farmer wording (AC6) and komy's K1 reading

The pause message is the existing entry `message_pause` (not new). One new
entry, `message_pause_confirm`:

| English | Swahili |
| --- | --- |
| Full plans are paused for now, so the planner cannot make your full plan. | Mipango kamili imesimamishwa kwa sasa, kwa hiyo mpangaji hawezi kutengeneza mpango wako kamili. |

Both wording files: added lines only.

**komy's K1 reading: recorded 2026-12-31.** komy read the new farmer line in English and Swahili and the new komy-page lines and answered "Reads well (Recommended)". Receipt: user-turn:2026-12-31/Reads well (Recommended).

### New lines on komy's page (English, written in code)

- "No harm pause is open."
- "Harm pause: open since <date and time>. No new plan, step 2 or picture starts; every link still opens." ("resuming" in place of "open" once a later task sets it)
- "No wrong-plan or harm report has been recorded."
- "Wrong-plan and harm reports, by month (East Africa Time). Counts only."
- "<month>: <n> wrong-plan report(s), <n> harm report(s)"
- "No new plan has been turned away by the harm pause."
- "Turned away by the harm pause (East Africa Time)." with "Each month:" and "Each day:"
- Buttons: "Record a wrong-plan report" and "Record a harm report (pauses new plans)"
- After a report: "The report is recorded." (an unknown report: "Unknown report.")
- In the existing picture count lines, a new reason word: "paused"

## Rollback

The migration `0022_harm_reports` only adds three tables in the platform
database. Revert the merge only on a copy whose planner switch is off, or with
no harm pause open or resuming: the older code knows no pause and would let
requests start. With the switch off a revert may run during a pause; the added
records stay and bring the pause back at roll-forward.

## Full suite at the task head

Local run of the whole suite with a fresh test database: 6789 passed,
6 skipped, 0 failed, 1 warning (also in main's run). This is 27 new tests more
than main (6795 against 6768). Main skips 7: the one more there is the
360-pixel drawing check in `tests/test_planner_house_view.py`, which needs a
browser that this machine has and CI lacks. The other 6 skips are the same.

An earlier run at an unfinished state failed
`tests/test_planner_task023.py::test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan`:
that test reads the planner with the platform database at migration `0020`,
where the pause table does not exist. The pause read now takes exactly that
"no such table" error as "not paused" (no report can have been recorded without
the table) and raises every other error. The test is unchanged and passes.

No existing test, fixture or prohibited path changed.

## Lead's checks at the task head (2026-12-31)

- Scored NFR-006 run and the task's own tests, fresh test database: `pytest --create-db tests/test_planner_t074_nfr006_runs.py tests/test_planner_nfr006_set_shape.py tests/test_planner_t074_nfr006_v035_shape.py tests/test_planner_check.py tests/test_planner_task062.py tests/test_planner_task023.py`: 767 passed, 1 skipped, 0 failed.
- `git diff --name-only 4370515 -- tests`: no existing test file changed (only the new `tests/test_planner_task062.py`, untracked until commit).
