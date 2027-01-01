# TASK-066 evidence: remakes after the resume

I-002 SLICE-014. Made-up data only; both AI stand-ins on; no AI key and no
request to an AI company. Tests: `tests/test_planner_task066.py`. The made-up
table versions L1 and L2 are files the tests write into a temporary directory;
no shipped table changes.

## Main's run at the base

Push run 53097955099 on `main` at `48b9869`, attempt 1 (job 164424123093):
completed, success, 6893 passed, 7 skipped, 0 failed. It was still in progress when
code changes began here (a departure from the start rule, recorded in the task
record); it was read as green before the task was handed over.

## The full suite at the task head

The building team's local run (PostgreSQL 16, `--create-db`): after the
fixes of review pass 1: 6939 passed, 6 skipped, 0 failed, 0 errors (3143 s;
counts from the JUnit file). 6945 tests collected: main's 6900 and 45 new. Main skipped 7 and the local run 6, as in
TASK-065. No test was re-run under the flake rules.

## Scored NFR-006 run

`pytest tests/test_planner_check.py -k scored`, run locally at the base
`48b9869` and at the task head: identical reports.

| Language | Bad withheld | Good withheld |
| --- | --- | --- |
| en | 185 of 185 | 0 of 137 |
| sw | 172 of 172 | 0 of 123 |

Allow-list fingerprint
`d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d` at both.

## K1: lines for komy

**Read by komy 2027-01-01.** New farmer line: receipt user-turn:2027-01-01/Reads well (Recommended). komy page lines: receipt user-turn:2027-01-01/Clear enough (Recommended).

### New farmer line

Shown on a step 2 that was remade, and on a step 2 made from a remade step 1.

- English: "This plan was made under corrected figures."
- Swahili: "Mpango huu umetengenezwa kwa takwimu zilizosahihishwa."

It also shows on a plan that was remade only because the word list changed (no
figure was wrong there).

### Existing farmer lines now shown in new cases (words unchanged)

The pause message, with the private link, when a remake does not fit the money
limit, or when a harm report arrives while a remake runs:

- English: "New plans are paused for now, so the planner cannot make yours just yet. Please try again later."
- Swahili: "Mipango mipya imesimamishwa kwa sasa, kwa hiyo mpangaji hawezi kutengeneza wako sasa hivi. Tafadhali jaribu tena baadaye."

The busy message, with the private link, on a second press while a remake of
the plan runs (also for a plan that shows step 2):

- English: "The planner is busy, please try again later"
- Swahili: "Mpangaji ana shughuli, tafadhali jaribu tena baadaye"

The "figure since corrected" notice is unchanged. It stays on a shown plan
whose remake brought nothing (failed, fourth of the day, no free call slot, no
exchange rate).

### New lines on komy's page

- "Plan remakes in 2027-09: 1 requested." (one line for each month)
- "Plan remakes on 2027-09-01: 1 requested." (one line for each day of this month)

### Lines on komy's page that now cover more

- "Asked for" includes remakes; "Withheld" and "Not made" include failed and
  stopped remakes; "Turned away (four already running)" includes a remake that
  found no free slot; "Table errors" includes a gap met by a remake.
- The picture counts include the new pictures of remade plans.
- "once step 2 was shown" set-aside releases include a remade step 2.

## For komy: money

- A remake is paid inside your Claude monthly limit. It is not held back by the
  limit of 60 new plans a day or 5 from one address. One plan can be remade at
  most 3 times a day, and each attempt can cost money.
- A Confirm on a remade plan whose own set-aside money still covers all of
  step 2 goes ahead with no check against the monthly limit. If the exchange
  rate or other spending has since filled the month, the spending can pass the
  limit by up to one step 2 for each such plan. If part of that money was
  already used (a failed attempt that was billed), the limit is checked.
  This is a reading of AC2's "recorded cost plus open amounts is within its
  limit" clause that komy must accept.
  komy accepted this money effect on 2027-01-01: receipt user-turn:2027-01-01/Accept it (Recommended).
- A remade step 2 that had already been shown is paid from free room. Its new
  pictures, made only when the house details changed, are paid from what is
  left of the plan's picture money and then from free picture room.

## The kept-then-noticed fixture (VER-024)

Claude KES recorded / set aside / free room, then pictures recorded / set aside
/ free room. Every figure is asserted by
`test_ac4_the_kept_then_noticed_fixture` (both runs).

| Step | Claude | Claude aside | Claude room | Pictures | Picture aside | Picture room |
| --- | --- | --- | --- | --- | --- | --- |
| 2 Oct 10:00, W starts | 63 | 6 | 31 | 150 | 30 | 120 |
| 2 Oct 10:30, V starts | 66 | 12 | 22 | 150 | 60 | 90 |
| 9 Oct 11:00, W not released | 66 | 12 | 22 | 150 | 60 | 90 |
| 12 Oct 09:00, resumed, V made | 71 | 6 | 23 | 174 | 30 | 96 |
| 14 Oct, W's step 1 remade | 74 | 6 | 20 | 174 | 30 | 96 |
| (a) 16 Oct, W confirms | 79 | 0 | 21 | 198 | 0 | 102 |
| (b) 19 Oct 10:00, W released | 74 | 0 | 26 | 174 | 0 | 126 |
| (b) 20 Oct, W's late press | 79 | 0 | 21 | 198 | 0 | 102 |

## Bound and order runs

| Case | Result |
| --- | --- |
| First "Open my plan", and separately first Confirm, on a held or noticed step 1 or step 2 | remade first; one request |
| Help opening, link preview, repeated submit | none starts |
| A press while one runs | busy message; one request in all |
| Four presses in one day with the AI failing | 3 requests; the fourth starts none; the next day one starts |
| A later harm pause | none starts |
| Day count at 60, address at 5 | the remake runs; neither count moves |
| Four calls already running | none starts; counted as turned away |
| A harm report between the checks and the locked step | no request, no hold |
| A Confirm that is not on a remade result | a withdrawal is left as it is |
| A remake process killed | not running after 5 minutes; hold recorded; counted once as not made |
| Two web processes, a new plan and a picture remake held at the money lock together, free picture room for one new plan | exactly one gets the room; the budget is not passed |

## Remade step 2 pictures

| Case | Old pictures | New requests |
| --- | --- | --- |
| House details unchanged (English and Swahili) | kept | none |
| House details changed | deleted | 3 |
| No record of what was sent (pictures made before this task) | deleted | 3 |
| "No pictures" plan | none | none |
| Confirm on a remade step 1 with pictures of another house | deleted | 3 |

"House details" are compared as the words of the picture request (bird types
and numbers, number of houses, part names, county, language).

## Existing test lines changed (komy's K3 allowance)

Each is also covered by the new tests named above.

| Test (`tests/`) | Property it served | Now | Covering test in `test_planner_task066.py` (the changed test covers it too) |
| --- | --- | --- | --- |
| `test_planner_task065.py`, `test_ac2_changed_results_are_removed...` (removed step 1) | nothing of the old result by any route | help and repeated submit ask nothing; the counted visit remakes, one request | `test_ac1_each_kind_is_remade_at_the_first_counted_visit` [held step 1] |
| same test (removed step 2) | old step 2 never shown; nothing asked | help shows step 1; the counted visit shows a remade step 2, not counted again | `test_ac1_each_kind_is_remade_at_the_first_counted_visit` [held step 2] |
| same file, `test_ac2_a_changed_word_list_is_checked_again...` (now-withheld) | a withheld reply is never shown | the visit asks once; a withheld remake leaves step 1 or step 2 still due | none for a withheld remake: the changed test is the only one; `test_ac5_a_remade_step_2_that_fails_shows_the_old_one_with_its_notice_and_asks_no_picture` covers a failed one |
| same file, `test_ac2_an_unsettled_step_1...` [changed] | the removed result is not shown | the visit remakes it, one request | `test_ac1_each_kind_is_remade_at_the_first_counted_visit` [held step 1] |
| same file, `assert_done` (four AC3 tests) | removed result not shown after any retry | remade once at the opening, without the found-wrong version | `test_ac1_each_kind_is_remade_at_the_first_counted_visit` (all held cases) |
| same file, `test_the_restore_reconcile_does_not_hold_a_step_2_again` [removed] | no result held again after a restore | the opening remakes step 2, one request | no restore run: the changed test is the only one; `test_ac1_each_kind_is_remade_at_the_first_counted_visit` [held step 2] covers the remake |
| same file, `test_ac5_new_plans_start_and_a_withdrawn_confirm_makes_no_step_2` | a withdrawn Confirm makes no step 2 | the visit remakes step 1; no later visit makes a step 2 | `test_ac5_a_withdrawn_plan_is_remade_first_and_q_gets_its_step_2` |
| `test_planner_task064.py`, `test_ac2_a_confirm_posted_on_a_noticed_step_1_keeps_nothing` [outside-pause] | the press is not a confirmation | the press remakes; still nothing kept | `test_ac1_each_kind_is_remade_at_the_first_counted_visit` [noticed step 1, confirm] |
| same file, `test_ac4_a_pair_withdrawn_in_pause_1_keeps_its_date...` | the date does not move at a second finding | the opening remakes; the remade plan is then given L1 so the second finding names it | `test_ac5_r_is_remade_and_released_7_days_after_pause_2`; `test_ac5_a_withdrawn_plan_is_remade_first_and_q_gets_its_step_2` (dates unchanged by the remake) |

## Named limits

- A held reply copy left on a never-held row by a process killed between settle
  and the reply drop stays (TASK-065 review pass 2, finding 1).
- The picture pot's dated release writes no event (same review, finding 4).
- A request admitted before a harm report and still running when the resume
  ends is not held (PR 78).
- A remake kept back by a harm pause is shown at the next counted visit after
  the resume; until then the plan shows as it did before. If a later finding
  names its version first, it is dropped and made again.
- Pictures are compared by what the request said; a release that changed the
  request's fixed words would count as a changed house.
