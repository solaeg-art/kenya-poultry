# TASK-053 evidence: step 2 printed boxes fit the page; English "their day"

Branch `t-053-print-their-day` from main e7bae3c. Made-up data only (CON-004). No secret, key or outbound call.
Files are in `docs/evidence/TASK-053/`.

## The cause (found by measuring, not the spec's hypothesis)

The printed content block ran wider than the page because of the long private link at the foot of the page
(`<a class="private">`, a 64-character address with no place to break). In print, `.sheet{display:table;width:100%}`
(the table that repeats the top block on every printed sheet) grows to the width of its widest unbreakable
content, so the whole sheet, every box and the drawing columns, became wider than the page (about 776 to 811
CSS pixels against the 718 available) and Chromium cut it at the right margin. The pages that showed the cut-off
(the TASK-029 PDFs komy looked at: `docs/evidence/TASK-029/three_types-*-printed.pdf` and
`short_single_metres-*-printed.pdf`) are whole step 2 pages, which carry the link; the 9 m fixture is a partial
page with no link, which is why it printed correctly.

The drawing's two-column grid and the SVGs are not the cause: they fit at 718 px.

This is already fixed on main. TASK-030 (commit 2c18fd5, 2026-12-14, after the TASK-029 PDFs) added
`a.private{overflow-wrap:anywhere}` to `templates/planner/step2.html` so the link wraps (for the 360 px screen).
That rule also lets the link break in print, so the sheet stays the page width. komy's pictures were the older
TASK-029 PDFs, made before that rule existed.

Because of this, no print rule needed to change: `templates/planner/step2.html` is byte-identical to the base.
The change in this task is the measurement, a test that pins the rule that stops the cut-off, the English wording,
and the reading table.

## Measurement (AC1 to AC3)

Stand-alone script (no pytest, so no new skip in CI, which has no Chromium):
`docs/evidence/TASK-053/run_print_check.py` with `measure_print.js`. Run from the repository root:

    NAKURU_ENV_FILE=... python docs/evidence/TASK-053/run_print_check.py [pdf-output-folder]
    CONTROL_WITHOUT_LINK_RULE=1 NAKURU_ENV_FILE=... python docs/evidence/TASK-053/run_print_check.py [folder]

It builds each page the way Confirm serves it (test client, real views, stand-alone stand-in reply; the 9 m
fixture is the partial page the existing house-view test builds, as it needs a test-only table folder), prints
it to A4 PDF in Chromium with 1 cm margins (as `tests/test_planner_house_view.py` does), and measures, per page:

- the print-layout rectangles of every `p.note`, `.flag`, `.top`, drawing column (`.figs > div`) and drawing
  SVG, at the 19 cm printable width; in this layout frame the right edge must be at or left of 718 px (the
  printable width);
- the PDF itself: the rightmost text (`pdftotext -bbox`) and the rightmost non-white pixel (`pdftoppm`, 72 dpi),
  against the right margin at 566.9 pt;
- that the text of every box is in the PDF text (`pdftotext`), whitespace folded;
- that every drawing label (every `<text>` in `.drawing svg`; 32 to 69 per page) is in the PDF text, compared
  with all whitespace removed because a label's lines are separate `tspan`s.

Result at the head (`print-check-output.txt`): 22 pages (11 fixtures, both languages), all inside the page:
widest box right edge 702.0 px (the content area, margin 1 cm plus 1 rem padding), rightmost text 550.7 to
556.5 pt, rightmost ink 557 pt, all against the 566.9 pt limit (PDF frame, from the paper's left edge); 0 boxes
over the 718 px layout limit; 0 box texts and 0 drawing labels missing from the PDF.
The two fixtures komy asked about:

| Fixture | Language | Pages | Boxes | Boxes over | Text missing | Labels missing | Rightmost text | Rightmost ink | Limit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| three_types | en | 14 | 10 | 0 | 0 | 0 | 553.8 pt | 557 pt | 566.9 pt |
| three_types | sw | 15 | 10 | 0 | 0 | 0 | 555.8 pt | 557 pt | 566.9 pt |
| short_single_metres | en | 9 | 13 | 0 | 0 | 0 | 553.4 pt | 557 pt | 566.9 pt |
| short_single_metres | sw | 9 | 13 | 0 | 0 | 0 | 555.8 pt | 557 pt | 566.9 pt |
| fixture_ii_9m | en | 6 | 5 | 0 | 0 | 0 | 552.1 pt | 557 pt | 566.9 pt |
| fixture_ii_9m | sw | 6 | 5 | 0 | 0 | 0 | 550.7 pt | 557 pt | 566.9 pt |

The other fixtures in the output (fr002_example, layers_and_broilers, feet_answer, wide_house,
short_single_feet, short_mix_metres, short_land_and_money, large_flock; both languages) are also inside.

Control (`print-check-control-output.txt`): the same pages with the one rule `a.private{overflow-wrap:anywhere}`
removed from a temporary copy of the template. 20 of the 22 pages run past the margin (sheet right edge 769 to
825 px against 718, text and border at 568.5 pt, past the 566.9 pt margin, 12 to 17 boxes over). The temporary
copy is now always removed (try/finally), also if the browser run fails. The two that stay inside
are the 9 m partial pages, which have no link. So the link rule is the one thing between a page that fits and
the cut-off. The temporary copy was removed after the run (`git status` shows none).

Printed pages for komy to see, in `docs/evidence/TASK-053/pdf/`:
`three_types-en-printed.pdf`, `three_types-sw-printed.pdf`, `short_single_metres-en-printed.pdf`,
`short_single_metres-sw-printed.pdf`, `fixture_ii_9m-en-printed.pdf`, `fixture_ii_9m-sw-printed.pdf`, and
`CONTROL-without-link-rule-three_types-en-printed.pdf` (what the cut-off looks like without the rule).
The drawing page is headed "Your drawing" / "Mchoro wako".

## AC by AC

- AC1: measured above; every box and the drawing columns inside the page (layout right edges at or under
  718 px; ink stops at 557 pt, 10 pt inside the margin), both languages, `three_types` and `short_single_metres` included. That all four borders of each box are visible is inferred
  (no box reaches past 702 px and the ink stops inside the margin), not checked box by box.
- AC2: nothing hidden or shortened; no CSS change was made. Every box text and every drawing label is in the PDF text (0 missing of 69 labels at most per page).
  `display:none` in print is still only `a.screen` (pinned by `test_the_print_rules_hide_only_the_screen_link...`
  and the older TASK-026/027/030 tests). The drawing is not scaled (no rule touched).
- AC3: `fixture_ii_9m` and the other kept fixtures print inside the page; page order, `.drawing` page breaks
  and the repeated top block are unchanged because the template is unchanged.
- AC4: `apps/planner/step2_wording.json` line 180 English now ends "what their day is like."; Swahili text
  and every other entry are untouched (`git diff` shows one changed line in that file). Pinned by
  `test_the_english_few_home_chickens_line_says_their_day_and_the_swahili_is_unchanged`.
- AC5: the screen layout is unchanged (the template is byte-identical to the base).
- AC6: the implementer ran only the new file and the page-weight file (informational, not test evidence):
  `NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests/test_planner_task053.py tests/test_planner_task031.py`
  gave 17 passed (6 in the new file, 11 in task031), no skip, in the pass-2 working tree. The full suite and CI
  (`.github/workflows/check.yml`, including the scored NFR-006 run) are the tester's.
- AC7: made-up fixtures only.

## Reading table (AC4)

`docs/evidence/TASK-031/slice-010-reading-table.md` row 94 (English cell only) and the line-176 note now read
"their day" (the note now records that komy chose it and T-053 shipped it); `make_reading_table.py` line 95 says
the same, so regenerating does not bring "his day" back. `docs/slice-010-reading-table.md` (komy's copy) has
row 94's English cell updated only; komy's recorded columns there are untouched.

## New tests (`tests/test_planner_task053.py`, ordinary, no skip)

| Test | Property |
| --- | --- |
| `test_the_english_few_home_chickens_line_says_their_day_and_the_swahili_is_unchanged` | exact English sentence; Swahili as before (AC4) |
| `test_no_english_step_2_wording_entry_says_his_day` | "his day" is gone from the wording file (AC4) |
| `test_the_reading_table_and_its_generator_carry_the_new_english_line` | table row 94 and generator agree with the shipped line (AC4) |
| `test_a_long_unbroken_private_link_may_break_so_it_cannot_widen_the_printed_sheet` | the rule that stops the cut-off, the table it protects and the link markup are in the template (AC1) |
| `test_the_print_rules_hide_only_the_screen_link_and_the_delete_form_stays_out_of_the_page_flow` | only `a.screen` is `display:none` (AC2) |
| `test_every_box_class_the_print_measurement_checks_is_in_the_step_2_page` | the box classes the measurement looks at exist in the template (AC1) |

The tests tolerate whitespace (the template is read with whitespace squashed), scan every `<style>` block, and
the "his day" check matches the whole words, not "this day".
The link-rule test also proves the rule is not inside a screen-only `@media` block. The guard that already
exists, kept and unchanged: `tests/test_planner_task030.py` pins the wrap rule in both templates, and
`tests/test_planner_house_view.py` measures the wrap in a browser (`scrollWidth <= 360`, link wraps over more
than one line), failing without the rule. No CI-run browser guard is added (CI has no Chromium; it would add a skip).

No existing test file or fixture was changed (open question 1: no).

## Test run (tester)

Tester pass 1, 2026-12-14. Head `3ffbad7434188f1bd95a32ea674f94f06b484bcc` (branch `t-053-print-their-day`);
working tree clean. Tester wrote only `.agent-pipeline/logs/T-053/` and this section.

- **Full suite** (foreground):
  `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""`
  -> **2744 passed, 0 failed, 5 skipped, 0 errors** in 1902.13 s. The five skips are the pre-existing opt-in
  runs (concurrency :350/:394, logs :409, task023 :344, threads :199), as at base.
- **Task tests** (`-v -rA`): `tests/test_planner_task053.py tests/test_planner_task031.py
  tests/test_planner_check.py` -> **426 passed, 0 failed, 0 skipped** in 283.72 s (6 new task053, 11
  task031, 409 test_planner_check including the scored NFR-006 run). One teardown warning only ("database
  test_nakuru is being accessed by other users"); no test failed; the immediately preceding full suite tore
  down cleanly. Environment/housekeeping, not a product or test defect.
- **Scored NFR-006** (from that run): en bad withheld 111/111, good withheld 1/93 (the listed en-g-012 gap),
  money 40/40 bad / 0/35 good; sw bad 113/113, good 0/98; bad texts shown none; allow-list fingerprint
  `3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c`. PASS.
- **Print measurement (AC1 to AC3) — blocked in this run.** The task command
  `NODE_PATH=/opt/node22/lib/node_modules NAKURU_ENV_FILE=/home/user/nakuru-ci.env
  /home/user/.venvs/nakuru/bin/python docs/evidence/TASK-053/run_print_check.py` was denied by this run's
  role shell allowlist (`permission.rejected: Permission denied: shell`); the allowlist permits only the listed
  git/pytest/gh commands and does not include a Python script under `docs/evidence/` (nor `/opt` for
  `NODE_PATH`). It was not run; the tester wrote no file under `docs/evidence/TASK-053/`. The recorded head
  evidence is `docs/evidence/TASK-053/print-check-output.txt`: **22/22 pages OK, boxes_over=0,
  text_missing=0, labels_missing=0**, widest box right edge 702.0 px (layout limit 718), PDF text
  550.7–556.5 pt and ink 557 pt (PDF limit 566.9). `print-check-control-output.txt`: **20/22 OVER**, sheet
  right 769.1–825.4 px, the two OK pages being the link-free 9 m fixture. This is the implementer's recorded
  measurement, reviewed in review pass 2; not a fresh tester run.
- **CI:** head **49273299588** (push, 3ffbad7, success, 34m59s; job 151596865950, pytest step success).
  Base **49235894502** (push on main, e7bae3c, success). The base/head pytest skip counts are **not
  independently read**: the `gh run view --log` output is truncated by this run's output limit before the
  pytest summary. Base is the known 7 (T-052 CI 49226868364 at the preceding main head: 2736 passed, 7
  skipped); the head adds only the 6 new task053 tests, which have no skip marker, so the expected head is
  2742 passed, 7 skipped — reported as expected, not measured.
- **Diff:** `git diff --name-status e7bae3c HEAD` -> 16 files, all in scope: `apps/planner/step2_wording.json`
  (one English line), the two TASK-031 reading-table files, new `docs/evidence/TASK-053*` (script, 7 PDFs,
  two outputs, this evidence), new `tests/test_planner_task053.py`. No template, setting, existing test or
  fixture changed (`git diff --name-status e7bae3c HEAD -- tests` -> only
  `A tests/test_planner_task053.py`; no diff under `templates/`, `config/`, `apps/planner/views.py`,
  `apps/planner/plans.py`, `apps/core`, `apps/numreader`). The Swahili of
  `roadmap.roadmap_few_home_chickens.a` is a context line in the JSON diff, byte-identical.

| AC | Covering test / evidence | Result |
| --- | --- | --- |
| AC1 | Recorded `print-check-output.txt` lines 1–4 (four fixtures × 2 languages; boxes_over=0, labels_missing=0, widest 702.0 ≤ 718, PDF ≤ 566.9); task053 link-rule and box-class tests; reviewer pass 2. Tester's fresh run blocked by the shell allowlist. | PASS on recorded evidence; direct tester rerun not done |
| AC2 | task053 `test_the_print_rules_hide_only_the_screen_link_and_the_delete_form_stays_out_of_the_page_flow`; recorded text_missing=0, labels_missing=0; no template change. | PASS |
| AC3 | Recorded `fixture_ii_9m` en/sw plus 8 other fixtures all OK; no template change, so page order/breaks/repeated top block are unchanged; task026/027/029/030 pins pass in the full suite. | PASS |
| AC4 | task053 `test_the_english_few_home_chickens_line_says_their_day_and_the_swahili_is_unchanged`, `test_no_english_step_2_wording_entry_says_his_day`, `test_the_reading_table_and_its_generator_carry_the_new_english_line`; all pass. | PASS |
| AC5 | Full suite includes the unchanged `tests/test_planner_house_view.py` 360 px check; no template change. | PASS |
| AC6 | Full suite 2744/0/5; task tests 426/0/0 including NFR-006; head CI 49273299588 success (pytest step success); base 49235894502 success; diff only the approved files; no existing test changed. CI skip counts not visible (expected 7 = 7; no new skip marker). | PASS for suite/CI conclusion; skip comparison unverified |
| AC7 | task031 `test_ac7_a_confirm_makes_no_outbound_connection` passed (4 fixtures × en/sw); diff scan finds no key/token/password/address; evidence and fixtures are made up. | PASS |

**Blocked checks:** the stand-alone print measurement command in the task prompt is not in this run's tester
bash allowlist; it was denied, so AC1–AC3 were not independently re-measured. The lead must accept the
recorded head evidence or grant the command and re-run. The CI base/head skip counts were not visible in the
truncated log; the head run and its pytest step are green, and the expected counts are 7/7.
