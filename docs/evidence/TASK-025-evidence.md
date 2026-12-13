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
and both ends of every leader line are tested against every text box. Counts below are 0 = good.

| Sample | SVG weight (limit 300 KB) | Text labels | Leader lines | Overlapping pairs | Clipped | Leader ends inside a label | Screenshot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `smallest-en-metres` | 8808 bytes (8.6 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-en-metres-360px.png` |
| `smallest-en-feet` | 8827 bytes (8.6 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-en-feet-360px.png` |
| `smallest-sw-metres` | 9019 bytes (8.8 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-sw-metres-360px.png` |
| `smallest-sw-feet` | 9038 bytes (8.8 KB) | 14 | 14 | 0 | 0 | 0 | `smallest-sw-feet-360px.png` |
| `largest-en-metres` | 8788 bytes (8.6 KB) | 14 | 14 | 0 | 0 | 0 | `largest-en-metres-360px.png` |
| `largest-en-feet` | 8810 bytes (8.6 KB) | 14 | 14 | 0 | 0 | 0 | `largest-en-feet-360px.png` |
| `largest-sw-metres` | 8999 bytes (8.8 KB) | 14 | 14 | 0 | 0 | 0 | `largest-sw-metres-360px.png` |
| `largest-sw-feet` | 9021 bytes (8.8 KB) | 14 | 14 | 0 | 0 | 0 | `largest-sw-feet-360px.png` |
| `fixture-i-en` | 8662 bytes (8.5 KB) | 13 | 13 | 0 | 0 | 0 | `fixture-i-en-360px.png` |
| `fixture-i-sw` | 8951 bytes (8.7 KB) | 13 | 13 | 0 | 0 | 0 | `fixture-i-sw-360px.png` |

Resource scan (test `test_ac2_...`): every SVG has no image, script, font file, link or outside address;
the only address is the SVG namespace name, and the only `url(...)` is the inline mesh pattern.

The checks are automated tests in `tests/test_planner_house_view.py` (the browser test is skipped where
Node, Playwright or Chromium is missing). The test also reads every label and drawn height back from the
SVG: each size label equals the stored value in the unit (feet with one decimal), each drawn height equals
the stored value times the one drawing scale, no beam, post, foundation, spacing or strength word appears,
and the only numbers on a drawing are its size labels.

## 4. The not-to-scale part (fixture (i))

The ridge height is "no source" in the made-up copy. Following ADR-011 (3a): the roof and the ridge are
dashed outlines with no fill, the two gable edges that depend on the ridge are dashed, no dimension line and
no number is drawn for the ridge, and the ridge and the roof are each named with the line
`drawing.part_not_to_scale`. The ridge is drawn at the fixed placeholder (2.95 m at a 3 m width; read back
from the drawing in the test). The other six size labels are kept. See `fixture-i-en-360px.png` and
`fixture-i-sw-360px.png`.

## 5. Reading table for the new Swahili wording (AC7, before merge)

Every entry below is new, made up and unapproved; the Swahili is unchecked. komy (or the product-owner's
reader) marks each Swahili line beside its English line. Nothing is marked yet.

| Entry | English | Swahili | Natural and the same? (komy) | Date |
| --- | --- | --- | --- | --- |
| `drawing.part_roof` | Roof | Paa | | |
| `drawing.part_ridge` | Ridge | Kigongo | | |
| `drawing.part_frame` | Frame | Fremu | | |
| `drawing.part_mesh_walls` | Mesh walls | Kuta za wavu | | |
| `drawing.part_dwarf_wall` | Dwarf wall | Ukuta mfupi | | |
| `drawing.part_mesh_door` | Mesh door | Mlango wa wavu | | |
| `drawing.part_footbath` | Footbath | Bafu la miguu | | |
| `drawing.size_eave_height` | Eave height | Urefu wa kingo za paa | | |
| `drawing.size_ridge_height` | Ridge height | Urefu wa kigongo | | |
| `drawing.size_dwarf_wall_height` | Dwarf-wall height | Urefu wa ukuta mfupi | | |
| `drawing.size_door_width` | Door width | Upana wa mlango | | |
| `drawing.size_door_height` | Door height | Urefu wa mlango | | |
| `drawing.size_footbath_length` | Footbath length | Urefu wa bafu la miguu | | |
| `drawing.size_footbath_width` | Footbath width | Upana wa bafu la miguu | | |
| `drawing.part_not_to_scale` | No reliable published figure was found. Not to scale. | Kipimo cha kuaminika kilichochapishwa hakikupatikana. Si kwa kipimo. | | |
| `drawing.house_title` | Drawing of the house | Mchoro wa banda | | |
| `drawing.callout_heading` | Parts of the house | Sehemu za banda | | |

The fallback form (fewer labels and a callout list; ADR-011 (6)) uses only these entries (the callout
heading is the last one). It is built in the code and tested but no fallback sample is made unless komy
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
- `tests/test_planner_house_view.py` alone: all pass, including the Chromium check (12 renders: 10 samples and 2 fallback samples).
- Changed or new files: `apps/planner/house_view.py` (new), `apps/planner/wording.json` (17 new entries, no existing entry changed), `tests/test_planner_house_view.py` (new), `tests/planner_house_view_fixtures.py` (new), this evidence file, `docs/evidence/TASK-025/` (SVG, PNG, PDF). No existing test file is touched; no page, view, template or address names the new code (test `test_ac6_...`); no dependency or CI file changed.
- Where the browser test is not available (no Node, Playwright or Chromium) it skips itself; the skip would then add one skip to a run's count.

## komy's answers (recorded by the lead, 2026-12-13)

- **AC4 (VER-034, product-owner):** komy saw the samples at 360 pixels (PNG) and printed (PDF, one A4 page per language), English and Swahili, metres and feet, plus the dashed fixture (i). Asked "Is this appealing enough to be the drawing we build from?", komy answered **"Yes, build from this"** on 2026-12-13. No fallback was needed.
- **AC5 (VER-015, product-owner):** komy confirmed nothing on the samples reproduces the 14 TikTok images, the 7 labelled pictures or the Ghanaian plan: **"Confirm both (Recommended)"**, 2026-12-13.
- **AC7 (VER-017):** the reading of the 17 new wording lines is still open; it happens before merge.
