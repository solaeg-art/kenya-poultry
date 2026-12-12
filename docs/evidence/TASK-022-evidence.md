# TASK-022 evidence (SLICE-009): a table gap or cases out of order never show a half plan, komy's page counts only, links unchanged

Made-up data only (CON-004). Both stand-ins on, no AI key, no outbound call (VER-205).
Base: 3857207. Branch: t-041-task022. Written by the implementer (Claude senior-dev);
the lead, reviewer and tester record outcomes.

## What changed, in plain terms

1. `apps/planner/tableerror.py` (new): one table-error count a day (new table
   `TableErrorCount`, platform database, a day and a number, nothing about any farmer;
   additive migration `0008_table_error_count.py`; the router lists it as a platform model)
   and one alert to komy through the existing `apps/core/alerts.py` function (used, not
   edited). The alert holds a fixed sentence and today's count only, never anything the
   farmer typed. The four outcome kinds and their counts are untouched.
2. Table gap (`views.py`): the existing neutral "not planned" answer now also counts once and
   alerts once. Still no plan row, no AI request, no invalid-input count.
   The count write is protected like the alert: a failing count or alert is logged (a fixed
   line, nothing typed) and the farmer's answer is the same (finding 3; tested for both
   branches).
3. Cases out of order (`step1.py`, `views.py`): the money count already shows the no-figure
   line (no dip sentence, no setup-loss line) and keeps each first-year line when its cases
   fall out of order. `step1.build` now records that the case-order test failed
   (`case_order_failed = not mp.in_order`), and the view counts and alerts once, when the
   form token is claimed, so a repeat tap adds nothing (read with `outputs.get`, so an
   outputs dict without the key counts as no failure).

   How the shipped failure surfaces (review finding 1): `MoneyPlan.case_order_ok()` in
   `money_count.py` RETURNS a bool; it never raises. At run time `MoneyPlan._lines` stores it
   as `self.in_order`. Only the build-time `money_fit.assert_case_order` raises
   `CaseOrderError`, and nothing at run time calls it. So an order failure cannot reach the
   gap branch's `except`; the plan is made and shown. The test seam returns False the same
   way. The shipped meanings (finding 2):

   - `case_order_ok`: `g <= t <= b` over the good, typical and bad paybacks, a payback of
     `None` counting as later than any month (`float("inf")`), so a plan with no payback in
     any case is IN order (no count, no alert); the same rule as `money_fit.in_order`
     (ADR-017 (10)).
   - `in_order` is always computed (`_lines`, before the payback line is chosen), whatever
     the payback figure is.
   - `figures["payback"].no_figure` is True only when a value the payback needs is missing
     (`_figure`: `missing = bool(ids & self.missing)`); it is not set by the order failure.
   - `_lines`: `if pay_fig.no_figure` gives the no-figure line, `elif not self.in_order`
     gives `payback_none()` (also the no-figure line, no dip sentence, no setup-loss line).

   So the trigger is exactly "the case-order test failed" (`not in_order`), independent of
   the payback figure; tests cover an order failure whose payback is already a no-figure
   (one count, one alert) and a legitimate no-payback plan (none).
4. komy's page (`backoffice.py`): shows requested, withheld, not made, turned away, invalid
   inputs and table errors by day and month. The two counts of the retired limits list
   check (and its status line, lead decision F7: counts only, ADR-018) are no longer shown; their models and the sweep stay for
   TASK-023. The sign-in, second factor and komy check are the existing `komy_required`
   guard (Open question 2: reachable inside `apps/planner`, nothing outside needed).
5. Tests: `tests/test_planner_table_errors.py` (new, 14 tests); `tests/test_planner_counts.py`
   changed (allowed).

## Test-only seams (unreachable outside the test runner)

No code seam exists in the shipped code. The gap is a real gap: the test copies the shipped
fit tables to a temporary folder, removes the layers' "birds_per_m2" row and points the
loader at the copy with pytest's monkeypatch. The out-of-order plan is made by monkeypatching
`MoneyPlan.case_order_ok`. No setting, address, header or form field switches either on;
`test_the_seams_are_not_reachable_from_any_request` posts such fields and headers and gets a
normal plan and no count.

## AC1 and AC2 runs (sample pages, plain text, from the new tests' own runs)

Table gap, English (no plan row, no AI request, table-error count 1, alert 1):

> Farm planner / Back to the form / Farm planner / The planner could not prepare a plan for these answers just now. Please try again later.

Table gap, Swahili:

> Mpangaji wa shamba / Rudi kwenye fomu / Mpangaji wa shamba / Mpangaji hakuweza kuandaa mpango kwa majibu haya kwa sasa. Tafadhali jaribu tena baadaye.

Cases out of order, English, step 1 (excerpt, the rest of the page is the normal step 1):

> ... First-year figure after the setup cost (KES) Bad case: -KES 42,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below. Typical case: KES 55,700 Good case: KES 117,200 ... When your setup money comes back **No reliable published figure was found.** Buying new birds later ...

Cases out of order, Swahili, step 1 (excerpt):

> ... Pesa yako ya kuanzisha inarudi lini **Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.** Kununua ndege wapya baadaye ...

(The English lines left on the Swahili page are the money count's own, carry-over (b); not this task's.)

Alerts sent in that run (counts only, nothing typed by the farmer):

- Planner table error: a value a plan needs is missing from a table; the plan was not made. Table errors today: N.
- Planner table error: the three cases fell out of order; the plan was shown with the no-figure line. Table errors today: N.

## AC3: komy's counts page (made-up run: 2 out-of-order plans and 2 gaps on one day)

Headings: Month / Day, Asked for, Withheld, Not made, Turned away (four already running),
Refused as not fitting, Table errors.

| Each month (East Africa Time) | Asked for | Withheld | Not made | Turned away | Refused as not fitting | Table errors |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12 | 2 | 0 | 0 | 0 | 0 | 4 |

The day table gives the same row for 2026-12-30. No plan, id, token, link or address is on
the page (the tests check it). Other roles, no session and a session before the second factor
are refused (`test_ac3_other_roles_and_a_session_without_the_second_factor_are_refused`; the
kept test in `test_planner_counts.py` checks the same). Plans made from sessions of each role
hold no identity (kept `test_plans_made_from_signed_in_sessions_of_each_role_hold_no_identity`,
still passing).

## AC4 and AC5: the kept link tests, run unchanged

`tests/test_planner_link.py` is byte-identical to Base-sha (`git diff` empty) and passes on
the new-shape plans: "Open my plan" moves the last visit, the help opening and link-preview
fetches do not, a deleted plan gives the expired page, and the 100,000 made-up links find no
plan. Link making is not touched by this task (`plans.py`, token creation in `views.py`
`form_page`: `secrets.token_hex(32)`, only the SHA-256 hash stored): for the architect's
inspection, `git diff 3857207 -- apps/planner/plans.py` is empty and the only `views.py`
changes are the two `tableerror.record` calls and an import.

## AC6: tests and diff

Full suite (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db`):
1932 passed, 4 skipped, 0 failed (implementer's run, informational).

Changed or added test files:

| File | Change | Reason |
| --- | --- | --- |
| `tests/test_planner_counts.py` | allowed change: the seven number columns become six (the two retired limits-check counts removed, `table_errors` added); expected rows adjusted | packet allows it: komy's page without the retired counters and with the new ones |
| `tests/test_planner_table_errors.py` | new, 14 tests | AC1 (both languages, repeat), AC2 (both languages, repeat tap, good plan has none, seams unreachable), AC3 (counts page, refusals) |

No other test file or helper changed (`tests/planner_plan_fixtures.py` untouched). Kept files
(`test_planner_link.py` and the others named in the spec) are byte-identical to Base-sha.
The three shared partials, existing migrations, `apps/core/`, `config/`, `templates/`,
`deploy/` are unchanged.

## AC7: wording-list diff and the reading table for komy

`apps/planner/wording.json` and `wording.py` are unchanged: the neutral "not planned" message
(`message_not_planned`) and the no-figure line (`no_figure`) already exist in both languages
and are reused as they are. No new or changed Swahili line, so there is nothing to read in
Swahili.

New English-only drafts, for komy's one end-of-step reading (not farmer-facing; komy's own
page and alerts are English, as before). No requirements wording exists for them; they are
the implementer's delegated choices (alert text, counts-page label).

| Where | English | Swahili | Requirements wording |
| --- | --- | --- | --- |
| komy's page, column heading | Table errors | none (komy's page is English) | none (delegated) |
| alert to komy, gap | Planner table error: a value a plan needs is missing from a table; the plan was not made. Table errors today: N. | none (alert to komy) | none (delegated) |
| alert to komy, order | Planner table error: the three cases fell out of order; the plan was shown with the no-figure line. Table errors today: N. | none (alert to komy) | none (delegated) |

## Carry-over (a): retired wording keys left in place

`layers_only` and `field_budget_band` stay in `apps/planner/wording.json` (lines 15 and 43);
this task did not make them reachable or unreachable; TASK-023 removes them.

## Not done here (out of scope)

Pots on komy's page (SLICE-011); alerts (a) to (c) (SLICE-013); deleting the retired limits
models and their sweep (TASK-023); the money count's second-count timing (carry-over (c)).

## Test run (tester)

- Date: 2026-12-12. Head tested: e23de1d58823c8b6c7568ef40127cf8e83a1f955 (branch t-041-task022); base 3857207.
- Full suite: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db` — **1932 passed, 0 failed, 4 skipped, 0 errors** (1936 collected). Skips are the pre-existing opt-in runs: test_planner_concurrency.py:350 and :394, test_planner_logs.py:409, test_planner_threads.py:199.
- Task tests by name (`-k "planner_table_errors or planner_counts or planner_link"`): 41 passed, 1895 deselected, 0 failed — 14 new table-error tests, 5 counts-page tests, 22 kept link tests unchanged.
- CI: head run **48970892762** (headSha e23de1d) success — 1931 passed, 5 skipped; base run **48966988564** (headSha 3857207) success — 1917 passed, 5 skipped. Skips equal (5 = 5); the extra CI skip over the local 4 is the pre-existing non-root logrotate skip at tests/test_log_limits_deploy.py:389–390.
- Diff: 10 paths (7 apps/planner, 2 tests, 1 evidence), all in the spec's Files in scope, no deletions. Kept/frozen files byte-identical to base: test_planner_link.py and the other kept planner tests, tests/planner_plan_fixtures.py, templates/planner/_front_link.html/_marker.html/_tab.html, every existing migration, fit_engine.py, fit_tables.py, money_*.py, wording.json, wording.py, templates/web, static. Only tests/test_planner_counts.py changed (allowed) plus the new test file.
- Reviewer routings: (a) money_lines DIP_TAIL/SETUP_LOSS/SETUP_LOSS_STRONG exist and the absence checks are guarded live by the synthetic dipping summary (passes); (b) the `monkeypatch.undo()` test was run twice in one process (28/28 passed) and does not affect later tests; (c) migration 0008 is one additive CreateModel (day, count) routed to the platform database; (d) wording files unchanged, wording diff empty.

| AC | Covering test | Result |
| --- | --- | --- |
| AC1 | tests/test_planner_table_errors.py::test_ac1_a_table_gap_gives_the_neutral_message_one_count_one_alert_no_plan_no_request[en]/[sw], ::test_ac1_each_gap_is_its_own_count_and_alert | pass |
| AC2 | ::test_ac2_cases_out_of_order_show_step_1_with_the_no_figure_line[en]/[sw], ::test_ac2_a_repeated_submit_of_the_same_token_adds_no_second_count, ::test_ac2_an_order_failure_whose_payback_is_already_a_no_figure_is_still_one_count_one_alert, ::test_a_plan_with_no_payback_in_any_case_is_in_order_so_no_count_and_no_alert, ::test_a_failing_counter_or_alert_never_changes_the_farmers_answer[count]/[alert], ::test_a_good_plan_has_no_table_error_and_no_alert, ::test_the_seams_are_not_reachable_from_any_request | pass |
| AC3 | ::test_ac3_komys_page_shows_the_table_error_counts_by_day_and_month_and_nothing_more, ::test_ac3_other_roles_and_a_session_without_the_second_factor_are_refused, plus the kept tests/test_planner_counts.py page/identity/refusal tests | pass |
| AC4 | tests/test_planner_link.py kept tests (22/22), incl. last-visit, help/preview no-move, deleted-plan expired page | pass |
| AC5 | test_planner_link.py::test_100000_random_links_find_no_plan_and_get_the_expired_page, ::test_the_token_has_256_random_bits_and_only_its_hash_is_stored; token code unchanged in the diff (architect inspection still komy's) | pass (automated half) |
| AC6 | Full local suite 1932/0/4/0 at e23de1d; CI head 1931 passed/5 skipped vs base 1917/5; kept files byte-identical; changed paths all in scope | pass |
| AC7 | Wording diff empty (not tester-owned) | n/a |

Failures: none.
