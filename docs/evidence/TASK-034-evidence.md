# TASK-034 evidence (T-054, I-002): the drawing restyle

Made-up data only (CON-004). Base-sha b44fb93. Pass 2 (review pass 1, findings 1 to 11) is folded in below; where a figure changed it is the pass-2 figure.
Work by the implementer; every figure below is from the implementer's own run and is
informational: the tester, or the lead in the tester's place (S13), runs the AC2 to AC4 measurements fresh at the task head
(`docs/evidence/TASK-034/run_task034_checks.py`, below), and only the lead ticks outcomes.

## 1. What was built

The house views (`apps/planner/house_view.py`) and the site plan (`apps/planner/site_plan.py`) are restyled as ADR-011 (8) to (8j) fix, to
the look komy found right in SPIKE-013 (`docs/previews/spike-013/bold/`, `5-page-sample-*.png`):

* every face in its own tone with a texture (iron-sheet roof, diamond mesh, block course), soft shading on the roof, a muted green ground
  with a soft shadow, a blue footbath; each face carries its tone as its own `fill` attribute and **no style rule sets a fill on a face**
  (`.ol` sets only a stroke), so SPIKE-013's `.ol{fill:none}` fault cannot hide a face;
* timber only on the three corner uprights, the two eave rails, the ridge line and the door frame; no post, stud or rafter between corners;
* the water tank and the feed-bag stack as two fixed-size symbols below a thin rule, each with its name and `drawing.symbol_not_to_scale`;
  small symbols inside the sized feed-store, water-point and water-tank rectangles on the site plan;
* bold part names, 14 px labels (the italic lines too), face outlines 2.2, timber 4 and 3.4, labels in bands above and below the house on
  leader lines (no two overlap), the drawing across the whole width; `drawing.textures_material_only` once per drawing;
* no bird, feeder or drinker; no input, size, position, dimension, label text or threshold changed;
* **every delivered dash pattern is as delivered** (review finding 1, and the lead's ruling after it): `.dash` (3a) `5 3`, the extension lines `.ext` `1.5 2` and the site plan's footbath
  strip `.strip` `3 2`, each as at Base-sha. Pass 1 had `6 4`, `2 2.5` and `4 3` and said no rule changed. Pinned: `test_xiii_...` asserts `.dash` `5 3` and `.ext` `1.5 2` (with `6 4` put back it
  fails on 12 fixtures), and `test_the_site_plans_footbath_strip_keeps_the_delivered_dash_pattern` asserts `.strip` `3 2`. The colour and weight of the dashed lines are the restyle's, which ADR-011 (8) allows;
* **the roof tone is darker than at pass 1** (`#1c2125` base, strokes `#12161a`; the shared roof pattern of the house views and the site plan; pass 1 had `#353c43`), so that the printed greys of the roof and the
  dwarf wall's far face are at least 10 apart (section 6). Still the iron-sheet grey of (8a); no other tone, shading or texture changed;
* the step 2 print layout: one column; the 3D views first, then the site plan (see section 9).

Three new made-up, unapproved wording entries in `apps/planner/wording.json` (section 8).

## 2. The fixtures measured (AC3's list)

`tests/planner_task034_fixtures.py` lists every made-up drawing fixture the suite holds; the new checks
(`tests/test_planner_task034.py`) and the browser script take that list, and guard tests fail if the suite holds a fixture that is not in it.

The guard (review finding 4) covers every fixture module of `tests/` that can hold a drawing, and lists the rest with the reason
(`test_every_fixture_module_that_can_hold_a_drawing_is_taken_by_the_guard`): in the guard are `planner_house_view_fixtures`,
`planner_task029_fixtures` and `planner_task034_fixtures` (the three that make or list drawings; the first two are checked by
`test_the_suite_holds_no_drawing_fixture_the_checks_do_not_take`); out of it, each with its reason in the test: `planner_fit_fixtures` (fit-engine land and
floor inputs, never sent through Confirm), `planner_house_parts_fixtures` (house-parts tables, used by the drawing fixtures), `planner_money_fixtures`
(money arithmetic), `planner_task028_fixtures` (comparison tables) and `planner_plan_fixtures` (the plan answer sets). The last is covered by a name
scan: for every `tests/test_planner_*.py` that contains a Confirm address, every plan name of the plan fixtures it mentions must be one of the plans
measured. That scan found `small_flock` and `land_too_small` (now added); the one other name it meets, `flock_start_day_old_chicks`, is an engine call in
`test_planner_task028.py` (no page) and is excluded in the test with that reason. A new module that makes a drawing, or a new unlisted module, fails the guard.

* 23 plans, each as a whole step 2 page in English and Swahili (46 pages), and the drawing samples below: 156 drawings in all (60 site plans, 96 house views): `fr002_example`, `broilers_only`, `kienyeji_only`, `layers_and_broilers`, `three_types`,
  `feet_answer`, `broilers_in_feet`, `wide_house`, `water_none_a` (TASK-029 fitting plans); `short_single_metres`, `short_single_feet`,
  `short_mix_metres`, `short_mix_feet`, `short_land_and_money` (land-short far-too-small plans); `money_only_short`; `large_flock`;
  `largest_mix`; `spike_013_mix` (SPIKE-013's mixed plan of three types: 200 layers in a 17 m by 3 m house, 200 broilers, 100 kienyeji; it is the
  `three_types` plan, whose layers house is the SPIKE-013 sample's house, checked by `test_spike_013s_mixed_plan_has_the_sample_houses`);
  `fixture_i` (ADR-011 (7) (i), the layers ridge "no source"); `fixture_ii_3m`, `fixture_ii_9m` ((ii), the eave "no source" at 3 m and 9 m);
  `small_flock` and `land_too_small` (pass 2, review finding 4: plans that other kept test files send through Confirm to a step 2 page, TASK-028 and TASK-030).
* 42 drawing samples of their own (the house-view samples of T-045: the eight smallest and largest by language and unit; fixture (i); fixture
  (ii) at 3 m and 9 m; the two fallback forms; the smallest and the largest house of each of the three types in both languages; the site
  plans of TASK-029), each wrapped in the step 2 page's own stylesheet and drawing block for the browser run.
* Case 3 (ADR-011 (4), the top line and, where the land is short, the drawing line) fixtures, read from the plan's `case`: `short_single_metres`,
  `short_single_feet`, `short_mix_metres`, `short_mix_feet`, `short_land_and_money`, `money_only_short` (the land-short drawing line only on the
  first five, as the design says). Their printed drawing page carries the top line (checked in the PDFs).

## 3. AC1: geometry equals Base-sha

`tests/fixtures/task034_base_geometry.json` holds what the drawing at Base-sha b44fb93 says, recorded by `record_base_geometry.py` from a
`git archive` of Base-sha (the drawing code at Base-sha; the fixture lists are the head's). `test_iv_...` takes each of the 156 drawings (148 at pass 1, plus the 8 of the two new plans) and compares: every label's
words (all size labels, part names, legend rows, scale text), every dimension's text and its drawn length divided by the drawing's stated scale,
every face outline and timber/dashed line length divided by the scale, every site-plan rectangle's stored position and size, the land outline,
the scale bar; the tolerance is the existing VER-034 one (0.02 drawing units, plus a coordinate's rounding) converted to metres. Result: 156 of 156 equal (the 148 recordings of pass 1 are unchanged in the JSON; the 8 new ones were recorded the same way).
`test_v_...` checks the only drawn objects the look adds (a ground and its shadow, shading and the door frame's timber on a shape already drawn, the two symbols;
on the site plan symbols inside their sized rectangles), `test_vi_...` the two fixed lines once, in the page's language, `test_vii_...` no bird, feeder or drinker.
The drawing's stated scale is larger than at Base-sha (bigger); no size changes, because every length is compared divided by it.

## 4. AC2: the fill in effect (browser, computed style) and its control run

`measure.js` reads `getComputedStyle(face).fill` for every `polygon[data-face]` of every house view and every land, house and place of every site
plan, on screen and in print media: **0 faces with fill none or transparent** in 312 drawing measurements (156 drawings, screen and print). It
reads every stylesheet rule that sets a fill: none matches a face, none matches a label or an outline. The control run adds the rule `svg.house-view .ol{fill:none}` (SPIKE-013's
fault) and re-reads: it hides **5 faces or more on every one of the 192 house-view measurements** (the check is therefore not vacuous: the control run fails it).
`test_viii_...` repeats the check from the SVG text for all 156 drawings (the fill attribute, no stylesheet rule on a face, the control rule hides every `.ol` face; review finding 6: the
`fill-opacity:0` line, which could never match the SVG's attribute syntax, now reads each face's own `fill-opacity` attribute and `style`, and fails on 0).
Patterns (`test_xi_...`, and the browser run): each pattern is defined once per drawing, holds no text or number, and has the same tile size in every
drawing, whatever the scale (roof 6 x 6, mesh and door 7 x 7, block 12 x 8; the site plan's roof 6 x 6). Symbols (browser run): the tank is 52.0 x 84.5 and the bags
68.0 x 45.0 drawing units in every house view (one size), carry no text or line of their own, and overlap neither the house, a dimension line nor a label (0 clashes).

## 5. AC3: 360 pixels, screen (measured in Chromium, device scale 1)

| Measure | Result over all fixtures (screen, 360 px) |
| --- | --- |
| drawings measured | 156 (96 house views, 60 site plans) in 88 fixtures (46 pages, 42 samples), English and Swahili |
| label overlaps, clipped labels, leader ends inside a label | 0 / 0 / 0 |
| sideways scroll (page scroll width) | 360 (never wider) |
| house view across the content width | every house view's box is 360 px of 360 (ratio 1.00) |
| smallest label (rendered px) | 14.0 |
| part names bold | every one (weight 700) |
| smallest face outline / smallest timber line (rendered px) | 2.20 / 3.40 |
| fixtures not measured | 0 (the run fails on one; `test_the_suite_holds_no_drawing_fixture_the_checks_do_not_take`) |

The drawing block of each page and a screenshot of each fixture are produced by the run (`shots/`, 88 JPEGs); 16 of them for komy are in
`docs/evidence/TASK-034/screenshots/` (the six chosen plans and the smallest layers and largest kienyeji house, English and Swahili).

## 6. AC4: A4 print with 1 cm margins

| Measure | Result over all fixtures (print) |
| --- | --- |
| drawings measured in print media at the printable width (718 px) | 156 |
| label overlaps, clipped labels, leader ends in a label | 0 / 0 / 0 |
| (xiv) **box check**: house-view SVG box against the content width | ratio 1.00 for every house view. This is a check of the SVG element's box, which the print CSS (`width:100%`) makes the content width; it cannot fail, and it is not a measure of the picture (review finding 2) |
| (xiv) **ink**: the painted drawing's width over the content width (named figure, measured, not gated) | house views **0.476 to 0.622** (mean 0.590): 326 to 426 px of the 686 px the figures column spans (the printable 718 px less the page's 1 rem side padding); the viewBox as drawn is 0.490 to 0.643 of it. Site plans 0.822 to 0.975. On screen, for comparison: house views 0.956 to 0.970, site plans 0.975 |
| smallest label (rendered px, scale included) | 13.08 |
| smallest face outline / smallest timber line | 2.06 / 3.18 |
| boxes or drawings past the printable width | 0 |
| black labels on a white halo | every label (computed fill rgb(0,0,0), stroke rgb(255,255,255)) |
| dim, extension, site dimension strokes | black; every dashed part dashed |
| the printed PDF (88 of them): the build-from line on exactly one page, with the warning, the structure note and the county note, no other section, and the case 3 top line (and the land-short line) | all as required |

The lead's ruling (task file, Decisions log) keeps the literal reading of (xiv) in print: the house view's SVG spans the content width. The ink figure above is what the
reader sees: the house view is about twice as tall as wide, A4 portrait with the fixed texts holds it at most 22.6 cm high, so the picture is about 60 per cent of the width
at best. komy sees the printed pages at the look confirmation and can refuse under S12.

**(ix) The grey values, on the printed greyscale (review finding 3): the rule holds.** The run probes, in Chromium's print layout, the points inside each face of each house view where that face
is the topmost thing (at least 3 px from the face's edges and from any other face's edge, 3 px clear of every line and leader dot; the face's own shading counts), finds the printed page from the view's own words in the printed PDF
(`pdftotext -bbox`, at least 18 words agreeing), refines the offset to where each face's pixels agree best (at most 3 px across and 24 px down; found 0 to 3 and 0 to 10, because the words' boxes sit above the glyphs by a few pixels), and reads
the grey value of the greyscale rendering of that PDF page (`pdftoppm -gray`, 96 dpi, 1 pixel per CSS pixel) at each point. The kept PNGs in `grey/` are the same pages at 45 dpi. Formula for the base tones (and poppler's own for the pixels):
`grey = (0.299 R + 0.587 G + 0.114 B) / 255 x 100`. An alignment is accepted only if at least 90 per cent of a view's points land on printed ink (in the run: all of them). The value of a face is the mean of its pixels (the median is in
`output/run-results.json` beside it). "The dwarf wall" is both its faces: the lit face and the far face are each compared with every other tone, and only with each other not (they are the two faces of one wall; far is darker than lit).

| Tone | Base colour | Base grey | Printed grey, range over the printed house views (mean) | Printed views |
| --- | --- | --- | --- | --- |
| roof | #1c2125 | 12.5 | 22.6 to 23.2 (23.1) | 84 |
| dwarf wall, far face | #69655b | 39.6 | 34.6 to 35.8 (35.0) | 96 |
| dwarf wall, lit face | #7a7569 | 45.9 | 40.1 to 41.1 (40.4) | 96 |
| ground | #86a170 | 57.8 | 53.8 to 58.0 (57.7) | 96 |
| end wall | #dde2d6 | 87.5 | 76.6 to 77.8 (77.6) | 88 |
| side wall | #fdfbf4 | 98.4 | 89.6 to 90.7 (90.3) | 88 |

Nearest printed pairs over all 96 printed views (threshold 10; every other pair is further apart): **dwarf wall far face and roof 11.4**, end wall and side wall 12.5, dwarf wall lit and ground 12.9, ground and
dwarf wall far face 18.1. **0 of 96 printed views have a pair under 10.** On base tones the nearest pair is 10.8 (end wall and side wall). The fixture (i) and (ii) views have fewer tones (the no-source parts have no fill).
Gate: `run_task034_checks.py` fails a view with any pair of its solid faces under 10 on the printed values; the run reports 0 failures. History: pass 2's first measurement used an offset that was a few pixels out and read the
neighbouring outlines into the faces, which wrongly showed 88 of 96 views failing; the refinement above corrects it. On the right offset only the roof against the far face of the dwarf wall was close (5.1 to 5.6 apart), and the roof tone was darkened
within (8a) to fix that. `tests/test_planner_task034.py::test_ix_...` (base tones) says in its docstring that the printed values are gated by the run.

A greyscale rendering of the printed drawing page of 12 fixtures is in `docs/evidence/TASK-034/grey/` (the run writes all pages of all 88 PDFs).
Per-measurement figures: `docs/evidence/TASK-034/output/measurements.json` (312 rows, the ink figure and the base greys in each) and `run-results.json` (`printed_grey`: every printed view's values, medians and pixel counts; `ink`).

## 7. AC5: weight

Every drawing is at most 300 KB (largest: the Swahili fixture (ii) 3 m house view, 15,148 bytes; the largest site plan 14,498 bytes) and loads nothing
outside (`test_ac2_each_sample...`, `test_the_site_plan_is_small...`, and the resource scan of `test_planner_task029`/`031`). Weights beside Base-sha
(`output/drawing-weights-base.json`, `drawing-weights-head.json`, all 156 drawings): house views 5,011 to 10,780 bytes at Base-sha, 9,640 to 15,148 at the head; site plans 4,843 to 12,574
at Base-sha, 6,352 to 14,498 at the head.

The step 2 page without its drawing (at most 100 KB), the real pages through Confirm (`test_planner_task031.py`'s WEIGHT lines), English / Swahili:

| Fixture | Page without drawing, Base-sha | Page without drawing, head | Drawing, Base-sha | Drawing, head |
| --- | --- | --- | --- | --- |
| largest_mix | 23,576 / 25,326 | 23,742 / 25,492 | 42,454 / 43,162 | 58,952 / 60,110 |
| large_flock | 14,639 / 15,618 | 14,805 / 15,784 | 17,250 / 17,500 | 23,745 / 24,230 |
| short_land_and_money (far too small) | 15,285 / 16,256 | 15,451 / 16,422 | 15,524 / 15,720 | 22,367 / 22,744 |
| short_mix_feet | 23,754 / 25,492 | 23,920 / 25,658 | 36,300 / 36,993 | 53,024 / 54,168 |
| three_types | 23,184 / 24,940 | 23,350 / 25,106 | 35,841 / 36,549 | 52,811 / 54,061 |

The restyled CSS adds 166 bytes to the page. Largest page without drawing: 25.7 KB.

## 8. AC6: the three new lines (for komy's reading)

In `apps/planner/wording.json` beside the other `drawing.*` lines (the step 2 wording file cannot hold them: the kept TASK-028 tests require every key there to start `comparison.` or `roadmap.`; and the Swahili symbol line avoids the word kipimo, because the kept TASK-028 test reads every rendered step 2 page for the dose word list, which holds it), made up and unapproved (the list's `"status": "unapproved"`). komy, or a Swahili speaker komy
trusts, reads each Swahili line beside its English line, the first two seen in place on the restyled drawing at 360 pixels (screenshots in
`docs/evidence/TASK-034/screenshots/`, for example `page-spike_013_mix-en.jpg` and `-sw.jpg`), and records each as natural and the same, or wrong.

| Key | English | Swahili (made up, unchecked) | Where it shows | komy's reading |
| --- | --- | --- | --- | --- |
| `drawing.textures_material_only` | Textures show the material only, not sizes or counts. | Michoro ya uso inaonyesha aina ya kifaa tu, si vipimo wala idadi. | once at the foot of each drawing | not yet read |
| `drawing.symbol_not_to_scale` | Symbol only, not to scale. | Alama tu, si ukubwa halisi. | beside each symbol (and once under the site plan's legend) | not yet read |
| `picture.band_not_your_size` | Picture only: not your size or number of birds. Build from the measured drawing below. | Picha tu: si ukubwa wako wala idadi ya ndege wako. Jenga kutoka kwenye mchoro uliopimwa hapa chini. | on no page (SLICE-012 shows it) | not yet read |

The English lines are the ones the design gives (ADR-011 (8b), (8f); the band line is the one komy read in Q-193's answer). The symbols are named by lines
already in the list: `drawing.water_tank` ("Water storage tank") and `element_feed_store` ("Feed store"). The automated page check
(`tests/test_planner_task034_band.py`): no step 1 form, no step 1 plan page and no step 2 page, in either language, holds the band line; no template or
module names its key. **For komy's look confirmation (review finding 11):** on the site plan the symbol line `drawing.symbol_not_to_scale` shows once, under the legend, for
the symbols in its sized rectangles, not once beside each symbol; each house view has it beside each of its two symbols. If AC1 (vi)'s "once beside each symbol" is meant to cover the site plan too,
that is a change for the lead to rule on. The existing TASK-031 reading table (`docs/slice-010-reading-table.md` and its generator, and its 118 rows) is unchanged.

## 9. Findings the lead should know

1. **Print: the drawing's own width.** The house view is about twice as tall as wide, and the step 2 print rules keep the drawing on its own page with its fixed texts
   (kept test `test_ac3_...`). A4 portrait cannot hold a 19 cm wide view of that height (about 38 cm) on a page with the fixed texts. The print rule is
   `.drawing svg{max-height:22.6cm}` with the SVG box at the whole content width: the box spans the content width (the measured ratio is 1.00),
   the view inside it is drawn at the largest size that fits a page, 336 to 441 px wide, so every label is at least 13.08 px and every outline and timber
   line at least 2.06 and 3.18 px, but the drawing itself does not fill the content width in print (the ink figure of section 6: 0.476 to 0.622 of the figures column; the lead keeps the
   literal reading, and the run's check is called a box check). If komy or the reviewer reads (xiv) as the
   drawn picture spanning the content width in print, it cannot be met on A4 portrait without the drawing leaving its page (S12): a return to the lead.
2. **Print order.** In print the 3D views come before the site plan (`order` on the site plan's cell), so the first view sits on the page with the fixed texts (the kept test
   needs a house-view label on that page) and the site plan follows on its own page. Screen order is unchanged.
3. The site plan's left margin (`LEFT`) is 26 instead of 22 so the 14 px land-width label does not touch its dimension line; every stored position and size is
   unchanged (the geometry check divides by the new scale).
4. Where the new fixed texts sit: the water tank and feed store are named from the existing wording, not by a new key.
5. The fallback form (`fallback=True`, not reached from any page) is restyled too, its part names bold, and carries the symbols and the textures line.

## 10. Tests changed (each named with the property it checked and the test that now covers it)

| File and test | Change | Property checked | Covered now by |
| --- | --- | --- | --- |
| `tests/test_planner_house_view.py::test_ac2_each_sample_is_at_most_300_kb_and_loads_nothing_outside` | the "only url() is #hv-mesh" line lists the restyle's inline defs | every `url(...)` points to a pattern, filter or gradient defined in the same SVG | the same test; `test_xi_...` |
| `...::test_ac1_fixture_i_a_no_source_ridge_...` | the `#c98f4f` line names the roof and shading classes | the no-source part's faces carry no face fill | the same test; `test_xiii_...` |
| `...::test_ac3_no_two_labels_overlap_...` (with `MEASURE_JS`, its sample list, its count) | helper counts the symbols' labels and fixed lines apart (`extraTexts`) and still measures them for overlap; the type samples are added; `12 + 4 + 14` becomes `12 + 4 + 14 + 12` | no overlap, none clipped, no leader end in a label, at 360 px, for the new fixtures too | the same test; the stand-alone run |
| `tests/test_planner_site_plan.py::test_fixture_ii_a_no_source_eave_...` | the two colour lines name the face classes (`roof`, `sh`; `blk`, `blkd`); the dwarf-wall line also asserts every dwarf-wall polygon carries a fill that is not `none` (pass 2, finding 5) | no-source parts carry no face fill; the dwarf wall is solid and filled | the same test; `test_xiii_...` |
| `...::test_the_views_style_is_scoped_to_its_own_svg_and_its_pattern_id_can_be_made_unique` | the id assertions list the eight inline defs | every id made unique by its `uid`; two views differ only in their ids; every rule scoped | the same test; `test_xi_...` |
| `...::test_the_site_plan_is_small_standalone_scoped_and_names_nothing_structural` | `"url(" not in markup` becomes: every `url(...)` points to the site plan's own pattern | standalone, no outside resource | the same test |
| `tests/test_planner_task029.py::test_the_print_rules_put_the_drawing_on_its_own_page_...` | the `grid-template-columns:1fr 1fr` line and the `max-width:360px` line | one full-width column in print; the drawing's width is the content width on screen | the same test |

Not changed: the `hv-mesh-` id count of `test_three_views_on_one_page_...` (the restyle's other ids use other prefixes, so it still counts 3). Fixture helpers
gained `type_samples()` (`tests/planner_house_view_fixtures.py`) and `SPIKE_013_MIX` (`tests/planner_task029_fixtures.py`); no existing fixture name or value changed. The new fixture list
`tests/planner_task034_fixtures.py` gained `OTHER_STEP2_PLANS` (`small_flock`, `land_too_small`) in pass 2.
New files: `tests/test_planner_task034.py`, `tests/test_planner_task034_band.py`, `tests/planner_task034_fixtures.py`, `tests/planner_task034_geometry.py`,
`tests/fixtures/task034_base_geometry.json`, and this folder.

## 11. How to run the measurements fresh (S13)

```
NAKURU_ENV_FILE=... NODE_PATH=/opt/node22/lib/node_modules python docs/evidence/TASK-034/run_task034_checks.py OUTDIR
```
Needs Node with Playwright and Chromium, and poppler's `pdftoppm` and `pdftotext` (the pass-1 run used both). Exit 0 and `failures: 0` in `OUTDIR/report.txt` is a pass; any failed check or unmeasured fixture exits 1.
The implementer's pass-2 run, fresh: 88 fixtures, 156 drawings, **0 failures** (`output/run-report.txt`).
`report.txt` also prints the ink figures and the printed grey ranges; `OUTDIR/grey/` holds the 45 dpi PNGs of every printed page, `OUTDIR/grey_measured/` the 96 dpi pages the values are read from.
`record_base_geometry.py` and `drawing_weights.py` are the Base-sha recorders.

## 12. Full suite

`NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db -o addopts=""` at the pass-2 head (implementer's own run, informational): **3727 passed, 5 skipped** in 22.6 minutes (pass 1: 3677 passed, 5 skipped; the 50 more
tests are the two new plans' parametrised cases, the new guard and the strip's dash pin; this environment has Node and Chromium, so the one browser test runs; no new skipped test). The browser run of section 11 is not part of the suite (CI has no Chromium); it passes (exit 0, 0 failures).

## Test run (tester)

### Run 1 — 2026-12-15 (tester pass 1, head 0372ec06920142253929b48e5c2a2961a51659b4)

- Clone `/home/user/nakuru-poultry-platform`, branch `t-054-drawing-restyle`; `git rev-parse HEAD` = `0372ec06920142253929b48e5c2a2961a51659b4`; `git status --porcelain` empty (clean).
- Full suite: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""` → **3727 passed, 0 failed, 5 skipped, 0 errors** in 1321.57 s (0:22:01). The 5 skips are the pre-existing opt-in/timed runs; the one browser test ran and passed locally.
- S13 fresh browser run: `cd /home/user/nakuru-poultry-platform && NAKURU_ENV_FILE=/home/user/nakuru-ci.env NODE_PATH=/opt/node22/lib/node_modules /home/user/.venvs/nakuru/bin/python docs/evidence/TASK-034/run_task034_checks.py /home/user/claude30/.agent-pipeline/logs/T-054/fresh-run` → **BLOCKED**: shell refused it (`Permission denied: shell`, permission.rejected); no `fresh-run` output was produced. The implementer's recorded run of section 11 remains informational and does not pass AC2 to AC4 (S13).
- CI: `gh run list --repo solaeg-art/kenya-poultry --branch t-054-drawing-restyle` head run **49420002058** (push, headSha `0372ec06920142253929b48e5c2a2961a51659b4`), conclusion **success**, job 152117611476; log summary **3725 passed, 7 skipped in 1620.23s (0:27:00)**. Base CI run 49287580205 skipped 7; head skipped 7: no new skipped test.
- Diff: `git -C /home/user/nakuru-poultry-platform diff --stat b44fb93 HEAD` → 52 files, all in the spec's files in scope; `apps/core`, `apps/numreader`, models and migrations untouched; no dependency/config/CI change; no key, token, password or address. Changed existing test lines only the allowed ones: `tests/test_planner_house_view.py` (i)–(iii), `tests/test_planner_site_plan.py` (i)–(iii), `tests/test_planner_task029.py` (ii); fixture helpers gained only new names (`type_samples()`, `SPIKE_013_MIX`); kept tests otherwise unchanged.
- Reviewer routings: pass 1 finding 10 (reviewer's patch omitted the Base-sha geometry JSON and measurements.json; fresh AC2–AC4 run and CI are the tester's, S13) — `test_planner_task034.py::test_iv...` ran and passed over all 156 drawings against the recordings; CI and full suite recorded above; fresh browser run BLOCKED as above. Pass 2 finding 14 (accepted known limit): the guard's plan-name scan in `test_every_fixture_module_that_can_hold_a_drawing_is_taken_by_the_guard` sees only quoted literal names from `planner_plan_fixtures`' AC1/AC2/AC3 lists in Confirm-reaching `test_planner_*.py` files; names via variables, dynamic construction or other lists would not be seen. Noted as a known limit per the lead.
- **Tests authored by:** implementer this task (`tests/test_planner_task034.py`, `tests/test_planner_task034_band.py`, new fixture/geometry helpers); kept tests pre-existing.
- Failures with reproduction steps: none in the suite/CI; only the S13 fresh browser run is BLOCKED by the shell refusal of the exact command above.

| AC | Covering test or evidence | Result |
| --- | --- | --- |
| AC1 | `test_planner_task034.py` `test_iv_...` (156/156 geometry equal to Base-sha), `test_v_...`, `test_vi_...`, `test_vii_...`, `test_x_...`, `test_xiii_...`; kept house-view/site-plan tests; all passed | pass (tester suite/evidence); note site-plan shared symbol line (finding 11) routed to komy |
| AC2 | suite `test_viii_...`, `test_xi_...`, `test_xii_...` passed; fresh browser computed-style fill and control run required (`run_task034_checks.py`) | BLOCKED — fresh run refused by shell; implementer's recorded run only, not accepted under S13 |
| AC3 | suite browser test `test_ac3_no_two_labels_overlap_...` ran at head and passed (360 px, its fixture set); full 156-drawing standalone fresh run required | BLOCKED for fresh standalone run; implementer's recorded run only (0/0/0, scroll 360, min label 14.0, outlines 2.20, timber 3.40) |
| AC4 | suite `test_ix_...` (base tones) passed; fresh A4 print and printed-grey run required | BLOCKED for fresh run; implementer's recorded run only (box 1.00, ink 0.476–0.622, printed greys nearest pair 11.4 vs gate 10, 0/96 under 10) |
| AC5 | suite weight/resource tests (`test_ac2_each_sample...`, `test_the_site_plan_is_small...`, TASK-029/031 WEIGHT lines) passed; evidence section 7 weights beside Base-sha; largest drawing 15,148 bytes, largest page without drawing 25.7 KB | pass |
| AC6 | `test_planner_task034_band.py` passed (three lines in wording, unapproved; band line on no page, template or module); komy's reading and look confirmation | OPEN — owner item before merge (findings 11 and 12 routed) |
| AC7 | full suite 3727 passed/5 skipped; CI 49420002058 success 3725 passed/7 skipped (base 7); diff in scope; allowed test lines only; no new skip; no secrets; S13 fresh browser run clause | pass on suite/CI/diff; S13 clause BLOCKED |

**ACs with no covering test:** none; the fresh S13 browser proof for AC2–AC4 is blocked, not uncovered.
