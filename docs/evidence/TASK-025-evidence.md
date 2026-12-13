# TASK-025 evidence (SPIKE-010, SLICE-010): the labelled house drawing, a sample for komy to judge

Every size below is made up (CON-004) and comes from the engine's stored outputs
(`types[type].house_parts`, T-046 / TASK-033). Nothing is copied from the 14 TikTok images, the 7
labelled pictures or the Ghanaian plan (CON-005). Plain text, readable on a tablet.
Written by the implementer (Claude senior-dev). komy's answers, the reviewer's and the tester's
results are recorded by the lead; the answer cells below are left empty on purpose.

## 1. Where to look (tablet)

Pictures (PNG at 360 pixels wide, taken at twice the pixel density) and one printed page per language
(PDF) are in `docs/previews/drawing-sample/` and, as a copy, in `docs/evidence/TASK-025/` next to the SVG
files:

- `house-drawing-sample-en.pdf`, `house-drawing-sample-sw.pdf`: the printed page, five drawings each.
- `<name>-360px.png`: one picture per sample (names in section 3).
- `<name>.svg`: the drawing itself.

## 2. Which made-up house rows are "smallest" and "largest"

The house table gives one width per bird type (layers 3 m, broilers 4 m, kienyeji 4 m), and each type has
one set of part sizes (house_parts, version 1, made up and unchecked). The drawing takes the type's stored
parts with the length and width of the house being drawn.

| Design | Plan used to get it from the engine | House drawn | Stored part sizes (m) |
| --- | --- | --- | --- |
| smallest | layers, 20 birds (the fewest a plan may hold) | 2 m long, 3 m wide (the narrowest width) | eave 2.2, ridge 3, dwarfwall 0.6, door width 0.9, door height 1.8, footbath length 1.5, footbath width 0.9 |
| largest | broilers, 5,000 birds | 25 m long (the table's longest), 4 m wide (the widest), 715 birds | eave 2.4, ridge 3.2, dwarfwall 0.6, door width 1, door height 1.9, footbath length 1.5, footbath width 1 |

Each sample shows all seven size labels (not only the smallest house, which the packet required).
Fixture (i) (ADR-011 (7)): a test-only made-up version of house_parts with the layers ridge height
recorded "no source", drawn for the smallest design in metres, English and Swahili.

## 3. The samples, their weights and the 360-pixel overlap check

Chromium (Playwright, no new dependency), 360 pixels wide, scale factor 2. For every text element the
browser's bounding box is compared with every other text element's, and with the picture's edges (clipped),
and both ends of every leader line are tested against every text box. Counts below are 0 = good. The largest samples have 15 text labels: the 14 plus the shortened-length note (section 3a); that note has its own plain line, not a leader of the 14.

| Sample | SVG weight (limit 300 KB) | Text labels | Leader lines | Overlapping pairs | Clipped | Leader ends inside a label | Screenshot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `smallest-en-metres` | 8887 bytes (8.7 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-en-metres-360px.png` |
| `smallest-en-feet` | 8906 bytes (8.7 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-en-feet-360px.png` |
| `smallest-sw-metres` | 9098 bytes (8.9 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-sw-metres-360px.png` |
| `smallest-sw-feet` | 9117 bytes (8.9 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-sw-feet-360px.png` |
| `largest-en-metres` | 9364 bytes (9.1 KB) | 15 | 14 | 0 | 0 | 0 | `largest-en-metres-360px.png` |
| `largest-en-feet` | 9387 bytes (9.2 KB) | 15 | 14 | 0 | 0 | 0 | `largest-en-feet-360px.png` |
| `largest-sw-metres` | 9583 bytes (9.4 KB) | 15 | 14 | 0 | 0 | 0 | `largest-sw-metres-360px.png` |
| `largest-sw-feet` | 9606 bytes (9.4 KB) | 15 | 14 | 0 | 0 | 0 | `largest-sw-feet-360px.png` |
| `fixture-i-en` | 8741 bytes (8.5 KB) | 13 | 13 | 0 | 0 | 0 | `fixture-i-en-360px.png` |
| `fixture-i-sw` | 9121 bytes (8.9 KB) | 13 | 13 | 0 | 0 | 0 | `fixture-i-sw-360px.png` |

Resource scan (test `test_ac2_...`): every SVG has no image, script, font file, link or outside address;
the only address is the SVG namespace name, and the only `url(...)` is the inline mesh pattern.

The checks are automated tests in `tests/test_planner_house_view.py` (the browser test is one test and skips itself, exactly one skip, where
Node, Playwright or Chromium is missing). The test also reads every label and drawn height back from the
SVG: each size label equals the stored value in the unit (one decimal for metres and for feet, ADR-017 (12)), each drawn height equals
the stored value times the one drawing scale, no beam, post, foundation, spacing or strength word appears,
and the only numbers on a drawing are its size labels (and the real length in the shortened-length note).

## 3a. Drawing rules the code makes (not taken from any table)

- **Length cap, `MAX_LENGTH_RATIO` = 1.5.** The house length is not one of the seven labelled sizes. A house longer than 1.5 times its width is drawn 1.5 times its width long, so the heights, door and footbath can keep one true scale and stay legible at 360 pixels (a 25 m house at the same scale would make the eave about 34 pixels high). The largest sample is therefore drawn 6 m long (4 m x 1.5), not its stored 25 m; the smallest (2 m by 3 m) is drawn in full. Heights, door and footbath sizes are always to the one scale.
- **The note (komy, 2026-12-13: "Yes, add the note").** A house drawn shortened carries a length axis along its long wall and, under the picture, the note "Length shortened to fit (real length N)", N being the stored length in the farmer's unit (25.0 m, or 82.0 ft). The note appears exactly when the drawn length is less than the stored length (tests `test_a_house_drawn_shorter_...` and `test_the_samples_carry_the_note_...`: 25 m yes; exactly 6 m, 5.5 m and 2 m no; 6.5 m yes). New wording entry `drawing.length_shortened` (English and Swahili, in the reading table below).
- **Footbath gap, `FOOT_GAP` = 0.3 m.** The footbath is drawn on the ground 0.3 m in front of the door. It is not labelled and no number of it is shown; it only keeps the tray from touching the wall in the picture.
- **Display.** Metres and feet always with one decimal (ADR-017 (12)); feet rounded half up. The footbath tray's rim (0.125 m) and the mesh door's own placement are drawing details with no label.

## 3b. Known limit: only a ridge "no source" is drawn (hand-off to TASK-029)

ADR-011 (3a) fixes one rule for any part with no source (for an eave: the roof and the mesh walls dashed; fixture (ii) is an eave "no source"). This task's AC1 covers fixture (i), the ridge, only. `house_view.render` therefore refuses (ValueError) any other part recorded "no source" (the eave, dwarf wall, door height, and the widths and footbath sizes) instead of guessing a drawing for it, and it keeps the ValueError for now. TASK-029's spec must carry the eave case (fixture (ii)) and the other parts; `fit_tables.placeholders` already works out the placeholder heights for them. Recorded in the task's open questions.

## 4. The not-to-scale part (fixture (i))

The ridge height is "no source" in the made-up copy. Following ADR-011 (3a): the roof and the ridge are
dashed outlines with no fill, the two gable edges that depend on the ridge are dashed, no dimension line and
no number is drawn for the ridge, and the ridge and the roof are each named with the line
`drawing.part_not_to_scale`. The ridge is drawn at the fixed placeholder (2.95 m at a 3 m width; read back
from the drawing in the test). The other six size labels are kept. See `fixture-i-en-360px.png` and
`fixture-i-sw-360px.png`.

## 5. Reading table for the new Swahili wording (AC7, before merge)

Every entry below (18) is new, made up and unapproved; the Swahili is unchecked. komy (or the product-owner's
reader) marks each Swahili line beside its English line. komy read all 18 lines on 2026-12-13 and marked each as below.

| Entry | English | Swahili | Natural and the same? (komy) | Date |
| --- | --- | --- | --- | --- |
| `drawing.part_roof` | Roof | Paa | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_ridge` | Ridge | Kigongo | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_frame` | Frame | Fremu | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_mesh_walls` | Mesh walls | Kuta za wavu | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_dwarf_wall` | Dwarf wall | Ukuta mfupi | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_mesh_door` | Mesh door | Mlango wa wavu | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_footbath` | Footbath | Bafu la miguu | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_eave_height` | Eave height | Urefu wa kingo za paa | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_ridge_height` | Ridge height | Urefu wa kigongo | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_dwarf_wall_height` | Dwarf-wall height | Urefu wa ukuta mfupi | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_door_width` | Door width | Upana wa mlango | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_door_height` | Door height | Urefu wa mlango | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_footbath_length` | Footbath length | Urefu wa bafu la miguu | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.size_footbath_width` | Footbath width | Upana wa bafu la miguu | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.part_not_to_scale` | No reliable published figure was found. Not to scale. | Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. Si kwa kipimo. | Natural and the same: yes (komy); changed after reading: the approved `no_figure` Swahili plus "Si kwa kipimo." (komy: "All fine, reuse approved line") | 2026-12-13 |
| `drawing.house_title` | Drawing of the house | Mchoro wa banda | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.callout_heading` | Parts of the house | Sehemu za banda | Natural and the same: yes (komy) | 2026-12-13 |
| `drawing.length_shortened` | Length shortened to fit (real length [length]) | Urefu umefupishwa ili ulingane (urefu halisi [length]) | Natural and the same: yes (komy) | 2026-12-13 |

The fallback form (fewer labels and a callout list; ADR-011 (6)) uses only these entries (the callout
heading and the shortened-length note are the last two). It is built in the code and tested but no fallback sample is made unless komy
answers no.

## 6. komy's answers (left empty for the lead to record)

| Question | Answer (yes / no) | Date |
| --- | --- | --- |
| AC4: appealing enough to be the drawing to build from (360 pixels and printed, both languages, the not-to-scale view included) | | |
| AC4, only if the first answer is no: the fallback samples, second answer | | |
| AC5: nothing on the samples reproduces the 14 TikTok images, the 7 labelled pictures or the Ghanaian plan | | |

## 7. Checks run by the implementer (informational, not independent test evidence)

- Kept tests first (new wording entries added, no drawing code yet reached): the planner tests (`-k planner`) passed at the T-046 head with the 17 new wording entries in place, so nothing is S10.
- Full suite (`NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest tests -q -rs --create-db -o addopts=""`) at this working tree on top of T-046 head `677d856`: 2011 passed, 0 failed, 5 skipped (the same five opt-in timed and gunicorn runs as T-046's tester run), 859 s. The new test file adds 47 tests (two of them use the browser); none were skipped here.
- `tests/test_planner_house_view.py` alone: all pass, including the Chromium check (12 renders: 10 samples and 2 fallback samples; 48 tests in the file).
- Changed or new files: `apps/planner/house_view.py` (new), `apps/planner/wording.json` (18 new entries, no existing entry changed), `tests/test_planner_house_view.py` (new), `tests/planner_house_view_fixtures.py` (new), this evidence file, `docs/evidence/TASK-025/` (SVG, PNG, PDF). No existing test file is touched; no page, view, template or address names the new code (test `test_ac6_...`); no dependency or CI file changed.
- **Pass 2 (review pass 1 findings, komy's note decision):** F-1 note added and explained (3a); F-2 the two AC3 browser tests merged into one, so where Node, Playwright or Chromium is missing there is exactly one skip (not two), and the earlier "one skip" claim was about the wrong number; F-3 limit and hand-off recorded (3b); F-4 metres always one decimal; F-5 rules stated (3a); F-7 the no-route test now fails only on a route or callback naming `house_view`, `house-view`, `house/view` or `drawing`.
- **CI and the browser test (F-2):** `.github/workflows/check.yml` installs only `requirements.txt` (Python 3.12, no Node setup, no Playwright, no Chromium), so the browser test is expected to skip in CI: one skip above the five at Base-sha. The CI run on head 7efed4c (run 49090871615, success) shows it: 2008 passed, 8 skipped, against 6 skipped at Base-sha and at T-046's head. The two extra skips are the two former AC3 browser tests, so CI has no Playwright or Chromium. After merging them into one test the same CI would show 7 skipped, one above Base-sha (this is a real one-skip increase against "skips as at Base-sha"; the lead decides whether to accept it, or to add a Playwright and Chromium step to the CI file, which is outside this task's scope).
- Full suite pass 2 (same command as above) at this working tree on head 7efed4c: 2012 passed, 0 failed, 5 skipped (the same five opt-in runs; the browser test ran here), 919 s. The local count is 5 because the sixth Base-sha CI skip is the non-root logrotate test, which runs as root here.

## komy's answers (recorded by the lead, 2026-12-13)

- **AC4 (VER-034, product-owner):** komy saw the samples at 360 pixels (PNG) and printed (PDF, one A4 page per language), English and Swahili, metres and feet, plus the dashed fixture (i). Asked "Is this appealing enough to be the drawing we build from?", komy answered **"Yes, build from this"** on 2026-12-13. No fallback was needed.
- **AC5 (VER-015, product-owner):** komy confirmed nothing on the samples reproduces the 14 TikTok images, the 7 labelled pictures or the Ghanaian plan: **"Confirm both (Recommended)"**, 2026-12-13.
- **Shortened-length note (F-1):** komy accepted the note on the new largest samples: **"Yes, looks fine (Recommended)"**, 2026-12-13.
- **CI skip:** komy accepted the one CI skip above Base-sha (the browser test, no Playwright in CI): **"Accept, tester records it (Recommended)"**, 2026-12-13. The tester runs the overlap check locally each time.
- **Wording reading (AC7):** komy read all 18 lines: **"All fine, reuse approved line (Recommended)"**, 2026-12-13. `drawing.part_not_to_scale` Swahili is now "Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. Si kwa kipimo."

## Test run (tester)

- Tester pass 1, 2026-12-13. Head `2b19c8b` on `t-045-drawing-sample`, working tree clean; base for this task is TASK-033 head `677d856` (packet Base-sha `4aedfda`).
- Full suite: **2012 passed, 0 failed, 5 skipped** in 812.66 s (the five opt-in timed/gunicorn runs). The AC3 browser test ran locally with Node, Playwright and Chromium (not skipped).
- Task file: `tests/test_planner_house_view.py` **48 passed, 0 failed, 0 skipped**; AC3 alone passed in 1.90 s (setup 1.78 s, 12 renders).
- CI: run **49093444426** at head `2b19c8b`, **success**, 19m8s; pytest summary **2010 passed, 7 skipped, 0 failed**. 7 = 6 at Base-sha + exactly 1 (the AC3 browser test; CI has no Node, Playwright or Chromium), the skip komy accepted on 2026-12-13.
- Diff `677d856..HEAD`: only the Files in scope plus TASK-033's evidence note; no test present at `677d856` changed; no page, template, config or address reaches `house_view` (AC6 test passes).
- Samples: 10 PNGs 107-149 KB; 10 SVGs 8.5-9.4 KB (all at most 300 KB); the largest samples carry the shortened-length note (25.0 m / 82.0 ft) in English and Swahili; fixture (i) shows the dashed roof/ridge with the not-to-scale line in the PNGs.
- AC1 to AC7: all pass. AC4, AC5 and AC7 are the product-owner records above; AC1, AC2, AC3 and AC6 are the tests and runs above.
- Note: the AC3 leader-end loop covers `line.ld` only, so the shortened note's `line.ln` is not in that loop (its text is checked, and the PNGs show clear space). This model cannot open PDFs, so the two PDF pages were not inspected.
