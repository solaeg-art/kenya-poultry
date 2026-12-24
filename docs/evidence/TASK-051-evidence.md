# TASK-051 evidence (I-002 SLICE-012): the worker makes a confirmed plan's pictures

Base 4e60b0a. Made-up data only, the picture stand-in only: no key, no outbound request.
These are the implementer's own runs, not independent test evidence.

## Label language

Labels are in the language of the Confirm press: `apps/planner/views.py` passes
`lang` to `plans.begin_confirm_money` (that one argument only; spec amendment,
T-080 question 6). Tested with a Swahili and an English Confirm. A retry through
`pictures.want_missing` keeps each row's stored language when the caller gives
none; a row never written takes its siblings'; a plan with no rows at all needs
a language from the caller. English is used only by the minute check's repair of
a lost "wanted" write, where no language was ever stored.

(Until review pass 1 the retry overwrote the language with English on every
counted-visit retry; fixed and tested in pass 3.)

## Full suite

`python -m pytest --create-db` locally, one process, on the final tree (after
the review pass 1 fixes): 6562 passed, 6 skipped, 0 failed in 50 minutes (6529
tests at the base plus 39 new; one fewer skip than CI because the 360-pixel
browser test runs here). CI at the task head has not run.

## VER-216 cases

Rate KES 100 a dollar unless said; hold KES 6; per-plan limit KES 20; the
usual made-up `usage` costs USD 0.0354 (KES 3.54). Tests are in
`tests/test_planner_task051_money.py` (M) and `..._loop.py` (L).

| Case | Result |
| --- | --- |
| One plan, 35 s stand-in (L) | 3 stored; test took 35.4 s (bound 60); 3 calls at once; SMS job ran meanwhile |
| Two plans, 35 s stand-in (L) | 6 stored; test took 70.9 s (bound 85); never more than 3 at once |
| 140 s call (L) | heartbeat never older than 5 s; no replacement; recorded 10.62 |
| Loop hung while calls run, moved clock (L) | replacement generation 2; calls stored by the old threads; 3 holds, 3 calls, recorded 10.62. The "60-second call" is a held call with a moved clock |
| Killed loop (L) | restarted by the job; 3 pictures failed after 5 minutes; recorded 18.00 (holds); late answers neither stored nor paid |
| Hung call and hang outside the call (L) | generation 2 at 2 minutes; failed at 5; leases gone; recorded 18.00; replacement hung too: no further one, "picture loop stalled" once; hung loops exit on waking |
| Worker killed during a call (M) | leases of the earlier start freed; at 4:59 still running, at 5:00 failed "no answer"; recorded 18.00, rest 2.00; the sweep adds nothing |
| Killed between reply and settle (M) | same amounts, by the hourly sweep |
| Plan deleted while running (M) | nothing stored; set-aside released; recorded 10.62 once |
| Rate 200 (M) | picture 1: cost 7.08, rest 12.92; picture 2: rest 5.84; picture 3 "did not fit", rest released; retry from free room: recorded 21.24. Free room of 5.99: not made |
| Budget passed (M), budget 60 | one picture of KES 30: one pass of 10.00, one alert; then "over budget", rest 20 kept; made after a release and, separately, after the month change |
| No `usage` (M) | 3 stored, 18.00 marked estimated, one alert |
| Above most-cost (M) | USD 0.24 against 0.040: one alert for 3 pictures |
| Billed and unbilled failures (M) | recorded 3.54, rest 16.46 |
| No answer (M) | hold 6.00 recorded, rest 14.00 |
| Wrong format, over 2 MB, over 300 KB (M) | two discarded and counted, one stored and counted "oversize"; recorded 10.62 |
| Lasting refusal (M) | one request, all three failed "lasting", no cost; made after 15 minutes at a visit |
| "Wanted" write lost (M) | rest 20 kept; the minute check made all 3 |
| Counts (M) | requested 3, made 2, short 1 on komy's page; the table holds day, outcome, number |

The S14 budget check runs before and after every money step (`set_aside`,
`confirm`, `release_due`, `release_locked`, `take_hold`, `settle_hold`,
`record_cost`, `record_restore_correction`) in every test of (M) and of (L),
through the shared `world` fixture: no step may take recorded plus open above
the budget except by a recorded pass. A test that lowers the budget by hand
starts above it; there the check is that no step adds to that.

### A death during an admission (M)

A hold is marked `started` just before its request goes. An open hold without
the mark is released at no cost, with its lease, by the next wake or (after 5
minutes) the hourly sweep, and its picture is wanted again. Killed before and
after the running mark, each found both ways: 3 requests, recorded 10.62, one
released hold of 0, no estimate. This replaces the earlier limit, under which
such a death charged the plan twice.

### Retries, first sending, slots (M)

A Swahili retry asks Swahili labels. An "over budget" and a "did not fit"
admission record no first real sending time; it is written when a hold has been
taken, before the request. A setting of 10 call slots gives 3.

## Migration

`apps/planner/migrations/0019_pictures.py`, additive: planner database
`planner_picture`; platform database `planner_picturehold`,
`planner_picturelease`, `planner_pictureloop`, `planner_picturecount`.

## Changed existing test lines (komy's allowance, 2026-12-23)

- `tests/test_planner_migration_check.py` line 108: adds `planner_picture`.
  Property kept: the planner database holds exactly the named tables.
- `tests/test_planner_task023.py` line 208: newest step `0019_pictures`;
  line 283 (in the allowed 281 to 283): adds `planner_picture`. Property
  kept: the upgrade run ends at the newest step with exactly these tables.

## Shared file

`apps/core/jobs.py`: one added line, `planner_pictures`, every minute.

## Rollout note

The picture token prices are now part of the picture money-settings
fingerprint. A copy with older recorded picture settings admits **no picture at
all** (wanted pictures stay waiting), starts no new plan and alerts komy until
the re-sizing step runs.

## Limits

- A late Confirm under a closed gate is in no late count on komy's page.
- The duplicate "model changed" alert under a narrow thread interleaving
  (T-079 finding 13) is unchanged; each picture stores its `model`.
- Content refusals are compared with the day's requests so far, so one refusal
  among the first three of a day already alerts.
- "300 KB" and "2 MB" are read as 300 x 1024 and 2 x 1024 x 1024 bytes.
- A death after a hold is marked `started` and before the request leaves is
  recorded as a cost after 5 minutes, as an unanswered call is (the safe side);
  the picture is failed, not asked again automatically.
- A plan deleted while its picture runs is counted "plan deleted".
- The hosted test copy was not touched; nothing here ran against it.
