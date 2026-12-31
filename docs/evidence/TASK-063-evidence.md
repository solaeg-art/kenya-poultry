# TASK-063 evidence: a Confirm during a harm pause, and held results

I-002 SLICE-014. Made-up data only; both AI stand-ins on; no AI key and no
request to an AI company. Tests: `tests/test_planner_task063.py`.

## Main's run at the base

Push run 52966454211 on `main` at `76dfd79`, attempt 1: completed, success,
6788 passed, 7 skipped, 0 failed (read before any code change).

## The full suite at the task head

The building team's local runs (PostgreSQL 16, `--create-db`). Runs 1 and 2
had 6814 tests collected (main's 6795 and 19 new); run 3, after the review
fixes, had 6816 (21 new) and had no failure.

| Run | Passed | Skipped | Failed | The failure |
| --- | --- | --- | --- | --- |
| 1 | 6807 | 6 | 1 | `tests/test_planner_task023.py::test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan`: a real defect of this task (the new mark table is absent on a platform database at an older migration). Fixed. |
| 2 (after that fix) | 6807 | 6 | 1 | `tests/test_planner_task061.py::test_ac4_an_interrupted_run_leaves_no_process_and_frees_the_port[twice]`: `OSError: Address already in use` when the test binds the copy's port again. It passed in runs 1 and 3; the file run alone after run 2 gave 17 passed. Not one of the named flakes; cause not established. |
| 3 (after the review fixes) | 6810 | 6 | 0 | None. |

Skips: main's run at the base skipped 7, the local runs 6. Five opt-in timed or
mixed runs and the logrotate test skip in both places. The seventh on main is
`tests/test_planner_house_view.py::test_ac3_no_two_labels_overlap_none_clipped_at_360_pixels_and_a_screenshot_of_each`
(the browser check, which skips where Playwright or its Chromium is not
installed); it runs and passes locally.

## New lines for komy's reading (K1)

Read by komy 2026-12-31: all lines below, including the changed meaning of the existing "Kept" line, read well (receipt user-turn:2026-12-31/Reads well (Recommended)).

One new farmer-facing line, wording entry `message_held`, shown with the
existing private-link line and address:

| English | Swahili |
| --- | --- |
| Plans are paused for now, so the planner cannot show you this plan. | Mipango imesimamishwa kwa sasa, kwa hiyo mpangaji hawezi kukuonyesha mpango huu. |

New English lines on komy's page (each shown only when there is something to
count):

- "Held until resume (a result kept back by a harm pause): N, KES X."
- "Picture set-asides held until resume: N, KES X."

One line already on komy's page changes what it counts; its wording is
unchanged. "Kept (a Confirm was let through)" now also counts pairs kept by a
press during a pause, where no request was made.

## The held-result fixture up to the resume (VER-024)

Cap KES 100, most costs 4 and 6, actual cost of a step 1 3; picture budget 300,
per-plan limit 30. KES. No picture or step 2 request falls before the resume.

| Time (2027, East Africa) | Claude recorded | Claude set aside | Claude room | Picture recorded | Picture set aside | Picture room |
| --- | --- | --- | --- | --- | --- | --- |
| 1 Sep 10:00, M starts | 70 | 6 | 24 | 180 | 30 | 90 |
| 8 Sep 11:00, M released | 70 | 0 | 30 | 180 | 0 | 120 |
| 8 Sep 12:00, K starts | 73 | 6 | 21 | 180 | 30 | 90 |
| 8 Sep 12:05, L starts | 76 | 12 | 12 | 180 | 60 | 60 |
| 9 Sep 10:00, H held | 79 | 18 | 3 | 180 | 90 | 30 |
| 10 Sep, M presses: late, not kept | 79 | 18 | 3 | 180 | 90 | 30 |
| 11 Sep, K presses: kept | 79 | 18 | 3 | 180 | 90 | 30 |
| 15 Sep 13:05, L released | 79 | 12 | 9 | 180 | 60 | 60 |
| 16 Sep 10:59, H not released | 79 | 12 | 9 | 180 | 60 | 60 |
| 17 Sep, L presses: late checks pass | 79 | 18 | 3 | 180 | 90 | 30 |

## A lost plan-row write after the platform commit (AC1)

| Step | Result |
| --- | --- |
| Paused Confirm with the plan-row write made to fail | busy message; both set-asides already kept; no kept time on the plan |
| Hourly tidy-up | kept time copied back from the ledger |
| Next press | pause confirm message; nothing new set aside |
| Day 7 plus 1 hour | neither set-aside released |

## Existing test lines changed (komy's K3 allowance)

Receipt: user-turn:2026-12-31/Allow them (Recommended). All in
`tests/test_planner_task062.py`; each now allows only the pressed plan's cleared
release time, and still checks that nothing else moved in the rows it reads.

| Test | Line at base | Added lines serving it |
| --- | --- | --- |
| `test_ac2_the_pause_stops_every_start_and_leaves_every_link_open` | 223 | the helper `kept(before, *tokens)` |
| `test_ac3_a_report_between_the_fast_checks_and_a_confirms_locked_step` | 299 | same helper |
| `test_ac3_two_web_processes_and_the_worker_a_report_in_one_stops_the_other` | 394 | same helper |

## Named limits

- A step 1 settle that fails, or a process stopped before it, while a pause is
  in force: the reply is stored, not shown while the pause lasts, and no held
  mark is made; its set-asides follow the ordinary rules (release time, hourly
  tidy-up). For TASK-065.
- Until TASK-065 adds the resume, a held plan stays held.
- Only a plan's first step 1 settle is held: the one whose "pending" mark the
  new-start locked step wrote. TASK-066's remade step 1 must not write that
  mark, or its settle would hold.
- A step 2 reply is held or not by one read of the pause under the month lock,
  before it is stored. A report recorded after that read, and before the plan
  row is written, does not hold it.

## Rollback

Revert the merge only on a copy whose planner switch is off, or with no harm
pause open or resuming. The new table `planner_resultmark` (migration 0023,
platform database) stays unused.
