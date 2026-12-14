# TASK-031 evidence (T-052, I-002, SLICE-010): the whole slice proven at its final head

Measurement and proof only. This task changed no source, template, wording, migration, setting or
existing test file. It adds one test file (`tests/test_planner_task031.py`, 11 ordinary tests, no skip)
and this document with its folder `docs/evidence/TASK-031/`. Made-up data only (CON-004); no outbound
connection; no AI key anywhere; no key value read or printed.

Code measured: `983e92c` (main after TASK-030 merged; same content as `c7d770a`, the T-051 head, plus the
merge commit). "Base-sha" is the packet's `4aedfda` (CI run 49035867757: 1935 passed, 6 skipped).
Machine: the building machine; Chromium (Google Chrome for Testing, via `/usr/bin/google-chrome`) and
Firefox from `/opt/pw-browsers`; PostgreSQL 16.

Every check below was run at the final head. Per line: "built" = new in this task; "re-run" = already
proved at an earlier head, run again at the final head.

## Result by criterion

| AC | VER | Result | Where |
| --- | --- | --- | --- |
| AC1 | VER-219 | Inventory built; 23 kept files byte-identical and passing; komy's architect inspection is komy's own | section 1 |
| AC2 | VER-013 | Full suite, local: 2738 passed, 0 failed, 5 skipped (2727 before the new file, plus its 11); CI skips stay 7 | section 2 |
| AC3 | VER-010 | All limits met; largest figures: form 10.9 KB, step 1 result 10.3 KB, step 2 without drawing 25.5 KB, drawing 43.2 KB (KB = 1,000 bytes) | section 3 |
| AC4 | VER-011 | 100 of 100 step 1 submits and 100 of 100 Confirm presses within 60 s (reported, not a stop) | section 4 |
| AC5 | VER-202 | 4 Confirm requests held 60 s; sign-in and group-buying pages at most 0.064 s; fifth requests 0.093 s at most and busy | section 5 |
| AC6 | VER-211 | Switch off equals Base-sha recording element for element; switch on link and tab checks pass; 186 PASS, 0 FAIL. Lead-added 360 px and 320 px check: 68 measurements, 0 over | section 6 |
| AC7 | VER-205 | Step 1 and Confirm make no outbound connection (8 + 8 cases); no settings module holds or defaults an AI key by name | section 7 |

No limit failed. No defect is routed back to an owning task.

## 1. AC1: the slice's test inventory (VER-219)

Facts are generated read-only from git by `docs/evidence/TASK-031/make_inventory.py`; its full output is
`docs/evidence/TASK-031/inventory-facts.txt` (the complete `git diff --name-status 4aedfda..983e92c`, the
kept-file proof and the function-level diff). Summary:

- Kept files: all 23 (the 11 planner files, the three `tests/test_numreader_*.py`, the six SLICE-009
  engine, money and failure-path files, and `templates/planner/_front_link.html`, `_marker.html`,
  `_tab.html`) are byte-identical to `4aedfda` (`git diff --quiet`, 23 IDENTICAL, 0 DIFFERS). Tolerance
  0 changed lines: met. They pass in the full suite (section 2).
- No test file outside the planner changed or was added since Base-sha (0). No test file was deleted.
- Seven existing test files differ from Base-sha, all inside "Planner tests at the base" (v041). Every
  changed or removed function is named below (the list is the `ast` diff, so none is left unnamed). The
  property and covering test are taken from each task's own evidence and re-checked against the code.
- This task adds `tests/test_planner_task031.py` only (new file; no existing test touched).

| File (allowed by) | Removed / changed / added | Property it checked | Covering test now |
| --- | --- | --- | --- |
| `tests/planner_nfr006_set.json` (changed list: rebuilt NFR-006 set; TASK-026, TASK-028) | 322 to 415 entries: 29 per language of step 2 texts added (TASK-028), the "eleventh-hour" text moved from good to bad and ordinal cases added (TASK-026); no entry dropped to pass | the scored run meets the NFR-006 tolerance per language | `test_planner_check.py::test_ac3_the_scored_run_meets_the_tolerance[en, sw]`; `test_planner_nfr006_set_shape.py` |
| `tests/test_planner_check.py` (changed list; v029 ordinal rule, step 2 slot lists) | removed `test_ac3_the_eleventh_hour_text_is_shown`; added `test_ac3_the_eleventh_hour_text_is_refused` and helper `_layout`; changed `_wrap`, `_score`, `test_ac1_every_category_has_a_bad_text_in_each_language`, `test_ac3_the_scored_run_meets_the_tolerance`; constants `STEP1_SECTIONS` added, `BAD`, `GOOD` narrowed to step 1 sections | the English "eleventh-hour" text: v029 (Q-185) makes ordinals refused, so the text moved from shown to refused; every bad category has a text; the scored run keeps its tolerance and prints the allow-list fingerprint; step 2 texts are checked in step 2's layout | `test_ac3_the_eleventh_hour_text_is_refused`; the same file's scored run; `test_planner_task028.py` page tests for step 2 texts |
| `tests/test_planner_nfr006_set_shape.py` (changed list) | removed `test_english_good_texts_carry_the_eleventh_hour_idiom`; changed `test_the_carried_no_number_shapes_are_shown`; added `test_minimum_of_10_good_texts_per_language_with_number_look_alikes`, `test_no_good_text_holds_an_ordinal`, `test_step_2_texts_cover_every_kind_in_both_languages_on_both_sides`, `test_the_allow_list_decision_has_a_case_in_each_language`, `test_the_named_borderline_texts_are_bad_texts` (and helper `texts`); constants `BORDERLINE`, `LOOKALIKE`, `ORDINAL_WORD`, `STEP2_SECTIONS` added, `REQUIRED_BAD_CATEGORIES`, `SECTIONS` extended | shape of the NFR-006 set | the same file's new tests (the "eleventh-hour is good" idea is now covered by the borderline-bad test) |
| `tests/test_planner_counts.py` (allowed: add the step 2 monthly count to komy's page) | changed `_wipe`, `parse`; `FIELDS`, `EXPECTED`, `EXPECTED_DAYS` gain a seventh number (0) | komy's page shows the six counts as before plus one more column | `test_komys_page_shows_daily_and_monthly_counts_equal_to_the_scripted_run`; `test_planner_task027.py::test_ac3_*` |
| `tests/test_planner_fit_tables.py` (allowed v020: house-parts table in the expected list) | `EXPECTED` gains `house_parts` (2 lines) | the shipped tables are exactly the ones the engine needs | `test_ac4_the_tables_are_the_ones_the_engine_needs`; the file's per-table checks |
| `tests/test_planner_rules.py` (allowed: cases that test the old drawing code) | removed 10: `test_the_sketch_is_drawn_to_one_scale`, `test_the_drawing_changes_when_the_sizes_change`, `test_every_element_lies_inside_the_land_at_its_size`, `test_the_svg_carries_the_class_every_style_rule_targets`, `test_the_svg_has_no_fixed_size_so_it_fits_a_phone`, `test_no_two_labels_overlap_and_all_lie_inside_the_viewbox`, and helpers `_rects`, `_four_places`, `_drawing_cases`, `feed_rect`; 8 module names only they used | the old drawing (`sketch.py`, deleted by TASK-029) | the six covering tests below |
| `tests/test_planner_step1.py` (allowed (iv): the Confirm button and the rights section) | changed `test_step_1_has_the_explaining_sections_the_warnings_and_the_link_and_nothing_more` (no Confirm marker; now exactly the Confirm form and the delete form, each by action address) and `test_every_number_on_step_1_is_an_output_a_step_number_or_the_farmers_own_answer` (the "What we keep" block taken out before numbers are scanned) | step 1 shows no drawing, picture or script, and every number is an output, a step number or the farmer's own answer | `test_planner_task030.py::test_ac1_the_section_adds_no_token_to_any_address_and_loads_nothing`, `test_ac1_what_we_keep_is_on_the_plan_page_with_every_line_and_the_date` |

The six removed old-drawing tests and their covering tests (TASK-029 evidence, "Changed and removed tests",
re-checked: each covering test exists in the named file and passes in the full suite):

| Removed test | Property | Covering test |
| --- | --- | --- |
| `test_the_sketch_is_drawn_to_one_scale` | every drawn size is the stored size times one scale | `test_planner_site_plan.py::test_every_house_and_place_is_its_stored_size_at_the_one_scale` |
| `test_the_drawing_changes_when_the_sizes_change` | the drawing follows the numbers | `test_planner_site_plan.py::test_changing_one_stored_place_size_changes_that_rectangle_its_legend_row_and_nothing_else`; `test_planner_task029.py::test_changing_one_stored_house_part_changes_that_view_and_nothing_else_on_the_drawing` |
| `test_every_element_lies_inside_the_land_at_its_size` | inside the land; overrun when short | `test_planner_site_plan.py::test_a_fitting_plan_lies_inside_the_outline_and_a_land_short_plan_runs_past_it` |
| `test_the_svg_carries_the_class_every_style_rule_targets` | svg class and its style; step 1 has no svg | the site plan scoped-style test; the print rules test; `test_planner_task029.py::test_the_step_2_page_is_the_only_place...` (step 1 draws nothing) |
| `test_the_svg_has_no_fixed_size_so_it_fits_a_phone` | fits a phone | viewBox and `width="360"` on the views, `max-width:100%` print and screen CSS; browser: no sideways scroll at 360 px (`test_planner_house_view.py` and this task's section 6) |
| `test_no_two_labels_overlap_and_all_lie_inside_the_viewbox` | no overlap, inside, round scale bar | `test_planner_house_view.py` browser test; the round scale bar test |

komy, as architect, inspects this inventory (it also covers TASK-029 AC5, the removed old-drawing tests):
open, listed for the one SLICE-010 sitting. komy's note: pending.

The wording-list diff is in `docs/evidence/TASK-031/slice-010-reading-table.md` (section 8).

## 2. AC2: the full suite (VER-013)

- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db -o addopts=""`.
- Run 1 (before the new test file existed): 2727 passed, 5 skipped, 0 failed in 1554.99 s. Same figures as the
  T-051 tester run (2727 passed, 5 skipped).
- Run 2 (with `tests/test_planner_task031.py`): 2738 passed, 5 skipped, 0 failed in 1648.91 s (2727 + the 11 new tests). The same 5 opt-in skips; no new skip.
- The 5 local skips are the opt-in long runs (the log run, the two timed concurrency runs, the timed step 1 run,
  the mixed run). In CI, base is 7 (the packet's 6 plus the one house-view browser test that skips where Chromium
  or Playwright is absent, accepted by komy on 2026-12-13); T-051's CI run 49205862200 shows 2725 passed, 7 skipped.
  This task adds no skipped test: the CI count stays 7, with 11 more passed. CI at this task's head is the
  record the tester and lead take.
- Build checks and the no-fee and money-path checks are inside the suite (`tests/test_build_checks.py` and the
  money tests) and passed.
- No flake seen in either run (the known TASK-027 `[no_layout]` test passed both times).

## 3. AC3: page weight (VER-010), both languages

`tests/test_planner_task031.py::test_ac3_the_weights_at_the_final_head_are_within_the_limits[en, sw]`
(re-run with `-s`; output kept in `docs/evidence/TASK-031/weights-output.txt`). Whole response bytes; step 2
"without the drawing" is the page with the drawing block cut out; nothing loaded from outside (the kept tests
`test_ac6_*` of `test_planner_task023.py` and the TASK-029 weight test also pass in the suite).

| Page (fixture) | English | Swahili | Limit |
| --- | --- | --- | --- |
| Form (the empty form) | 10,495 B (10.5 KB) | 10,864 B (10.9 KB) | 100 KB |
| Step 1, largest mix (`t29.LARGEST_MIX`, key `largest_mix`) | 9,950 B (9.9 KB) | 10,288 B (10.3 KB) | 100 KB |
| Step 1, far too small (`planner_step1_evidence.CASE3_LAND` on `BASE`) | 8,048 B (8.0 KB) | 8,314 B (8.3 KB) | 100 KB |
| Step 2 without drawing, largest mix (`t29.LARGEST_MIX`) | 23,576 B (23.6 KB) | 25,326 B (25.3 KB) | 100 KB |
| Step 2 without drawing, large flock (`t29.LARGE_FLOCK`) | 14,639 B (14.6 KB) | 15,618 B (15.6 KB) | 100 KB |
| Step 2 without drawing, far too small, land and money short (`t29.LAND_SHORT`, key `short_land_and_money`) | 15,285 B (15.3 KB) | 16,256 B (16.3 KB) | 100 KB |
| Step 2 without drawing, short mix in feet (`t29.LAND_SHORT`, key `short_mix_feet`) | 23,754 B (23.8 KB) | 25,492 B (25.5 KB) | 100 KB |
| Step 2 without drawing, three types (`t29.FITTING`, key `three_types`) | 23,184 B (23.2 KB) | 24,940 B (24.9 KB) | 100 KB |
| Drawing, largest mix (`t29.LARGEST_MIX`) | 42,454 B (42.5 KB) | 43,162 B (43.2 KB) | 300 KB |
| Drawing, large flock (`t29.LARGE_FLOCK`) | 17,250 B (17.3 KB) | 17,500 B (17.5 KB) | 300 KB |
| Drawing, far too small (`t29.LAND_SHORT`, `short_land_and_money`) | 15,524 B (15.5 KB) | 15,720 B (15.7 KB) | 300 KB |
| Drawing, short mix in feet (`t29.LAND_SHORT`, `short_mix_feet`) | 36,300 B (36.3 KB) | 36,993 B (37.0 KB) | 300 KB |
| Drawing, three types (`t29.FITTING`, `three_types`) | 35,841 B (35.8 KB) | 36,549 B (36.5 KB) | 300 KB |

Unit: B = bytes, KB = 1,000 bytes (the limits are 100,000 and 300,000 bytes, and the test asserts those). `t29` is `tests/planner_task029_fixtures.py`. The step 1 "largest mix" row now uses the same named `t29.LARGEST_MIX` fixture as the step 2 largest-mix rows, so they are comparable (pass 2 finding 3; the first run computed a different mix from the top of the bird range, 10,052 and 10,390 B). All within limits (largest: 25.5 KB without drawing, 43.2 KB drawing). The test also asserts that the cut drawing region holds the `<svg` and the rest of the page holds none (finding 2). Status: built (printed table) plus
re-run of the kept asserts.

## 4. AC4: reply time (VER-011), reported, not a stop (Q-025)

Stand-in delay: uniform 10 to 55 seconds, seed 20261212, four calls at a time (the web limit), the normal
planner budget. This is TASK-007's recorded made-up distribution (40 plans, 12.7 to 54.6 s, p95 54.4 s); SPIKE-004's
timings are not in the repository (as T-042 found). It is a made-up spread, not a measurement of the real
service; the real step 2 reply may be longer than step 1's.

Step 1 (re-run, kept test `tests/test_planner_task023.py::test_timed_ac7_100_step1_submits_with_the_standin_delayed_like_the_service`,
run locally with `NAKURU_PLANNER_TIMED_RUNS=1`; 13 min 52 s; output `step1-timed-output.txt`): 100 submits, delays
10.3 to 54.8 s; cut plans (land-cut and money-cut, Q-182): 50 of 50 within 60 s, slowest 55.4 s, p95 52.8 s;
not cut: 50 of 50, slowest 54.6 s, p95 51.6 s; all: 100 of 100 within 60 s (share 1.0), slowest 55.4 s.

Confirm (built: stand-alone `docs/evidence/TASK-031/run_confirm_timed.py`, report `confirm-timed-report.json`,
13 min 56 s wall clock): 100 made-up plans made first with no delay (13 layers, 13 broilers, 13 kienyeji,
13 layers and broilers, 12 three types, 12 cut by land, 12 cut by money, 12 far too small), then 100 Confirm
presses, four at a time. All 100 showed the step 2 page; 100 stand-in calls, delays 10.3 to 54.8 s; 100 plans in
step 2 state; no slot left in use.

| Kind | Presses | Within 60 s | Slowest | p95 |
| --- | --- | --- | --- | --- |
| all | 100 | 100 (share 1.0) | 57.9 s | 51.7 s |
| layers | 13 | 13 | 51.7 s | 51.7 s |
| broilers | 13 | 13 | 52.8 s | 52.8 s |
| kienyeji | 13 | 13 | 48.4 s | 48.4 s |
| layers and broilers | 13 | 13 | 55.0 s | 55.0 s |
| three types | 12 | 12 | 54.9 s | 54.9 s |
| cut by land | 12 | 12 | 48.0 s | 48.0 s |
| cut by money | 12 | 12 | 51.4 s | 51.4 s |
| far too small | 12 | 12 | 57.9 s | 57.9 s |

Share within 60 seconds: 100 percent for step 1 and 100 percent for Confirm. The slowest Confirm (57.9 s) is about 3 s above the
largest stand-in delay (54.8 s): the page and database work done with four presses at once. Per question 5
the stand-in spread is the lead-confirmed one.

## 5. AC5: four Confirm requests held for 60 seconds (VER-202)

Built: stand-alone `docs/evidence/TASK-031/run_held_server.py`; report `held-server-report.json`. Setup: the
unchanged compose web command (two workers) with the hosted web thread settings in the environment
(`GUNICORN_CMD_ARGS="--threads 8 --timeout 120"`, set by the harness `Server` of `tests/test_planner_concurrency.py`; the report records the value read back from the running server process's environment in `/proc`, plus its command line, not a typed string), the stand-in delayed 60 s, six made-up plans, a made-up
helper signed in (as the kept mixed run does). Addresses named (question 6): the sign-in page `GET /signin/`
and its phone step `POST /signin/`; the group-buying pages `GET /orders/` and `GET /orders/<id>/`, signed in.

- Four Confirm requests held: exactly 4 slots in use while held (read from the database).
- While held, 5 rounds of each page on fresh connections (so both workers were reached): 20 timings;
  statuses 200 (sign-in page, orders list, order page) and 302 (phone step, as normal); slowest 0.064 s
  against the 2 s limit.
- Fifth planner request, 4 Confirm presses and 4 step 1 submits: every one got the busy message at once, 0.041 to
  0.093 s (limit 2 s).
- The four held Confirm requests finished after 60.2 s, all four showed step 2, slots in use afterwards 0.
- Server log search: Traceback 0, WORKER TIMEOUT 0, SIGKILL 0, CRITICAL 0.

## 6. AC6: shared pages unchanged and responsive (VER-211)

Tool: the unchanged TASK-009 scripts in place (`run_recording.py`, `record.js`, `check.js`; byte-identical,
unedited), Chromium for every page and Firefox for the front page, 16 widths from 320 to 1280, made-up roles
(komy, helper, supplier, pickup agrovet). Recordings: `recording-base-4aedfda/` (a clean `git archive 4aedfda`,
switch off), `recording-final-switch-off/` and `recording-final-switch-on/` (final head). Comparison
`check-output.txt`: 186 PASS, 0 FAIL, 6 RECORDED (front 320 px in each engine per Q-110, and 1151/1152 px,
which are not AC2 widths, as in TASK-009 and TASK-023), ends `RESULT: all checks pass`. With the switch off the
front page and every role's top bar and menu equal the Base-sha recording element for element at all widths,
with no marker; with it on the link and tab checks pass unchanged. Rerun:
`cd docs/evidence/TASK-031 && node ../TASK-009/check.js recording-final-switch-on recording-final-switch-off recording-base-4aedfda check-output.txt`.

Shared files unchanged since Base-sha: `git diff --name-only 4aedfda 983e92c` names no `templates/web/`,
`apps/web/`, `config/`, `apps/core/`, `apps/ops/`, `deploy/` or `docs/runbooks/` path and no dependency or CI
file (section 1's `inventory-facts.txt` lists every changed path: only `apps/planner/`, `templates/planner/`,
`tests/` and `docs/evidence/`); the three shared planner partials are byte-identical.

Lead-added item (question 3): planner pages at 360 px (and 320 px), scroll width at most the window width, both
languages, Chromium, `run_responsive.py` + `measure_width.js` (output `responsive-360-320-output.txt`, data
`responsive-360-320.json`). Pages: form; step 1 result (largest mix, far too small, large flock, three types,
short mix in feet); step 2 with the drawing (the same five); the link page (before and after step 2); the
"Delete your plan?" question page; the expired page; the busy page (a stand-in that errors); the not-available
page (switch off). Result: 68 measurements (34 per width), 0 over the window width; every page's scroll width
equals the window (360 and 320). This includes the long private link that ran past the edge on 2026-12-13
(fixed by TASK-030, T-051). Fixture (i) (a no-source ridge on a made-up table version) is not reachable through a
running server without a table change, so it stays covered by the house-view browser test (it measures the
drawing pages at 360 px).

## 7. AC7: no outbound connection; no AI key (VER-205)

- Step 1 (re-run, kept): `test_planner_task021.py::test_ac5_a_submit_makes_no_outbound_connection` (4 type
  fixtures x 2 languages) and `test_planner_client.py::test_ac5_the_full_flow_makes_no_outbound_connection`
  passed in the suite.
- Confirm (built): `tests/test_planner_task031.py::test_ac7_a_confirm_makes_no_outbound_connection[en, sw x
  fr002_example, broilers_only, kienyeji_only, three_types]`, 8 cases: step 1 then Confirm through the real
  views with every socket connect, `create_connection`, `getaddrinfo` and `gethostbyname` blocked; step 2 page
  shown; stand-in called exactly twice (once per call); 0 connection attempts. All 8 passed.
- Settings by name (re-run, kept): `test_planner_task021.py::test_ac5_no_settings_module_holds_or_defaults_an_ai_key_by_name`
  passed. By-name check, repeated here (names only, no value read): the setting names in `config/settings/*.py`
  (`__init__`, `base`, `demo`, `hosted_staging`, `local`, `production`, `staging`, `test`) and `config/envfile.py`
  that match anthropic, claude, api key, ai key or ai credential: none (0). The planner client reads
  `PLANNER_AI_CREDENTIAL` with `getattr(settings, ..., None)` (`apps/planner/client.py:146`); no settings module
  defines it, so there is no default. The data-owner's inspection (komy, by name; made-up fixtures): open, for the
  sitting. komy's note: pending.

## 8. The slice's wording (for the one reading sitting)

`docs/evidence/TASK-031/slice-010-reading-table.md` (copied to `docs/slice-010-reading-table.md` in claude30 for
komy): generated by `make_reading_table.py` from the final-head wording files, English beside Swahili, grouped by
task, TASK-025's 18 lines marked already read (2026-12-13). Completeness check (the wording-list diff against
`4aedfda`): 118 new lines (`wording.json` 71: `drawing.*` 30, `step2.*` 30, `keep.*` 9, `choice_none_water` and
`choice_none_power` 2; `step2_wording.json` 47: `roadmap.*` 28, `comparison.*` 19), 1 removed (`choice_none`), 0
changed in place. By task: TASK-025 18, TASK-026 2, TASK-027 30, TASK-028 47, TASK-029 12, TASK-030 9 (sum 118).
`test_the_combined_reading_table_holds_every_new_line_as_shipped` checks the table against the shipped files (118
rows, each key once, both texts equal the shipped ones).

Farmer-visible text outside those two files: the made-up materials and comparison tables hold keys and numbers
(their headers `table,version,checked`, `value,amount,unit` and `item,type,detail,low,typical,high,use`; I did not read
every row), the allow-list (`lists/allow_list.json`: "at once", "mara moja") and the ordinal list are check data
shown to no farmer. None found to add. The lead may want to confirm that reading.

## 9. Things for the lead

- No limit failed; nothing routed back to an owning task.
- Open for komy at the one sitting (komy's own record): AC1 architect inspection of section 1; AC7 data-owner
  inspection of section 7; the reading table; TASK-028 AC2 and AC4; TASK-029 AC4; the end-list items (listed at the end
  of the reading table).
- This task adds no skipped test (the CI skip count stays 7) and the long runs are stand-alone scripts.
- The held-server and Confirm runs delete nothing outside their own throwaway test databases.

## Test run (tester)

Tester pass 1, 2026-12-14. Head `2324840` (`23248400f5748e679f5224966533382eb7d00608`); `git status --porcelain` clean.

- Full suite (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest tests -q -rs --create-db -o addopts=""`): **2738 passed, 0 failed, 5 skipped, 0 errors in 1797.50 s**. The 5 skips are the pre-existing opt-in long runs (`test_planner_concurrency.py:350` and `:394`, `test_planner_logs.py:409`, `test_planner_task023.py:344`, `test_planner_threads.py:199`); no new skip.
- `tests/test_planner_task031.py -v -rA`: **11 passed** (8 Confirm no-outbound cases, 2 weight cases, 1 reading-table case), no skip.
- CI head run `49226868364` (push, headSha 2324840): **success, 2736 passed, 7 skipped**; base run `49214194845` (main 983e92c): **success, 2725 passed, 7 skipped**. Skips equal (7 = 7); the 11 extra passes are the new test file; no new skipped test.
- Diff `983e92c..HEAD`: 25 files, all new (`A`), only under `docs/evidence/` plus `tests/test_planner_task031.py`; no existing file changed. The 23 kept files are byte-identical to Base-sha `4aedfda` (independent `git diff --name-only 4aedfda HEAD -- <23 paths>`: empty) and pass in the full suite.
- Recorded figures checked against the limits: weights every page ≤ 100 KB (max 25,492 B) and every drawing ≤ 300 KB (max 43,162 B), both languages; step 1 100/100 and Confirm 100/100 within 60 s (share 1.0); held run 4 slots held 60.2 s, pages ≤ 0.064 s of 2 s, 8 fifth requests busy in 0.041–0.093 s, `GUNICORN_CMD_ARGS` read back from `/proc/<pid>/environ` with the server command line; 68 width measurements, 0 over; `check-output.txt` 186 PASS / 0 FAIL / `RESULT: all checks pass`, with `chromium.json` and `firefox.json` in all three recording directories; inventory 23 kept files identical.
- Per AC: AC1 pass (evidence) with komy's architect inspection **open**; AC2 pass (local + CI); AC3 pass; AC4 pass, reported not a stop; AC5 pass; AC6 pass (incl. the lead-added 360/320 px item); AC7 pass (tests) with komy's data-owner inspection **open**.
- No failure to route, no flake. One environment-only pytest teardown warning in the 11-test run (test database still in use after the separate full-suite run), not a test failure.
