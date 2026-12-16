# TASK-039 evidence: komy's planner page shows the Claude month, and the monthly summary

Task T-058 (I-002 SLICE-011, FR-008, BR-006, VER-220). All data is made up (CON-004): a cap of KES 100, most-costs of
KES 4 (step 1) and KES 6 (step 2), a rate of KES 100 for one US dollar, a made-up cost of KES 3 for step 1. No network,
no key. The page and summary are komy's, not farmer lines, so no wording entry is added.

## What komy reads on their page (new lines, plain text, no table, no link)

| Line (made-up numbers) | Where it comes from |
| --- | --- |
| Claude cost recorded this month: KES 6. | `ClaudeMonth.recorded_kes` of the East Africa Time month |
| Open holds and set-asides at the rate now: KES 12. | every open entry above 0, in dollars, times the rate now |
| Held for requests in progress: 0, KES 0. | open holds |
| Not yet confirmed (released at their release time): 2, KES 12. then one line per set-aside: "KES 6, releases 2027-06-08 10:00" | open set-asides with a release time |
| Kept (a Confirm was let through): 1, KES 3. | open set-asides with no release time |
| Next release: 2027-06-08 10:30. (or "nothing waiting") | the earliest release time among the not-yet-confirmed ones; a due one not yet released shows its past time |
| Late confirmations this month: 1 passed, 0 turned away. | `ClaudeDay` (new), from the 1st of the East Africa Time month |
| Days in the last 7 on which a check found new plans paused: 3 (0 by set-asides, 3 by recorded cost). | `ClaudeDay` (new). A check is the form view, a submit or the locked step, so a day counts even when no plan was refused (question 3) |
| Warning: new plans were paused on 3 of the last 7 days. A script may be filling the pot. | shown at 3 or more days, not at 2 |
| Warning: at the rate now, the recorded cost plus the open amounts are over the cap, so no new plan starts until releases or the next month make room. | recorded plus open at the rate now above the cap |
| Set-aside releases in the last 7 days: 1 by the locked step, 1 by the hourly job, 0 by a delete, 0 once step 2 was shown, 1 kept. Latest release came 3600 seconds after its time. (or "No release came after its time.") | `ClaudeEvent`, the same 7 days. The lateness is that of the latest release by time, not the largest delay |
| With no rate set: "Open holds and set-asides cannot be shown in KES until a rate is set." | |
| Exchange rate now / Earlier rates (as built) | `ClaudeRate` |

Amounts are shown exactly as the ledger holds them (up to 6 decimals, trailing zeros dropped). The 7 days (pause days and release figures) are today
and the 6 East Africa Time days before it; the late-confirmation figures cover the current month (komy's lead, review finding 4). A long list of not-yet-confirmed set-asides is one line each (a cap of KES
25,000 holds a few thousand at most). The page lists and opens no plan, and shows no reference, token, input or address.

## The monthly summary

On the first East Africa Time day, the first hourly run sends one alert (kind `planner_month`) through the existing
alert function, from the group of steps that need no planner read, for the month just ended. Made-up text:

`Planner 2027-06: Check the Claude bill against your rate of 100. Claude cost recorded KES 41.5. Asked for 12,
withheld 1, not made 2, turned away 3, refused 4, table errors 2, step 2 plans 6.`

One a month (the de-duplication key carries the month, window 40 days); a missed 1st is not caught up on later days.
It holds counts, cost and the rate only. It is under 270 characters, so the SMS (which adds a 31-character prefix) is
not cut inside the reminder. The sweep still returns exactly `{"deleted", "cleared"}` and its run row is unchanged.

## The new platform table (RISK-211), migration 0015

`planner_claudeday` (platform database only; migration 0015 is additive, 0001 to 0014 are byte-identical):

| Column | Type |
| --- | --- |
| day | date (key, East Africa Time day) |
| paused_by_set_asides | boolean |
| paused_by_cost | boolean |
| late_passed | integer |
| late_turned_away | integer |

A day, two yes/no flags and two numbers: no token, plan id, answer, input, reference or address. Not in the planner
database.

Rules built (komy's answers 2 and 3): a day counts as paused when a check (the fast check on the form or submit, or the
locked step) returns the pause verdict at least once that day; the cause is "by recorded cost" when recorded cost plus
the new start's two most-costs would not fit even with nothing open, otherwise "by set-asides". A late confirmation
"passed" when the press wrote a new kept set-aside; "turned away" when the verdict was late. The row is written only on
those paths, after the locked step has ended, and a failure to write it never changes the farmer's answer.

## Not on the ordinary paths (kept TASK-023 walk)

A submit, an open or a Confirm that passes in the ordinary way never reads or writes `planner_claudeday`
(`test_ac2_an_ordinary_start_and_an_ordinary_confirm_write_no_day_row`). Only the pause path and the late-check path
write it, and the kept upgrade walk reaches neither. The planner database is untouched (`test_ac5_the_new_platform_table...`).

## Routed items

- `undo_confirm` writes no release fact (answer 5): a give-back after a failed plan-row write is not a 7-day release and
  is not counted in the release figures. No code change.
- A kept set-aside left at 0 (answer 4, as corrected by the lead on 2026-12-16): it reserves nothing, so the page
  neither counts nor shows it
  (`test_ac1_a_kept_set_aside_resting_at_zero_adds_nothing_and_is_not_counted`). Expected and harmless for the cap.
- `ClaudeTidyRun` (answer 7): exists, is never pruned, and is not shown on the page.
- Kept tests and the 1st (answer 6): no kept test counts alerts or outbox rows across a sweep run on the 1st; the
  alert counts in the kept tests filter by their own kind. See the full run figures in the task record.

## Pass 2 notes (review findings)

- Finding 1: the summary now runs after `release_due` and `record_stopped_holds`, in its own try/except that logs and
  does not raise (`test_ac4_a_failing_summary_never_stops_the_release_of_a_due_set_aside_that_hour`).
- Finding 2: TASK-037's 7-day fixture is the body of one kept test (`test_ac2_the_7_day_fixture_amounts_at_every_step`),
  not an importable fixture; a kept file may not change. Its moves are replayed unchanged in
  `test_ac1_the_7_day_fixture_of_task037_replayed_move_for_move_with_the_page_at_chosen_moments`, with the page read
  at six chosen moments. The tester confirms against VER-008.
- Finding 8: a failed pause-day or late write is logged (`log.exception`); no new alert kind.
- Finding 10 (for the tester): the pause cause is read just after the locked step has ended, so the label may rest on
  values a hair off the ones the decision used; the day count is unaffected.
- Finding 11 (for the tester): the suite figures, the S1 check on alert and outbox rows across a sweep on the 1st, that
  the platform alias is "default", that `clock.EAT` is a zoneinfo zone, and that `bo.page` keeps the line breaks of
  `text=` items (shown by the captured page strings in the tests).

## Tests per criterion (`tests/test_planner_task039.py`)

| AC | Tests |
| --- | --- |
| AC1 | `test_ac1_the_page_equals_the_ledger_at_each_chosen_moment_of_the_7_day_fixture`, `..._late_confirmations_passed_and_turned_away_are_counted_by_their_day`, `..._no_rate_set_...`, `..._a_kept_set_aside_resting_at_zero_...` |
| AC2 | `test_ac2_two_paused_days_show_no_warning_and_three_show_one`, `..._by_set_asides_is_told_from_one_by_recorded_cost_...`, `..._older_than_the_last_7_days_...`, `..._a_failure_to_record_the_pause_day_...`, `..._an_ordinary_start_and_an_ordinary_confirm_write_no_day_row` |
| AC3 | `test_ac3_a_rate_raise_that_leaves_open_amounts_over_the_cap_warns_and_lowering_it_clears_it`, `..._exactly_at_the_cap_is_not_over_it` |
| AC4 | `test_ac4_one_summary_on_the_1st_...`, `..._a_missed_1st_is_not_caught_up_...`, `..._holds_no_input_text_token_reference_or_address`, `..._with_the_switch_off_the_job_still_sends_the_summary` |
| AC5 | `test_ac5_the_money_lines_list_and_open_no_plan_...`, `..._keeps_komys_role_and_second_factor`, `..._with_the_planner_switch_off_...`, `..._the_new_platform_table_holds_...`, `..._the_release_figures_count_what_the_ledger_holds`, `..._the_rate_form_and_the_two_count_tables_stay_on_the_page` |
| AC6 | the full suite and the byte-identical check of every Base-sha test (see the task record) |

## Test run (tester)

Tester pass 1 at head `90321fe094849628e2130f5aca473422b71f797a`; `git status --porcelain` clean. The page wording lines are listed above; komy reads them before the merge.

- Task tests (foreground): `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_task039.py /home/user/nakuru-poultry-platform/tests/test_planner_task038.py /home/user/nakuru-poultry-platform/tests/test_planner_task037.py /home/user/nakuru-poultry-platform/tests/test_planner_task036.py /home/user/nakuru-poultry-platform/tests/test_planner_task023.py /home/user/nakuru-poultry-platform/tests/test_planner_job.py /home/user/nakuru-poultry-platform/tests/test_planner_migration_check.py /home/user/nakuru-poultry-platform/tests/test_build_checks.py -v -rA --create-db -o addopts=""` -> **201 passed, 1 skipped, 0 failed, 0 errors** in 29.73s. The skip is the pre-existing opt-in `tests/test_planner_task023.py:346` (set `NAKURU_PLANNER_TIMED_RUNS=1`).
- Tests authored by: implementer this task (`tests/test_planner_task039.py`, 24 tests; `docs/evidence/TASK-039-evidence.md`); all other selected tests are pre-existing and byte-identical.
- CI head: run `49690825222` (job `153063798048`, head `90321fe`) conclusion **success**; pytest step logged `3861 passed, 7 skipped in 2286.76s (0:38:06)`. Base CI skips 7; head skips 7: no new skip. The full local suite is the lead's run.
- Diff `f1d5e32..HEAD`: 8 files, all in scope (`apps/planner/backoffice.py`, `claude_money.py`, `jobs.py`, `models.py`, `routers.py`, new `migrations/0015_claude_day.py`, new `docs/evidence/TASK-039-evidence.md`, new `tests/test_planner_task039.py`). Every existing test file and `tests/conftest.py` byte-identical; migrations 0001-0014 byte-identical; 0015 additive (`CreateModel ClaudeDay` only: day, two booleans, two positive integers). No diff in `config/`, `apps/core/`, `apps/numreader/`, `templates/`, `deploy/`, runbooks, `wording.json` or `views.py`. No key, token, password or address literal in added lines (made-up test data only).

Reviewer routings:

- (a) AC1 replay against VER-008 (`T-056.md:73`) and kept `test_ac2_the_7_day_fixture_amounts_at_every_step`: **matches**. `test_ac1_the_7_day_fixture_of_task037_replayed_move_for_move_with_the_page_at_chosen_moments` replays the same moves: state(70, JUN); 2 June 10:00 P/Q/R -> recorded 79, open 18, page 3 unconfirmed KES 18, next release 2027-06-09 10:00; 2 June 11:00 pause check 107 (1 by set-asides); P confirms 4 June; Q opens 5 June; R confirms 7 June -> page recorded 89, open 6, kept 0; Q opens 8 June; 9 June 11:00 sweep -> 0 open, nothing waiting, 1 by hourly job, 2 shown/2 kept, latest late 3600 s; T starts 10 June; Q late 11 June fails 104 (0 passed, 1 turned away); T confirms 12 June; Q late 13 June fails 103 (0 passed, 2 turned away, recorded 97); Q confirms 2 July 10:00 passes check 6 (recorded JUL 5, 1 passed, 0 turned away). Intermediate day-4 (84/12) and day-10 (92/6) amounts are asserted in the kept test; the replay's page values equal the ledger at six moments. PASS.
- (b) No kept test counts alert or outbox rows across a sweep on the 1st: **confirmed**. `test_planner_task038.py:398` sweeps at 2027-02-01 00:30 and asserts ClaudeMonth/ClaudeCost only (fixture wipes Alert rows, counts no mail/outbox); `test_planner_task027.py:594-601` sweeps at 2026-12-01 09:06 and asserts return/state/limits only; `test_planner_task036.py:338-364` runs on 1 February and filters alerts by kind `planner_rate_missing`; `test_planner_job.py:253` filters kind `job_heartbeat_missed`; no test outside the planner calls `jobs.sweep`; the new `test_planner_task039.py` is the task's own test, not kept. All selected kept tests passed. PASS.
- (c) Platform database alias is `default`: **confirmed**. `config/settings/base.py:95-121` returns aliases `default` (platform), `audit` (same platform DB test name) and `planner`; `note_pause`/`note_late` use `transaction.atomic(using="default")`, and the router keeps `claudeday` on the platform database (the new-table test checks the planner DB has no `planner_claude*` table). PASS.
- (d) `clock.EAT` is a zoneinfo zone: **confirmed**. `apps/core/clock.py:8,12` imports `ZoneInfo` and sets `EAT = ZoneInfo("Africa/Nairobi")`; `clock.eat(year, month, day, hour=0, minute=0, second=0)` at line 40 accepts three arguments (used by `_window_start`), and all page tests render and pass. PASS.
- (e) Page renders text items with their line breaks: **confirmed**. `apps/web/backoffice.py:32-34` passes `text=` to `render("web/komy_page.html", ...)`; `templates/web/komy_page.html:4` prints `{{ t }}` inside `<p class="role" style="white-space:pre-wrap;...">`, preserving and displaying embedded newlines; tests strip tags while keeping line breaks and find the multi-line sections. PASS.
- (f) Worker can import `apps.planner.backoffice`: **confirmed**. `monthly_summary` imports it late (`apps/planner/claude_money.py:797`); the AC4 tests call `jobs.sweep()` -> `_monthly_summary` -> `monthly_summary` -> import `apps.planner.backoffice` and pass (including the failing-summary test). The import chain (`apps.planner.backoffice` -> `apps.web.backoffice`/`decorators`) needs no request and only ordinary Django imports; the deployed worker runs `python manage.py worker` (`deploy/server/compose.yaml:58-62`) which calls `jobs.run_due` -> `apps.planner.jobs.sweep`. PASS.
- (g) After a month change the previous month's late confirmations show 0: **intended by the lead's ruling**, confirmed by `test_ac1_late_confirmations_cover_the_current_month_from_the_1st` (1 passed, 0 turned away on 28 June; 0 passed, 0 turned away on 1 July). PASS.

Acceptance-criteria coverage:

| AC | Covering test or evidence | Result |
| --- | --- | --- |
| AC1 | `test_planner_task039.py`: `test_ac1_the_page_equals_the_ledger_at_each_chosen_moment_of_the_7_day_fixture`, replay test, month-window test, no-rate test, zero-set-aside test; kept `test_planner_task037.py::test_ac2_the_7_day_fixture_amounts_at_every_step`; routing (a) | PASS |
| AC2 | `test_ac2_two_paused_days_show_no_warning_and_three_show_one`, cause split/both, older-than-7-days, failed-write logged and answer unchanged, ordinary-path no day row | PASS |
| AC3 | `test_ac3_a_rate_raise_that_leaves_open_amounts_over_the_cap_warns_and_lowering_it_clears_it`, `test_ac3_exactly_at_the_cap_is_not_over_it` | PASS |
| AC4 | `test_ac4_one_summary_on_the_1st_...`, missed-1st, no input/text/token/reference/address, switch-off, failing-summary-does-not-stop-release; sweep return/release kept tests | PASS |
| AC5 | `test_ac5_the_money_lines_...`, role/second factor, switch-off page and job, `ClaudeDay` columns/platform-only, release figures, rate form and count tables; kept page-parser tests `test_planner_counts.py` and `test_planner_task027.py` are byte-identical and pass in the CI head full suite | PASS |
| AC6 | Diff inspection (in-scope files, kept tests byte-identical, 0001-0014 unchanged, 0015 additive, no prohibited paths or secrets); task tests 201/1; CI head `49690825222` success 3861 passed, 7 skipped (= base 7); lead's full local suite is the lead's run | PASS |

**ACs with no covering test:** none. **Failures:** none. **Test-fix loops needed:** none.
