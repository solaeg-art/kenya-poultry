# TASK-033 evidence (T-046): the made-up house-parts table and the stored part sizes

Every value below is made up (CON-004) and marked unchecked. No value comes from any real source. Plain text, readable on a tablet.

## 1. House-parts summary (for komy's reading, AC5)

Table `house_parts`, version 1, marked made up and unchecked. One standard house design per bird type, at the width the house table gives for that type. The only items are these seven overall sizes, all in metres:

1. eave height
2. ridge height
3. dwarfwall height (the low wall under the mesh)
4. door width
5. door height
6. footbath length
7. footbath width

Each item has a low, a typical and a high end, and a `use` column naming the end the engine reads. All three types use the typical end.

| Type | House width | Eave | Ridge | Dwarfwall | Door width | Door height | Footbath length | Footbath width |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| layers | 3 | 2.2 | 3.0 | 0.6 | 0.9 | 1.8 | 1.5 | 0.9 |
| broilers | 4 | 2.4 | 3.2 | 0.6 | 1.0 | 1.9 | 1.5 | 1.0 |
| kienyeji | 4 | 2.5 | 3.4 | 0.7 | 1.0 | 1.9 | 1.5 | 1.0 |

The made-up values were chosen so that for every type the heights stand strictly in the order dwarfwall < door height < eave < ridge (for layers 0.6 < 1.8 < 2.2 < 3.0), and so that no height needs a placeholder, so the placeholder room check has nothing to refuse. The item name is written `dwarfwall_height_m` (one word) so that the existing word check on the table files, which refuses the word for a structural part, still passes unchanged.

What is not in the table or in any stored output: no beam or post size, no post spacing, no foundation depth, no roof strength. Every value has one made-up source row (source `made-up-T036`, low confidence) and the table has one made-up approval row naming its fingerprint (sha256 of the file's bytes), status "made up and unchecked".

Files: `apps/planner/made_up_tables/house_parts.csv`, `house_parts.sources.csv`, `house_parts.approval.csv`.

## 2. Stored outputs, one fixture per type and width

For 100 birds of one type on 200 m by 100 m of land with the common answers (piped water, mains power, day-old chicks, warm, flat and dry ground, first-time keeper), the engine stores on each house of the type, beside the existing `birds`, `length_m` and `width_m`, a `parts` entry. First house of each:

| Type | Birds | Length | Width | Stored parts |
| --- | --- | --- | --- | --- |
| layers | 100 | 10 | 3 | eave 2.2, ridge 3, dwarfwall 0.6, door width 0.9, door height 1.8, footbath length 1.5, footbath width 0.9 |
| broilers | 100 | 3.5 | 4 | eave 2.4, ridge 3.2, dwarfwall 0.6, door width 1, door height 1.9, footbath length 1.5, footbath width 1 |
| kienyeji | 100 | 10 | 4 | eave 2.5, ridge 3.4, dwarfwall 0.7, door width 1, door height 1.9, footbath length 1.5, footbath width 1 |

A value recorded "no source" is stored as the text "no source", never a number. Example with the layers ridge recorded "no source" (test-only version): eave 2.2, ridge no source, dwarfwall 0.6, door width 0.9, door height 1.8, footbath length 1.5, footbath width 0.9.

Every engine output lists `house_parts`, its version (1), its fingerprint and checked = false among the versions used. The house table gives one width per type today, so there is one design per type. Each house of a type carries its own copy of the same seven sizes.

## 3. Refusal runs (test-only made-up versions)

Each version fails the build check (`fit_tables.check_house_parts`) and the same check refuses it when the engine's tables load; no plan is made from it. The message names table, version and reason:

- A version missing the broilers door width row: `table house_parts version 1 refused: broilers width 4 m: no row for door_width_m`
- A version holding a post spacing item: `table house_parts version 1 refused: layers width 3 m post_spacing_m: an item outside the seven part sizes`
- Door top above the eave (2.5 over 2.2): `... layers width 3 m: the door top (2.5) is not below the eave (2.2)`
- Door top equal to the eave (2.2 and 2.2): `... layers width 3 m: the door top (2.2) is not below the eave (2.2)`
- Ridge below the eave (2.1 under 2.2): `... layers width 3 m: the eave (2.2) is not below the ridge (2.1)`
- Fixture (iii), layers at 3 m, eave "no source", dwarfwall 0.5, door 2.0, ridge 2.2: `... layers width 3 m: the eave has no room for its placeholder: 0.2 m between its neighbours is less than twice the margin (0.3 m)`
- Fixture (ii), layers at 3 m (ridge 3.0) and at 9 m (ridge 4.0), eave "no source", dwarfwall 0.5, door 2.0: both pass the check.

The check also reads the end each row's `use` column names (a door top whose `use` end is above the eave is refused although its typical end is fine, and the reverse passes).

## 4. The one changed test

`tests/test_planner_fit_tables.py`, the sponsor's allowance recorded with handoff v041: the list `EXPECTED` gains `house_parts`. Its property: the shipped tables are exactly the ones the engine needs (the file listing assertion in the same test is built from the names, so it follows). Covering test: `test_ac4_the_tables_are_the_ones_the_engine_needs`; the new table also passes that file's per-table tests (name and version, unchecked marks, ends, one source row per value, approval naming the fingerprint, no structural word). No other assertion changed.

## 5. Step 1 unchanged (AC6)

`tests/test_planner_house_parts.py::test_ac6_the_step1_pages_equal_the_recording_made_at_base_sha` compares the 52 generated step 1 pages (English and Kiswahili, screen and printed) with the sha256 recorded at Base-sha 4aedfda (`d7445c20...0d05`), and checks that no part item name appears on any page.
