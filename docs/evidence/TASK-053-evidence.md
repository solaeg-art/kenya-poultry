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
