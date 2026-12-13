# TASK-027 evidence (T-048): Confirm turns step 1 into step 2's mini business plan

Made-up data only. Plain text, readable on a tablet. Written by the
implementer (senior-dev, pass 1). Nothing here ticks an acceptance
criterion; the lead does that.

Base: main at 4fe61c5 (same content as dda5fee plus the merge commit).
Branch t-048-step2-plan. Spec approved under komy's standing approval of
2026-12-12 for SLICE-010.

## 1. Each need: already at base, or built

"Exists" was re-checked by running or reading the code at the base.

| Need | Result | Where / run |
| --- | --- | --- |
| Confirm button on step 1 | built | templates/planner/plan.html (a POST form, token in a hidden body field, fixed address per language); views._plan_page context only. `_step1_sections`, `_top_lines`, `step1.build` untouched |
| Confirm address, POST with the token in the body, always 200 | built | urls.py (`sw/confirm/`, `en/confirm/`), views.confirm_plan (`csrf_exempt`) |
| Plan states: step 1, confirming, step 2 | built | models.Plan.STATE_CONFIRMING, STATE_STEP2; migration 0010 (state list only, see section 2) |
| Confirm under one conditional update; a second press meets the running attempt | built | plans.begin_confirm (one update step 1 to confirming) |
| Confirm counts as a visit | built | begin_confirm sets last_visit; record_visit now covers step 2 |
| "Open my plan" shows step 2; step 1 until then; busy while confirming | changed | views._shown |
| Four calls at once, a fifth turned away | already at base (reused) | limits.try_acquire; Confirm takes one slot and is turned away before any work |
| Stand-in asked once within 90 seconds; check; failure keeps nothing | built | views._make_step2, plans.abandon_confirm (step 1 stays as it was) |
| Stuck attempt (5 minutes) cleared by the existing sweep | changed | plans.clear_if_stale and clear_stale_attempts cover "confirming" (back to step 1, never deleted); jobs.py unchanged, its record keeps its two numbers |
| Step 2 slot list and layout | built | check.py: layout is a parameter (step 1 default, same behaviour), STEP2_SECTIONS = money_meaning; same five slots, no slot change |
| Step 2 instruction text | built | client.STEP2_INSTRUCTIONS (new constant); AI_INSTRUCTIONS and the request keys unchanged |
| Step 2 stand-in reply | built | standin.text(lang, "step2") from wording `step2.standin_money_meaning` |
| Step 2 money figures from the one count | built | apps/planner/step2.py: same read (validate), same engine and count (`step1.plan`, `step1.build`); no figure of its own except the first-birds line below, which reads the count's own one-off amounts |
| Setup items, running items, income, profit, first-year, payback, restock, lines, labels | already in the count; layout built | step2.py, views._step2_sections, templates/planner/step2.html |
| Month and old-range flag on every figure | already at base (reused) | views._dated, step1.is_old |
| Top line first; money range with month and flag; money-short line at the top of the money section | built (step 2 variant) | views._step2_top, views._money_short; `_top_lines` returns the same as before |
| Warning, money warning with the oldest month, estimate line, structure note, county note, borrowed-from-layers line | already as entries; laid out on step 2 | step2.html |
| Materials label | built | wording `step2.materials_label` (section 4) |
| Stored house design for the materials | built | step2 outputs "design" (the engine's houses, the seven part sizes with "no source" kept, floors, places); `step1.build` unchanged |
| Step 2 monthly count, once per plan, survives deletion, nothing about any farmer | built | models.Step2Count (platform database), plans.count_step2, backoffice.py (one more column), routers.py |
| With the switch off the 200 "not available" page; unknown or deleted token the 200 "expired" page | already at base (reused) | views._not_available, _expired |

## 2. Decisions the spec left to the implementer, and one point to report

- Storage on the plan row. The spec (Comparison table) expected new step 2
  columns on the plan table. The kept test
  tests/test_planner_task023.py (not changeable) walks the planner database back to
  migration 0006 and forward to 0009, then submits a plan with the current model, and asserts
  the planner database holds only the plan table and the migration record. A new column
  (or table) in the planner database would make that kept test fail. The storage on the plan
  row is a delegated choice (packet Delegated-choices), so no column is added: once a plan is
  step 2, `outputs` holds step 2's outputs (with step 1's recomputed outputs as "base"), `result`
  its checked text and `tables_used` the table versions it used. Until Confirm they hold step 1's,
  so every existing plan reads as step 1. A failed attempt leaves the row exactly as it was.
- Migration 0010 (planner app): the state list gains "confirming" and "step2" (no column changes) on
  the planner database, and the step 2 count table on the platform database. Existing migrations are
  untouched.
- The step 2 count marker is `outputs["counted"]` in the step 2 outputs, set by one conditional update;
  a count a crash left unraised is raised by the next open, never twice.
- Because the kept TASK-023 upgrade test leaves both databases at migration 0009 (its hard-coded final
  migration), tests/test_planner_task027.py brings both databases to the head before it runs. Nothing else
  in the suite reads the step 2 count after that test.
- The top line's money range carries "Last checked in [month]" and the old-range flag on step 2 for
  every form of the range, including "up to about KES N more" (AC5 reads "every page"). Step 1's own
  exemption of that form is unchanged. Reported as an unsettled point.
- The step 2 page shows no Claude section on space; Claude's one section is "What the money means".
- Order-independent database restore (pass 2, finding 2). The kept tests/test_planner_task023.py (not
  changeable) walks both databases back to migration 0006 and forward to its hard-coded final 0009, which
  reverses 0010 and leaves the platform database without the step 2 count table. Test files that run after it
  (alphabetically tests/test_planner_task027.py, and any run of a single file or another order) would meet that
  database. tests/test_planner_task027.py therefore brings both databases to the head at module setup and
  again in a module-scoped finalizer, so it neither depends on collection order nor leaves the databases behind
  the head. tests/test_planner_counts.py (earlier alphabetically) reads the step 2 count and runs against the head
  when it runs before task023; run after task023 on its own it would need the head restored, which any run that
  includes tests/test_planner_task027.py does. CI and the tester run the whole suite in one process.
- Rows of step 1 reused on step 2 (setup, running, profit, first-year) are chosen by their identity (the
  keys of the stored outputs' rows), not by position; test_step_2_rows_are_chosen_by_identity_* pin the
  mapping for one, two and three types and a no-figure case.
- The step 2 count (pass 2, finding 7): the plan row is locked, the count is raised first and the marker set after
  it, so a crash before the count loses nothing (the next open raises it once, tested). The two databases cannot
  share a transaction: a crash in the instant between the count and the marker could raise it a second time.
- Equipment counts: the count holds equipment as a cost per bird, not as a count of items, so
  "equipment" is the cost line only (lead's answer 1: shown as they are in the count).

## 3. The first birds line

"First birds" is shown among the setup items with three cases and its month, outside the setup total.
It is the day-0 purchase of the birds (their number times the price for the flock start), read from the
count's own one-off amounts, rounded to the nearest KES 100 like every other figure. Its note reads:

- English: "These are already counted in the first-year figure below. They are not added to the setup total."
- Kiswahili: "Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha."

The test recomputes the three cases from the money tables alone (birds times the price of the flock start)
and the month from the buy values it reads.

## 4. The materials table and its rules (made up, unchecked, for komy's later inspection)

Own folder: apps/planner/made_up_materials_tables/ (materials.csv, materials.sources.csv, materials.approval.csv),
made up and unchecked (version 1, checked "no"), with a made-up source row for every value and a made-up approval
naming the file's fingerprint. Loader and rules: apps/planner/materials.py (`MaterialTables` refuses a version
that is not well formed, naming table, version and reasons, as the other tables do). It cannot sit in
made_up_tables/ or made_up_money_tables/ because tests that may not change list those folders exactly.
Quantities only, no prices.

Values (all made up). Pass 2 removed the post spacing and the timber posts item (BR-003, ADR-024 (1a): no post spacing, post or beam size, foundation depth or roof strength in any table, list or output); a test (test_ac1_no_post_spacing_post_or_beam_size_foundation_depth_or_roof_strength_anywhere) checks the table files, items, wording, stored outputs and the page:

| Value | Amount | Meaning |
| --- | --- | --- |
| sheet_cover_m2 | 2 m2 | the roof area one roof sheet covers |
| ridge_cap_length_m | 0.9 m | the length one ridge cap covers |
| block_face_m2 | 0.08 m2 | the wall face of one dwarf-wall block |
| cement_wall_m2_per_bag | 10 m2 | the dwarf-wall area one bag of cement lays |

Rules, house by house (L = house length, W = house width, from the engine's houses; eave, ridge, dwarf wall,
door width and door height are the plan's stored house-parts values), whole pieces rounded up, the houses of a type added:

| Item | Rule | Parts it needs |
| --- | --- | --- |
| Roof sheets | ceil(L x (W + 2 x (ridge - eave)) / sheet cover) | eave, ridge |
| Ridge caps | ceil(L / ridge cap length) | none |
| Wire mesh (square metres) | ceil(2 x (L + W) x (eave - dwarf wall) - door width x (door height - dwarf wall)) | eave, dwarf wall, door width, door height |
| Dwarf-wall blocks | ceil((2 x (L + W) - door width) x dwarf wall / block face) | dwarf wall, door width |
| Cement bags | ceil((2 x (L + W) - door width) x dwarf wall / wall area per bag) | dwarf wall, door width |

An item whose rule needs a part recorded "no source" shows the no-figure line and no number
(tests: test_ac1_a_no_source_house_part_gives_the_no_figure_line_and_no_number, one case for each part). The
list shows one block for each bird type with the materials label above it:
"Approximate; confirm with your fundi." The tests work every quantity again from the plan's stored design values.

## 5. The Confirm flow in short

- Confirm is a POST with the token in the body to /planner/en/confirm/ or /planner/sw/confirm/. It always answers 200.
- Switch off: the "not available" page. Unknown, deleted or non-POST: the "expired" page.
- Step 1 plan: the page checks for a free call slot (a fifth gets the busy message at once, counted "turned away"),
  builds step 2 by the one computation path, takes the row with one conditional update (step 1 to confirming, last
  visit moved), counts "asked for", asks the stand-in once inside 90 seconds, checks the reply, and only then moves the row to
  step 2 and raises the step 2 count once. A refused, failed, silent or withheld reply leaves the row at step 1 with nothing
  of step 2 kept, counts "not made" or "withheld" once, and shows the busy message; a later press may succeed.
- A plan that is confirming gets the busy message; a press clears an attempt stopped for 5 minutes (back to step 1, counted
  "not made", never deleted) and starts nothing; the next press starts again. The hourly sweep clears the same.
- A plan that is already step 2: Confirm and "Open my plan" show step 2 and move the last visit; nothing is counted again.
- Writes are single conditional updates, so a plan deleted meanwhile is never revived.
- komy's page: one more column, "Step 2 plans made", by day and by month; no plan is listed.

## 6. Tests changed, each named with its property and covering test

| File | Change | Property | Covering test |
| --- | --- | --- | --- |
| tests/test_planner_step1.py | line 415 area only: the "no Confirm" markers (`<button`, `<form`, "confirm", "thibitisha") replaced by one Confirm form check (allowed change (iv)); the other markers stay | step 1 shows exactly one Confirm form, a POST with the token in a hidden body field to the fixed address of the page's language; no drawing, picture or script | the same test, test_step_1_has_the_explaining_sections_the_warnings_and_the_link_and_nothing_more, both languages |
| tests/test_planner_counts.py | only to add the step 2 monthly count to komy's page: `FIELDS` gains "step2", the expected rows gain a seventh number (0), the cleanup also clears the step 2 count, the import gains the model | komy's page shows one more column; the other six numbers are what they were | test_komys_page_shows_daily_and_monthly_counts_equal_to_the_scripted_run (unchanged logic) and tests/test_planner_task027.py::test_ac3_* for the new column |

No other existing test file is changed. The new files are tests/test_planner_task027.py (this task's tests).
Every kept test passes byte-identical (git diff of tests/ shows only the two files above and the new one).

## 7. Test results

Informational run by the implementer (the tester's run is the independent record).

- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db -o addopts=""`
- Result at this patch (pass 2): 2227 passed, 5 skipped, 0 failed (the same 5 skips as at base) (about 19 minutes).
- New tests: tests/test_planner_task027.py, 116 tests, covering AC1 to AC5 and the wording and text-check rules
  (AC1: the eight confirmed fixtures, the committed fixtures, the materials rules, the no-source parts and the BR-003 check;
  AC2: the Confirm lifecycle, busy cases, the stale attempt, the sweep, the fifth call, withheld and failed replies, the
  deleted plan, switch off, expired; AC3: two months on a moved clock, deletion, no second count, a crash before the count;
  AC4: land, money and both short, metres and feet, four type sets, both languages; AC5: an old and a recent fixture,
  the dated tables at two dates, an unsourced figure, the oldest month on the top line; the row-identity mapping).
- AC6: every kept test passes byte-identical; the only test files changed are the two named in section 6.
- AC7 is komy's reading (section 9).

## 7a. Migration 0010 on fresh databases (pass 2, finding 4)

Two fresh local databases with made-up names (t048_platform, t048_planner; dropped afterwards), the per-database
migrate commands at the task head (settings config.settings.test, NAKURU_DB_NAME=t048_platform,
NAKURU_DB_PLANNER_NAME=t048_planner):

```
$ python manage.py migrate --database=default
  ... Applying planner.0008_table_error_count... OK
  Applying planner.0009_drop_limits_models... OK
  Applying planner.0010_step2_plan_and_count... OK
  (then the other apps' last migrations, all OK)

$ python manage.py migrate --database=planner planner
  Applying planner.0001_arrangement_and_counts... OK
  ... (0002 to 0009, all OK)
  Applying planner.0010_step2_plan_and_count... OK
```

Check of where the tables landed (psql, tables list):

```
platform database, planner_* tables: planner_arrangement, planner_invalidinputcount, planner_outcomecount,
  planner_plantimebucket, planner_step2count, planner_tableerrorcount
planner database, all tables: django_migrations, planner_plan
planner database, last planner migration recorded: 0010_step2_plan_and_count
```

So step2count lands in the platform database only, and plan stays alone in the planner database (the state-list
change adds no column).

## 8. Step 2 pages from the made-up fixtures

Page text in page order, made from the real pages by removing the markup. "Printed form" is the page without
the other-language link and with the top block marked: the print rules repeat that block at the head of every
printed sheet (HTML check plus print stylesheet check, no browser, as for step 1).

#### Dip fixture (i): 1,000 layers from day-old chicks (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,370,000
Typical case: KES 1,320,000
Good case: KES 1,220,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,400,000
Typical case: KES 1,350,000
Good case: KES 1,250,000
Last checked in December 2026.
First birds
Bad case: KES 100,000
Typical case: KES 90,000
Good case: KES 80,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 137,900
Typical case: KES 136,600
Good case: KES 132,000
Last checked in December 2026.
Labour
Bad case: KES 29,600
Typical case: KES 29,300
Good case: KES 28,300
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,900
Typical case: KES 9,800
Good case: KES 9,400
Last checked in December 2026.
Water and power
Bad case: KES 19,700
Typical case: KES 19,500
Good case: KES 18,900
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 5,900
Typical case: KES 5,100
Good case: KES 4,300
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 202,900
Typical case: KES 200,100
Good case: KES 192,900
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 262,000
Typical case: KES 273,600
Good case: KES 287,700
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 59,100
Typical case: KES 73,500
Good case: KES 94,800
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,320,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: -KES 1,131,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 814,200 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/5a6856f0955c19f07bf9274ff24cd8f53f7da8ac316c465c156d6de38b2c030b/
```

#### Mixed fixture: 1,000 layers and 1,000 broilers (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 2000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 44,000
Typical case: KES 44,000
Good case: KES 44,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,456,000
Typical case: KES 1,306,000
Good case: KES 1,156,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,500,000
Typical case: KES 1,350,000
Good case: KES 1,200,000
Last checked in December 2026.
First birds
Bad case: KES 230,000
Typical case: KES 215,000
Good case: KES 200,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Running cost per month, Layers (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Broilers
Feed
Bad case: KES 90,400
Typical case: KES 83,300
Good case: KES 73,500
Last checked in December 2026.
Labour
Bad case: KES 19,400
Typical case: KES 17,800
Good case: KES 15,700
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 6,500
Typical case: KES 5,900
Good case: KES 5,200
Last checked in December 2026.
Water and power
Bad case: KES 12,900
Typical case: KES 11,900
Good case: KES 10,500
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 45,800
Typical case: KES 43,800
Good case: KES 41,700
Last checked in December 2026.
Running cost per month, Broilers (KES)
Bad case: KES 174,900
Typical case: KES 162,700
Good case: KES 146,600
Last checked in December 2026.
Feed bag size
per 50 kg bag (growing)
Last checked in December 2026.
per 50 kg bag (standing)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 372,800
Typical case: KES 357,900
Good case: KES 338,400
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month, Layers (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Income per month, Broilers (KES)
Bad case: KES 170,000
Typical case: KES 221,700
Good case: KES 253,200
Last checked in December 2026.
Income per month (KES)
Bad case: KES 406,000
Typical case: KES 479,400
Good case: KES 532,200
Last checked in December 2026.
Profit per month, Layers (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Profit per month, Broilers (KES)
Bad case: -KES 4,900 You could lose money: in a bad case this farm costs more than it earns.
Typical case: KES 58,900
Good case: KES 106,600
Last checked in December 2026.
per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away
Profit per month once the birds produce (KES)
Bad case: KES 33,300
Typical case: KES 121,600
Good case: KES 193,800
Last checked in December 2026.
Whole plan, per month from about month 5, when the layers start laying: the average over each type's cycle
First-year figure after the setup cost (KES)
Bad case: -KES 1,675,700 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 515,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: KES 457,500
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money comes back in about 11 to 16 months, or not within 3 years in a bad case.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 2000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Broilers
Roof sheets: 98
Ridge caps: 40
Wire mesh (square metres): 154
Dwarf-wall blocks: 630
Cement bags: 6
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/0555dfec96e13b4071b97a5a07ecd5c937578f5353bcd27e70fc5e4fb8c41870/
```

#### Kienyeji fixture: 1,000 improved kienyeji from day-old chicks (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 40,000
Typical case: KES 40,000
Good case: KES 40,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 360,000
Typical case: KES 310,000
Good case: KES 260,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 400,000
Typical case: KES 350,000
Good case: KES 300,000
Last checked in December 2026.
First birds
Bad case: KES 160,000
Typical case: KES 150,000
Good case: KES 140,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Improved kienyeji
Feed
Bad case: KES 104,200
Typical case: KES 99,200
Good case: KES 93,700
Last checked in December 2026.
Labour
Bad case: KES 22,300
Typical case: KES 21,300
Good case: KES 20,100
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 7,400
Typical case: KES 7,100
Good case: KES 6,700
Last checked in December 2026.
Water and power
Bad case: KES 14,900
Typical case: KES 14,200
Good case: KES 13,400
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 9,400
Typical case: KES 8,400
Good case: KES 7,500
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 158,300
Typical case: KES 150,100
Good case: KES 141,300
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 175,400
Typical case: KES 183,000
Good case: KES 189,700
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 17,000
Typical case: KES 32,900
Good case: KES 48,400
Last checked in December 2026.
per month from about month 6, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,092,600 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 937,900 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 783,200 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 29 to 36 months, or not within 3 years in a bad case. It may come back around month 18 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
No published figure for how long improved kienyeji lay was found. These figures are borrowed from layers and may be wrong for your birds.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Improved kienyeji
Roof sheets: 290
Ridge caps: 115
Wire mesh (square metres): 430
Dwarf-wall blocks: 2060
Cement bags: 20
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/58a7fe7595c7a54654af868d1f7fdb8c4f1ce3e36d22e694fa1d5ffad3be5b11/
```

#### Loss fixture: 1,000 broilers with a bad batch (Kiswahili, on screen)

```
English
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 14,000
Hali ya kawaida: KES 14,000
Hali nzuri: KES 14,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 386,000
Hali ya kawaida: KES 336,000
Hali nzuri: KES 286,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 400,000
Hali ya kawaida: KES 350,000
Hali nzuri: KES 300,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 110,000
Hali ya kawaida: KES 105,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Broileri
Chakula
Hali mbaya: KES 90,400
Hali ya kawaida: KES 83,300
Hali nzuri: KES 73,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 19,400
Hali ya kawaida: KES 17,800
Hali nzuri: KES 15,700
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 6,500
Hali ya kawaida: KES 5,900
Hali nzuri: KES 5,200
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 12,900
Hali ya kawaida: KES 11,900
Hali nzuri: KES 10,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 45,800
Hali ya kawaida: KES 43,800
Hali nzuri: KES 41,700
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (growing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (standing)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 174,900
Hali ya kawaida: KES 162,700
Hali nzuri: KES 146,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 170,000
Hali ya kawaida: KES 221,700
Hali nzuri: KES 253,200
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: -KES 4,900 You could lose money: in a bad case this farm costs more than it earns.
Hali ya kawaida: KES 58,900
Hali nzuri: KES 106,600
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 459,000 You could lose money: in a bad case this farm costs more than it earns.
Hali ya kawaida: KES 357,200
Hali nzuri: KES 978,800
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 4 to 9 months, or not within 3 years in a bad case. In a typical case, it may come back around month 7 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Broileri
Mabati ya paa: 98
Vifuniko vya kigongo cha paa: 40
Wavu wa waya (mita za mraba): 154
Matofali ya ukuta mfupi: 630
Mifuko ya saruji: 6
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/2a1bfefa19f750991679d23bb7acf155823a51f421a767ea381d49443f04fc05/
```

#### Money short, dated values on 12 December 2026 (values last checked March to November 2026) (English, on screen)

```
Your money is not enough; you would need about KES 1,987,700 to 2,277,500 more.
Last checked in March 2026.
This range may be out of date.
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Your land or your budget does not hold even the smallest plan, so the figures below are for the 1000 birds you asked for.
Budget check
Your budget of KES 5,000 does not cover the money needed at its high end. For the 1000 birds you asked for you would need about KES 1,987,700 to 2,277,500 more.
Last checked in March 2026.
This range may be out of date.
These costs are for the birds you asked for. Your money does not cover them.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in March 2026.
This range may be out of date.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in March 2026.
This range may be out of date.
Equipment
Bad case: KES 1,370,000
Typical case: KES 1,320,000
Good case: KES 1,220,000
Last checked in March 2026.
This range may be out of date.
Setup cost (KES)
Bad case: KES 1,400,000
Typical case: KES 1,350,000
Good case: KES 1,250,000
Last checked in March 2026.
This range may be out of date.
First birds
Bad case: KES 100,000
Typical case: KES 90,000
Good case: KES 80,000
Last checked in November 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 137,900
Typical case: KES 136,600
Good case: KES 132,000
Last checked in September 2026.
Labour
Bad case: KES 29,600
Typical case: KES 29,300
Good case: KES 28,300
Last checked in September 2026.
Vaccination (plan with your vet)
Bad case: KES 9,900
Typical case: KES 9,800
Good case: KES 9,400
Last checked in September 2026.
Water and power
Bad case: KES 19,700
Typical case: KES 19,500
Good case: KES 18,900
Last checked in September 2026.
New chicks (average per month)
Bad case: KES 5,900
Typical case: KES 5,100
Good case: KES 4,300
Last checked in September 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in October 2026.
per 50 kg bag (laying)
Last checked in October 2026.
Running cost per month (KES)
Bad case: KES 202,900
Typical case: KES 200,100
Good case: KES 192,900
Last checked in September 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 262,000
Typical case: KES 273,600
Good case: KES 287,700
Last checked in May 2026.
This range may be out of date.
Profit per month once the birds produce (KES)
Bad case: KES 59,100
Typical case: KES 73,500
Good case: KES 94,800
Last checked in May 2026.
This range may be out of date.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,320,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: -KES 1,131,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 814,200 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in March 2026.
This range may be out of date.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in September 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in September 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 5000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in March 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/544c5b7211c759b97f1765d1106621af7d6f458ab0a8602286368c4afa8f0f33/
```

#### Money short, dated values on 12 December 2026 (English, printed form)

```
[head of every printed sheet]
Your money is not enough; you would need about KES 1,987,700 to 2,277,500 more.
Last checked in March 2026.
This range may be out of date.
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Your land or your budget does not hold even the smallest plan, so the figures below are for the 1000 birds you asked for.
Budget check
Your budget of KES 5,000 does not cover the money needed at its high end. For the 1000 birds you asked for you would need about KES 1,987,700 to 2,277,500 more.
Last checked in March 2026.
This range may be out of date.
These costs are for the birds you asked for. Your money does not cover them.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in March 2026.
This range may be out of date.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in March 2026.
This range may be out of date.
Equipment
Bad case: KES 1,370,000
Typical case: KES 1,320,000
Good case: KES 1,220,000
Last checked in March 2026.
This range may be out of date.
Setup cost (KES)
Bad case: KES 1,400,000
Typical case: KES 1,350,000
Good case: KES 1,250,000
Last checked in March 2026.
This range may be out of date.
First birds
Bad case: KES 100,000
Typical case: KES 90,000
Good case: KES 80,000
Last checked in November 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 137,900
Typical case: KES 136,600
Good case: KES 132,000
Last checked in September 2026.
Labour
Bad case: KES 29,600
Typical case: KES 29,300
Good case: KES 28,300
Last checked in September 2026.
Vaccination (plan with your vet)
Bad case: KES 9,900
Typical case: KES 9,800
Good case: KES 9,400
Last checked in September 2026.
Water and power
Bad case: KES 19,700
Typical case: KES 19,500
Good case: KES 18,900
Last checked in September 2026.
New chicks (average per month)
Bad case: KES 5,900
Typical case: KES 5,100
Good case: KES 4,300
Last checked in September 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in October 2026.
per 50 kg bag (laying)
Last checked in October 2026.
Running cost per month (KES)
Bad case: KES 202,900
Typical case: KES 200,100
Good case: KES 192,900
Last checked in September 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 262,000
Typical case: KES 273,600
Good case: KES 287,700
Last checked in May 2026.
This range may be out of date.
Profit per month once the birds produce (KES)
Bad case: KES 59,100
Typical case: KES 73,500
Good case: KES 94,800
Last checked in May 2026.
This range may be out of date.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,320,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: -KES 1,131,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 814,200 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in March 2026.
This range may be out of date.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in September 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in September 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 5000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in March 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/4618205285963f0ed9a5262a5892996dc5b94167c17e52fc35d58b01c6a2fd53/
```

#### Money short, dated values on 1 April 2027 (more figures are old) (Kiswahili, printed form)

```
[head of every printed sheet]
Pesa zako hazitoshi; ungehitaji takriban KES 1,987,700 hadi 2,277,500 zaidi.
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 1000 uliowaomba ungehitaji takriban KES 1,987,700 hadi 2,277,500 zaidi.
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
Vifaa
Hali mbaya: KES 1,370,000
Hali ya kawaida: KES 1,320,000
Hali nzuri: KES 1,220,000
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,400,000
Hali ya kawaida: KES 1,350,000
Hali nzuri: KES 1,250,000
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
Ndege wa kwanza
Hali mbaya: KES 100,000
Hali ya kawaida: KES 90,000
Hali nzuri: KES 80,000
Ilikaguliwa mwisho mwezi Novemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 137,900
Hali ya kawaida: KES 136,600
Hali nzuri: KES 132,000
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Wafanyakazi
Hali mbaya: KES 29,600
Hali ya kawaida: KES 29,300
Hali nzuri: KES 28,300
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,900
Hali ya kawaida: KES 9,800
Hali nzuri: KES 9,400
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Maji na umeme
Hali mbaya: KES 19,700
Hali ya kawaida: KES 19,500
Hali nzuri: KES 18,900
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 5,900
Hali ya kawaida: KES 5,100
Hali nzuri: KES 4,300
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Oktoba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Oktoba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 202,900
Hali ya kawaida: KES 200,100
Hali nzuri: KES 192,900
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 262,000
Hali ya kawaida: KES 273,600
Hali nzuri: KES 287,700
Ilikaguliwa mwisho mwezi Mei 2026.
Kiwango hiki huenda kimepitwa na wakati.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 59,100
Hali ya kawaida: KES 73,500
Hali nzuri: KES 94,800
Ilikaguliwa mwisho mwezi Mei 2026.
Kiwango hiki huenda kimepitwa na wakati.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,320,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali ya kawaida: -KES 1,131,800 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 814,200 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Machi 2026.
Kiwango hiki huenda kimepitwa na wakati.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Septemba 2026.
Kiwango hiki huenda kimepitwa na wakati.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 5000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Machi 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/882ee90cff9c1b1ff091ce73f5e8c1f85c2c8d97e48801bfa4a4574421d79926/
```

#### Land short only: 300 layers on a 6 m by 4 m piece of land, budget KES 50,000,000 (English, on screen)

```
Your land is not enough; you would need about 151 m² more.
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land does not hold the houses and the other places for the 300 birds you asked for.
To hold the 300 birds you asked for, your land would need about 151 m² more.
Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 198,800
Typical case: KES 195,000
Good case: KES 191,300
Last checked in December 2026.
Other places
Bad case: KES 66,600
Typical case: KES 63,000
Good case: KES 59,400
Last checked in December 2026.
Equipment
Bad case: KES 57,000
Typical case: KES 54,000
Good case: KES 51,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 322,400
Typical case: KES 312,000
Good case: KES 301,700
Last checked in December 2026.
First birds
Bad case: KES 240,000
Typical case: KES 234,000
Good case: KES 228,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 40,200
Typical case: KES 40,300
Good case: KES 40,300
Last checked in December 2026.
Labour
Bad case: KES 8,600
Typical case: KES 8,600
Good case: KES 8,600
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 2,900
Typical case: KES 2,900
Good case: KES 2,900
Last checked in December 2026.
Water and power
Bad case: KES 5,700
Typical case: KES 5,800
Good case: KES 5,800
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 2,200
Typical case: KES 2,100
Good case: KES 1,900
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 59,700
Typical case: KES 59,700
Good case: KES 59,500
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 78,800
Typical case: KES 86,500
Good case: KES 91,800
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 19,100
Typical case: KES 26,800
Good case: KES 32,300
Last checked in December 2026.
per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 42,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: KES 55,700
Good case: KES 117,200
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.
Buying new birds later
By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 300 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 58
Ridge caps: 28
Wire mesh (square metres): 89
Dwarf-wall blocks: 414
Cement bags: 4
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/5eae8d641b3a607a7fc180dbb0fda84054414288f8d8f12cd9c8f8871b3107dc/
```

#### Land and money short, a mix in feet: 200 layers and 200 broilers on 20 ft by 13 ft, KES 5,000 (English, on screen)

```
Your land and money are not enough; you would need about 1936 ft² more and about KES 509,900 to 556,300 more.
Last checked in December 2026.
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land does not hold the houses and the other places for the 400 birds you asked for.
To hold the 400 birds you asked for, your land would need about 1936 ft² more.
Your land or your budget does not hold even the smallest plan, so the figures below are for the 400 birds you asked for.
Budget check
Your budget of KES 5,000 does not cover the money needed at its high end. For the 400 birds you asked for you would need about KES 509,900 to 556,300 more.
Last checked in December 2026.
These costs are for the birds you asked for. Your money does not cover them.
Setup costs, item by item
Houses
Bad case: KES 199,600
Typical case: KES 194,200
Good case: KES 188,900
Last checked in December 2026.
Other places
Bad case: KES 66,600
Typical case: KES 63,000
Good case: KES 59,400
Last checked in December 2026.
Equipment
Bad case: KES 56,000
Typical case: KES 52,000
Good case: KES 48,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 322,200
Typical case: KES 309,200
Good case: KES 296,300
Last checked in December 2026.
First birds
Bad case: KES 182,000
Typical case: KES 177,000
Good case: KES 172,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 26,800
Typical case: KES 26,900
Good case: KES 26,900
Last checked in December 2026.
Labour
Bad case: KES 5,700
Typical case: KES 5,800
Good case: KES 5,800
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 1,900
Typical case: KES 1,900
Good case: KES 1,900
Last checked in December 2026.
Water and power
Bad case: KES 3,800
Typical case: KES 3,800
Good case: KES 3,800
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 1,500
Typical case: KES 1,400
Good case: KES 1,300
Last checked in December 2026.
Running cost per month, Layers (KES)
Bad case: KES 39,800
Typical case: KES 39,800
Good case: KES 39,700
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Broilers
Feed
Bad case: KES 16,200
Typical case: KES 15,800
Good case: KES 14,300
Last checked in December 2026.
Labour
Bad case: KES 3,500
Typical case: KES 3,400
Good case: KES 3,100
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 1,200
Typical case: KES 1,100
Good case: KES 1,000
Last checked in December 2026.
Water and power
Bad case: KES 2,300
Typical case: KES 2,300
Good case: KES 2,000
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 9,200
Typical case: KES 8,800
Good case: KES 8,300
Last checked in December 2026.
Running cost per month, Broilers (KES)
Bad case: KES 32,300
Typical case: KES 31,300
Good case: KES 28,700
Last checked in December 2026.
Feed bag size
per 50 kg bag (growing)
Last checked in December 2026.
per 50 kg bag (standing)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 72,100
Typical case: KES 71,100
Good case: KES 68,400
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month, Layers (KES)
Bad case: KES 52,500
Typical case: KES 57,600
Good case: KES 61,200
Last checked in December 2026.
Income per month, Broilers (KES)
Bad case: KES 42,300
Typical case: KES 44,300
Good case: KES 55,700
Last checked in December 2026.
Income per month (KES)
Bad case: KES 94,800
Typical case: KES 102,000
Good case: KES 116,900
Last checked in December 2026.
Profit per month, Layers (KES)
Bad case: KES 12,800
Typical case: KES 17,900
Good case: KES 21,500
Last checked in December 2026.
per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Profit per month, Broilers (KES)
Bad case: KES 10,000
Typical case: KES 13,000
Good case: KES 26,900
Last checked in December 2026.
per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away
Profit per month once the birds produce (KES)
Bad case: KES 22,700
Typical case: KES 30,900
Good case: KES 48,500
Last checked in December 2026.
Whole plan, per month from about month 2, when the broilers are first sold: the average over each type's cycle
First-year figure after the setup cost (KES)
Bad case: -KES 34,900 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: KES 92,100
Good case: KES 156,800
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money comes back in about 9 to 22 months.
Buying new birds later
By about month 12 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 29 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 400 birds your land and your budget of KES 5000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 40
Ridge caps: 19
Wire mesh (square metres): 63
Dwarf-wall blocks: 294
Cement bags: 3
Broilers
Roof sheets: 20
Ridge caps: 8
Wire mesh (square metres): 39
Dwarf-wall blocks: 158
Cement bags: 2
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/325e2fc5894c1e2af92a4f154c22ed1a7c56c5f325c0827bf304ab036d3a94c9/
```

#### No source for the egg price: the figures that need it show the no-figure line (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in November 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in November 2026.
Equipment
Bad case: KES 1,370,000
Typical case: KES 1,320,000
Good case: KES 1,220,000
Last checked in November 2026.
Setup cost (KES)
Bad case: KES 1,400,000
Typical case: KES 1,350,000
Good case: KES 1,250,000
Last checked in November 2026.
First birds
Bad case: KES 100,000
Typical case: KES 90,000
Good case: KES 80,000
Last checked in November 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 137,900
Typical case: KES 136,600
Good case: KES 132,000
Last checked in November 2026.
Labour
Bad case: KES 29,600
Typical case: KES 29,300
Good case: KES 28,300
Last checked in November 2026.
Vaccination (plan with your vet)
Bad case: KES 9,900
Typical case: KES 9,800
Good case: KES 9,400
Last checked in November 2026.
Water and power
Bad case: KES 19,700
Typical case: KES 19,500
Good case: KES 18,900
Last checked in November 2026.
New chicks (average per month)
Bad case: KES 5,900
Typical case: KES 5,100
Good case: KES 4,300
Last checked in November 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in November 2026.
per 50 kg bag (laying)
Last checked in November 2026.
Running cost per month (KES)
Bad case: KES 202,900
Typical case: KES 200,100
Good case: KES 192,900
Last checked in November 2026.
Income and profit per month once the birds produce
Income per month (KES)
No reliable published figure was found.
Profit per month once the birds produce (KES)
No reliable published figure was found.
First-year figure after the setup cost (KES)
No reliable published figure was found.
When your setup money comes back
No reliable published figure was found.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in November 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in November 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in November 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/f96c9fdf85101979b476408422fe45e637e35d58624cc2589507ef97b001dccc/
```

#### Setup fixture: 1,000 layers (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 570,000
Typical case: KES 470,000
Good case: KES 370,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 600,000
Typical case: KES 500,000
Good case: KES 400,000
Last checked in December 2026.
First birds
Bad case: KES 120,000
Typical case: KES 110,000
Good case: KES 100,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 716,700 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: -KES 372,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 21,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/f0f05a88963b4b33e0e8ce18359b5beed163145899539fb8c85d21d788bff2c7/
```

#### Setup fixture: 1,000 layers (English, printed form)

```
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 570,000
Typical case: KES 470,000
Good case: KES 370,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 600,000
Typical case: KES 500,000
Good case: KES 400,000
Last checked in December 2026.
First birds
Bad case: KES 120,000
Typical case: KES 110,000
Good case: KES 100,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 716,700 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Typical case: -KES 372,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 21,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/15f2b59e525d0dd6791d98be22e21c2b8d9b41c91268ae68c579239ee380c2ed/
```

#### Setup fixture: 1,000 layers (Kiswahili, on screen)

```
English
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 570,000
Hali ya kawaida: KES 470,000
Hali nzuri: KES 370,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 600,000
Hali ya kawaida: KES 500,000
Hali nzuri: KES 400,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 120,000
Hali ya kawaida: KES 110,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 133,600
Hali ya kawaida: KES 132,300
Hali nzuri: KES 130,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 28,600
Hali ya kawaida: KES 28,300
Hali nzuri: KES 28,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,500
Hali ya kawaida: KES 9,400
Hali nzuri: KES 9,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 19,100
Hali ya kawaida: KES 18,900
Hali nzuri: KES 18,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 7,000
Hali ya kawaida: KES 6,200
Hali nzuri: KES 5,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 197,900
Hali ya kawaida: KES 195,100
Hali nzuri: KES 191,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 236,000
Hali ya kawaida: KES 257,800
Hali nzuri: KES 279,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 38,200
Hali ya kawaida: KES 62,700
Hali nzuri: KES 87,200
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 716,700 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali ya kawaida: -KES 372,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 21,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/0715e7f48fbca346b0b2c3b39729aed79e3608e814b35a075ad61f2a021a2c76/
```

#### Setup fixture: 1,000 layers (Kiswahili, printed form)

```
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 570,000
Hali ya kawaida: KES 470,000
Hali nzuri: KES 370,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 600,000
Hali ya kawaida: KES 500,000
Hali nzuri: KES 400,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 120,000
Hali ya kawaida: KES 110,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 133,600
Hali ya kawaida: KES 132,300
Hali nzuri: KES 130,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 28,600
Hali ya kawaida: KES 28,300
Hali nzuri: KES 28,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,500
Hali ya kawaida: KES 9,400
Hali nzuri: KES 9,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 19,100
Hali ya kawaida: KES 18,900
Hali nzuri: KES 18,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 7,000
Hali ya kawaida: KES 6,200
Hali nzuri: KES 5,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 197,900
Hali ya kawaida: KES 195,100
Hali nzuri: KES 191,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 236,000
Hali ya kawaida: KES 257,800
Hali nzuri: KES 279,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 38,200
Hali ya kawaida: KES 62,700
Hali nzuri: KES 87,200
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 716,700 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali ya kawaida: -KES 372,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 21,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/6ebe07f2f6025d0c8c2cb644a0da284a71d101d5325f34f1a49102c2489d05ae/
```

#### No-payback fixture: 1,000 layers (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,370,000
Typical case: KES 970,000
Good case: KES 870,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,400,000
Typical case: KES 1,000,000
Good case: KES 900,000
Last checked in December 2026.
First birds
Bad case: KES 120,000
Typical case: KES 110,000
Good case: KES 100,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,516,700 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 521,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/01efcd74b414dca39793bc9be6efbbe0021af8311544bd5cf0fe04d7fc61cd87/
```

#### No-payback fixture: 1,000 layers (English, printed form)

```
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,370,000
Typical case: KES 970,000
Good case: KES 870,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,400,000
Typical case: KES 1,000,000
Good case: KES 900,000
Last checked in December 2026.
First birds
Bad case: KES 120,000
Typical case: KES 110,000
Good case: KES 100,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,516,700 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 521,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/a09462c354c68613c23030c6c7cadd4cf598ff1850c5204b86a1082e560b3fbf/
```

#### No-payback fixture: 1,000 layers (Kiswahili, on screen)

```
English
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 1,370,000
Hali ya kawaida: KES 970,000
Hali nzuri: KES 870,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,400,000
Hali ya kawaida: KES 1,000,000
Hali nzuri: KES 900,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 120,000
Hali ya kawaida: KES 110,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 133,600
Hali ya kawaida: KES 132,300
Hali nzuri: KES 130,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 28,600
Hali ya kawaida: KES 28,300
Hali nzuri: KES 28,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,500
Hali ya kawaida: KES 9,400
Hali nzuri: KES 9,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 19,100
Hali ya kawaida: KES 18,900
Hali nzuri: KES 18,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 7,000
Hali ya kawaida: KES 6,200
Hali nzuri: KES 5,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 197,900
Hali ya kawaida: KES 195,100
Hali nzuri: KES 191,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 236,000
Hali ya kawaida: KES 257,800
Hali nzuri: KES 279,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 38,200
Hali ya kawaida: KES 62,700
Hali nzuri: KES 87,200
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,516,700 You could lose money: your setup money may not come back within 3 years.
Hali ya kawaida: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 521,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
You could lose money: your setup money may not come back within 3 years.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/83762ba4ea275de0d43e5536aa41bdda78e3495ba5e8c1b34a30cc2e8571cd82/
```

#### No-payback fixture: 1,000 layers (Kiswahili, printed form)

```
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 1,370,000
Hali ya kawaida: KES 970,000
Hali nzuri: KES 870,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,400,000
Hali ya kawaida: KES 1,000,000
Hali nzuri: KES 900,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 120,000
Hali ya kawaida: KES 110,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 133,600
Hali ya kawaida: KES 132,300
Hali nzuri: KES 130,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 28,600
Hali ya kawaida: KES 28,300
Hali nzuri: KES 28,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,500
Hali ya kawaida: KES 9,400
Hali nzuri: KES 9,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 19,100
Hali ya kawaida: KES 18,900
Hali nzuri: KES 18,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 7,000
Hali ya kawaida: KES 6,200
Hali nzuri: KES 5,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 197,900
Hali ya kawaida: KES 195,100
Hali nzuri: KES 191,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 236,000
Hali ya kawaida: KES 257,800
Hali nzuri: KES 279,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 38,200
Hali ya kawaida: KES 62,700
Hali nzuri: KES 87,200
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,516,700 You could lose money: your setup money may not come back within 3 years.
Hali ya kawaida: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 521,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
You could lose money: your setup money may not come back within 3 years.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/aa6f7b921b269ff5999b44c4ef4477d38688bd7dd89a5e88cf874364fafad773/
```

#### Late-payback fixture: 1,000 layers (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,070,000
Typical case: KES 970,000
Good case: KES 670,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,100,000
Typical case: KES 1,000,000
Good case: KES 700,000
Last checked in December 2026.
First birds
Bad case: KES 120,000
Typical case: KES 110,000
Good case: KES 100,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,216,700 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 321,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/8282c9bc2751372f2adb1623a23cfc6f33dd095dbe10580710475ae803920d45/
```

#### Late-payback fixture: 1,000 layers (English, printed form)

```
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 30,000
Typical case: KES 30,000
Good case: KES 30,000
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,070,000
Typical case: KES 970,000
Good case: KES 670,000
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,100,000
Typical case: KES 1,000,000
Good case: KES 700,000
Last checked in December 2026.
First birds
Bad case: KES 120,000
Typical case: KES 110,000
Good case: KES 100,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 133,600
Typical case: KES 132,300
Good case: KES 130,500
Last checked in December 2026.
Labour
Bad case: KES 28,600
Typical case: KES 28,300
Good case: KES 28,000
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 9,500
Typical case: KES 9,400
Good case: KES 9,300
Last checked in December 2026.
Water and power
Bad case: KES 19,100
Typical case: KES 18,900
Good case: KES 18,600
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 7,000
Typical case: KES 6,200
Good case: KES 5,400
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 197,900
Typical case: KES 195,100
Good case: KES 191,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 236,000
Typical case: KES 257,800
Good case: KES 279,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 38,200
Typical case: KES 62,700
Good case: KES 87,200
Last checked in December 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,216,700 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 321,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 232
Ridge caps: 112
Wire mesh (square metres): 356
Dwarf-wall blocks: 1656
Cement bags: 16
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/357bafca08e1ba4f964c9cc5b27b30eb1c258a1c772380aaf862041f0993a375/
```

#### Late-payback fixture: 1,000 layers (Kiswahili, on screen)

```
English
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 1,070,000
Hali ya kawaida: KES 970,000
Hali nzuri: KES 670,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,100,000
Hali ya kawaida: KES 1,000,000
Hali nzuri: KES 700,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 120,000
Hali ya kawaida: KES 110,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 133,600
Hali ya kawaida: KES 132,300
Hali nzuri: KES 130,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 28,600
Hali ya kawaida: KES 28,300
Hali nzuri: KES 28,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,500
Hali ya kawaida: KES 9,400
Hali nzuri: KES 9,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 19,100
Hali ya kawaida: KES 18,900
Hali nzuri: KES 18,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 7,000
Hali ya kawaida: KES 6,200
Hali nzuri: KES 5,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 197,900
Hali ya kawaida: KES 195,100
Hali nzuri: KES 191,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 236,000
Hali ya kawaida: KES 257,800
Hali nzuri: KES 279,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 38,200
Hali ya kawaida: KES 62,700
Hali nzuri: KES 87,200
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,216,700 You could lose money: your setup money may not come back within 3 years.
Hali ya kawaida: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 321,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/addf6cc2a3e7e2ae3b706a3091d7baf822c1a413cb706efbbef7a3718ee2ad26/
```

#### Late-payback fixture: 1,000 layers (Kiswahili, printed form)

```
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 30,000
Hali ya kawaida: KES 30,000
Hali nzuri: KES 30,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 1,070,000
Hali ya kawaida: KES 970,000
Hali nzuri: KES 670,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,100,000
Hali ya kawaida: KES 1,000,000
Hali nzuri: KES 700,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 120,000
Hali ya kawaida: KES 110,000
Hali nzuri: KES 100,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 133,600
Hali ya kawaida: KES 132,300
Hali nzuri: KES 130,500
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 28,600
Hali ya kawaida: KES 28,300
Hali nzuri: KES 28,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 9,500
Hali ya kawaida: KES 9,400
Hali nzuri: KES 9,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 19,100
Hali ya kawaida: KES 18,900
Hali nzuri: KES 18,600
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 7,000
Hali ya kawaida: KES 6,200
Hali nzuri: KES 5,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 197,900
Hali ya kawaida: KES 195,100
Hali nzuri: KES 191,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 236,000
Hali ya kawaida: KES 257,800
Hali nzuri: KES 279,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 38,200
Hali ya kawaida: KES 62,700
Hali nzuri: KES 87,200
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,216,700 You could lose money: your setup money may not come back within 3 years.
Hali ya kawaida: -KES 872,500 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 321,300 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Kununua ndege wapya baadaye
By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 232
Vifuniko vya kigongo cha paa: 112
Wavu wa waya (mita za mraba): 356
Matofali ya ukuta mfupi: 1656
Mifuko ya saruji: 16
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/5f29112ed98d5150a9348c9f5da0d35a2d458731e09ec1b9fd8634f990fef108/
```

#### Ready-to-lay gap fixture (ii): 1,000 layers (English, on screen)

```
Kiswahili
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 25,200
Typical case: KES 25,200
Good case: KES 25,200
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,674,800
Typical case: KES 1,574,800
Good case: KES 1,474,800
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,700,000
Typical case: KES 1,600,000
Good case: KES 1,500,000
Last checked in December 2026.
First birds
Bad case: KES 900,000
Typical case: KES 850,000
Good case: KES 800,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 140,600
Typical case: KES 136,600
Good case: KES 132,000
Last checked in December 2026.
Labour
Bad case: KES 30,100
Typical case: KES 29,300
Good case: KES 28,300
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 10,000
Typical case: KES 9,800
Good case: KES 9,400
Last checked in December 2026.
Water and power
Bad case: KES 20,100
Typical case: KES 19,500
Good case: KES 18,900
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 5,800
Typical case: KES 5,100
Good case: KES 4,300
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 206,600
Typical case: KES 200,100
Good case: KES 192,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 263,200
Typical case: KES 273,600
Good case: KES 287,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 56,600
Typical case: KES 73,500
Good case: KES 94,100
Last checked in December 2026.
per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,100,000 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 830,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 500,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 195
Ridge caps: 96
Wire mesh (square metres): 297
Dwarf-wall blocks: 1377
Cement bags: 12
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/7277374ed06ca9aa8f4e667fbc81c009c5246033eb728dc806fa45b8cea6129e/
```

#### Ready-to-lay gap fixture (ii): 1,000 layers (English, printed form)

```
Your full plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.
Space check
Your land holds the houses and the other places for the 1000 birds you asked for.
Budget check
Your budget of KES 50,000,000 covers the money needed, even at its high end.
Setup costs, item by item
Houses
Bad case: KES 25,200
Typical case: KES 25,200
Good case: KES 25,200
Last checked in December 2026.
Other places
Bad case: KES 0
Typical case: KES 0
Good case: KES 0
Last checked in December 2026.
Equipment
Bad case: KES 1,674,800
Typical case: KES 1,574,800
Good case: KES 1,474,800
Last checked in December 2026.
Setup cost (KES)
Bad case: KES 1,700,000
Typical case: KES 1,600,000
Good case: KES 1,500,000
Last checked in December 2026.
First birds
Bad case: KES 900,000
Typical case: KES 850,000
Good case: KES 800,000
Last checked in December 2026.
These are already counted in the first-year figure below. They are not added to the setup total.
Running costs per month, item by item
Layers
Feed
Bad case: KES 140,600
Typical case: KES 136,600
Good case: KES 132,000
Last checked in December 2026.
Labour
Bad case: KES 30,100
Typical case: KES 29,300
Good case: KES 28,300
Last checked in December 2026.
Vaccination (plan with your vet)
Bad case: KES 10,000
Typical case: KES 9,800
Good case: KES 9,400
Last checked in December 2026.
Water and power
Bad case: KES 20,100
Typical case: KES 19,500
Good case: KES 18,900
Last checked in December 2026.
New chicks (average per month)
Bad case: KES 5,800
Typical case: KES 5,100
Good case: KES 4,300
Last checked in December 2026.
Feed bag size
per 50 kg bag (rearing)
Last checked in December 2026.
per 50 kg bag (laying)
Last checked in December 2026.
Running cost per month (KES)
Bad case: KES 206,600
Typical case: KES 200,100
Good case: KES 192,800
Last checked in December 2026.
Income and profit per month once the birds produce
Income per month (KES)
Bad case: KES 263,200
Typical case: KES 273,600
Good case: KES 287,000
Last checked in December 2026.
Profit per month once the birds produce (KES)
Bad case: KES 56,600
Typical case: KES 73,500
Good case: KES 94,100
Last checked in December 2026.
per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
First-year figure after the setup cost (KES)
Bad case: -KES 1,100,000 You could lose money: your setup money may not come back within 3 years.
Typical case: -KES 830,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Good case: -KES 500,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Last checked in December 2026.
first year: income less running costs and less the setup cost
When your setup money comes back
Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Buying new birds later
By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Last checked in December 2026.
By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Last checked in December 2026.
What the money means
These figures are rough. They are for the 1000 birds your land and your budget of KES 50000000 can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend.
Materials list
Approximate; confirm with your fundi.
Layers
Roof sheets: 195
Ridge caps: 96
Wire mesh (square metres): 297
Dwarf-wall blocks: 1377
Cement bags: 12
Before you build
All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
The structure must be designed and checked by a qualified builder or engineer.
Check with your county about building approval and distances from neighbours, boundaries and water sources before building.
Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/21a96f92c0efb40ae033e9a06fddacbf50bba84ef81084594a1399e212f2e35b/
```

#### Ready-to-lay gap fixture (ii): 1,000 layers (Kiswahili, on screen)

```
English
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 25,200
Hali ya kawaida: KES 25,200
Hali nzuri: KES 25,200
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 1,674,800
Hali ya kawaida: KES 1,574,800
Hali nzuri: KES 1,474,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,700,000
Hali ya kawaida: KES 1,600,000
Hali nzuri: KES 1,500,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 900,000
Hali ya kawaida: KES 850,000
Hali nzuri: KES 800,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 140,600
Hali ya kawaida: KES 136,600
Hali nzuri: KES 132,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 30,100
Hali ya kawaida: KES 29,300
Hali nzuri: KES 28,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 10,000
Hali ya kawaida: KES 9,800
Hali nzuri: KES 9,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 20,100
Hali ya kawaida: KES 19,500
Hali nzuri: KES 18,900
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 5,800
Hali ya kawaida: KES 5,100
Hali nzuri: KES 4,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 206,600
Hali ya kawaida: KES 200,100
Hali nzuri: KES 192,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 263,200
Hali ya kawaida: KES 273,600
Hali nzuri: KES 287,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 56,600
Hali ya kawaida: KES 73,500
Hali nzuri: KES 94,100
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,100,000 You could lose money: your setup money may not come back within 3 years.
Hali ya kawaida: -KES 830,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 500,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Kununua ndege wapya baadaye
By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 195
Vifuniko vya kigongo cha paa: 96
Wavu wa waya (mita za mraba): 297
Matofali ya ukuta mfupi: 1377
Mifuko ya saruji: 12
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/3963bca3ae3c76fba07e16acd9c807f892a335ff90e0f2f55ecd8dbde5173526/
```

#### Ready-to-lay gap fixture (ii): 1,000 layers (Kiswahili, printed form)

```
Mpango wako kamili (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.
Ukaguzi wa nafasi
Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
Ukaguzi wa bajeti
Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
Gharama za kuanzisha, moja moja
Mabanda
Hali mbaya: KES 25,200
Hali ya kawaida: KES 25,200
Hali nzuri: KES 25,200
Ilikaguliwa mwisho mwezi Desemba 2026.
Sehemu nyingine
Hali mbaya: KES 0
Hali ya kawaida: KES 0
Hali nzuri: KES 0
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaa
Hali mbaya: KES 1,674,800
Hali ya kawaida: KES 1,574,800
Hali nzuri: KES 1,474,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya kuanzisha (KES)
Hali mbaya: KES 1,700,000
Hali ya kawaida: KES 1,600,000
Hali nzuri: KES 1,500,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Ndege wa kwanza
Hali mbaya: KES 900,000
Hali ya kawaida: KES 850,000
Hali nzuri: KES 800,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha.
Gharama za uendeshaji kwa mwezi, moja moja
Tabaka
Chakula
Hali mbaya: KES 140,600
Hali ya kawaida: KES 136,600
Hali nzuri: KES 132,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Wafanyakazi
Hali mbaya: KES 30,100
Hali ya kawaida: KES 29,300
Hali nzuri: KES 28,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Chanjo (panga na daktari wako wa mifugo)
Hali mbaya: KES 10,000
Hali ya kawaida: KES 9,800
Hali nzuri: KES 9,400
Ilikaguliwa mwisho mwezi Desemba 2026.
Maji na umeme
Hali mbaya: KES 20,100
Hali ya kawaida: KES 19,500
Hali nzuri: KES 18,900
Ilikaguliwa mwisho mwezi Desemba 2026.
Vifaranga vipya (wastani kwa mwezi)
Hali mbaya: KES 5,800
Hali ya kawaida: KES 5,100
Hali nzuri: KES 4,300
Ilikaguliwa mwisho mwezi Desemba 2026.
Ukubwa wa mfuko wa chakula
per 50 kg bag (rearing)
Ilikaguliwa mwisho mwezi Desemba 2026.
per 50 kg bag (laying)
Ilikaguliwa mwisho mwezi Desemba 2026.
Gharama ya uendeshaji kwa mwezi (KES)
Hali mbaya: KES 206,600
Hali ya kawaida: KES 200,100
Hali nzuri: KES 192,800
Ilikaguliwa mwisho mwezi Desemba 2026.
Mapato na faida kwa mwezi ndege wakianza kuzalisha
Mapato kwa mwezi (KES)
Hali mbaya: KES 263,200
Hali ya kawaida: KES 273,600
Hali nzuri: KES 287,000
Ilikaguliwa mwisho mwezi Desemba 2026.
Faida kwa mwezi ndege wakianza kuzalisha (KES)
Hali mbaya: KES 56,600
Hali ya kawaida: KES 73,500
Hali nzuri: KES 94,100
Ilikaguliwa mwisho mwezi Desemba 2026.
per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
Hali mbaya: -KES 1,100,000 You could lose money: your setup money may not come back within 3 years.
Hali ya kawaida: -KES 830,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Hali nzuri: -KES 500,000 Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Ilikaguliwa mwisho mwezi Desemba 2026.
first year: income less running costs and less the setup cost
Pesa yako ya kuanzisha inarudi lini
Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
You could lose money: your setup money may not come back within 3 years.
Kununua ndege wapya baadaye
By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
Ilikaguliwa mwisho mwezi Desemba 2026.
By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
Ilikaguliwa mwisho mwezi Desemba 2026.
Maana ya pesa hizi
Takwimu hizi ni za makadirio. Ni za ndege 1000 ambao eneo lako na bajeti yako ya KES 50000000 vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa.
Orodha ya vifaa
Makadirio; thibitisha na fundi wako.
Tabaka
Mabati ya paa: 195
Vifuniko vya kigongo cha paa: 96
Wavu wa waya (mita za mraba): 297
Matofali ya ukuta mfupi: 1377
Mifuko ya saruji: 12
Kabla ya kujenga
Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.
Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/a6c71ab72102e5118be26075e49d35ebbcdd60810cf2e6df82f8051e4f2ec723/
```

## 9. Reading table for the one SLICE-010 reading (AC7)

Every new Swahili line beside its English line. All are made up, unchecked and marked unapproved in
apps/planner/wording.json. No existing wording entry is changed. The count's own lines and labels (loss, setup, payback, dip,
restock, profit labels, the bag-size label) stay English on a Kiswahili page, marked as English, until the wording release (as on
step 1). Reused unchanged on step 2: `case_bad`, `case_typical`, `case_good`, `row_setup`, `row_running`,
`row_profit_total`, `row_profit_type`, `row_first_year`, `step1_*` headings, `fixed_line_money`, `checked_in`,
`old_range_flag`, `no_figure`, `warning`, `money_warning`, `estimate_line`, `structure_note`, `county_note`,
`plan_link_line`, the top-line entries and the type names.

| Entry | New or changed | English draft | Swahili draft | Requirements' wording |
| --- | --- | --- | --- | --- |
| `step2.confirm_note` | new | Happy with this? Press Confirm to get your full plan: the costs item by item, the profit, the first-year figure, when your setup money comes back, and the materials list. | Umeridhika? Bonyeza Thibitisha upate mpango wako kamili: gharama moja moja, faida, takwimu ya mwaka wa kwanza, lini pesa za kuanzisha zitarudi, na orodha ya vifaa. | - |
| `step2.confirm_button` | new | Confirm | Thibitisha | - |
| `step2.title` | new | Your full plan (draft) | Mpango wako kamili (rasimu) | - |
| `step2.setup_heading` | new | Setup costs, item by item | Gharama za kuanzisha, moja moja | - |
| `step2.item_houses` | new | Houses | Mabanda | - |
| `step2.item_places` | new | Other places | Sehemu nyingine | - |
| `step2.item_equipment` | new | Equipment | Vifaa | - |
| `step2.item_first_birds` | new | First birds | Ndege wa kwanza | FR-005 (a): "first birds" (a setup item) |
| `step2.first_birds_note` | new | These are already counted in the first-year figure below. They are not added to the setup total. | Hizi tayari zimehesabiwa kwenye takwimu ya mwaka wa kwanza hapa chini. Hazijaongezwa kwenye jumla ya gharama ya kuanzisha. | - |
| `step2.running_heading` | new | Running costs per month, item by item | Gharama za uendeshaji kwa mwezi, moja moja | - |
| `step2.item_feed` | new | Feed | Chakula | FR-005 (b): "feed with its bag size" |
| `step2.item_labour` | new | Labour | Wafanyakazi | FR-005 (b): labour |
| `step2.item_health` | new | Vaccination (plan with your vet) | Chanjo (panga na daktari wako wa mifugo) | FR-005 (b): "vaccination (plan with your vet)" |
| `step2.item_water_power` | new | Water and power | Maji na umeme | FR-005 (b): "water, power" |
| `step2.item_chicks` | new | New chicks (average per month) | Vifaranga vipya (wastani kwa mwezi) | - |
| `step2.item_shared` | new | Costs shared by the whole plan | Gharama za pamoja za mpango mzima | - |
| `step2.item_total_running` | new | Running cost per month, {name} (KES) | Gharama ya uendeshaji kwa mwezi, {name} (KES) | - |
| `step2.feed_bag_heading` | new | Feed bag size | Ukubwa wa mfuko wa chakula | - |
| `step2.income_heading` | new | Income and profit per month once the birds produce | Mapato na faida kwa mwezi ndege wakianza kuzalisha | - |
| `step2.income_type` | new | Income per month, {name} (KES) | Mapato kwa mwezi, {name} (KES) | - |
| `step2.income_total` | new | Income per month (KES) | Mapato kwa mwezi (KES) | - |
| `step2.meaning_heading` | new | What the money means | Maana ya pesa hizi | - |
| `step2.materials_heading` | new | Materials list | Orodha ya vifaa | - |
| `step2.materials_label` | new | Approximate; confirm with your fundi. | Makadirio; thibitisha na fundi wako. | Q-145, BR-002: "approximate; confirm with your fundi" (the requirements' words; capital letter and full stop added) |
| `step2.mat_roof_sheets` | new | Roof sheets | Mabati ya paa | - |
| `step2.mat_ridge_caps` | new | Ridge caps | Vifuniko vya kigongo cha paa | - |
| `step2.mat_wire_mesh` | new | Wire mesh (square metres) | Wavu wa waya (mita za mraba) | - |
| `step2.mat_dwarf_blocks` | new | Dwarf-wall blocks | Matofali ya ukuta mfupi | - |
| `step2.mat_cement_bags` | new | Cement bags | Mifuko ya saruji | - |
| `step2.standin_money_meaning` | new | These figures are rough. They are for the {birds} birds your land and your budget of KES {budget} can carry. Prices and results change, so check each figure with your fundi and a registered vet before you spend. | Takwimu hizi ni za makadirio. Ni za ndege {birds} ambao eneo lako na bajeti yako ya KES {budget} vinaweza kubeba. Bei na matokeo hubadilika, kwa hiyo hakiki kila takwimu na fundi wako na daktari wa mifugo aliyesajiliwa kabla ya kutumia pesa. | - |

komy's own page (English only, as the page already is): one new column header, "Step 2 plans made".

## Test run (tester)

Tester pass 1, 2026-12-13. Independent run in the clone at head
f89bf1dbd3659bdd11d1a2cfed4b7706556964e9 (branch t-048-step2-plan); working
tree clean before and after. Tests authored by the implementer this task
(senior-dev): the new tests/test_planner_task027.py and the two allowed kept-test
edits; the tester wrote no tests.

### Run 1 — full suite

- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""`
- Result: **2227 passed, 5 skipped, 0 failed, 0 errors** in 993.53 s (16:33).
- Five skips, all opt-in: test_planner_concurrency.py:350 and :394 (timed runs),
  test_planner_logs.py:409 (log run), test_planner_task023.py:344 (timed run),
  test_planner_threads.py:199 (mixed run).

### Run 2 — task tests with -v -rA

- Command: the same interpreter and environment over tests/test_planner_task027.py,
  tests/test_planner_step1.py, tests/test_planner_counts.py,
  tests/test_planner_task023.py, tests/test_planner_task026.py,
  tests/test_planner_check.py (order as listed), `-v -rA --create-db -o addopts=""`.
- Result: **681 passed, 1 skipped** in 445.87 s (7:25). The only skip is
  test_planner_task023.py:344 (the opt-in timed run).
- tests/test_planner_task027.py alone: 116 passed in 209.85 s (3:29); its module
  setup and finalizer bring both databases to the head, so it also passes when run
  alone (the order note in section 2 holds).

### CI at the task head, and the base

- Head run 49118402342 (push, workflow check, branch t-048-step2-plan, head
  f89bf1dbd3659bdd11d1a2cfed4b7706556964e9): **success**. One job, one pytest step,
  `python -m pytest --create-db`, no xdist — single-process whole-suite, as section 2
  records. Log summary: **2225 passed, 7 skipped** in 1468.83 s (24:28).
- Base run 49109940930 (push on main, head
  4fe61c589890de74a7dada9477b9e378ea3bba87): success. Summary: **2109 passed,
  7 skipped** in 632.70 s.
- Skips: base 7 = head 7 (AC6 tolerance met). The local 5 are the opt-in runs; the
  two further CI skips are environment-conditional checks that pass locally
  (test_log_limits_deploy.py:389-390 needs root; test_planner_house_view.py:303-309
  needs Node and Playwright/Chromium). Totals agree: 2232 tests either way
  (2225 + 7; 2227 + 5).

### Diff and scope (AC6)

- `git diff --stat 4fe61c5 HEAD`: 22 files, 5628 insertions, 67 deletions, all in the
  spec's Files in scope (apps/planner/*, made_up_materials_tables/*, migration 0010,
  templates/planner/plan.html and step2.html, wording.json, docs/evidence,
  tests/test_planner_counts.py, tests/test_planner_step1.py, new
  tests/test_planner_task027.py).
- `git diff --quiet 4fe61c5 HEAD` reports no differences for apps/numreader and the
  other prohibited areas (apps/core, apps/web, apps/ops, config, templates/web,
  deploy, docs/runbooks, requirements.txt, .github).
- tests: `--stat` shows only test_planner_counts.py (15 lines),
  test_planner_step1.py (9 lines) and the new test_planner_task027.py (1048 lines).
  `git diff --quiet 4fe61c5 HEAD -- tests` with those three excluded reports no
  differences, so every other test file is byte-identical.
- Both allowed kept-test diffs were read: test_planner_step1.py changes only the
  line-415 markers into the one-POST-form check (allowed change (iv));
  test_planner_counts.py only adds the seventh number/column and the Step2Count
  cleanup (allowed). No other assertion is weakened.
- Shared templates _front_link.html, _marker.html and _tab.html are byte-identical;
  apps/planner/lists, made_up_tables, made_up_money_tables and fit_tables.py are
  byte-identical; migrations 0001 to 0009 are byte-identical (only 0010 is added).

### Migration and fingerprint

- Section 7a's per-database migrate record is present and consistent with the code:
  the platform database applies 0010 (planner_step2count) and holds the planner_*
  count tables; the planner database applies 0010 and holds only django_migrations
  and planner_plan. Migration 0010 is CreateModel Step2Count plus the AlterField on
  plan.state; routers.PlannerRouter.PLATFORM_MODELS includes "step2count".
- The step 1 allow-list fingerprint
  3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c is unchanged:
  it is the constant at tests/test_planner_task026.py:225,
  test_ac2_the_allow_list_is_pinned_by_its_fingerprint passed in run 2, and
  apps/planner/lists is byte-identical.

### Acceptance-criteria coverage

| AC | Covering test / evidence | Result |
| --- | --- | --- |
| AC1 | test_ac1_every_money_item_equals_the_count_with_its_lines (8 fixtures); test_ac1_the_committed_fixtures_give_step_2_for_each_type_and_a_mix (6); test_ac1_no_step_2_for_an_unconfirmed_plan; test_ac1_materials_equal_the_rules_worked_from_the_stored_house_parts_and_carry_the_label (3); test_ac1_a_no_source_house_part_* (6); test_ac1_no_post_spacing_*; test_step_2_rows_are_chosen_by_identity_for_one_two_and_three_types (6) and test_step_2_rows_by_identity_in_a_no_figure_case | pass |
| AC2 | test_ac2_confirm_is_a_post_with_the_token_in_the_body_and_turns_the_plan_to_step_2; test_ac2_a_second_press_while_the_attempt_runs_*; test_ac2_an_attempt_stopped_for_5_minutes_*; test_ac2_the_hourly_sweep_*; test_ac2_a_fifth_planner_request_*; test_ac2_a_withheld_or_failed_reply_* (5 ways); test_ac2_with_the_switch_off_*; test_ac2_an_unknown_or_deleted_token_*; test_ac2_a_plan_deleted_while_the_attempt_runs_*; test_ac2_open_for_help_on_step_2_writes_nothing | pass |
| AC3 | test_ac3_the_monthly_step_2_count_equals_the_first_step_2_plans_and_survives_deletion; test_ac3_a_failed_attempt_is_not_counted_and_a_deleted_plan_cannot_be_counted_again; test_ac3_a_crash_before_the_count_loses_nothing_the_next_open_raises_it_once; tests/test_planner_counts.py::test_komys_page_shows_daily_and_monthly_counts_equal_to_the_scripted_run | pass |
| AC4 | test_ac4_step_2_of_a_far_too_small_plan_is_for_the_birds_asked_with_the_top_line_first (2 languages x 2 units x 3 shortages x 4 type sets) | pass |
| AC5 | test_ac5_the_top_line_money_range_carries_its_month_and_the_flag_when_more_than_6_months_old (old and recent, both languages); test_ac5_exactly_the_step_2_ranges_older_than_6_whole_months_are_flagged; test_ac5_an_unsourced_figure_and_every_figure_derived_from_it_* (2 sources, both languages); test_ac5_the_top_line_shows_the_oldest_month_when_its_values_carry_different_months | pass |
| AC6 | Run 1 full suite; CI head run 49118402342 success; diff/scope checks above; skips 7 = base 7 | pass |
| AC7 | Section 9 reading table (30 step2.* entries, both languages); reviewer pass 2 counted it against the wording diff; owner is the product-owner, not the tester | OPEN |

Failures: none. No flake reruns were needed.

