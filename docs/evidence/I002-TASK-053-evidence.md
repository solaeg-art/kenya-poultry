# I-002 TASK-053 (SLICE-012): the picture slice proven end to end on a closed local copy

Made-up data only (CON-004). Both AI stand-ins; no key, nothing sent outside localhost. Base of this task:
0fec947 (= origin/main). Slice Base-sha: e9ba68db22d30f3dc37f810c0cd66e1b08e8ebfc. This file sits beside the
earlier, unrelated `TASK-053-evidence.md` (printed boxes), which is unchanged.

**No production code changed.** The run showed no fault. New: two test files, this file and
`I002-TASK-053/`.

## What was run

| Criterion | Run by | Result |
| --- | --- | --- |
| AC1 (money, moved clock) | `tests/test_planner_slice012_money.py` (4 tests; CI) | passed |
| AC2 (timed, closed copy) | `I002-TASK-053/run_timed.py` (local only; output `I002-TASK-053/run_timed_result.txt`) | all checks passed |
| AC3 (whole journey) | `tests/test_planner_slice012_journey.py` (2 tests; CI) | passed |
| AC4 (slice-wide) | `I002-TASK-053/ac4_diff.sh` (output `ac4_diff.txt`), full suite | diff within the allowed paths; suite 0 failed |

## AC1: amounts at every step (KES: recorded, open, free; requests = sent to the picture stand-in so far)

The tests assert each row exactly. They also check after every money step that recorded plus open is at most
the month's budget plus its recorded passes. Run with `-s` to print the rows.

### NFR-007 scenario (budget 150, per-plan limit 30, hold 10; a picture costs 8 unless said)

| Date (2027, EAT) | Step | Recorded | Open | Free | Requests |
| --- | --- | ---: | ---: | ---: | ---: |
| 01-12 10:00 | a start that failed releases at once | 0 | 0 | 150 | 0 |
| 01-12 10:00 | A to E start; F gets the pause message | 0 | 150 | 0 | 0 |
| 01-13 10:00 | A confirms while paused, picture 2 fails (not billed) | 16 | 134 | 0 | 3 |
| 01-13 10:00 | A opens: picture 2 made, rest 6 released | 24 | 120 | 6 | 4 |
| 01-17 11:00 | C confirms, 3 pictures running (B opened 14 and 17 Jan) | 24 | 120 | 6 | 4 |
| 01-17 11:00 | C picture 1 costs 14: the 4 above its hold comes from free room | 38 | 110 | 2 | 5 |
| 01-17 11:00 | picture 2 costs 14: 2 from free room, **pass of 2** | 52 | 100 | -2 | 6 |
| 01-17 11:00 | picture 3 costs 14: **pass of 4** | 66 | 90 | -6 | 7 |
| 01-18 10:00 | new start paused; D confirms and opens: "could not be made now", no request | 66 | 90 | -6 | 7 |
| 01-19 10:59 | B and E (unconfirmed) released by the hourly job | 66 | 30 | 54 | 7 |
| 01-19 10:59 | D's pictures made with no visit | 90 | 0 | 60 | 10 |
| 01-20 10:00 | B confirms late, check passes: 3 pictures | 114 | 0 | 36 | 13 |
| 01-30 10:00 | G starts | 114 | 30 | 6 | 13 |
| 01-30 10:00 | E confirms late, check fails: no request, then or at a later visit | 114 | 30 | 6 | 13 |
| 02-01 00:00 | February: G's set-aside carried over | 0 | 30 | 120 | 13 |
| 02-06 10:59 | G released | 0 | 0 | 150 | 13 |
| 02-26 10:00 | H to M start | 0 | 150 | 0 | 13 |
| 02-26 10:00 | H's 3 pictures cost 20 each: **passes of 10, 10, 10** | 60 | 120 | -30 | 16 |
| 02-28 10:00 | new start paused; I confirms and opens: blocked, no request | 60 | 120 | -30 | 16 |
| 03-01 00:00 | March: I, J, K, M carried over | 0 | 120 | 30 | 16 |
| 03-01 00:00 | I's pictures made with no visit | 24 | 90 | 36 | 19 |
| 03-05 10:59 | J, K, M released | 24 | 0 | 126 | 19 |

Passes recorded: 5; budget-passed alerts: 5. In C's case the excess above holds is 12: 6 from free room, then
6 as passes. In H's case there was no free room: 30 above holds, 30 passed. No plan has more than 3 pictures.
Every unconfirmed set-aside is still open 1 second before its release time and released within the hour after.

### VER-037 heavier-picture fixture (budget 1,000, set-aside 30, hold 10, call slots 1)

| Step | Recorded | Open | Free | Requests |
| --- | ---: | ---: | ---: | ---: |
| Confirm: set-aside 30 | 0 | 30 | 970 | 0 |
| picture 1 costs 14 (4 above its hold, from the rest) | 14 | 16 | 970 | 1 |
| picture 2 costs 14 (rest 2) | 28 | 2 | 970 | 2 |
| picture 3's hold does not fit: rest 2 released at once; "could not be made now" | 28 | 0 | 972 | 2 |
| next counted visit, room ample: picture 3 from free room (hold 10, costs 8, 2 goes back) | 36 | 0 | 964 | 3 |
| other case, free room 9.99 (under one hold): not requested | 28 | 0 | 9.99 | 2 |

### VER-037 7-day fixture with real pictures (budget 300, limit 30, 180 recorded on 1 March)

D confirms on 7 March outside a harm pause (the harm pause is SLICE-014), so D's pictures are made then.

| Date (2027) | Step | Recorded | Open | Free | Requests |
| --- | --- | ---: | ---: | ---: | ---: |
| 03-02 10:00 | A to D start; a fifth at 11:00 paused | 180 | 120 | 0 | 0 |
| 03-04 | A confirms, pictures 24; still paused | 204 | 90 | 6 | 3 |
| 03-07 | D confirms, pictures 24 (B opened 5 and 8 March) | 228 | 60 | 12 | 6 |
| 03-09 10:59 | B and C released | 228 | 0 | 72 | 6 |
| 03-10 | F starts | 228 | 30 | 42 | 6 |
| 03-11 | B confirms late: passes, pictures 24 | 252 | 30 | 18 | 9 |
| 03-13 | C (confirmed 12, opened 13): no room, fixed line, no request | 252 | 30 | 18 | 9 |
| 03-31 | F long past 7 days, released; a new plan starts | 252 | 30 | 18 | 9 |
| 04-01 | April: set-aside carried over | 0 | 30 | 270 | 9 |

### Where each VER-037 (v041) clause is proven

Tests named `slice012` are new (in `test_planner_slice012_money.py`); the others existed at 0fec947.

| Clause | Test |
| --- | --- |
| Start until new plans pause; budget holds after each request; pause message without "until next month" | task049_pot `test_ac1_plans_start_until_the_pot_pauses_...`; slice012 `test_ac1_the_nfr_007_scenario_...` |
| Failed step 1 starts release at once | task049_pot `test_ac1_a_start_that_shows_nothing_and_delete_now_release_at_once`; scenario |
| Confirm while paused: pictures from the set-aside | scenario (A) |
| 7-day fixture | task049_pot `test_ac2_and_ac5_the_7_day_fixture_amount_by_amount_...`; slice012 `..._the_7_day_fixture_with_real_pictures` |
| Unused amounts released when step 2 is shown with all pictures | task051_money `test_ac5_the_rest_goes_when_step_2_is_shown_with_all_pictures`; scenario |
| Month change carry-over | task049_pot `test_ac1_the_month_change_also_brings_the_pot_back`; scenario |
| No plan shows more than 3 pictures | scenario; task052_page `test_ac2_each_picture_is_where_it_belongs` |
| Picture stop with the budget full: new plan starts, sets nothing aside, earlier set-asides kept | task049_pot `test_ac1_a_stopped_gate_starts_a_plan_with_no_pictures_...` |
| Costs above holds pass the budget: recorded, alerted, nothing starts until back within or the month changes | task049_pot `test_ac1_a_pass_is_recorded_alerted_...`; task051_money `test_ac4_over_budget_fails_with_the_rest_kept_...`; scenario |
| A blocked confirmed plan gets step 2 at once with the fixed line, pictures with no visit later | task052_wait `test_ac3_over_budget_lays_the_page_out_without_waiting`; scenario (D, I) |
| Heavier-picture fixture, including the free room smaller than a hold | slice012 `test_ac1_ver_037_the_heavier_picture_fixture` |
| A failed automatic attempt is retried at visits only; a released rest gets no automatic attempt | task051_money `test_ac4_a_failed_automatic_attempt_is_left_for_a_visit` |
| Per-plan limit at least 3 holds (inspection: KES 20 >= 3 x 6) | task049_settings_restore `test_ac6_3_holds_over_the_limit_...`, `test_ac6_the_settings_in_force_hold_komys_k9_values` |
| What is left of a hold goes back where it came from | heavier fixture (free room); task051_money `test_ac4_billed_and_unbilled_failures` (rest) |
| A billed failed request is recorded and settled | task051_money `test_ac4_billed_and_unbilled_failures` |

Excluded, as SLICE-014's (harm pause and remade step 2): the held-result and kept-then-noticed fixtures of
VER-024, a press during a harm pause, and the remade step 2 cases (Q-217 remade, Q-221).

## AC2: VER-202's picture clauses

Full output in `I002-TASK-053/run_timed_result.txt`; run on 4 CPUs.

- Layout: `gunicorn config.wsgi --bind 127.0.0.1:<port> --workers 2` with
  `GUNICORN_CMD_ARGS="--threads 8 --timeout 120"` (2 threaded workers), planner on; a separate
  `manage.py worker` process (`worker_launch.py`); two databases of the run's own; test settings (no HTTPS
  front door, no Caddy, no Docker). Picture stand-in delayed 140 s, Claude stand-in 30 s.
- 3 pictures running (131 s measured): slowest sign-in or group-buying page 0.070 s (limit 2 s). Two made-up
  SMS queued a minute apart were sent after 59.8 s and 59.1 s; the outbox job ran in all 3 minute slots.
- 4 Confirms waiting: a fifth request got the busy message (new plan 0.097 s, Confirm 0.032 s); slowest page
  0.056 s; the four Confirms answered step 2 after 104.0, 104.1, 104.1 and 104.0 s (limit 110 s). Part 1's
  Confirm answered after 104.0 s.
- The pictures were slower than the wait on purpose, so these Confirms show the longest wait, not the picture
  arrival. No traceback, worker timeout, kill or failed job in either process.

To repeat (PostgreSQL running, the environment holding `requirements.txt`, `NAKURU_ENV_FILE` set):
`python docs/evidence/I002-TASK-053/run_timed.py` (about 5 minutes).

## AC3: the whole journey

Two made-up farmers, one English and one Swahili, through the planner's addresses with the real picture loop:
form, step 1, Confirm, step 2 with picture 1 under the band directly above the drawing and pictures 2 and 3
below, "What we keep" naming the picture company, the picture addresses answering the stand-in's picture,
delete-now removing the plan, its picture rows and its set-aside (the addresses then no longer answer the
picture). One farmer's picture 2 fails: the fixed line shows, "Open for help" does not retry it, the next
counted visit does. Run twice, so that each language is once the failing one.

komy's page afterwards equals the run: "7 requested, 6 made, 1 not made (1 short); 0 costs estimated. Step 2
pages after Confirm: 1 with all pictures within 120 seconds, 1 missed"; picture cost recorded KES 21.24 (6 x
3.54); set-asides open KES 0; asked for 4 (2 step 1, 2 Confirm); step 2 plans made 2.

## AC4: slice-wide checks against e9ba68d

`I002-TASK-053/ac4_diff.txt`:

- Shared files, added lines only: `apps/core/jobs.py` +1 -0, `apps/ops/inventory.py` +78 -0,
  `config/settings/base.py` +8 -0.
- Outside `apps/planner/`, `templates/planner/`, `tests/` and `docs/evidence/`: those three files only. No
  `deploy/`, runbook, dependency or CI change.
- Check, lists, Claude client, money count and the three kept templates unchanged; `wording.json` +84 -0;
  migrations 0016 to 0019 added, none changed; no evidence file present at Base-sha changed.

### Every changed existing test line since e9ba68d, with its allowance

"Packet" = handoff v051 "Planner tests at the base", allowed by komy 2026-12-21 (K8, receipt
user-turn:2026-12-21/Allow them). Line numbers are those the allowance names.

| File and line(s) | Task | Allowance record |
| --- | --- | --- |
| `tests/test_planner_form.py` 411-413 | TASK-048 | Packet |
| `tests/test_planner_migration_check.py` 107 (adds `planner_picturelaunch`, plus one comment line) | TASK-048 | komy, T-077 record (user-turn:2026-12-21/Allow it (Recommended)) |
| `tests/test_planner_t073_refusal_reasons.py` 540 (adds `no_pictures`) | TASK-048 | komy, T-077 record (user-turn:2026-12-22/Allow both (Recommended)) |
| `tests/test_planner_task023.py` 208 (newest migration) | TASK-048, 049, 051 | komy: T-077 record (2026-12-22 "Allow both"), T-078 record (user-turn:2026-12-22/Allow it (Recommended)), T-080 record (user-turn:2026-12-23/Allow it (Recommended)) |
| `tests/test_planner_task023.py` 282-283 (table set) | TASK-048, 051 | komy: T-077 record (user-turn:2026-12-22/Allow it (Recommended)), T-080 record (user-turn:2026-12-23) |
| `tests/test_planner_migration_check.py` 107-108 (adds `planner_picture`) | TASK-051 | komy, T-080 record (user-turn:2026-12-23/Allow it (Recommended)) |
| `tests/test_planner_task029.py` 286 (one line became two) | TASK-052 | Packet |
| `tests/test_planner_task030.py` 244 (and one added line) | TASK-052 | Packet |
| `tests/test_planner_task034_band.py` 35-58 | TASK-052 | Packet |
| `tests/test_log_limits_deploy.py` 73 (digest of `logs.py`) | TASK-052 | komy, T-081 record (2026-12-24, "Allow it (Recommended)") |

No other existing test line is changed. TASK-053 changes none.

## Full suite

`python -m pytest --create-db -q -p no:randomly -rs --durations=0 --durations-min=1.0`, once, on 0fec947 plus
this task's files: **6622 passed, 6 skipped, 0 failed** (exit 0). That is the CI base (6615 passed, 7 skipped) plus
the 6 new tests, with one skip fewer locally (the browser test that skips in CI runs here). Expected in CI:
6621 passed, 7 skipped. The 6 skips: the timed and opt-in local runs (5) and `logrotate` not installed (1).

Run time: 51 minutes 5 seconds (wall clock) with the new tests. The new tests take about 20 seconds in the
suite (the NFR-007 scenario 6.4 s, the two journeys 5.4 s and 5.3 s, the 7-day fixture 2.6 s), so without
them about 50 minutes 45 seconds. That "before" figure is worked out, not measured by a second run.

## Limits (recorded, no change)

- A billed answer arriving after the 150-second call limit: the hold is recorded as an estimate and the real
  bill could differ. "Real cost" in AC1 means the recorded cost.
- A restore's reconcile re-creates set-asides with no room check.
- A late Confirm under a closed gate appears in no late count on komy's page.
- Token prices are in the picture money fingerprint: a copy with older recorded picture settings admits no
  picture until the re-sizing step runs. For TASK-054: a copy with none recorded is accepted
  (`settings_match`); whether the hosted copy has any is checked there.
- The first-showing count (NFR-002) is taken only where the picture loop has started; the journey starts it
  before the first Confirm.
- AC2 is a local run with test settings on this environment, not the hosted copy (that is sitting B). CI does
  not run it.
- AC1's pictures are made by calling the loop's wake and the call from the test; the real loop and its
  threads are exercised in AC2, AC3 and TASK-051's loop tests.
