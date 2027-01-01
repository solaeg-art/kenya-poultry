# TASK-068 evidence (I-002 SLICE-014): the slice proof

Made-up data only, on a closed local copy and test databases, both AI
stand-ins on. No key, no outside request, nothing deployed. The hosted test
copy is not changed.

## Main's run at the start

Push run 53178307248 at `af81b83` (attempt 1, job 164675971397), completed
success: 6957 passed, 7 skipped, 0 failed. Read as green before the first edit.

## The run

`tests/test_planner_task068.py::test_the_harm_pause_money_and_limits_on_the_closed_copy`:
the compose file's web command (two web processes, P1 and P2 here) and the
worker, one platform database, TASK-059's closed copy with a test-only part
(`tests/planner_task068_copy.py`, `tests/planner_task068_settings.py`) that
reads the made-up table versions, counts stand-in requests and holds a request
at a named point until the test releases it. komy's report, finding and resume
are made on his page over HTTP. Made-up limits: Claude KES 600, pictures KES
2000. To make a pot full, or to start at 59, the test writes a made-up figure
into the month's recorded cost or the day's count and puts the cost back after.

No fault was found in the planner. No production file is changed.

| # | When | Step | Starts and messages | Day count | Stand-in requests (text, picture) | Claude recorded + open | Pictures recorded + open | First non-zero kinds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 03-01 09:00 | markers typed as answers; one plan | 5 refused, 1 step 1 | 1 | 1, 0 | 1 + 7 | 0 + 20 | claude unconfirmed, pictures unconfirmed |
| 2 | 03-01 10:00 | pot made full for one submit, day 1 | paused | 1 | 1, 0 | 1 + 7 | 0 + 20 | - |
| 3 | 03-02 10:00 | pot made full for one submit, day 2 | paused | 0 | 1, 0 | 1 + 7 | 0 + 20 | - |
| 4 | 03-03 10:00 | pot made full for one submit, day 3 | paused | 0 | 1, 0 | 1 + 7 | 0 + 20 | - |
| 5 | 03-04 10:00 | two submits at a count of 59, one in each web process, then a third | 1 step 1, 2 day limit (locked step and fast check the same) | 60 | 2, 0 | 2 + 14 | 0 + 40 | - |
| 6 | 03-05 09:00 | seven plans; one confirmed with its three pictures | step 1 x7, step 2 x1 | 7 | 10, 3 | 10 + 56 | 10.62 + 160 | - |
| 7 | 03-05 09:00 | two submits with one form token, one in each web process | 1 plan, 1 hold, 1 set-aside a pot | 8 | 11, 3 | 11 + 63 | 10.62 + 180 | - |
| 8 | 03-05 09:00 | harm report on komy's page while a text request waits | its result held | 9 | 12, 3 | 12 + 70 | 10.62 + 200 | claude held, pictures held |
| 9 | 03-05 09:00 | two Confirms during the pause | Confirm kept x2 | 9 | 12, 3 | 12 + 70 | 10.62 + 200 | claude kept, pictures kept |
| 10 | 03-05 09:00 | komy's finding names version L1 | 1 Confirm withdrawn | 9 | 12, 3 | 12 + 70 | 10.62 + 200 | claude withdrawn, pictures withdrawn |
| 11 | 03-05 09:00 | komy resumes | pause ended | 9 | 12, 3 | 12 + 70 | 10.62 + 200 | - |
| 12 | 03-05 09:00 | a new plan on each web process after the resume | step 1 x2 | 11 | 14, 3 | 14 + 84 | 10.62 + 240 | - |
| 13 | 03-05 09:00 | a submit and a picture remake compete for the last picture room | submit: step 1; remade pictures made: 0 of 3 | 12 | 16, 3 | 16 + 91 | 10.62 + 260 | - |
| 14 | 03-06 09:00 | harm report while a submit, a Confirm, a remake and a picture admission are held | none started; locked step and fast check the same | 3 | 20, 3 | 20 + 105 | 10.62 + 320 | pictures missing |
| 15 | 03-06 09:00 | komy resumes; a new plan on each web process | step 1 x2 | 5 | 22, 3 | 22 + 119 | 10.62 + 360 | - |
| 16 | 03-07 09:00 | a kept plan is opened after the resume | step 2 | 0 | 23, 6 | 23 + 112 | 21.24 + 340 | - |
| 17 | 03-14 09:00 | a released plan is confirmed | step 2, late check passed, pictures given | 0 | 24, 9 | 24 + 14 | 31.86 + 60 | late given pictures, late passed |
| 18 | 03-14 09:00 | a released plan is confirmed with no picture room | step 2, late check passed, no pictures | 0 | 25, 9 | 25 + 14 | 31.86 + 60 | late no picture room |
| 19 | 03-14 09:00 | a released plan is confirmed with no Claude room | too late | 0 | 25, 9 | 25 + 14 | 31.86 + 60 | late turned away |
| 20 | 03-14 09:00 | the two confirmed plans are pressed again | step 2 x2 | 0 | 25, 9 | 25 + 14 | 31.86 + 60 | - |

Money in KES. Neither pot passed its limit at any step.

AC1 in the table: (1) step 5; (2) step 14; (3) step 8; (4) step 7; (5) step 13;
(6) steps 5 and 14 (same page text from the fast check and the locked step);
new plans on both web processes after each resume, steps 12 and 15.

In step 14 the four were held in one web process and the worker while komy's
report was made in the other: no stand-in request, no hold and no new
set-aside; the submit left no plan, the Confirm was kept, the remake left step 1
with its notice, the three pictures were failed as paused. Every column of
every money row (Claude entries, picture set-asides, picture holds) was the
same as just before the report, except that the kept Confirm's two set-asides
have no release time.

Where each of the four was held: the submit, the Confirm and the remake before
their locked steps, after their fast checks. The "picture" gate holds the
worker before `picture_loop._take`. `_admit` calls `_take` with no pause check
before it, so the picture has no separate fast check for the pause; the only
check behind this gate is `harm.paused()` inside `_take`, the locked step.

In step 13 both sides were held before their locked steps and released
together. Which one gets the room differs between runs (both outcomes were seen
while building); the test requires that exactly one does. In the run of this
table the submit got it and the remade pictures did not fit.

## komy's page against the ledger

After each of the 20 steps komy's page was fetched from the copy and compared
with figures read from the ledger rows: for each pot, recorded and open
amounts; set-asides unconfirmed (each amount and release time), kept, held
until resume (result kept back; Confirm withdrawn), and for pictures confirmed
with a picture missing and free room; Claude holds; next release time; late
confirmations by outcome; pause days of the last 7, with the warning. All were
equal at every step.

- Pause days: 2 at step 3 with no warning, 3 at step 4 with the warning.
- Late outcomes changed only at the press on a released plan (steps 17 to 19);
  pressing the two confirmed plans again (step 20) and opening a kept plan
  (step 16) added none.
- RISK-226: a plan kept during the first pause and never visited again was, at
  the end, still step 1, shown as kept, with both amounts unchanged.
- The page showed no plan token, token hash, reference or internet address.

## Inventory (AC3)

File numbers stand for `tests/test_planner_task0<number>.py` (`51_money` is
`tests/test_planner_task051_money.py`).

### FR-014 oracle

| Item | Proven by (file number::test) |
| --- | --- |
| (1) reports only as monthly counts | `62::test_ac1_two_wrong_plan_reports_and_a_harm_report_in_june` |
| (2) no start; pause and fixed messages; money kept from the press or room checks at it; withdrawal | `62::test_ac2_the_pause_stops_every_start_and_leaves_every_link_open`<br>`63::test_ac1_a_paused_confirm_keeps_both_set_asides_and_records_it_on_the_plan`<br>`63::test_ac2_released_set_asides_get_the_late_checks_at_the_paused_press`<br>`64::test_ac3_a_kept_confirm_is_withdrawn_and_the_others_stay_kept` |
| (3) existing links open during the pause | `62::test_ac2_the_pause_stops_every_start_and_leaves_every_link_open` |
| (4) set-asides change only as the money rules allow; a month change leaves the pause | `62::test_ac2_the_pause_stops_every_start_and_leaves_every_link_open`<br>`63::test_ac4_a_held_step_1_is_not_released_at_day_7`<br>`65::test_ac4_the_pause_end_dates_both_pots_and_nothing_else_does` |
| (5) after the resume new plans start and a waiting Confirm makes step 2, a withdrawn one none | `65::test_ac5_a_kept_confirm_gets_step_2_at_its_first_counted_visit_with_no_room_check`<br>`65::test_ac5_new_plans_start_and_a_withdrawn_confirm_makes_no_step_2` |
| (6) held results, their set-asides, and a withdrawn Confirm's | `63::test_ac3_a_passing_step_1_reply_is_held`<br>`63::test_ac4_a_passing_step_2_reply_is_held_and_keeps_its_pictures`<br>`65::test_ac2_changed_results_are_removed_before_the_pause_ends_and_the_others_shown`<br>`65::test_ac5_the_held_result_fixture_from_the_resume_to_28_september`<br>`66::test_ac4_the_kept_then_noticed_fixture` |
| (7) a running request that fails holds nothing | `63::test_ac3_a_failed_request_during_the_pause_holds_nothing` |
| (8) replaced held results never shown, remade at the first counted visit within bound and cap | `65::test_ac2_changed_results_are_removed_before_the_pause_ends_and_the_others_shown`<br>`66::test_ac1_each_kind_is_remade_at_the_first_counted_visit`<br>`66::test_ac1_at_most_three_a_plan_in_one_eat_day_and_a_failed_one_keeps_the_plan`<br>`66::test_ac2_a_remake_that_does_not_fit_shows_the_pause_message_with_no_request` |
| (9) resume refused with no approved newer version | `65::test_ac1_refused_until_the_version_found_wrong_has_an_approved_newer_one` |
| (10) notice, no Confirm on a noticed step 1, withdrawn plan remade first | `64::test_ac2_every_opening_of_a_plan_that_used_l1_shows_the_notice`<br>`64::test_ac2_a_confirm_posted_on_a_noticed_step_1_keeps_nothing`<br>`66::test_ac1_each_kind_is_remade_at_the_first_counted_visit`<br>`66::test_ac5_a_withdrawn_plan_is_remade_first_and_q_gets_its_step_2` |
| (11) remakes counted as requested and not again as step 2 | `66::test_ac1_each_kind_is_remade_at_the_first_counted_visit`<br>`66::test_ac1_komys_page_counts_remakes_per_day_and_month` |

### VER-024 additions

| Item | Proven by (file number::test) |
| --- | --- |
| no picture request during the pause | `62::test_ac2_the_pause_stops_every_start_and_leaves_every_link_open`<br>`62::test_ac3_a_report_between_a_wanted_picture_and_its_admission`<br>`68::test_the_harm_pause_money_and_limits_on_the_closed_copy` |
| pause-press cases (within 7 days; after the release) | `63::test_ac1_a_paused_confirm_keeps_both_set_asides_and_records_it_on_the_plan`<br>`63::test_ac2_released_set_asides_get_the_late_checks_at_the_paused_press`<br>`63::test_ac2_a_failed_picture_check_marks_the_plan_no_pictures_for_good` |
| re-check after a checker | `65::test_ac1_a_checked_table_needs_the_checkers_re_check` |
| held-result fixture | `63::test_ac5_the_held_result_fixture_up_to_17_september`<br>`65::test_ac5_the_held_result_fixture_from_the_resume_to_28_september` |
| kept-then-noticed fixture | `66::test_ac4_the_kept_then_noticed_fixture` |
| remade step 2 pictures only as the picture rule sets out | `66::test_ac3_unchanged_house_details_keep_the_old_pictures_and_ask_for_none`<br>`66::test_ac3_changed_house_details_delete_the_old_pictures_and_want_new_ones` |

### VER-208

| Item | Proven by (file number::test) |
| --- | --- |
| (1) a refused resume changes nothing | `65::test_ac1_refused_until_the_version_found_wrong_has_an_approved_newer_one` |
| (2) removed before the pause ends; help and link preview show none | `65::test_ac2_changed_results_are_removed_before_the_pause_ends_and_the_others_shown` |
| (3) database unavailable, process killed, Finish resume and hourly job | `65::test_ac3_the_planner_database_lost_in_step_2`<br>`65::test_ac3_the_process_killed_in_the_middle_of_step_2` |
| (4) a version changed between step 1 and step 3 | `65::test_ac3_a_version_changed_between_the_steps_and_the_retry_compares_the_new_set` |
| (5) a held step 2 counted once, in the month produced; remakes count nothing | `65::test_ac5_a_held_step_2_is_counted_in_the_month_it_was_produced`<br>`66::test_ac1_each_kind_is_remade_at_the_first_counted_visit` |
| (6) a changed word list, re-checked with no request | `65::test_ac2_a_changed_word_list_is_checked_again_with_no_request` |

### VER-220 (4)

| Item | Proven by (file number::test) |
| --- | --- |
| press within 7 days keeps both past day 7, no request | `63::test_ac1_a_paused_confirm_keeps_both_set_asides_and_records_it_on_the_plan` |
| press after the release runs the late checks | `63::test_ac2_released_set_asides_get_the_late_checks_at_the_paused_press`<br>`63::test_ac2_a_failed_picture_check_marks_the_plan_no_pictures_for_good` |
| kept plan's step 2 and pictures at its first counted visit, from the kept amounts | `65::test_ac5_a_kept_confirm_gets_step_2_at_its_first_counted_visit_with_no_room_check` |
| held step 1 not released at day 7 | `63::test_ac4_a_held_step_1_is_not_released_at_day_7` |
| release time pause end plus 7 days, not before on a failed step; released within the hour; a second pause does not move it | `65::test_ac4_the_pause_end_dates_both_pots_and_nothing_else_does` |
| a remake settled in an open pause changes no release time | `66::test_ac2_a_report_during_a_remake_keeps_it_unshown_with_no_mark_and_no_date_changed` |
| kept, then noticed: P marked and withdrawn, Q stays kept | `64::test_ac3_a_kept_confirm_is_withdrawn_and_the_others_stay_kept`<br>`66::test_ac4_the_kept_then_noticed_fixture` |
| finding step stopped between the two databases and retried | `64::test_ac3_stopped_between_the_two_databases_and_retried_by_the_hourly_run` |
| resume cannot end before the step has finished | `65::test_ac1_refused_while_the_latest_findings_step_has_not_finished` |
| P's Open, and separately Confirm, remake step 1 first; Q gets step 2 | `66::test_ac5_a_withdrawn_plan_is_remade_first_and_q_gets_its_step_2` |
| P released after end plus 7 days though opened every day | `65::test_ac4_the_pause_end_dates_both_pots_and_nothing_else_does`<br>`66::test_ac4_the_kept_then_noticed_fixture` |
| variant: P confirms on day 3 from the reserved amounts, with the notice | `66::test_ac5_p_confirms_on_day_3_from_the_reserved_amounts_with_no_room_check` |
| a paused press after the finding on a P-like plan keeps nothing | `64::test_ac3_a_kept_confirm_is_withdrawn_and_the_others_stay_kept` |
| no step 2 shown that used the version found wrong | `66::test_ac4_the_kept_then_noticed_fixture`<br>`65::test_ac2_changed_results_are_removed_before_the_pause_ends_and_the_others_shown` |
| kept in one pause, noticed in the next (also opened every day) | `64::test_ac4_kept_in_one_pause_noticed_in_the_next`<br>`66::test_ac5_r_is_remade_and_released_7_days_after_pause_2`<br>`68::test_kept_in_one_pause_noticed_in_the_next_and_opened_every_day` |
| let through outside a pause, step 2 failed, then a finding: not withdrawn, remade first, draws on the kept amounts | `64::test_ac4_let_through_outside_a_pause_made_or_held_step_2_are_not_in_scope`<br>`66::test_ac5_a_plan_confirmed_outside_a_pause_is_remade_first_and_then_draws_on_the_kept_amounts` |
| a picture rest that cannot cover a hold (the slice has no test of its own for it; the two TASK-051 tests cover it) | `51_money::test_ac4_not_from_free_room_smaller_than_a_hold`<br>`51_money::test_ac4_a_raised_rate_takes_the_excess_from_the_rest_then_one_rule` |

No item is unmapped. `pytest --collect-only -q` on the 46 listed names (by
file and test name) collects 76 tests, the parametrized ones counted each:

```
tests/test_planner_task051_money.py: 2
tests/test_planner_task062.py: 3
tests/test_planner_task063.py: 11
tests/test_planner_task064.py: 8
tests/test_planner_task065.py: 27
tests/test_planner_task066.py: 23
tests/test_planner_task068.py: 2
```

The same run listed by test id shows each of the 46 names at least once, none
missing.

## Slice-wide diff (AC4)

`git diff c95909a` at the task head (`af81b83` plus this task's new files):

- `apps/planner/`: 25 files (the module's code, five new migrations 0022 to
  0026, `wording.json`). `templates/planner/`: `page.html`, `plan.html`,
  `step2.html`. `tests/` and `docs/evidence/`.
- No change under `config/`, `apps/core/`, `apps/ops/`, `apps/web/`,
  `templates/web/`, `apps/ledger/`, `apps/numreader/`, `deploy/`,
  `docs/runbooks/`, `.github/`, or to `Dockerfile`, `requirements.txt`,
  `pyproject.toml`.
- Byte-identical: `apps/planner/logs.py`, `check.py`, `lists/`,
  `money_count.py`, `picture_request.py`, `picture_client.py`,
  `picture_provider.py`, `picture_standin.py`, `picture_status.py`,
  `picture_record.json`, every `made_up_*` table directory,
  `_front_link.html`, `_marker.html`, `_tab.html`.
- `apps/planner/client.py` is not byte-identical: it differs from `c95909a`
  only by TASK-061's K2-allowed refusal-form lines. `build_request`,
  `allowed_names` and both instruction texts are unchanged.
- Wording: `wording.json` has 8 added entries, none changed or removed; the two
  other wording files are unchanged.
- Migrations: new tables, added columns and added choices only; nothing
  dropped, renamed or narrowed, no rows deleted.
- Existing evidence files: none changed (TASK-061 to TASK-067 files are new
  against the base).

After the run, every table of both databases, the web and worker logs and the
alert records (107 places) were searched for 6 made-up markers typed as a
farmer's answers (five refused answers and one field the form does not have)
and the 48 made-up addresses of the run, and their digests: 0 matches.

## Changed test lines since `c95909a`

Test files that exist at `c95909a`: only TASK-061's K2 lines are changed or
removed. Receipt: user-turn:2026-12-30/Allow them (Recommended). Detail in
`docs/evidence/TASK-061-evidence.md`.

| File | Lines |
| --- | --- |
| `tests/test_planner_task056.py` | 126, 129 |
| `tests/test_planner_task057.py` | 508, 509, two added lines |
| `tests/test_planner_task059.py` | 434, `__enter__`, `__exit__`, environment lines, added helpers |
| `tests/planner_closed_copy_settings.py` | two added lines |

Later K3 lines, in test files new in this slice:

| Task | File and lines | Receipt |
| --- | --- | --- |
| TASK-063 | `test_planner_task062.py` 223, 299, 394 (at its base) and the helper | user-turn:2026-12-31/Allow them (Recommended) |
| TASK-066 | `test_planner_task064.py` and `test_planner_task065.py`, the lines listed in `docs/evidence/TASK-066-evidence.md` | user-turn:2027-01-01/Allow them (Recommended) |

This task changes no existing test line (`git diff af81b83 -- tests/` shows
three new files).

## Named limits, not fixed

- T-095 review pass 2 finding 1: a kill between settle and the reply drop can
  leave `held_reply` on a never-held row.
- T-095 review pass 2 finding 4: the picture pot's dated release writes no
  event.
- The PR 78 point: a request admitted before a harm report may still be running
  when a resume ends, and is not held.
- PR 80 point 1: a late picture whose row still exists but no longer belongs to
  its attempt is counted "plan deleted" (`apps/planner/picture_loop.py`).

The second PR 80 point (the test helper `reconciled`) and the other limits in
`docs/evidence/TASK-067-evidence.md` stay where they are.

## Full suite

The building team's local run at the task head (PostgreSQL 16, `--create-db`):
6960 passed, 6 skipped, 0 failed, 0 errors (2776 s; counts from the JUnit
file). 6966 tests collected: main's 6964 and 2 new. Main skipped 7 and the
local run 6, as in TASK-065 to TASK-067 (the 360 px browser check runs here).
The 6 local skips are the opt-in timed and server runs and one test that needs
`logrotate`. No test was re-run under the flake rules. This is not CI's run at
the task head.

That run was before the fixes of review pass 1, which changed this task's test
file (money rows compared column by column) and this evidence file. After them
only `tests/test_planner_task068.py` was run again: 2 passed, 0 failed, 0
errors, 0 skipped.
