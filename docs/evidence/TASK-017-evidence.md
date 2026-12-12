# TASK-017 (T-036) evidence: the sizing and fit engine and its made-up tables

- Task: T-036 / I-002 TASK-017 (SLICE-009), branch `t-036-task017`, base `1756d3c5e3c9eb47913f6513d4eab1c386cfd8ad`.
- Data: made-up tables, fixtures and text only (CON-004). Nothing here comes from the 14 TikTok images, the 7 labelled pictures or the Ghanaian plan. No money (that is TASK-018). Nothing reaches a page; the old engine and old tables are untouched and still in use.
- Where things are:
  - Engine: `apps/planner/fit_engine.py` (new). Table reader: `apps/planner/fit_tables.py` (new).
  - Tables: `apps/planner/made_up_tables/`, three files per table: `<name>.csv`, `<name>.sources.csv`, `<name>.approval.csv`.
  - Tests: `tests/test_planner_fit_engine.py`, `tests/test_planner_fit_tables.py`, fixtures `tests/planner_fit_fixtures.py` (all new).

## How the engine works, in plain words

1. Birds per square metre (the lowest number in the table, which is the safer one) give the floor a type needs. A percent is added for brooding, depending on the flock start.
2. A house has the table's width for its type. Its length is its floor divided by the width, rounded up to the table's 0.5 m step, never below the smallest length and never above the largest. If one house of the largest size cannot hold the birds, there are several houses, as few as possible, and the birds are shared as evenly as whole birds allow (the first houses get the one extra bird).
3. The other places (feed store, water point, manure shed, clean entry with footbath) take the table's size for the total birds. Water "none" adds water tanks from the water-storage table. Power "none" gives only warmth methods that need no power.
4. Layout, a fixed rule: houses side by side in the order layers, broilers, kienyeji with a 1 m gap, then a 2 m gap, then one band of places (1 m gaps) set by the ground answer's order, plus the drain strip. The footprint's longer and shorter sides are compared with the land's longer and shorter sides. Feet are converted at exactly 0.3048 m per foot.
5. Case 1: everything asked fits. Case 2: the largest share (the same for every type, each type rounded down to whole birds) that fits with every type at or above 20 birds and above its smallest house. Case 3: no such share; the plan is for the birds asked. For cases 2 and 3 "about X more" is worked for the birds asked: one side over gives "about N m (or ft) wider or longer" with the extra area; both sides over gives the extra area. Amounts are rounded up to a whole metre, foot, square metre or square foot.
6. Every output lists each table read, its version and its fingerprint (sha256 of the file's bytes).

## Table summary (for komy's AC5 reading)

Every value is made up by the implementer for this task. Each table file names itself and its version (all are version 1, "checked: no"). Every row carries low, typical and high ends; a text answer repeats its one answer in all three. The `use` column names the end the engine reads (the safer one). Every row has one made-up source row (source name `made-up-T036`, confidence low, excerpt, not a seller, month 2026-12) and every table has one made-up approval (approver "made-up approver", 2026-12-11, "made up and unchecked") naming the file's fingerprint. No beam, post, foundation or roof figure appears anywhere. No value, label or text was taken from the 14 TikTok images, the 7 labelled pictures or the Ghanaian plan, and no Ghanaian figure is used.

| Table | What it holds (low / typical / high; the end used) |
| --- | --- |
| density | Birds per m2: layers 4 / 5 / 6, broilers 8 / 10 / 12, kienyeji 3 / 4 / 5 (low used) |
| house_sizes | House width (layers 3 m, broilers 4 m, kienyeji 4 m), smallest length (1.5, 2, 1.5 m), largest length (30, 25, 20 m), step 0.5 m |
| flock_start | Extra floor for brooding, percent: layers and kienyeji day-old 10 / 15 / 20, young birds 5 / 8 / 10, ready to lay 0, not sure same as day-old; broilers (day-old only) 5 / 8 / 10 (high used). Brooding weeks: day-old 5 / 6 / 7, young birds 1 / 2 / 3, ready to lay 0, broilers 2 / 3 / 4 (typical used; shown only) |
| ventilation | Opening as percent of house floor by warmth: layers and kienyeji hot 10 / 11 / 12, warm 7 / 8 / 9, cool highland 4 / 5 / 6; broilers 12 / 14 / 16, 9 / 11 / 13, 6 / 8 / 10; not sure takes the hot row (high used) |
| warmth_method | Method per power answer and flock start, named only here: electric_brooder_lamp (mains or solar, day-old; needs power), extra_bedding (young birds), none_needed (ready to lay), deep_bedding_and_cover (day-old with power none; needs no power); not sure follows day-old |
| places | Sizes by total birds (length x width, m): feed store 3x2 (to 500), 4x3 (to 2,000), 6x4 (to 6,000), 8x6 (to 15,000); manure shed 3x2, 4x3, 5x4, 8x5; water point 2x2; clean entry with footbath 2x1 |
| water_storage | Read only for water "none": litres per bird per day (layers and kienyeji 0.2 / 0.25 / 0.3, broilers 0.35 / 0.4 / 0.5), days of storage 2 / 3 / 4 (high used); tank steps 1x1 (to 500 litres), 1.5x1.5 (to 2,000), 2x2 (to 5,000, then more tanks of 2x2) |
| placement | Side and band order of each place per ground answer (flat dry: beside or far; sloping and wet: water upslope, manure downslope; not sure takes the sloping row) |
| drainage | A drainage note key and the width of a shallow drain strip per ground answer: flat 0 m, sloping 0 / 0.5 / 1 m, wet 1 / 1.5 / 2 m, not sure as wet (high used) |
| experience | A roadmap wording key per experience answer; no number |
| layout | Gaps: between houses 1 m, between houses and the places band 2 m, between places 1 m |
| bird_range | Smallest 20 birds, largest 5,000 birds of one type |

The smallest number of birds for a type is 20, or the birds its smallest house holds if that is more: layers 20 (the smallest house holds 18), kienyeji 20 (18), broilers 64.

## Extra-answer summary (for komy's AC6 reading)

The four extra answers act only through table rows, as listed here.

- Flock start (layers and kienyeji: day-old chicks, young birds, ready to lay, not sure; broilers are always day-old): changes the extra brooding floor and so the house length, and the brooding weeks. 100 layers need a 10 m house day-old, 9.5 m young birds, 8.5 m ready to lay; "not sure" is the day-old row.
- Warmth (hot, warm, cool highland, not sure): changes only the ventilation opening. The only warmth methods the tables name are the four in the warmth_method row above; no other method appears, and none is invented for any answer. Day-old chicks with power "none" get deep_bedding_and_cover, which needs no power.
- Ground (flat and dry, sloping, wet after rain, not sure): changes the order and side of the places and the drain strip (a shallow surface drain beside the places) and the drainage note key. No foundation, no raised floor and no other building design appears in any table or output.
- Experience (first time, a few home chickens, kept layers): changes only the roadmap wording key; the tests prove no number changes.

## Fixtures worked by hand

Common answers: water piped, power mains, day-old chicks, warm, flat dry ground, first time. Working for a layer: floor 1 / 4 x 1.2 = 0.3 m2; house width 3 m; length = birds x 0.3 / 3 = birds / 10, rounded up to 0.5 m; the largest house (3 m x 30 m = 90 m2) holds floor(90 x 4 / 1.2) = 300 layers. Broiler: floor 1.1 / 8 = 0.1375 m2, width 4 m, largest house 100 m2 holds 727. Kienyeji: floor 1.2 / 3 = 0.4 m2, width 4 m, largest house 80 m2 holds 200. Footprint: run = house widths + 1 m gaps + 2 m + the widest place (2 m up to 500 birds, 3 m to 2,000, 4 m to 6,000); across = the longer of the longest house and the places band (13 m up to 500 birds: 3+1+2+1+3+1+2; 15 m to 2,000; 18 m to 6,000).

Worked examples:

- 400 layers on 20 m x 10 m: two houses of 200, each 200 / 10 = 20 m x 3 m; run = 3 + 1 + 3 + 2 + 2 = 11, across = max(20, 13) = 20. Footprint 20 x 11: the shorter side is 1 m over, so "about 1 m wider", extra area 1 x 20 = 20 m2. Largest fit: one house of 200 (20 x 3, footprint 20 x 7); 201 birds would need a 20.5 m house. Case 2, 200 layers, share 200/400 = 1/2.
- Same in feet, 66 ft x 32 ft (20.1168 m x 9.7536 m): 11 m is 36.089 ft, 4.089 ft over, so "about 5 ft wider"; area 4.089 x 66 = 269.9, so 270 ft2. Case 2, 200 layers.
- 400 layers on 15 m x 8 m: both sides over; footprint area 20 x 11 = 220 less 15 x 8 = 120 gives 100 m2. Largest fit 150 layers (15 m house): 3/8.
- 400 broilers on 13 m x 9 m: one house, 400 x 0.1375 / 4 = 13.75, so 14 m x 4 m, footprint 14 x 8; the 14 m is 1 m over the 13 m side: "about 1 m longer", area 1 x 9 = 9 m2. Largest fit: 378 broilers (51.975 / 4 = 12.99 so 13 m; 379 gives 13.5 m). Case 2.
- 300 kienyeji on 15 m x 10 m: two houses of 150, each 60 / 4 = 15 m x 4 m; run 4 + 1 + 4 + 2 + 2 = 13, across 15; footprint 15 x 13, "about 3 m wider", 3 x 15 = 45 m2. One house of 150 (15 x 8) fits; case 2, 150 kienyeji, share 1/2.
- Mix 200 layers + 100 kienyeji on 16 m x 12 m: layers house 20 x 3, kienyeji house 10 x 4; run 3 + 1 + 4 + 2 + 2 = 12, across 20: footprint 20 x 12, "about 4 m longer", 4 x 12 = 48 m2. Largest same share 4/5 gives 160 layers (16 m) and 80 kienyeji; 161 layers needs 16.5 m. Case 2. In feet (52 ft x 40 ft) the share is 31/40: 155 layers and 77 kienyeji; "about 14 ft longer", 545 ft2.
- Mix of all three, 200 + 200 + 100 on 18 m x 14 m: footprint 20 x 17 (run 3+1+4+1+4+2+2 = 17); both over, 340 - 252 = 88 m2. Largest same share 7/10: 140 layers, 140 broilers, 70 kienyeji. Case 2.
- Water none: 100 layers on 14 m x 7 m. With piped water the footprint is 13 x 7 and fits (case 1). With water none the tank (100 x 0.3 x 4 days = 120 litres, a 1 m x 1 m tank) adds 2 m to the band: 15 x 7, "about 1 m longer", 7 m2; fewer birds cannot shrink the band, so case 3.
- Power none: 200 layers: the lamp is replaced by deep_bedding_and_cover and no size changes.
- Large flock: 5,000 layers: a house holds at most 300, so 17 houses; 5,000 = 17 x 294 + 2, so two houses of 295 and fifteen of 294, all 29.5 m x 3 m (no larger than 30 x 3). Footprint 73 x 29.5 (17 x 3 + 16 + 2 + 4 = 73).
- Far too small (5 m x 4 m, or 16 ft x 13 ft): 100 layers case 3, footprint 13 x 7, extra area 71 m2 (772 ft2); 100 broilers 13 x 8, 84 m2 (912 ft2); 100 kienyeji 13 x 8, 84 m2 (912 ft2); 100 layers + 100 kienyeji 13 x 12, 136 m2 (1,472 ft2); 5,000 layers 73 x 29.5, 2,134 m2 (22,973 ft2).
- Twenty-bird floor: 200 layers + 25 kienyeji on 13 m x 12 m: the largest fit is 130 layers (13 m), which puts kienyeji at floor(130 / 200 x 25) = 16, under 20: case 3 for 200 + 25. The same with 90 broilers gives 58, under the 64 the smallest broiler house holds: case 3; with 100 broilers it is 65, so case 2 (130 layers, 65 broilers). 25 kienyeji at 60 percent is 15 and 200 layers with 25 kienyeji at 60 percent is 120 + 15: both case 3, tested through the cut rule with a fit that holds exactly 60 percent. End to end on land: 300 layers with 25 kienyeji on 18 m x 12 m. Layers need 0.3 m2 each, so 180 layers make an 18 m house (181 make 18.5 m); the largest fitting share is 180/300 = 3/5, which puts kienyeji at floor(3/5 x 25) = 15, under 20: case 3 for 300 + 25 (footprint 30 x 12, "about 12 m longer", 144 m2). With these made-up tables no land gives exactly 60 percent for 25 kienyeji alone or for 200 layers with 25 kienyeji, because the places band (13 m across) is the same for 15 and 25 kienyeji and fits at 130 layers; for those two numbers the proof is the rule-level test plus the real-land fixtures above (25 kienyeji on 5 m x 4 m land, and 200 layers with 25 kienyeji on 13 m x 12 m, which is case 3 at 65 percent).
- A fit that is not monotone (more birds can fit where fewer do not): 400 layers on 18 m x 14 m. 300 layers need one 30 m house and do not fit; 301 need two houses of 15.5 m and 15 m and fit; 360 (two 18 m houses, footprint 18 x 11) is the most that fits. The cut is 360 = 9/10 of 400, "about 2 m longer", 28 m2. Also 300 layers (cut 180, 3/5) and 600 broilers (one 21 m house does not fit; cut 523, 523/600) on the same land. The engine scans every share from the whole one downward and stops at the first that fits.
- Reading of "cut puts a type under its smallest house or under 20 birds": the largest fitting share is found first; if it leaves any type under 20 birds or under its smallest house the result is case 3 for the birds asked (v026 "How much fits"); a smaller share is not tried. Pinned by the 20-bird floor fixtures above.
- Combination fixtures with exact numbers: 100 layers (young birds, hot, wet ground, water none, power none) gives a 9.5 m x 3 m house, opening 3.42 m2, 120 litres in a 1 x 1 m tank, footprint 15 x 9; 600 broilers (ready-to-lay answer ignored, cool, sloping, water none) gives a 21 m x 4 m house, opening 8.4 m2, a 1.5 x 1.5 m tank, footprint 21 x 10.

The full list of fixture inputs and expected outputs is `LAND_FIXTURES`, `TOO_SMALL` and `FLOOR_FIXTURES` in `tests/planner_fit_fixtures.py`; each expected value was worked by hand before the engine was run.

## How each criterion is proved

- AC1: `test_ac1_land_fixture_equals_hand_worked_output` (27 land fixtures: layers, broilers, kienyeji and mixes, by area and by one narrow side, in metres and feet, including three non-monotone fits and the end-to-end 60 percent fixture); `test_ac1_cut_is_the_largest_fitting_share_whatever_the_search` (the engine's cut against an independent plain scan from the whole share down, on 9 lands and 8 bird sets) and `test_ac1_decide_cut_scans_and_does_not_assume_fit_gets_harder`; water none, power none, large flock (several houses, evenly split, none larger than the largest size, together all 5,000, for each type and two flock starts) and `test_ac1_no_house_is_larger_than_the_largest_size`.
- AC2: `test_ac2_*` tests: one fixture per flock start, warmth, ground, experience and power choice for each type (broilers day-old only; other flock-start answers give the day-old result), including each "not sure" and day-old chicks with power none, plus two exact combination fixtures (a smoke test over all combinations is marked as such); experience changes no number; the offered choices equal the form's choice lists.
- AC3: `test_ac3_*` tests: far-too-small land in metres and feet for each type and a mix, the floor fixtures, the 60 percent fixtures, the end-to-end 60 percent fixture, the exact boundary cases (20 and 64 birds), no result under 20 birds of a type, and the 20 to 5,000 range check.
- AC4: `test_ac4_*` in both new test files: each table names itself and its version and holds low, typical and high ends; one source row per value; one approval naming the sha256 of the file; every engine output lists the tables read with version and fingerprint (and the water-storage table only for water "none"); no structural or banned word in any file.
- AC5 and AC6: komy's readings of the table summary and the extra-answer summary above. Nobody records them for him.
- AC7: the full suite command below; no existing test file or old planner file is changed.

## Test list

`tests/test_planner_fit_engine.py`: test_ac1_land_fixture_equals_hand_worked_output (27 fixtures); test_ac1_cut_is_the_largest_fitting_share_whatever_the_search; test_ac1_water_none_adds_the_storage_the_table_gives; test_ac1_power_none_adds_nothing_needing_power_and_changes_no_size; test_ac1_large_flock_gets_several_houses_split_evenly; test_ac1_no_house_is_larger_than_the_largest_size; test_ac1_decide_cut_scans_and_does_not_assume_fit_gets_harder; test_ac3_land_far_too_small_is_case_3_for_the_birds_asked (6 bird sets x metres and feet); test_ac3_floor_fixtures_on_real_land (4); test_ac3_smallest_birds_are_20_or_the_smallest_house; test_ac3_25_kienyeji_at_60_percent_is_case_3_for_25; test_ac3_200_layers_with_25_kienyeji_at_60_percent_is_case_3; test_ac3_cut_at_exactly_the_floor_or_the_smallest_house_is_case_2; test_ac3_no_result_holds_fewer_than_20_birds_of_a_type; test_ac3_birds_outside_20_to_5000_are_refused; test_ac2_flock_start_rows; test_ac2_warmth_rows_set_ventilation; test_ac2_ground_rows_set_placement_and_drainage; test_ac2_warmth_method_rows_per_power_and_start; test_ac2_experience_changes_only_wording_never_a_number; test_ac2_every_offered_choice_is_covered; test_ac2_smoke_every_choice_combination_runs_for_every_type; two test_ac2_combination_fixture_* tests; test_ac4_every_output_names_each_table_version_and_fingerprint.

`tests/test_planner_fit_tables.py`: test_ac4_the_tables_are_the_ones_the_engine_needs; test_ac4_table_names_itself_and_its_version_unchecked; test_ac4_every_value_holds_low_typical_and_high_ends; test_ac4_one_source_record_row_per_value; test_ac4_made_up_approval_names_the_fingerprint; test_ac4_bird_range_is_20_to_5000; test_ac4_no_structural_value_and_no_banned_source; test_ac4_every_table_value_the_engine_reads_has_a_row (the per-table ones run once per table).

## Test run

Full suite result: see the task file's Decisions log and Test results (command `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q`).

## Test run (tester)

- Date: 2026-12-12. Head under test: `06f2248072444f67250a05ffa68b38c231eb8bf1` (branch `t-036-task017`, clean tree), base `1756d3c5e3c9eb47913f6513d4eab1c386cfd8ad`.
- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db`
- Local counts: **1420 tests, 1416 passed, 0 failed, 0 errors, 4 skipped** (270.7 s; the 4 skips are the existing opt-in concurrency ×2, planner_logs and planner_threads tests). The two new files alone: **204 passed**, no skips.
- CI at the head: run **48902899633** (job `test`) — **completed, success**, **1415 passed, 5 skipped in 347.74 s**.
- Base CI at `1756d3c` (main, run **48575693406**): **completed, success**, **1211 passed, 5 skipped in 332.01 s**. Skips are the same 5 in CI at base and at head (the four opt-ins plus the logrotate test, which skips on the non-root CI runner and runs locally as root); the +204 passed at head are the new test files. No skip differs.
- AC7 second half: `git diff --name-status 1756d3c HEAD` is 42 paths, all `A` (Added); no `M` or `D`. The tests diff is 3 new files, 639 insertions, 0 deletions — no test present at Base-sha changed.
- F7: all 12 approval fingerprints equal `sha256(<table>.csv bytes)` and equal `parse(...).fingerprint` (`test_ac4_made_up_approval_names_the_fingerprint`, 12/12 passed; the covering tests compute the digest because the tester's command allowlist has no `sha256sum`).
- F8: covered by `test_ac4_table_names_itself_and_its_version_unchecked` (12/12: `parse` accepts every new table, `checked is False`) and `test_ac4_made_up_approval_names_the_fingerprint` (12/12: fingerprint is the sha256 of the bytes).
- AC5/AC6: both required sections are present above ("Table summary" and "Extra-answer summary"). One readability note for komy: the table summary pairs power "solar" with `electric_brooder_lamp` ("needs power: yes"), which a non-technical reader could briefly find odd; the engine only ever reports the table's own row and no number changes. komy records AC5 and AC6.

| AC | Covering test(s) | Result |
| --- | --- | --- |
| AC1 | `test_ac1_land_fixture_equals_hand_worked_output` (27), `test_ac1_cut_is_the_largest_fitting_share_whatever_the_search`, `test_ac1_decide_cut_scans_and_does_not_assume_fit_gets_harder`, `test_ac1_water_none_adds_the_storage_the_table_gives`, `test_ac1_power_none_adds_nothing_needing_power_and_changes_no_size`, `test_ac1_large_flock_gets_several_houses_split_evenly`, `test_ac1_no_house_is_larger_than_the_largest_size` | pass |
| AC2 | `test_ac2_flock_start_rows`, `test_ac2_warmth_rows_set_ventilation`, `test_ac2_ground_rows_set_placement_and_drainage`, `test_ac2_warmth_method_rows_per_power_and_start`, `test_ac2_experience_changes_only_wording_never_a_number`, `test_ac2_every_offered_choice_is_covered`, `test_ac2_smoke_every_choice_combination_runs_for_every_type`, `test_ac2_combination_fixture_layers_wet_ground_hot_water_none_power_none`, `test_ac2_combination_fixture_broilers_sloping_cool_water_none_ready_to_lay_answer` | pass |
| AC3 | `test_ac3_land_far_too_small_is_case_3_for_the_birds_asked` (6 × metres/feet), `test_ac3_floor_fixtures_on_real_land` (4), `test_ac3_smallest_birds_are_20_or_the_smallest_house`, `test_ac3_25_kienyeji_at_60_percent_is_case_3_for_25`, `test_ac3_200_layers_with_25_kienyeji_at_60_percent_is_case_3`, `test_ac3_cut_at_exactly_the_floor_or_the_smallest_house_is_case_2`, `test_ac3_no_result_holds_fewer_than_20_birds_of_a_type`, `test_ac3_birds_outside_20_to_5000_are_refused` | pass |
| AC4 | `test_ac4_the_tables_are_the_ones_the_engine_needs`, `test_ac4_table_names_itself_and_its_version_unchecked` (12), `test_ac4_every_value_holds_low_typical_and_high_ends` (12), `test_ac4_one_source_record_row_per_value` (12), `test_ac4_made_up_approval_names_the_fingerprint` (12), `test_ac4_bird_range_is_20_to_5000`, `test_ac4_no_structural_value_and_no_banned_source` (12), `test_ac4_every_table_value_the_engine_reads_has_a_row`, `test_ac4_every_output_names_each_table_version_and_fingerprint` | pass |
| AC5 | owner inspection (table summary) | present — komy records |
| AC6 | owner inspection (extra-answer summary) | present — komy records |
| AC7 | full suite at head + CI run 48902899633 + base-to-head diff (42 A, no M/D) | pass |

- No failure against the product or the new tests. A local run without `--create-db` reused a stale test database and failed at fixture setup (`TermsVersion` / `NoticeVersion` missing): environment only; with `--create-db` (as CI runs) the suite is green.
