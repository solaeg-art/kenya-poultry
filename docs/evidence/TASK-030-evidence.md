# TASK-030 evidence (T-051, I-002 SLICE-010): the plan page says what we keep, the farmer can delete his plan now, and links behave on step 2 plans as before

Made-up data only. Written by senior-dev, pass 1. These are the implementer's own checks, not independent test evidence. Base: main at 88ae0a9 (content of t-050-drawing head 6ded5ff).

## Comparison: already at base or built

| Need | Verdict | Where |
| --- | --- | --- |
| The 31-day line, the Anthropic sentences of the recorded arrangement, the privacy contact | Already at base (reused through `notice_no_copy`, `wording.ANTHROPIC_SENTENCE_KEY` with `plans.arrangement_value()`, `notice_privacy_contact`; not copied) | `wording.json`, `plans.py` |
| "What we keep" section on step 1 and step 2 pages and on the help view | Built | `views._keep_context`, a `<section class="keep">` after the notes (and, on step 1, after the Confirm form) in `plan.html` and `step2.html` |
| The due date = the last visit as stored after the visit moved, plus 30 days | Built (the page reads the row again after "Open my plan" and after Confirm on a step 2 plan; East Africa calendar day) | `views._shown`, `views.confirm_plan`, `views._keep_context` |
| "Open for help" shows the same and writes nothing | Already at base as behaviour; kept true (help page equals open page without the help note, tested) | `views.help_plan` |
| "Delete my plan now" button, confirmation page, delete at once, expired page | Built: two fixed POST addresses `/planner/<lang>/delete/` (ask) and `/planner/<lang>/delete/confirm/` (delete), one new template `delete.html`, one plan function `plans.delete_now` | `urls.py`, `views.py`, `plans.py`, `templates/planner/delete.html` |
| A running Confirm for a deleted plan keeps and shows nothing | Already at base (`plans.finish_step2` is a conditional update; busy page); the proof through the new address is built | `tests/test_planner_task030.py` |
| The step 2 monthly count survives the delete | Already at base (separate table); proof built | `tests/test_planner_task030.py` |
| The hourly sweep removes step 2 plans 30 days after the last visit | Already at base (`jobs.sweep` -> `plans.delete_expired`); moved-clock proof built | `tests/test_planner_task030.py` |
| Step 2 visits: open and Confirm move the last visit; help, link preview, openings after deletion, restore do not | Already at base as behaviour; proof on step 2 plans built | `tests/test_planner_task030.py` |
| VER-201 for Confirm and the new addresses | Built (proofs); the new views answer the busy page (200) on an error | `views._failed`, `tests/test_planner_task030.py` |
| VER-026 whole-page county-note check over the finished step 2 page | Built | `tests/test_planner_task030.py` |
| Private link wraps at 360 px | Built: one CSS rule `a.private{overflow-wrap:anywhere}` in each template's own style block, text and address unchanged | `plan.html`, `step2.html` |
| Timing test | Built (test only) | `tests/test_planner_task027.py` |

No new column, table, setting, job, migration or dependency. `jobs.sweep()` still returns exactly `{"deleted", "cleared"}`.

## Decisions made while building (for the lead)

1. Open question 2 (an error inside a new view): the view catches it, logs it on Django's request logger with the request in `extra`, so the planner's existing filter (`logs.py`, not changed) keeps only the error class and the file, line and function of each step, and answers the busy page with HTTP 200. The admin email (made-up address, in-memory outbox) holds "details withheld", the class name and no token. The page never says the plan is deleted or expired on a failure. Tested for both views and a failing plan lookup.
2. Open question 3: delete works on preliminary, confirming and step 2 rows; a "writing" row is left alone and answers busy; a missing row answers the expired page. `plans.delete_now` is one conditional delete of one row (by primary key and those states) inside `policy.system_scope`; it never revives a row and writes and counts nothing.
3. Open question 1: the confirmation page has "Yes, delete my plan now" (posts to the delete address) and "No, keep my plan" (posts the token to the existing "Open my plan" address, a person's open, so it moves the visit). The Anthropic sentence of the recorded arrangement stands on the confirmation page beside the buttons (ADR-009, "the sentence next to the button"). The delete button shows on the help view too (the kept equality test needs the same page).
4. `step2.html` had no print rule for a `screen` form (only step 1's page had one); I added `form.screen{height:0;overflow:hidden;visibility:hidden;margin:0}` to its print block so the printed step 2 page has no live delete button (constraint 11). Nothing else in print changed.
5. The "What we keep" lines (the keeping periods and the date) hold numbers that are not step 1's outputs; see the second forced change below.

## Changed tests (AC6), each named

Forced changes in packet-listed step 1 tests (allowed by "Planner tests at the base" item (iv), the rights section):

| Test | Change | Property it keeps | Covering test |
| --- | --- | --- | --- |
| `tests/test_planner_step1.py::test_step_1_has_the_explaining_sections_the_warnings_and_the_link_and_nothing_more` (~line 418) | one form and one button became two of each, with the Confirm form and the delete form each found once by its action address | step 1 has exactly the Confirm form and the delete form, each posting the token in its body; no script, image or drawing | `test_planner_task030.py::test_ac1_the_section_adds_no_token_to_any_address_and_loads_nothing`, `test_ac2_delete_my_plan_now_asks_first_and_changes_nothing` |
| `tests/test_planner_step1.py::test_every_number_on_step_1_is_an_output_a_step_number_or_the_farmers_own_answer` | the `<section class="keep">` block is taken out of the page before the numbers are scanned | every number in step 1's own layout is an output, a step number or his own answer | `test_planner_task030.py::test_ac1_what_we_keep_is_on_the_plan_page_with_every_line_and_the_date` and `test_ac1_the_due_date_is_the_last_visit_as_stored_after_the_visit_moved_plus_30_days` (the section's 30, 31 days and the date) |

Forced changes in this slice's own tests:

- `tests/test_planner_task027.py::test_ac2_a_withheld_or_failed_reply_shows_the_busy_message_keeps_nothing_and_a_later_press_may_succeed` (extra item (b)): after the failing press and `standin.reset()`, `del settings.PLANNER_BUDGET_SECONDS` puts the budget back to the normal one before the later press. The 0.5 s budget stays for the failing press (the "silent" case needs it). No other assertion changed.
- `tests/test_planner_house_view.py` browser test (the one existing skip; no new skip): the measure script gets one more kind of item (a whole plan page with its private link, measured at 360 px for sideways scroll and the link's right edge); `browser_check` takes the extra `links` list; a new helper `_plan_pages_with_link()` lays out a step 1 and a step 2 page per language with the views' own helpers, the real private link (64 characters, unbroken) and the "What we keep" section; `test_ac3_...` filters those four out of the svg list and asserts: no sideways scroll, the link ends inside 360 px, the link text is unchanged. Proof it is not vacuous: with the CSS rule removed the same test fails (`assert 917 <= 360`).

No other kept test changed. Every test file listed as kept is byte-identical (`git diff --stat` shows only the files above).

New test files: `tests/test_planner_task030.py` (62 test cases).

## Runs

- New file alone: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests/test_planner_task030.py -q --create-db -o addopts=""`: 62 passed.
- Timing test, its five cases: 5 passed. House-view browser test (`-k ac3`): 1 passed (not skipped; Node, Playwright and Chromium are here).
- Pass 1 full suite (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db -o addopts=""`, 30 min 56 s): 2727 passed, 5 skipped, 0 failed. The 5 skips are the opt-in long runs (`NAKURU_PLANNER_TIMED_RUNS`, `NAKURU_PLANNER_LOG_RUN`, `NAKURU_PLANNER_MIXED_RUN`); the house-view browser test ran here (not skipped), so no new skip was added.

## The 360 px link check (extra item (a))

Measured in Chromium at 360 px wide with the private link of 64 unbroken characters; with the rule absent the page was 917 px wide (sideways scroll); with `a.private{overflow-wrap:anywhere}`:

| Page | scroll width | link right edge |
| --- | --- | --- |
| step 1, English | 360 | 344 |
| step 1, Swahili | 360 | 344 |
| step 2, English | 360 | 344 |
| step 2, Swahili | 360 | 344 |

The link text and address are unchanged (the test compares the whole `<a class="private" ...>` element).

## Page weight

The section adds 1,031 bytes (English) and 1,141 bytes (Swahili) to a page. Step 1 test page: 9,100 bytes (en) / 9,388 (sw); step 2 test page of `three_types` with its drawing: 51,910 (en) / 53,564 (sw). The kept 100 KB test for step 1 passes.

## County-note check and the printed page (AC5)

Seven confirmed fixtures (`fr002_example`, `broilers_only`, `kienyeji_only`, `three_types`, `small_flock`, the land-short `land_too_small`, the large-flock `wide_house`), both languages, the page shown at Confirm, at "Open my plan" and at "Open for help": the approved county note is on the page, and with it removed the siting-distance list finds nothing anywhere in the page, "What we keep" included.

Printed: the print rules hide only `a.screen` and `form.screen` (the delete form); no rule hides the section's text. A local print-to-PDF check (Chromium, then `pdftotext`) of a step 1 and a step 2 page in each language: the county note, "What we keep" with its due-date line and the private link are all in the printed text; the "Delete my plan now" button text is not.

## Reading table (AC7)

Every new line, English beside Swahili, made up and unapproved, for komy's one SLICE-010 reading. Reused lines (not new): the 31-day line (`notice_no_copy`), the Anthropic sentences (`notice_anthropic_standard`, `notice_anthropic_zero`) and the privacy contact (`notice_privacy_contact`), shown unchanged.

| Key | English | Swahili |
| --- | --- | --- |
| keep.heading | What we keep | Tunachohifadhi |
| keep.answers | Your answers, with the budget you typed, and your plan and its drawing. | Majibu yako, pamoja na bajeti uliyoandika, na mpango wako na mchoro wake. |
| keep.due | Your plan is due for deletion on [date], 30 days after your last visit. | Mpango wako utafutwa tarehe [date], siku 30 baada ya ulipotembelea mara ya mwisho. |
| keep.delete_lead | You can delete your plan now. It is removed at once and cannot be brought back. | Unaweza kufuta mpango wako sasa. Unaondolewa mara moja na hauwezi kurudishwa. |
| keep.delete_button | Delete my plan now | Futa mpango wangu sasa |
| keep.confirm_heading | Delete your plan? | Futa mpango wako? |
| keep.confirm_text | Your answers and your plan will be removed at once. We keep no copy, so it cannot be brought back. | Majibu yako na mpango wako vitaondolewa mara moja. Hatuhifadhi nakala, kwa hiyo hauwezi kurudishwa. |
| keep.confirm_yes | Yes, delete my plan now | Ndiyo, futa mpango wangu sasa |
| keep.confirm_no | No, keep my plan | Hapana, uache mpango wangu |

Note on keep.due: [date] is replaced by a day, a month name and a year, for example 30 April 2026.

Note for the reading: the confirmation page also shows the Anthropic sentence beside the buttons, so the farmer sees that deletion does not reach Anthropic's copy (ADR-009). The privacy contact stays the existing unapproved placeholder.

## Unsettled for the lead

- "No, keep my plan" posts to "Open my plan", so a "No" counts as a visit and moves the last visit (as decided in question 1).

## Pass 2 (review pass 1 findings 1 to 3)

1. `views._shown` and `views.confirm_plan` now pass `plans.count_step2` the same plan object as at base (captured before the re-read); only the page uses the re-read row. The counted day is read from the clock inside `count_step2`, so it cannot change. Chosen: pass the base object, no extra test.
2. The reading table shows the shipped `keep.due` entry verbatim; the [date] note is on its own line.
3. The browser test now measures the link's box height against its line height (`linkHeight > 1.5 * lineHeight`), so the wrap itself is asserted.

Pass 2 runs: test_planner_task030.py, test_planner_task027.py (inside the full suite) and test_planner_house_view.py pass; full suite 2727 passed, 5 skipped, 0 failed (28 min 32 s).

## Test run (tester)

Independent tester run, 2026-12-14, pass 1. Head c8df7e3f640b918cc14db95805f1993dd100e9f2, working tree clean; base 88ae0a940c2457f085cc5d0c6bb9b6c249137c81.

- Full suite: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""` -> **2727 passed, 5 skipped, 0 failed, 0 errors** in 1567.45 s (26:07). The 5 skips are the pre-existing opt-in long runs (concurrency x2, logs, task023, threads); the house-view browser test ran here (not skipped), so no new skip.
- Task files with `-v -rA` (test_planner_task030, test_planner_task027, test_planner_step1, test_planner_link, test_planner_house_view) -> **320 passed, 0 failed, 0 skipped** in 483.62 s. The new file is 62 tests (`--collect-only`: 62 collected). The timing test's five cases passed, including the later press after `del settings.PLANNER_BUDGET_SECONDS`. The house-view browser test passed with the 360 px private-link measurement.
- Routed reviewer check: `test_planner_rules.py::test_every_wording_entry_formats_with_the_plan_slots` and `test_planner_form.py::test_wording_list_is_made_up_and_marked_unapproved` -> **2 passed**. `keep.due` uses the `[date]` bracket form (no brace slot); the list's one `"approval": {"status": "unapproved"}` covers the nine `keep.*` entries.
- CI: head run **49205862200** (attempt 1, c8df7e3, success): **2725 passed, 7 skipped**. Base run **49194665236** (attempt 1, 88ae0a9, success): **2663 passed, 7 skipped**. Skips equal (7 = 7); the 62-test difference is the new test file, which has no skip markers, so no new skipped test. The AC4 forced-error test (one admin email) passed in CI, so it works under the CI settings with ADMINS set at runtime.
- Diff 88ae0a9..HEAD: 12 files, all in the spec's Files in scope. `apps/numreader/` and `apps/core/` untouched. Test files touched are only test_planner_step1.py, test_planner_task027.py, test_planner_house_view.py (three forced changes, each named above) plus new test_planner_task030.py; every other test file present at the packet Base-sha 4aedfda is byte-identical to 88ae0a9.
- AC4: no token, answer, request object or private link in any captured planner log line or any locmem email, switch on and off and on forced errors (0 matches; tests passed).
- AC1-AC6 pass; AC7 is OPEN (the product-owner reading is still due at the one SLICE-010 sitting; this is not a failure).
