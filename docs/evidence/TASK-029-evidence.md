# TASK-029 evidence (T-050, I-002 SLICE-010): step 2 shows our exact labelled drawing

Made-up data only. Written by senior-dev, pass 1. These are the implementer's own checks, not independent test evidence.
Files: pictures and printed pages are in `docs/evidence/TASK-029/` (`NAME-LANG-drawing-360px.png` is the drawing block at 360 px; `*-printed.pdf` is the whole step 2 page printed for the mixed `three_types` plan and the land-short `short_single_metres` plan, the drawing on its own page).

## Page weight (AC3)

Measured at the base (main eb3463f, before any change), whole step 2 page in bytes (en / sw): largest mix (5,000 layers, 5,000 broilers, 5,000 kienyeji, 3000 m land) 21,626 / 23,266; large flock (5,000 layers) 12,689 / 13,558; far-too-small (300 layers on 6 m by 4 m, budget KES 5,000) 13,335 / 14,196; three types 21,234 / 22,880. All far under 100 KB: no S9.

At the head (drawing bytes = every inline svg; page = the page without the drawing block, T-044 CSS included). Limits 300 KB and 100 KB:

| Plan | drawing en | page en | drawing sw | page sw |
| --- | --- | --- | --- | --- |
| largest_mix | 41,415 | 22,348 | 42,114 | 23,988 |
| large_flock | 16,490 | 13,411 | 16,740 | 14,280 |
| short_land_and_money | 14,490 | 14,057 | 14,694 | 14,918 |
| three_types | 34,802 | 21,956 | 35,501 | 23,602 |
| short_mix_feet | 35,034 | 22,526 | 35,733 | 24,154 |
| fixture_i | 14,255 | 13,456 | 14,674 | 14,343 |
| fixture_ii_9m | 14,558 | 13,493 | 15,072 | 14,398 |

## Comparison: already at base or built

Already at base: the house view (`house_view.py`), the table-side placeholders, the stored part sizes, the materials no-figure rule. Built: stored layout keys (`design.houses`, `drain_strip_m`, `footprint_longer_m`, `footprint_shorter_m`; SHAPE 3), the no-source eave, view style scoped to `svg.house-view` and `uid`-unique pattern ids, `site_plan.py`, the drawing block and print rules, 12 wording lines, removal of `sketch.py`, new tests.

## Changed and removed tests (AC5)

Removed from `tests/test_planner_rules.py` (the only file where tests of `sketch` lived; its import, `ELEMENTS` and helpers used only by them also go; every other test there is unchanged). `git grep sketch` in apps and tests finds no import.

| Removed test | Property | Covering new test |
| --- | --- | --- |
| test_the_sketch_is_drawn_to_one_scale | every drawn size is the stored size times one scale | test_planner_site_plan.py::test_every_house_and_place_is_its_stored_size_at_the_one_scale |
| test_the_drawing_changes_when_the_sizes_change | the drawing follows the numbers | test_changing_one_stored_place_size_changes_that_rectangle_its_legend_row_and_nothing_else; test_planner_task029.py::test_changing_one_stored_house_part_changes_that_view_and_nothing_else_on_the_drawing |
| test_every_element_lies_inside_the_land_at_its_size | inside the land; overrun when short | test_a_fitting_plan_lies_inside_the_outline_and_a_land_short_plan_runs_past_it |
| test_the_svg_carries_the_class_every_style_rule_targets | svg class and its style; step 1 has no svg | test_the_site_plan_is_small_standalone_scoped...; test_the_print_rules...; test_the_step_2_page_is_the_only_place...step_1_draws_nothing |
| test_the_svg_has_no_fixed_size_so_it_fits_a_phone | fits a phone | the site plan and views carry viewBox and `width="360"`; the page sizes them with `max-width:100%`/`width:100%` CSS (test_the_print_rules...); browser: no sideways scroll at 360 px (house-view browser test) |
| test_no_two_labels_overlap_and_all_lie_inside_the_viewbox | no overlap, inside, round scale bar | house-view browser test (site plans and pages at 360 px); test_the_scale_bar_is_a_round_length... |

Forced changes in this slice's own tests (each named):
- `test_planner_task028.py` line 985: `== 2` became `== 3` (SHAPE).
- `test_planner_house_view.py::test_ac1_the_drawing_has_no_input...`: the `render` parameter tuple gains the keyword-only `uid`; the eave `no source` expectation became a dwarf-wall `no source` refusal plus an eave render that must succeed. Covering: fixture (ii) tests.
- `test_planner_house_view.py::test_ac6_the_drawing_is_reached_from_no_page_or_address`: the scan of apps/templates/config for the text "house_view" removed (the step 2 view now names it); the resolver check stays. Covering: test_planner_task029.py::test_the_step_2_page_is_the_only_place....
- `test_planner_house_view.py` browser test (the one existing skip): measure script now also handles site plans, fixture (ii) views and four partial step 2 pages (360 px scroll, overlaps, print colours, PDF; with `pdftotext`, the drawing page holds the fixed texts and the top line and no other section). It adds no skipped test.
- `tests/planner_house_view_fixtures.py`: added fixture (ii) and site plan samples.
No `test_planner_task027.py` or `planner_task028_fixtures.py` change was needed. The `test_planner_task028.py` medicine and dose scan first tripped on the Swahili word "Kipimo" (also the dose word) in my scale label; I changed my wording to "Mizani" instead of changing the scan.

## Decisions and unsettled points for the lead

1. (Pass 2, review finding 10, lead ruling under komy's Q-192 and ADR-011 (3a).) A no-source dwarf wall, door height or width, or footbath length or width is now drawn dashed by the fixed placeholder rule, with the not-to-scale label, no dimension line and no number; it is no longer refused. Placeholders: heights by `fit_tables.placeholders`; door width 0.25 W, footbath width 0.25 W and footbath length 0.15 W, the footbath independent of the door width (pass 3, review finding 12; all stated in ADR-011 (3a), so no S9). Dashed: dwarf wall (and the mesh walls above it), the door, the footbath. The page still falls back to the no-figure line only if the view raises ValueError (it cannot for stored values that pass the table check).
2. Chromium does not repeat the top box on later printed pages (checked at the base too). The drawing page therefore carries its own print-only copy of the top line (hidden on screen); a browser that does repeat the header would show it twice on that page.
3. Fixed texts (warning, structure note, county note) sit above the figures so they stay on the drawing's first printed page. Print lays the site plan and views in two columns; three types fit one A4 page.
4. A land-short plan: houses and places are drawn past the outline; there is no extra mark beyond the drawing line.
5. The view draws the longest house of a type (answer 4). Eave no-source: roof, mesh walls, gable, eave rails and the upper part of each corner upright (from the door top to the drawn eave) dashed; eave, roof and mesh walls labelled with the not-to-scale line (answer 2).
6. The five `element_*` lines are kept and read by the site plan (house name uses the new `drawing.house_site`).
7. Site plan labels: a numbered marker per kind and size with a legend (the rectangles are often too small for names). The drain strip is drawn and listed when the ground has one.

## Reading table (AC7): new English and Swahili lines, all made up and unapproved

| Key | English | Swahili | Use |
| --- | --- | --- | --- |
| `drawing.part_eave` | Eave | Kingo za paa | Name of a no-source eave (its label) |
| `drawing.heading` | Your drawing | Mchoro wako | Heading of the drawing block |
| `drawing.build_from` | This is the drawing to build from | Huu ndio mchoro wa kujengea | Packet text, English fixed |
| `drawing.land_short` | This drawing is for the birds you asked for. It does not fit your land. | Mchoro huu ni wa ndege uliowaomba. Haulingani na ardhi yako. | Packet text, English fixed; land-short case 3 only |
| `drawing.site_title` | Your land and buildings, seen from above | Ardhi yako na majengo, vikionekana kutoka juu | Site plan title (screen readers) |
| `drawing.land_length` | Land length | Urefu wa ardhi | Land outline label |
| `drawing.land_width` | Land width | Upana wa ardhi | Land outline label |
| `drawing.scale_bar` | Scale | Mizani | Scale bar label (not 'Kipimo': that word is on the dose list) |
| `drawing.house_site` | [type] house | Banda la [type] | Site plan name of a house |
| `drawing.water_tank` | Water storage tank | Tanki la kuhifadhi maji | Site plan name |
| `drawing.drain_strip` | Drain strip | Mfereji wa maji | Site plan name of the drain strip |
| `drawing.house_design` | House drawing: [type] | Mchoro wa banda: [type] | Title above each house view |

## Pass 2 (review findings)

- Finding 1: a ValueError from `site_plan.render` now drops the drawing block; the rest of step 2 shows (test_a_site_plan_that_cannot_be_drawn_drops_the_drawing_block...).
- Finding 2: an unknown place kind gets a readable name ("Guard post hut"), no KeyError (test_an_unknown_place_kind_gets_a_readable_name...).
- Finding 3: the drain strip is proved on a sloping-ground plan (strip 1 m): drawn, listed, and `test_a_sloping_ground_plan_draws_and_lists_the_drain_strip...` checks against `fit_engine._layout` (run = band_x + band_depth + drain strip; footprint longer/shorter = max/min of run and across) that the stored footprint includes the strip. Read at the head: sloping gives strip 1, footprint 25 by 8 (band depth 7 + 1); wet ground strip 2, 25 by 9.
- Finding 4: fixtures (i) and (ii) (3 m and 9 m) are printed in both languages: `fixture_i-*-printed.pdf`, `fixture_ii_3m-*-printed.pdf`, `fixture_ii_9m-*-printed.pdf` in `docs/evidence/TASK-029/`, with 360 px PNGs. The house-view browser test now builds these pages, requires dashed elements on every no-source page (and none on the others), that the not-to-scale text is on the drawing page and the no-figure line prints (where `pdftotext` exists).
- Finding 5: accepted; the tester checks the printed drawing page carries the top line once.
- Finding 6: `element_house` is read by nothing (the house name uses `drawing.house_site`); it stays in `wording.json` and is not in the reading table. Nothing else reads it.
- Finding 7: kept: `site_plan.py` imports `_num`, `_wrap`, `scoped` and constants from `house_view.py`; recorded as accepted coupling.

## Print (AC4, for komy's inspection)
`three_types-en/sw-printed.pdf` (mixed) and `short_single_metres-en/sw-printed.pdf` (far too small, land short): find the page headed "Your drawing" / "Mchoro wako".

## Test run
Full suite, local, `--create-db`: 2646 passed, 5 skipped, 4 failed (21 min). The 4 failures were `test_planner_task027.py::test_ac5_the_top_line_money_range...` (my first print-top copy used `display:none`, which that kept test's print-block scan refuses). Fixed by hiding the copy off screen instead; those tests, `test_planner_task029.py`, `test_planner_task028.py` and the house-view browser test passed after the fix (264 + 6 passed). The browser test ran here (Chromium present), so the local skip count is below CI's.

Pass 2 full suite at the head, local, `--create-db`: 2664 passed, 5 skipped, 0 failed (22 min). The browser test ran here, so the local skip count is below CI's (no new skipped test).

## Pass 3

- Finding 12: a no-source footbath is drawn 0.25 W wide by 0.15 W long (ADR-011 (3a)'s fixed extent), whether the door width is sourced or not; the door width placeholder stays 0.25 W. The drawn extents are in the svg's `data-door-width-m`, `data-footbath-width-m` and `data-footbath-length-m`. `test_the_placeholder_extents_of_a_no_source_door_and_footbath_follow_adr_011_3a` fails if either extent is wrong (a stored door width of 0.9 m differs from 0.25 W, so a footbath tied to the door would fail it). Earlier mention of "footbath width the drawn door width" is replaced by this reading.
- Finding 13: forced change to `tests/test_planner_house_view.py::test_ac1_the_drawing_has_no_input_for_a_structural_size_or_a_table`. Property: the drawing takes no input for a structural size or a table (the `render` parameter tuple, an item outside the seven refused). Changes: the tuple gains the keyword-only `uid`; the old "a no-source eave is refused" expectation is replaced by "a no-source dwarf wall or door height renders" (ADR-011 (3a), komy's Q-192; the eave since pass 1). Covering tests: `test_planner_site_plan.py::test_fixture_ii_a_no_source_eave_is_drawn_dashed...`, `::test_a_no_source_dwarf_wall_door_or_footbath_is_drawn_dashed_by_the_fixed_placeholder_not_refused` and `::test_the_placeholder_extents_of_a_no_source_door_and_footbath_follow_adr_011_3a`.

Pass 3 full suite at the head, local: 2665 passed, 5 skipped, 0 failed (28 min).

## Test run (tester)

Tester pass 1, 2026-12-14. Head `8c2f6ce05b6c06389411ad7072203db278158a0b`, tree clean
(`git status --porcelain` empty). Task base `eb3463f15aa0741274a975271117e769a62eab92`.

Commands and results (all foreground, local, PostgreSQL running):

- Full suite: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""` -> **2665 passed, 5 skipped, 0 failed, 0 errors** in 1563.04 s. The 5 skips are the pre-existing opt-in ones in `test_planner_concurrency.py` (2), `test_planner_logs.py`, `test_planner_task023.py` and `test_planner_threads.py`; no new skipped test.
- Task tests: `pytest tests/test_planner_house_view.py tests/test_planner_site_plan.py tests/test_planner_task029.py tests/test_planner_rules.py tests/test_planner_task028.py -v -rA --create-db -o addopts=""` -> **495 passed, 1 warning, 0 failed, 0 skipped** in 344.79 s.
- CI: head run **49187441251** (`t-050-drawing`, push, pass 3) **success** (19m9s). Base run **49142684680** latest attempt is **attempt 2, success** (the first attempt failed one timing test in `tests/test_planner_task027.py`, `test_ac2_a_withheld_or_failed_reply...[no_layout]`, and was re-run). Base skips 7; head skip count 7 is derived from the unchanged skip set (no new skip site; local 5 because the browser test runs here and the non-root logrotate test does not run in CI). The captured `gh run view --log` tail ends in the Postgres service dump, so the pytest summary line itself was not visible in the tail returned to the tester.
- Diff: `git diff --stat eb3463f HEAD` -> 45 files, 1850 insertions, 472 deletions. Only the spec's Files in scope. `apps/numreader/` and `apps/core/` untouched. `apps/planner/sketch.py` deleted; no import of it remains (only the removal assertions name it). The only changed test file present at packet Base-sha 4aedfda is `tests/test_planner_rules.py` (allowed); every other 4aedfda test file outside the allowed list is byte-identical to eb3463f. `tests/test_planner_link.py` untouched (lines 183 and 200 pass).
- Pictures: `fixture_ii_9m-en-drawing-360px.png` and `three_types-en-drawing-360px.png` were opened and read. No label overlap or clipping in either; site-plan markers/legend and every house-view label and leader line are inside the image, and the shortened-length and not-to-scale notes are fully visible.
- Printed top line: **not checked**. `pdftotext` cannot be executed from the tester's shell (the command and a throwaway extraction helper outside the repo tests were both rejected), and this model cannot read PDF input. The evidence PDF is Chromium's; the code emits one off-screen print-only copy of the case-3 top line and Chromium does not repeat the header at base. `three_types` is a fitting plan and has no top line; the lead's finding 5 check applies to the case-3 `short_single_metres` printed page. Remains OPEN for the lead / a run with pdftotext permission.

Tests authored by: implementer this task (`test_planner_task029.py`, `test_planner_site_plan.py`, and the forced changes/additions in `test_planner_house_view.py`, `planner_house_view_fixtures.py`, `test_planner_task028.py`); `test_planner_rules.py` is pre-existing with the allowed sketch-test removal.

Acceptance-criteria coverage:

| AC | Covering test / evidence | Result |
| --- | --- | --- |
| AC1 | `test_planner_task029.py` (stored labels/lengths, one view per design, fixed texts, joint materials fixture); `test_planner_site_plan.py` (one scale, scale bar, outline labels, positions, overrun, fixtures (i)/(ii), placeholder extents); `test_planner_house_view.py` view label/height tests | PASS (automated) |
| AC2 | `test_planner_site_plan.py::test_a_fitting_plan_lies_inside_the_outline_and_a_land_short_plan_runs_past_it`; `test_planner_task029.py::test_the_drawing_line_is_on_a_land_short_plan_in_metres_and_feet_single_and_mix_and_not_otherwise` | PASS (automated) |
| AC3 | `test_planner_task029.py::test_the_drawing_is_at_most_300_kb_the_page_without_it_at_most_100_kb_and_nothing_is_loaded_from_outside`; weights table above | PASS (automated) |
| AC4 | `test_planner_task029.py::test_the_print_rules_put_the_drawing_on_its_own_page_in_black_on_white_and_the_shared_partials_are_untouched`; folded browser print check in `test_planner_house_view.py::test_ac3_no_two_labels_overlap_none_clipped_at_360_pixels_and_a_screenshot_of_each`; evidence PDFs/PNGs. komy inspection | PASS automated / **OPEN owner item** |
| AC5 | `test_planner_site_plan.py::test_the_old_drawing_code_is_gone_and_nothing_imports_it`; removed-test inventory above; diff; full suite. komy architect inspection | PASS automated / **OPEN owner item** |
| AC6 | full suite 2665 passed / 5 skipped / 0 failed; head CI 49187441251 success; diff scope check | PASS |
| AC7 | Reading table above (12 new lines, en/sw) and `test_planner_site_plan.py::test_the_new_wording_lines_are_there_in_both_languages_made_up_and_without_a_slot_the_rules_test_cannot_fill`. komy reading | PASS automated / **OPEN owner item** |

Failures: none. AC4's and AC5's komy inspections and AC7's reading are OPEN owner items for the one SLICE-010 sitting, not failures.
