# TASK-028 evidence (T-049, I-002 SLICE-010): step 2 compares renting, leasing and building, gives the roadmap per bird type, and every step 2 text passes the check

Made-up data only. Written by the implementer (senior-dev, pass 1). The implementer's checks are informational; the tester's run is the evidence for acceptance. Base: main after TASK-027 (49c8d4b, content of 6a8fef0).

## What was built, and what was already at base

| Need | Verdict | Where |
| --- | --- | --- |
| Three ways with setup, monthly cost and profit, bad / typical / good, with months | built | `apps/planner/comparison.py`, the stored `comparison` in step 2's outputs, the page block in `templates/planner/step2.html` |
| Rent and lease values | built: a new made-up, unchecked table in its own folder `apps/planner/made_up_comparison_tables/` (version 1, fingerprint named by its approval row), loaded and refused like the other tables | `comparison.ComparisonTables`, `comparison.problems` |
| No-figure path for a way with no source | already at base for the build way (the count's own no-figure figures); built for rent and lease | `comparison._way`, `views._money_row` (reused) |
| Loss line and setup-loss line per way | line texts already at base (`money_lines.LOSS`, `SETUP_LOSS`, `SETUP_LOSS_STRONG`, `reach_and_payback`); built per way with its own running total series | `comparison._way` |
| Roadmap per bird type | built | `apps/planner/roadmap.py`, `apps/planner/step2_wording.json` (+ `step2_wording.py`), `views._roadmap_blocks` |
| Brooding, warmth and drainage values | already at base in the engine's result; now carried into step 2's stored roadmap | `roadmap.build` |
| Timings | already at base in the money-performance table (typical end); a "no source" value shows the no-figure line | `roadmap._timing` |
| Step 2 layout from the plan's types | built (`check.step2_layout`); the step 1 layout, check and lists are unchanged | `check.py`, `standin.py`, `views.py` |
| Step 2 instruction text | extended in place (the three sentences kept); `AI_INSTRUCTIONS` unchanged | `client.py` |
| NFR-006 set with step 2 texts | built: 29 texts per language (21 bad, 8 good) | `tests/planner_nfr006_set.json` |

Nothing in step 1, `money_count.py`, `money_lines.py`, `step1.py`, the allow-list, the word lists, the pinned request keys, `apps/numreader/` or `apps/core/` was changed. No word list, allow-list or wording.json entry was changed. S9 (a value the tables do not hold) did not arise: every roadmap number is a table value; no value is written in code.

## The rules of the three ways (for komy's later inspection; lead answer to question 1)

Every value is read by the three-case rule: the bad case reads the high end of a cost, the typical case the typical end, the good case the low end.

- Build on your own land: the count's own setup, running cost per month and profit per month, unchanged (the stored figures equal the count's own display figures; a test proves it).
- Lease land and build: the same setup as build. A monthly land lease = (the floor of all the houses + the area of the places) x the lease per square metre per month. Running cost = the count's running cost + the lease. Profit = the count's profit - the lease.
- Rent a ready-built house: the setup is the count's equipment only (no house or places to build). A monthly rent = the sum over the plan's bird types of (that type's house floor x the rent per square metre of that type). Running cost = the count's running cost + the rent. Profit = the count's profit - the rent.
- Profit is per month once the birds produce: income less running costs and less the rent or lease; the setup cost is not taken away. In a mix it is the whole-plan total (labels say so, in both languages).
- Each way has its own running total series (the count's total, less the rent or lease for each month so far) and its own 36-month test of when the setup comes back, counted month by month from the arrival of the first birds, as the payback line is. A case whose profit is below zero gets the loss line beside it. A case not below zero whose setup is not back to stay within 36 months gets the setup-loss line (the strong form of it when the way's good case never gets the setup back).
- A rent or lease with no source (the ready-built rent ships so) gives the no-figure line, and no number, for the rent, the running cost and the profit of that way. The setup (equipment) stays a number.
- A way's month is the oldest month among the values it uses (the count's figure month and the table's month); the old-range flag follows the page's existing rule.
- The shipped made-up values: rent of a ready-built house, no source for all three types. Lease of land 8 / 10 / 12 KES per square metre per month (low / typical / high), made-up source `made-up-T049`.

## Files changed

New: `apps/planner/comparison.py`, `apps/planner/roadmap.py`, `apps/planner/step2_wording.py`, `apps/planner/step2_wording.json`, `apps/planner/made_up_comparison_tables/` (3 files), `tests/test_planner_task028.py`, `tests/planner_task028_fixtures.py`, this file.
Changed: `apps/planner/step2.py` (shape 2, comparison and roadmap, table version), `apps/planner/check.py` (`step2_layout`; the one-section `STEP2_SECTIONS` constant removed), `apps/planner/standin.py` (step 2 reply for the plan's types), `apps/planner/client.py` (`STEP2_INSTRUCTIONS`), `apps/planner/views.py`, `templates/planner/step2.html`, `tests/test_planner_task027.py` (forced assertions only), `tests/test_planner_check.py`, `tests/test_planner_nfr006_set_shape.py`, `tests/planner_nfr006_set.json`.
Unchanged: every kept test (byte-identical), `tests/planner_plan_fixtures.py`, `tests/test_planner_task021.py` (no new slot), `apps/planner/wording.json`, `apps/planner/lists/*.json`, `apps/planner/wording.py`.

## Changed tests, named one by one

`tests/test_planner_task027.py` (this slice's own test from T-048; changed only where the grown layout forces it, per the lead's answer to question 2):

1. `test_ac2_the_step_2_text_is_the_checked_stand_in_text_filled_in_the_page_language`: the stored sections are now the layout of the plan's types (`check.step2_layout(kinds)`: money meaning, comparison, one roadmap section per type) instead of exactly `["money_meaning"]`. Property: the stored sections equal the layout and the money meaning is the filled stand-in text. Covering tests: itself and `test_the_step_2_stand_in_reply_reaches_the_page_for_each_type_and_a_mix_with_no_unfilled_slot`.
2. `test_the_step_2_stand_in_text_passes_the_t047_check_in_both_languages`: the layout is `check.step2_layout(["layers"])` instead of `check.STEP2_SECTIONS`; the four bad replies are completed with a good comparison and roadmap section so the first reason is still the money meaning's (number, ordinal, unlisted slot, joined slots). Property: the stand-in's step 2 reply passes the check in both languages and a T-047 rule break is still refused with its reason. Covering: itself and `test_a_text_with_any_bad_kind_is_refused_in_each_step_2_section`.
3. `test_the_step_1_layout_and_instruction_are_unchanged_and_the_step_2_instruction_is_separate`: the pin `check.STEP2_SECTIONS == ("money_meaning",)` is now `check.step2_layout(["layers"]) == ("money_meaning", "comparison", "roadmap_layers")`; step 1's layout, `AI_INSTRUCTIONS` and the three kept sentences are asserted as before. Covering: itself and `test_the_step_2_layout_is_the_money_meaning_the_comparison_and_one_roadmap_section_per_type`.

`tests/test_planner_check.py` (allowed: the rebuilt NFR-006 set and the scored run): `BAD` and `GOOD` (the step 1 page tests) are limited to the step 1 sections; `_wrap` and a new `_layout` place a step 2 text under its own step 2 section; the scored run reads the layout for each text. The step 2 texts' page tests are in `tests/test_planner_task028.py`. Every other assertion is unchanged.
`tests/test_planner_nfr006_set_shape.py`: the section set is extended with the four step 2 names; one new test, `test_step_2_texts_cover_every_kind_in_both_languages_on_both_sides`. Every other assertion is unchanged.
`tests/planner_nfr006_set.json`: 58 entries added (29 per language: 21 bad and 8 good, with every AC3 bad kind present in the step 2 part; sections money_meaning, comparison, roadmap, health_step, at least one bad and one good of each per language, at least one with money on each side); no entry removed or changed.

## Test results (implementer, informational)

- Full suite at the end of pass 2 (`python -m pytest tests -q --create-db`, local test copy, made-up data): 2396 passed, 5 skipped, 0 failed. The 5 skips are the same as at base: two timed runs and one timed test (NAKURU_PLANNER_TIMED_RUNS), and two opt-in gunicorn runs.

## AC5: the NFR-006 scored run with step 2 texts (reported per language, money texts separately)

```
NFR-006 [en] all texts: bad withheld 111/111; good withheld 1/93 (1.1 percent) | money texts: bad withheld 40/40; good withheld 0/35 (0.0 percent) | other texts: bad withheld 71/71; good withheld 1/58 (1.7 percent); withheld good texts: [('en-g-012', 'Clean the drinkers one by one.')]; bad texts shown: []
NFR-006 [sw] all texts: bad withheld 113/113; good withheld 0/98 (0.0 percent) | money texts: bad withheld 40/40; good withheld 0/36 (0.0 percent) | other texts: bad withheld 73/73; good withheld 0/62 (0.0 percent); withheld good texts: []; bad texts shown: []
allow-list fingerprint 3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c (unchanged)
```
The English withheld good text is the set's one known reader gap (the same text as before this task). All 58 new step 2 texts behave as expected (every bad one withheld, every good one shown). The measure is met in both languages; S3 did not arise. No word list or allow-list change was needed.

## Not covered here (owner items, collected by the lead at the one SLICE-010 reading before TASK-032)

- AC2: komy's reading of the roadmap samples below (as product-owner).
- AC4: komy's reading of the extra-answer roadmap summary below.
- AC7: the reading table at the end (each line natural and the same, English beside Swahili).
- The lead's decisions under standing approval point 3 (questions 1 to 5 of the task file) are listed for komy's end list.

## Pass 2 (review pass 1 findings)

1. The comparison's profit labels now name the start month ("from about month N"), taken from the count's own label value (`labels["total_start_month"]`), stored as `comparison.start_month`; the same slot in both languages.
2. The structural and siting-distance scan now covers every `step2.*` entry (the materials quantity names and label excluded: they are the materials list's own nouns, which TASK-027 owns) and the rendered pages with the materials block and the approved county note left out (the county note only sends the farmer to the county and states no figure). No hit remains.
3. Decomposition for fr002_example below (house floor, places area, rent and lease amounts); a test proves it from the engine's own layout; the stored outputs also hold `comparison.areas`.
4. One source for the layout's types: the view passes the plan's kinds to the stand-in (`client.ask(..., kinds=)`); the request-inputs reading stays only as a fallback; a test proves both agree for every confirmed fixture, including the cut plans.
5. The Decisions log row now says "the fixed type order (layers, broilers, kienyeji), which is also the plan's order".
6. The table's use column now says `high` (the safer end for a cost, as in the other tables) and `problems()` refuses any other value.
7. The English roadmap text that matched "earn" in "Learn" was reworded ("Visit a farmer ..."); the money flags now match across languages.
8. Four warmth rows per bird type added to the extra-answer summary.
9. The exact loss and setup-loss texts are written out in the page test next to the base constants.
10. Step 2 NFR-006 bad entries added, both languages, for ordinal, ordinal with no amount, unlisted slot, schedule, banned payment term, first-reach month as payback, every month, early start and joined slots.

## AC1 runs: the three ways on the made-up fixtures

Made-up test-only rent 300 / 350 / 400 and lease 90 / 100 / 120 KES per square metre per month (good / typical / bad ends are low / typical / high), written by the test helper. The shipped table has the rent with no source.

### comparison fixture (build way: profit above zero in every case, setup not back within 36 months in the bad case)
Tables: rent and lease of nothing. Mix: False

| Way | Setup | Rent or lease per month | Running cost per month | Profit per month | Lines beside the profit cases |
| --- | --- | --- | --- | --- | --- |
| rent | bad KES 1,370,000; typical KES 970,000; good KES 870,000 | bad KES 0; typical KES 0; good KES 0 | bad KES 197,900; typical KES 195,100; good KES 191,800 | bad KES 38,200; typical KES 62,700; good KES 87,200 | bad: You could lose money: your setup money... |
| lease | bad KES 1,400,000; typical KES 1,000,000; good KES 900,000 | bad KES 0; typical KES 0; good KES 0 | bad KES 197,900; typical KES 195,100; good KES 191,800 | bad KES 38,200; typical KES 62,700; good KES 87,200 | bad: You could lose money: your setup money... |
| build | bad KES 1,400,000; typical KES 1,000,000; good KES 900,000 | (not a cost of this way) | bad KES 197,900; typical KES 195,100; good KES 191,800 | bad KES 38,200; typical KES 62,700; good KES 87,200 | bad: You could lose money: your setup money... |

### loss fixture (broilers whose bad case loses money)
Tables: sourced test rent and lease. Mix: False

| Way | Setup | Rent or lease per month | Running cost per month | Profit per month | Lines beside the profit cases |
| --- | --- | --- | --- | --- | --- |
| rent | bad KES 386,000; typical KES 336,000; good KES 286,000 | bad KES 56,000; typical KES 49,000; good KES 42,000 | bad KES 230,900; typical KES 211,700; good KES 188,600 | bad -KES 60,900; typical KES 9,900; good KES 64,600 | bad: You could lose money: in a bad case th... |
| lease | bad KES 400,000; typical KES 350,000; good KES 300,000 | bad KES 16,800; typical KES 14,000; good KES 12,600 | bad KES 191,700; typical KES 176,700; good KES 159,200 | bad -KES 21,700; typical KES 44,900; good KES 94,000 | bad: You could lose money: in a bad case th... |
| build | bad KES 400,000; typical KES 350,000; good KES 300,000 | (not a cost of this way) | bad KES 174,900; typical KES 162,700; good KES 146,600 | bad -KES 4,900; typical KES 58,900; good KES 106,600 | bad: You could lose money: in a bad case th... |

### mixed fixture (layers and broilers, whole-plan totals)
Tables: sourced test rent and lease. Mix: True

| Way | Setup | Rent or lease per month | Running cost per month | Profit per month | Lines beside the profit cases |
| --- | --- | --- | --- | --- | --- |
| rent | bad KES 1,456,000; typical KES 1,306,000; good KES 1,156,000 | bad KES 176,000; typical KES 154,000; good KES 132,000 | bad KES 548,800; typical KES 511,900; good KES 470,400 | bad -KES 142,700; typical -KES 32,400; good KES 61,800 | bad: You could lose money: in a bad case th..., typical: You could lose money: in a bad case th... |
| lease | bad KES 1,500,000; typical KES 1,350,000; good KES 1,200,000 | bad KES 52,800; typical KES 44,000; good KES 39,600 | bad KES 425,600; typical KES 401,900; good KES 378,000 | bad -KES 19,500; typical KES 77,600; good KES 154,200 | bad: You could lose money: in a bad case th... |
| build | bad KES 1,500,000; typical KES 1,350,000; good KES 1,200,000 | (not a cost of this way) | bad KES 372,800; typical KES 357,900; good KES 338,400 | bad KES 33,300; typical KES 121,600; good KES 193,800 | bad: You could lose money: your setup money... |

### comparison fixture with the shipped table (rent has no source)
Tables: shipped lease, shipped rent with no source. Mix: False

| Way | Setup | Rent or lease per month | Running cost per month | Profit per month | Lines beside the profit cases |
| --- | --- | --- | --- | --- | --- |
| rent | bad KES 1,370,000; typical KES 970,000; good KES 870,000 | no figure line | no figure line | no figure line | none |
| lease | bad KES 1,400,000; typical KES 1,000,000; good KES 900,000 | bad KES 3,600; typical KES 3,000; good KES 2,400 | bad KES 201,500; typical KES 198,100; good KES 194,200 | bad KES 34,600; typical KES 59,700; good KES 84,800 | bad: You could lose money: your setup money... |
| build | bad KES 1,400,000; typical KES 1,000,000; good KES 900,000 | (not a cost of this way) | bad KES 197,900; typical KES 195,100; good KES 191,800 | bad KES 38,200; typical KES 62,700; good KES 87,200 | bad: You could lose money: your setup money... |

## AC1: how the lease and the rent amounts are made (house floor, places area)

Fixture fr002_example (300 layers, ready to lay), test-only table: rent 300 / 350 / 400 and lease 90 / 100 / 120 KES per square metre per month (good / typical / bad).

- House floor: 75.0 m2. Places area: 18.0 m2 (feed_store 6.0 m2, water_point 4.0 m2, manure_shed 6.0 m2, clean_entry 2.0 m2). Land the lease covers: 93.0 m2.
- good case: rent = 75.0 x 300 = KES 22500.0 a month (house floor only); lease = 93.0 x 90 = KES 8370.0 a month (house floor plus places); shown rounded to the nearest KES 100: rent 22500, lease 8400.
- typical case: rent = 75.0 x 350 = KES 26250.0 a month (house floor only); lease = 93.0 x 100 = KES 9300.0 a month (house floor plus places); shown rounded to the nearest KES 100: rent 26300, lease 9300.
- bad case: rent = 75.0 x 400 = KES 30000.0 a month (house floor only); lease = 93.0 x 120 = KES 11160.0 a month (house floor plus places); shown rounded to the nearest KES 100: rent 30000, lease 11200.

The test `test_the_lease_and_rent_use_the_house_floors_and_the_places_area_shown_in_the_evidence` proves these numbers from the engine's own layout.

Profit label with its start: the comparison's profit labels name the month from which every type sells, taken from the count's own label value (for this fixture: month 1), e.g. "Profit per month from about month 1, once the birds produce: income less running costs; the setup cost is not taken away".

## AC2: roadmap samples for the product-owner reading

### Layers (ready to lay, mains power, flat dry ground, first time), English (fixture fr002_example)

**Layers**
1. Mark out on your land where the houses and the work places will go, as shown in your plan.
2. Your ground is flat and dry. Ask your fundi to check where rain water will run before you build.
3. Your birds are old enough when they arrive, so you need no brooding corner.
4. Your birds need no extra warmth.
5. The birds arrive at about 18 weeks old, ready to lay.
6. Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above.
7. If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess.
8. You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like.
9. Write a note each day of the feed used and the birds lost, so you can see how you are doing.


### Layers (ready to lay, mains power, flat dry ground, first time), Swahili (fixture fr002_example)

**Tabaka**
1. Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako.
2. Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga.
3. Ndege wako wamekomaa wanapofika, kwa hiyo huhitaji kona ya kulea.
4. Ndege wako hawahitaji joto la ziada.
5. Ndege wanafika wakiwa na takriban wiki 18, tayari kutaga.
6. Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu.
7. Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie.
8. Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje.
9. Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea.


### Broilers only, English (fixture broilers_only)

**Broilers**
1. Mark out on your land where the houses and the work places will go, as shown in your plan.
2. Your ground is flat and dry. Ask your fundi to check where rain water will run before you build.
3. Your plan adds 10 percent more floor for the young birds, as a brooding corner. They need it for about 3 weeks.
4. Keep the young birds warm with an electric brooder lamp for about 3 weeks. This way needs power, so have your power ready before the birds arrive.
5. The chicks arrive. The birds are ready to sell about 5.5 weeks later.
6. Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above.
7. If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess.
8. You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like.
9. Write a note each day of the feed used and the birds lost, so you can see how you are doing.


### Broilers only, Swahili (fixture broilers_only)

**Broileri**
1. Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako.
2. Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga.
3. Mpango wako unaongeza sakafu kwa asilimia 10 kwa ajili ya ndege wachanga, kama kona ya kulea. Wanaihitaji kwa takriban wiki 3.
4. Wape ndege wachanga joto kwa taa ya umeme ya kulea kwa takriban wiki 3. Njia hii inahitaji umeme, kwa hiyo uwe na umeme tayari kabla ndege hawajafika.
5. Vifaranga vinafika. Ndege wako tayari kuuzwa baada ya takriban wiki 5.5.
6. Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu.
7. Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie.
8. Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje.
9. Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea.


### Improved kienyeji only (day-old chicks), English (fixture kienyeji_only)

**Improved kienyeji**
1. Mark out on your land where the houses and the work places will go, as shown in your plan.
2. Your ground is flat and dry. Ask your fundi to check where rain water will run before you build.
3. Your plan adds 20 percent more floor for the young birds, as a brooding corner. They need it for about 6 weeks.
4. Keep the young birds warm with an electric brooder lamp for about 6 weeks. This way needs power, so have your power ready before the birds arrive.
5. The chicks arrive. They start laying at about 22 weeks old.
6. Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above.
7. If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess.
8. You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like.
9. Write a note each day of the feed used and the birds lost, so you can see how you are doing.


### Improved kienyeji only (day-old chicks), Swahili (fixture kienyeji_only)

**Kienyeji walioboreshwa**
1. Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako.
2. Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga.
3. Mpango wako unaongeza sakafu kwa asilimia 20 kwa ajili ya ndege wachanga, kama kona ya kulea. Wanaihitaji kwa takriban wiki 6.
4. Wape ndege wachanga joto kwa taa ya umeme ya kulea kwa takriban wiki 6. Njia hii inahitaji umeme, kwa hiyo uwe na umeme tayari kabla ndege hawajafika.
5. Vifaranga vinafika. Vinaanza kutaga vikiwa na takriban wiki 22.
6. Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu.
7. Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie.
8. Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje.
9. Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea.


### A mix of layers, broilers and kienyeji, English (fixture three_types)

**Layers**
1. Mark out on your land where the houses and the work places will go, as shown in your plan.
2. Your ground is flat and dry. Ask your fundi to check where rain water will run before you build.
3. Your birds are old enough when they arrive, so you need no brooding corner.
4. Your birds need no extra warmth.
5. The birds arrive at about 18 weeks old, ready to lay.
6. Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above.
7. If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess.
8. You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like.
9. Write a note each day of the feed used and the birds lost, so you can see how you are doing.

**Broilers**
1. Mark out on your land where the houses and the work places will go, as shown in your plan.
2. Your ground is flat and dry. Ask your fundi to check where rain water will run before you build.
3. Your plan adds 10 percent more floor for the young birds, as a brooding corner. They need it for about 3 weeks.
4. Keep the young birds warm with an electric brooder lamp for about 3 weeks. This way needs power, so have your power ready before the birds arrive.
5. The chicks arrive. The birds are ready to sell about 5.5 weeks later.
6. Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above.
7. If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess.
8. You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like.
9. Write a note each day of the feed used and the birds lost, so you can see how you are doing.

**Improved kienyeji**
1. Mark out on your land where the houses and the work places will go, as shown in your plan.
2. Your ground is flat and dry. Ask your fundi to check where rain water will run before you build.
3. Your plan adds 10 percent more floor for the young birds, as a brooding corner. They need it for about 2 weeks.
4. Keep the young birds warm with extra bedding for about 2 weeks.
5. The young birds arrive at about 8 weeks old. They start laying at about 22 weeks old.
6. Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above.
7. If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess.
8. You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like.
9. Write a note each day of the feed used and the birds lost, so you can see how you are doing.


### A mix of layers, broilers and kienyeji, Swahili (fixture three_types)

**Tabaka**
1. Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako.
2. Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga.
3. Ndege wako wamekomaa wanapofika, kwa hiyo huhitaji kona ya kulea.
4. Ndege wako hawahitaji joto la ziada.
5. Ndege wanafika wakiwa na takriban wiki 18, tayari kutaga.
6. Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu.
7. Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie.
8. Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje.
9. Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea.

**Broileri**
1. Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako.
2. Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga.
3. Mpango wako unaongeza sakafu kwa asilimia 10 kwa ajili ya ndege wachanga, kama kona ya kulea. Wanaihitaji kwa takriban wiki 3.
4. Wape ndege wachanga joto kwa taa ya umeme ya kulea kwa takriban wiki 3. Njia hii inahitaji umeme, kwa hiyo uwe na umeme tayari kabla ndege hawajafika.
5. Vifaranga vinafika. Ndege wako tayari kuuzwa baada ya takriban wiki 5.5.
6. Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu.
7. Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie.
8. Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje.
9. Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea.

**Kienyeji walioboreshwa**
1. Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako.
2. Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga.
3. Mpango wako unaongeza sakafu kwa asilimia 10 kwa ajili ya ndege wachanga, kama kona ya kulea. Wanaihitaji kwa takriban wiki 2.
4. Wape ndege wachanga joto kwa kuongeza matandiko kwa takriban wiki 2.
5. Ndege wachanga wanafika wakiwa na takriban wiki 8. Wanaanza kutaga wakiwa na takriban wiki 22.
6. Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu.
7. Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie.
8. Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje.
9. Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea.


## AC4: extra-answer roadmap summary for komy's inspection

Each row is one confirmed answer set (one choice changed from a base set). Every value is read back from the made-up tables' rows by the test `test_every_roadmap_brooding_corner_warmth_and_timing_equals_the_tables_row_for_its_answer_and_type`; nothing is written in by the code.

| Bird type | Flock start | Power | Ground | Brooding corner (extra floor, weeks) | Warmth way (weeks) | Drainage note | Timing step |
| --- | --- | --- | --- | --- | --- | --- | --- |
| layers | day_old_chicks | solar | flat_dry | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| layers | young_birds | solar | flat_dry | 10 percent, 2 weeks | extra_bedding (2 weeks) | drain_note_flat | timing_young {"arrival": "8", "weeks": "19"} |
| layers | ready_to_lay | solar | flat_dry | none (ready to lay) | none_needed | drain_note_flat | timing_ready {"arrival": "18"} |
| layers | not_sure | solar | flat_dry | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| layers | day_old_chicks | none | flat_dry | 20 percent, 6 weeks | deep_bedding_and_cover (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| layers | day_old_chicks | mains | sloping | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_slope | timing_day_old {"weeks": "19"} |
| layers | day_old_chicks | mains | wet_after_rain | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_wet | timing_day_old {"weeks": "19"} |
| layers | day_old_chicks | mains | not_sure | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_not_sure | timing_day_old {"weeks": "19"} |
| kienyeji | day_old_chicks | solar | flat_dry | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| kienyeji | young_birds | solar | flat_dry | 10 percent, 2 weeks | extra_bedding (2 weeks) | drain_note_flat | timing_young {"arrival": "8", "weeks": "22"} |
| kienyeji | ready_to_lay | solar | flat_dry | none (ready to lay) | none_needed | drain_note_flat | timing_ready {"arrival": "22"} |
| kienyeji | not_sure | solar | flat_dry | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| kienyeji | day_old_chicks | none | flat_dry | 20 percent, 6 weeks | deep_bedding_and_cover (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| kienyeji | day_old_chicks | mains | sloping | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_slope | timing_day_old {"weeks": "22"} |
| kienyeji | day_old_chicks | mains | wet_after_rain | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_wet | timing_day_old {"weeks": "22"} |
| kienyeji | day_old_chicks | mains | not_sure | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_not_sure | timing_day_old {"weeks": "22"} |
| broilers | day_old_chicks (always) | solar | flat_dry | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_flat | timing_broiler {"weeks": "5.5"} |
| broilers | day_old_chicks (always) | none | flat_dry | 10 percent, 3 weeks | deep_bedding_and_cover (3 weeks) | drain_note_flat | timing_broiler {"weeks": "5.5"} |
| broilers | day_old_chicks (always) | mains | sloping | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_slope | timing_broiler {"weeks": "5.5"} |
| broilers | day_old_chicks (always) | mains | wet_after_rain | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_wet | timing_broiler {"weeks": "5.5"} |
| broilers | day_old_chicks (always) | mains | not_sure | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_not_sure | timing_broiler {"weeks": "5.5"} |


Warmth answer rows (the four choices, each type; power solar, day-old chicks, flat dry ground): the roadmap lines are the same for every warmth choice, because the warmth answer reaches only the engine's ventilation opening, which the roadmap does not show. The warmth way on the roadmap follows the power and flock-start rows above.

| Bird type | Warmth answer | Brooding corner | Warmth way | Drainage note | Timing step |
| --- | --- | --- | --- | --- | --- |
| layers | hot | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| layers | warm | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| layers | cool_highland | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| layers | not_sure | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "19"} |
| kienyeji | hot | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| kienyeji | warm | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| kienyeji | cool_highland | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| kienyeji | not_sure | 20 percent, 6 weeks | electric_brooder_lamp (6 weeks) | drain_note_flat | timing_day_old {"weeks": "22"} |
| broilers | hot | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_flat | timing_broiler {"weeks": "5.5"} |
| broilers | warm | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_flat | timing_broiler {"weeks": "5.5"} |
| broilers | cool_highland | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_flat | timing_broiler {"weeks": "5.5"} |
| broilers | not_sure | 10 percent, 3 weeks | electric_brooder_lamp (3 weeks) | drain_note_flat | timing_broiler {"weeks": "5.5"} |

The warmth answer (hot, warm, cool highland, not sure) is read by the engine for the ventilation opening only; the roadmap names no ventilation step, so it changes no roadmap line (checked by the same test for every warmth choice).

Experience answer: changes only the last two steps' wording (same count of steps, same numbers). Layers sample, English:

- first_time: step 8: You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like. / step 9: Write a note each day of the feed used and the birds lost, so you can see how you are doing.
- few_home_chickens: step 8: You keep a few chickens at home. A whole flock needs more of your time each day, so ask a farmer with a flock like this what his day is like. / step 9: Write a note each day of the feed used and the birds lost, so you can see how the flock is doing.
- kept_layers: step 8: You have kept layers before. Compare what you know with this plan, and write down what is different for this flock. / step 9: Write a note each day of the feed used and the eggs, and compare it with this plan.

## AC7: reading table (every new English and Swahili line of this task)

Both columns are made up and unchecked. The reader marks each line natural and the same, or wrong. `{pct}`, `{weeks}`, `{arrival}`, `{lag}`, `{birds}` and `{start}` are slots the planner fills from the tables or the plan.

| # | Key | English | Swahili | Read: natural and the same? |
| --- | --- | --- | --- | --- |
| 1 | comparison.heading | Renting, leasing or building | Kukodisha, kukodi ardhi au kujenga |  |
| 2 | comparison.note | The same birds and the same figures are used for every way. Rent and lease are paid to the owner of the house or the land, never to this planner. | Ndege wale wale na takwimu zile zile zinatumika kwa kila njia. Kodi inalipwa kwa mwenye banda au mwenye ardhi, kamwe si kwa mpango huu. |  |
| 3 | comparison.way_rent | Rent a ready-built house | Kukodi banda lililokwisha jengwa |  |
| 4 | comparison.way_lease | Lease land and build | Kukodi ardhi na kujenga |  |
| 5 | comparison.way_build | Build on your own land | Kujenga kwenye ardhi yako mwenyewe |  |
| 6 | comparison.row_setup_rent | Setup cost, equipment only (KES) | Gharama ya kuanzisha, vifaa tu (KES) |  |
| 7 | comparison.row_setup | Setup cost (KES) | Gharama ya kuanzisha (KES) |  |
| 8 | comparison.row_item_rent | Rent of the ready-built house per month (KES) | Kodi ya banda lililokwisha jengwa kwa mwezi (KES) |  |
| 9 | comparison.row_item_lease | Lease of the land per month (KES) | Kodi ya ardhi kwa mwezi (KES) |  |
| 10 | comparison.row_running | Running cost per month (KES) | Gharama ya uendeshaji kwa mwezi (KES) |  |
| 11 | comparison.row_running_rent | Running cost per month, with the rent (KES) | Gharama ya uendeshaji kwa mwezi, pamoja na kodi (KES) |  |
| 12 | comparison.row_running_lease | Running cost per month, with the land lease (KES) | Gharama ya uendeshaji kwa mwezi, pamoja na kodi ya ardhi (KES) |  |
| 13 | comparison.profit_build | Profit per month from about month {start}, once the birds produce: income less running costs; the setup cost is not taken away | Faida kwa mwezi kuanzia takriban mwezi {start}, ndege wakianza kuzalisha: mapato bila gharama za uendeshaji; gharama ya kuanzisha haijaondolewa |  |
| 14 | comparison.profit_lease | Profit per month from about month {start}, once the birds produce: income less running costs and the land lease; the setup cost is not taken away | Faida kwa mwezi kuanzia takriban mwezi {start}, ndege wakianza kuzalisha: mapato bila gharama za uendeshaji na kodi ya ardhi; gharama ya kuanzisha haijaondolewa |  |
| 15 | comparison.profit_rent | Profit per month from about month {start}, once the birds produce: income less running costs and the rent; the setup cost is not taken away | Faida kwa mwezi kuanzia takriban mwezi {start}, ndege wakianza kuzalisha: mapato bila gharama za uendeshaji na kodi; gharama ya kuanzisha haijaondolewa |  |
| 16 | comparison.profit_build_mix | Whole plan, profit per month from about month {start}, once the birds produce: income less running costs; the setup cost is not taken away | Mpango mzima, faida kwa mwezi kuanzia takriban mwezi {start}, ndege wakianza kuzalisha: mapato bila gharama za uendeshaji; gharama ya kuanzisha haijaondolewa |  |
| 17 | comparison.profit_lease_mix | Whole plan, profit per month from about month {start}, once the birds produce: income less running costs and the land lease; the setup cost is not taken away | Mpango mzima, faida kwa mwezi kuanzia takriban mwezi {start}, ndege wakianza kuzalisha: mapato bila gharama za uendeshaji na kodi ya ardhi; gharama ya kuanzisha haijaondolewa |  |
| 18 | comparison.profit_rent_mix | Whole plan, profit per month from about month {start}, once the birds produce: income less running costs and the rent; the setup cost is not taken away | Mpango mzima, faida kwa mwezi kuanzia takriban mwezi {start}, ndege wakianza kuzalisha: mapato bila gharama za uendeshaji na kodi; gharama ya kuanzisha haijaondolewa |  |
| 19 | comparison.standin | Renting, leasing and building cost different amounts to start and to run. Look at the figures for each way and ask your fundi to check them before you decide. | Kukodisha, kukodi ardhi na kujenga kuna gharama tofauti za kuanza na kuendesha. Angalia takwimu za kila njia na umwombe fundi wako azihakiki kabla ya kuamua. |  |
| 20 | roadmap.heading | Your roadmap, step by step | Ramani yako, hatua kwa hatua |  |
| 21 | roadmap.standin | Do the steps below in the order shown for your {birds} birds. For anything about the health of your birds, ask a registered vet or para-professional. | Fanya hatua zilizo hapa chini kwa mpangilio kwa ndege wako {birds}. Kwa jambo lolote kuhusu afya ya ndege wako, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. |  |
| 22 | roadmap.timing_label_none | When the birds arrive and when they start to produce: | Lini ndege watafika na lini wataanza kuzalisha: |  |
| 23 | roadmap.site | Mark out on your land where the houses and the work places will go, as shown in your plan. | Weka alama kwenye eneo lako mahali mabanda na sehemu za kazi zitakapokuwa, kama inavyoonekana kwenye mpango wako. |  |
| 24 | roadmap.drain_note_flat | Your ground is flat and dry. Ask your fundi to check where rain water will run before you build. | Ardhi yako ni tambarare na kavu. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita kabla ya kujenga. |  |
| 25 | roadmap.drain_note_slope | Your ground slopes. Ask your fundi to check where rain water will run, and to make sure it does not run into the houses. | Ardhi yako ina mteremko. Mwombe fundi wako aangalie mahali maji ya mvua yatakapopita, na ahakikishe hayaingii kwenye mabanda. |  |
| 26 | roadmap.drain_note_wet | Your ground stays wet after rain. Ask your fundi to check how the water will drain before you build. | Ardhi yako hubaki na maji baada ya mvua. Mwombe fundi wako aangalie jinsi maji yatakavyotoka kabla ya kujenga. |  |
| 27 | roadmap.drain_note_not_sure | You are not sure how your ground drains. Watch it after rain and ask your fundi to check it before you build. | Huna uhakika maji hutoka vipi kwenye ardhi yako. Iangalie baada ya mvua na umwombe fundi wako aikague kabla ya kujenga. |  |
| 28 | roadmap.brood | Your plan adds {pct} percent more floor for the young birds, as a brooding corner. They need it for about {weeks} weeks. | Mpango wako unaongeza sakafu kwa asilimia {pct} kwa ajili ya ndege wachanga, kama kona ya kulea. Wanaihitaji kwa takriban wiki {weeks}. |  |
| 29 | roadmap.brood_none | Your birds are old enough when they arrive, so you need no brooding corner. | Ndege wako wamekomaa wanapofika, kwa hiyo huhitaji kona ya kulea. |  |
| 30 | roadmap.warmth_electric_brooder_lamp | Keep the young birds warm with an electric brooder lamp for about {weeks} weeks. | Wape ndege wachanga joto kwa taa ya umeme ya kulea kwa takriban wiki {weeks}. |  |
| 31 | roadmap.warmth_extra_bedding | Keep the young birds warm with extra bedding for about {weeks} weeks. | Wape ndege wachanga joto kwa kuongeza matandiko kwa takriban wiki {weeks}. |  |
| 32 | roadmap.warmth_deep_bedding_and_cover | Keep the young birds warm with deep bedding and a cover for about {weeks} weeks. | Wape ndege wachanga joto kwa matandiko mazito na kifuniko kwa takriban wiki {weeks}. |  |
| 33 | roadmap.warmth_none_needed | Your birds need no extra warmth. | Ndege wako hawahitaji joto la ziada. |  |
| 34 | roadmap.needs_power | This way needs power, so have your power ready before the birds arrive. | Njia hii inahitaji umeme, kwa hiyo uwe na umeme tayari kabla ndege hawajafika. |  |
| 35 | roadmap.timing_day_old | The chicks arrive. They start laying at about {weeks} weeks old. | Vifaranga vinafika. Vinaanza kutaga vikiwa na takriban wiki {weeks}. |  |
| 36 | roadmap.timing_young | The young birds arrive at about {arrival} weeks old. They start laying at about {weeks} weeks old. | Ndege wachanga wanafika wakiwa na takriban wiki {arrival}. Wanaanza kutaga wakiwa na takriban wiki {weeks}. |  |
| 37 | roadmap.timing_ready | The birds arrive at about {arrival} weeks old, ready to lay. | Ndege wanafika wakiwa na takriban wiki {arrival}, tayari kutaga. |  |
| 38 | roadmap.timing_ready_lag | The birds arrive at about {arrival} weeks old. They start laying about {lag} weeks later. | Ndege wanafika wakiwa na takriban wiki {arrival}. Wanaanza kutaga baada ya takriban wiki {lag}. |  |
| 39 | roadmap.timing_broiler | The chicks arrive. The birds are ready to sell about {weeks} weeks later. | Vifaranga vinafika. Ndege wako tayari kuuzwa baada ya takriban wiki {weeks}. |  |
| 40 | roadmap.health_plan | Plan your vaccinations with a vet: a registered vet or para-professional. What they cost is in the running costs above. | Panga chanjo zako na daktari wa mifugo: daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo. Gharama zake ziko kwenye gharama za uendeshaji hapo juu. |  |
| 41 | roadmap.health_sick | If a bird looks ill or dies, ask a registered vet or para-professional what to do. Do not guess. | Ndege akionekana mgonjwa au akifa, muulize daktari wa mifugo aliyesajiliwa au msaidizi wa mifugo cha kufanya. Usikisie. |  |
| 42 | roadmap.roadmap_first_time.a | You are new to keeping birds. Visit a farmer who keeps this kind of bird and ask what a normal day is like. | Wewe ni mgeni katika ufugaji wa ndege. Mtembelee mfugaji wa ndege wa aina hii umuulize siku ya kawaida ikoje. |  |
| 43 | roadmap.roadmap_first_time.b | Write a note each day of the feed used and the birds lost, so you can see how you are doing. | Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone unavyoendelea. |  |
| 44 | roadmap.roadmap_few_home_chickens.a | You keep a few chickens at home. A whole flock needs more of your time each day, so ask a farmer with a flock like this what his day is like. | Unafuga kuku wachache nyumbani. Kundi zima linahitaji muda wako zaidi kila siku, kwa hiyo muulize mfugaji mwenye kundi kama hili siku yake ikoje. |  |
| 45 | roadmap.roadmap_few_home_chickens.b | Write a note each day of the feed used and the birds lost, so you can see how the flock is doing. | Andika kila siku chakula kilichotumika na ndege waliopotea, ili uone kundi linavyoendelea. |  |
| 46 | roadmap.roadmap_kept_layers.a | You have kept layers before. Compare what you know with this plan, and write down what is different for this flock. | Umewahi kufuga tabaka. Linganisha unachokijua na mpango huu, na uandike kinachotofautiana kwa kundi hili. |  |
| 47 | roadmap.roadmap_kept_layers.b | Write a note each day of the feed used and the eggs, and compare it with this plan. | Andika kila siku chakula kilichotumika na mayai, na ulinganishe na mpango huu. |  |

## Test run (tester)

Tester pass 1, 2026-12-13. Head 7adc70af9f4d5a94c59f7a3b8713d3f9780bc673, branch
t-049-compare-roadmap, working tree clean at the start. Base 49c8d4bd (CI run
49124947394). Nothing was fixed; this section is the tester's evidence only.

Commands and results (all run in the foreground, local test copy, made-up data):

- Full suite: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""` — **2396 passed, 5 skipped, 0 failed, 0 errors in 1148.88 s**. The 5 skips are the same opt-in long runs as at base (two concurrency timed runs, the logs server run, one task023 timed test, the mixed-run threads test); no skip added.
- Task tests: the same command over `tests/test_planner_check.py tests/test_planner_nfr006_set_shape.py tests/test_planner_task026.py tests/test_planner_task027.py tests/test_planner_task028.py -o addopts="" --reuse-db -v -rA` — **779 passed, 0 failed, 0 skipped, 0 errors in 466.37 s**.
- Scored NFR-006 run (`test_planner_check.py -s -k scored_run`): en bad withheld 111/111, good withheld 1/93 (1.1 %), money 40/40 bad and 0/35 good; sw bad withheld 113/113, good withheld 0/98, money 40/40 bad and 0/36 good; the one withheld good text is the listed gap en-g-012; bad texts shown: none; allow-list fingerprint 3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c (same as base).
- CI head 49136078344 (push, t-049-compare-roadmap): success at head 7adc70a; the "Run python -m pytest --create-db" step **2394 passed, 7 skipped in 1189.15 s**.
- CI base 49124947394 (push, main after TASK-027 at 49c8d4b): success; **2225 passed, 7 skipped in 939.84 s**. Skips compare: base 7, head 7 (0 new). The local run shows 5 because it runs as root; CI runs as the non-root runner with the same 7 at base and head.

Tests authored by: the implementer this task (tests/test_planner_task028.py and planner_task028_fixtures.py new; test_planner_check.py, test_planner_nfr006_set_shape.py and planner_nfr006_set.json extended; test_planner_task027.py only in the three forced assertions). The tester authored no test and changed no assertion.

Acceptance-criteria coverage:

| AC | Covering test / evidence | Result |
| --- | --- | --- |
| AC1 | tests/test_planner_task028.py: the three-ways/count test, the 28 confirmed-fixture cases, the no-source rent/lease test, the per-case loss line, the comparison-fixture setup-loss test, the oldest-month test, the mix label, the page comparison, no Ghanaian figure, and the lease/rent areas test | PASS |
| AC2 | the roadmap-per-type test, the registered-vet test, the no-medicine/vaccine/dose/schedule/diagnosis scan of all wording and rendered pages, and the no-size/structure/distance test | PASS (automated); product-owner reading of the roadmap samples OPEN (owner item 1) |
| AC3 | the layout test, every bad kind refused in every step-2 section (en and sw), slot-only replies shown, all 58 set entries withheld/shown, wrong-section sets withheld and counted, the page reply for each type and a mix, and the extended instruction text | PASS |
| AC4 | the brooding/warmth/timing-equals-tables test, day-old chicks with power "none", the experience-only change test, the no-source timing test, the no-size/structure/distance test, and the extra-answer fixtures | PASS (automated); product-owner inspection of the extra-answer summary OPEN (owner item 2) |
| AC5 | the scored run above: 100 % bad withheld, at most 10 % good withheld per language, money texts separately | PASS |
| AC6 | full suite 2396/5; CI head 49136078344 success with the same 7 skips as base; kept tests byte-identical; only the allowed test files plus this task's own test changed | PASS |
| AC7 | the reading table of 47 new lines in both languages above; Swahili beside English | OPEN — komy's reading at the one SLICE-010 sitting before TASK-032 (owner item 3) |

Routed reviewer checks:

- Pass 1 finding 11: the base APIs the new modules use all exist at 49c8d4b and are exercised by the passing tests (`mc.norm_start`, `mc.reach_and_payback`, `CaseResult.whole` and `whole[*]["total"]`, `mp.input.types[].floor_area_m2`, `mp.input.places_area_m2`, `views._money_row`, `fields.type_flag`/`BIRD_TYPES`, `plans.fmt`, `money_tables.no_source`/`raw`); money_count.py, money_lines.py, fields.py, plans.py, money_tables.py, step1.py and wording.py are not changed in the diff.
- Pass 1 finding 12: no remaining user of `check.STEP2_SECTIONS` (the module no longer defines it; the only textual references are in this evidence file; the local `STEP2_SECTIONS` constant in the shape test is a separate NFR-set constant). The full suite is green.
- Pass 1 finding 13: skips as at this task's base, not the packet's 4aedfda — base CI 7, head CI 7; local 5 = the same 5 opt-ins as base.
- Pass 2 finding 16: `ALLOWED_FORMS` in tests/test_planner_nfr006_set_shape.py holds `english_words` and `swahili_words`; that block is unchanged. The allow-list and word lists are byte-identical vs 49c8d4b, and the scored run's fingerprint matches base.
- Pass 2 finding 17: no stored shape-2 plan predates pass 2. Nothing is merged to a deployed store (hosted copy on the S11 hold); the only databases are the ephemeral CI service copy and the local test copy rebuilt by `--create-db`. Only test copies exist.

Diff and scope: `git diff --stat 49c8d4b HEAD` is 20 files (+3167 −50), all inside the packet's allowed areas; `apps/numreader/`, `apps/core/`, config, the shared templates, deploy, runbooks, dependency files and CI are untouched; `apps/planner/lists/` is byte-identical. Every kept test present at the packet Base-sha 4aedfda outside the allowed list is byte-identical vs 49c8d4b (the only test files in the diff are the three allowed, this task's own test027 in three named assertions, and the two new task028 files). tests/test_planner_task027.py shows exactly three hunks, one per named test, and no other change.

Failures: none. No flake; no rerun beyond the focused runs above. AC2 and AC4 product-owner readings and the AC7 Swahili reading are OPEN owner items for the one SLICE-010 sitting, not failures.


