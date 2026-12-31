# TASK-064 evidence: komy's finding, the finding step and the notices

I-002 SLICE-014. Made-up data only; both AI stand-ins on; no AI key and no
request to an AI company. Tests: `tests/test_planner_task064.py`. The made-up
layer table version "L1" of the criteria is written by the tests onto the
plans that "used" it.

## Main's run at the base

Push run 53003440692 on `main` at `ba1735e`, attempt 1: completed, success,
6809 passed, 7 skipped, 0 failed (read before any code change).

## The full suite at the task head

The building team's local run (PostgreSQL 16, `--create-db`): 6834 passed,
6 skipped, 0 failed, 1 warning (2390 s). 6840 tests collected: main's 6816 and
24 new. Main skipped 7 and the local run 6: the 360 px browser check of
`tests/test_planner_house_view.py` runs here and skips on main.

## New lines for komy's reading (K1)

Read by komy on 2026-12-31: "Reads well (Recommended)" (receipt
user-turn:2026-12-31/Reads well). The wording below is kept as written.

One new farmer-facing line, wording entry `figure_corrected_notice`, shown near
the top of a step 1 or step 2 plan (a noticed step 1 shows no Confirm button):

| English | Swahili |
| --- | --- |
| This plan used a figure that has since been corrected. | Mpango huu ulitumia takwimu ambayo baadaye imesahihishwa. |

New English lines on komy's page (read by komy on 2026-12-31, kept as written):

| Line | When shown |
| --- | --- |
| "Record a finding (the pause stays open)" (heading and button) | while a harm pause is in force |
| "No table value was found wrong" (tick box) | with the form |
| "Found wrong: table T, version V, fingerprint F" (one tick box for each version) | with the form |
| "The finding is recorded." | after recording |
| "Tick either "No table value was found wrong" or at least one table version. Nothing is recorded." | neither or both ticked |
| "Unknown table version. Nothing is recorded." | a posted version that is not loaded or on a plan |
| "A finding can be recorded only while a harm pause is open. Nothing is recorded." | posted with no pause |
| "Findings (East Africa Time). Table versions only." | once a finding exists |
| "DATE TIME: no table value found wrong." | each such finding |
| "DATE TIME: found wrong:" then "table T, version V, fingerprint F" | each finding naming versions |
| "Finding step: finished for the latest finding." | once a finding exists |
| "Finding step: not finished yet for the latest finding. It is tried again every hour." | while a plan in scope is unhandled |
| "Held until resume (Confirm withdrawn by a finding): N, KES X." | when there is one |
| "Picture set-asides of withdrawn Confirms, held until resume: N, KES X." | when there is one |

Two existing komy-page lines keep their wording but change meaning; komy read
this on 2026-12-31: "Clear enough (Recommended)" (receipt
user-turn:2026-12-31/Clear enough). A withdrawn pair leaves the
"Kept (a Confirm was let through)" and "Picture set-asides confirmed, step 2 not
yet shown" counts, and is not counted in the two "held until resume" lines of
held results.

## Scope: what the finding step does with each made-up plan

The finding names L1. "Marked" is "held until resume" on both pots' entries.

| Plan | Confirm kept when | Step 1 used L1 | Step 2 | Marked | Withdrawn | Test |
| --- | --- | --- | --- | --- | --- | --- |
| P | in pause 1 | yes | not made | yes | yes | `test_ac3_a_kept_confirm_is_withdrawn_and_the_others_stay_kept` |
| Q | in pause 1 | no | not made | no | no | same |
| P-like, pressed after the finding | never (the press keeps nothing) | yes | not made | no | no | same |
| R, pause 1 names no version, pause 2 names L1 | in pause 1 | yes | not made | yes, in pause 2 | yes | `test_ac4_kept_in_one_pause_noticed_in_the_next` |
| Withdrawn in pause 1, second finding in pause 2 | in pause 1 | yes | not made | not again; date unchanged | stays | `test_ac4_a_pair_withdrawn_in_pause_1_keeps_its_date_at_a_second_finding` |
| Let through outside a pause, step 2 failed | outside any pause | yes | failed | no | no | `test_ac4_let_through_outside_a_pause_made_or_held_step_2_are_not_in_scope` |
| Step 2 made | outside any pause | yes | made | no | no | same |
| Step 2 held | outside any pause | yes | held | no | no | same |
| Step 2 attempt running | in pause 1 | yes | running | not until it ends | by the next run | `test_ac3_a_running_step_2_keeps_the_step_unfinished_and_an_unread_database_too` |

## Faults and retries (AC3)

| Step | Result |
| --- | --- |
| Finding recorded, the plan-row write made to fail after the platform commit | finding recorded; P's entries marked; its confirm choice still there; komy's page says not finished |
| Hourly run | confirm choice cleared, withdrawal recorded; money unchanged; finished |
| Hourly run again | nothing changes |

## Named limits

- A Confirm pressed during the pause whose plan-row write is still uncommitted
  when the finding is recorded can be missed by that run when the press made a
  new set-aside; the next hourly run takes it, and komy's page reads the state
  live.
- Until TASK-065 adds the resume, a withdrawn pair stays held.
- For TASK-066: a remade step 1 that a farmer confirms again should clear the
  "withdrawn" mark and the plan row's `withdrawn` key; while they stand, a later
  finding treats the pair as already withdrawn.

## Restore and rollback

The restore reconcile reads the plan rows' `withdrawn` copy: such a pair is
never kept again nor released by its first start time, and a date the resume
has given stands. Revert the merge only on a copy whose planner switch is off,
or with no harm pause open or resuming. The new table `planner_harmfinding`
(migration 0024, platform database) stays unused.
