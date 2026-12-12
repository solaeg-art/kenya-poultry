# TASK-020 (T-039) evidence: step 1 carries the top line, the county note, a month on every money figure, the old-range flag and the no-figure line, on screen and printed

- Task: T-039 / I-002 TASK-020 (SLICE-009), branch `t-039-task020`, base `32d530e9130c7ff8c897bae2b140d93938eb3e41` (TASK-017 to TASK-019 merged). Implementer: Claude senior-dev, pass 1; pass 2 (review 1 fixes: no drawing line on step 1, month and flag on the budget range, pinned land wording, printed samples, exact no-figure counts); pass 3 (review 2 fixes and two owner rulings, below).
- Data: made-up tables, fixtures and text only (CON-004). Every amount, month and name below is made up.
- Nothing reaches the hosted test copy (S4, S11): no deploy file, setting, dependency or migration changed. Production unchanged (the planner switch stays off by default).
- Unchanged and byte-identical: the three shared partials, every existing migration, `fit_engine.py`, `fit_tables.py`, `money_*.py` and every kept test (including `tests/test_planner_link.py`).

## Where things are

- `apps/planner/step1.py`: each money row and each restock line now carries the month its values were last checked (the count's own `oldest_month`); `is_old` hands the count's own 6-month rule to the page. No change to what the count computes.
- `apps/planner/views.py`: `_top_lines` (case 3 only: the top line, then the drawing line when the land is short and the costs line when the money is short), `_land_x` (the land part of X, in the farmer's unit), `_dated` (the month line and the old-range flag, worked out when the page is drawn, from the stored month and the Kenya date), `_no_figure_lang` (the count's no-figure line shown from one wording entry in the page's language), the county note.
- `apps/planner/wording.json`: the entries in the reading table below. The unused `county_note` entry is replaced by the requirements' proposed wording (owner ruling 2026-12-12).
- `templates/planner/plan.html`: the top block first (inside `.sheet`), the month and flag under each money row and each restock line, the county note after the structure note, and the print rules (`@media print`) in the same file because shared styles are prohibited.
- Tests: new `tests/test_planner_step1_lines.py` (AC1 to AC3); `tests/planner_step1_evidence.py` and `tests/test_planner_step1_evidence.py` changed (below).

## Decisions and differences the reviewer should know

1. **The fixed lines on step 1 (pass 2, owner ruling of komy, 2026-12-12).** The drawing's fixed line ("This drawing is for the birds you asked for...") is not shown on step 1; it belongs with the drawing (SLICE-010). On step 1 the top line is followed only by the money fixed line ("These costs are for the birds you asked for. Your money does not cover them."), when the money is short, so a land-short plan has the top line alone. This amends AC1 for step 1. The unused `fixed_line_land` entry was removed.
2. **The top line says which is short (pass 3, owner ruling of komy, 2026-12-12).** Three entries on the requirements' base line "Your land or money is not enough; you would need about X more": land only ("Your land is not enough; you would need {X}."), money only ("Your money is not enough; ...") or both ("Your land and money are not enough; you would need {land X} and {money X}."). X is the land part (an area in the farmer's unit, or "about N m wider" / "about N m longer" with the area after it, the space check's own form) or the money part (the budget check's own range, rounded outward, "up to about KES N more" when the good end is zero). No new number is computed. All three forms, with Swahili drafts, are in the reading table.
3. **The month on each figure.** The requirements' form is "last checked in March 2026" (FR-020, Q-128). It is shown once under each three-case row (the row is one figure: bad, typical and good), as "Last checked in March 2026.", and under each restock line. The month is the oldest of the values the figure draws on, as the count gives it. The budget check's "about KES A to B more" range carries the money-needed figure's oldest month and the old-range flag (pass 2, same two entries). That month is the asked birds' own money-needed month (pass 3: the count of the asked plan is made when the plan is cut, so a cut plan does not borrow the placed plan's month; a wiring test makes the count report a different month for the asked birds and checks the page shows it. A case-2 fixture whose asked and placed months differ cannot be built from the approved tables' structure: both plans have the same types (a cut keeps every type) and read the same table rows, only the bird counts and floor areas differ; checked over 42 cut plans with a different month on every value, none differed. The first test of this kind (a real cut plan) is kept as a regression guard). The sample writer prints the budget check's month and flag as it does for rows and restocks (pass 3, document regenerated); the payback line counts months, not money, and carries none; the typed budget and "up to about KES N more" carry none (FR-003).
4. **The old-range flag.** A fixed line under the month, "This range may be out of date.", on exactly the figures whose month is more than 6 whole months before the current month in Kenya time (the count's own `is_old`). It is worked out when the page is drawn, from the stored month, so a plan opened later is judged by the day it is opened. A plan stored by TASK-019 holds no month and shows neither line.
5. **The no-figure line.** TASK-019 already showed the line (English, marked `lang="en"` on a Swahili page). It is now one wording entry, `no_figure`, English identical to `money_lines.NO_FIGURE`, with a Swahili draft; the budget check, the money rows, the payback line and the restock lines show that same entry in the page's language. It is not shown twice and no third spelling of the budget is added (the "KES 2,000,000" and "KES 2000000" forms stay as TASK-019 left them, for TASK-021).
6. **The money warning.** It already names the plan's oldest month (TASK-019, from the count's `oldest_month`). Unchanged; tests now prove it moves with the tables (AC3).
7. **County note.** One paragraph in the notes section of every step 1, the requirements' proposed wording (BR-008). It is in the printed form: the print rules hide only the other-language link.
8. **Print layout.** Inside `plan.html`: on paper the top block becomes a table header group, which browsers repeat at the head of every printed sheet (ADR-023 (5)); the language link is hidden; list items, flags and notes do not split across sheets. **Not checked in a browser:** the print model here is page text plus CSS; the printed-form samples below are a model (the page text without the other-language link, top block marked), not a print rendering. The lead does a real browser print check at test time.
9. **Retired and untouched.** `layers_only`, `field_budget_band` and the old `county_note` text are not used by any page; the first two are left for TASK-021/023.
10. **Money-count English lines on a Swahili page** (the labels, the payback and restock lines, the lines beside cases) stay English and marked `lang="en"` as in TASK-019; only the no-figure line gained a Swahili form.

## Owner ruling (a), pass 3: the setup-loss warning shown once - NOT DONE, needs the lead

"You could lose money: your setup money may not come back within 3 years." appears beside a first-year case and, as the payback box, under the payback line. The requirements require both places: FR-020 says the setup-loss line sits "beside a payback line that says 'not within 3 years' and beside a first-year case ... that is not a running loss but whose setup money does not come back within 36 months", and VER-032 pins the no-payback fixture: "the setup-loss line appears beside the bad-case first-year figure and beside the payback line". Showing it once would break that pinned placement (and TASK-018's pinned lines), so nothing was changed. The lead and komy need to decide whether to amend the requirement.

## Changed and new tests, and why

| File | Change | Reason |
| --- | --- | --- |
| `tests/test_planner_step1_lines.py` | new | AC1 (case 3 top line and fixed lines, 4 type sets x 3 shortages x metres and feet x 2 languages), AC2 (county note and no siting distance on every step 1 of the 37 fixtures x 2 languages, and the print rules keep it), AC3 (month on every row and restock line, flags for exactly the old ranges on six moved-clock dates and the 6-month boundary, no-figure lines, the money warning's month, the 100 KB limit). |
| `tests/planner_step1_evidence.py` | changed | The sample page writer now lays out the top block, the month and flag lines, the county note and a printed-form variant, and writes the reading table; new samples for case 3, dated and no-source plans. |
| `tests/test_planner_step1_evidence.py` | changed | Compares this document's generated blocks (pages and reading table) with the writer. TASK-019's document is a record of that task and no longer equals the page (its pages had none of TASK-020's lines), so it is no longer compared. |
| `tests/test_planner_step1.py`, `tests/planner_plan_fixtures.py` | not changed | Every assertion still holds with the new lines (the new lines sit in separate paragraphs, not inside the rows' list items). |

## How each acceptance criterion is proved

| AC | Where | What it proves |
| --- | --- | --- |
| AC1 | `tests/test_planner_step1_lines.py::test_ac1_*` | (Step 1 carries the top line and, when money is short, the money line; no drawing line.) For layers, broilers, kienyeji and a mix, land-short, money-short and both-short, in metres and feet, in English and Swahili: the page's first words are the top line then the money line when money is short, written out in the test; X equals TASK-017's land "about more" and TASK-018's money "about more" called directly; the plan is for the birds asked; no top line or fixed line in cases 1 and 2; the print rules show the top block as a repeating header and hide only the other-language link. |
| AC2 | `test_ac2_*` | The county note, word for word in both languages, once on every step 1 of the 37 planner fixtures; no siting word or distance-from phrase in any other planner line; the print rules hide neither the note nor the top block. |
| AC3 | `test_ac3_*` | Dated tables on a moved clock (six dates): every row shows its month; the budget check's range with its month and flag (and none on "up to about KES N more"); a flag on exactly the rows whose month is more than 6 whole months old (boundary checked on five dates); restock lines likewise; a no-source egg price and chick price give the no-figure line and no number (and the Swahili line on a Swahili page); the money warning names the oldest month and moves with the tables; each no-figure line exactly once per affected figure; a plan stored without months still opens; a new plan reopened on a later date shows its months and that day's flags. |
| AC4 | the reading table below | Every new or changed wording entry, English beside Swahili beside the requirements' words. komy's reading is recorded in the last column. |
| AC5 | the full run below | 0 failures; kept files untouched. |

## AC4: the reading table (komy reads every English draft and every Swahili line before merge)

Drafts: the English of every entry except the county note, the money fixed line and the English of `no_figure` (those four are the requirements' own words); the Swahili of every entry. Money warning (`money_warning`): its month form is unchanged this task, so it is not in the table. komy's reading: to be recorded by the lead in the last column.

<!-- BEGIN GENERATED reading-table -->
| Entry | New or changed | English draft | Swahili draft | Requirements' wording |
| --- | --- | --- | --- | --- |
| `county_note` | changed (replaces the unused shorter entry) | Check with your county about building approval and distances from neighbours, boundaries and water sources before building. | Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga. | BR-008, proposed wording: "Check with your county about building approval and distances from neighbours, boundaries and water sources before building." |
| `top_line_land` | new | Your land is not enough; you would need {more}. | Eneo lako halitoshi; ungehitaji {more}. | FR-019/Q-138: "Your land or money is not enough; you would need about X more" (owner ruling 2026-12-12: say which is short) |
| `top_line_money` | new | Your money is not enough; you would need {more}. | Pesa zako hazitoshi; ungehitaji {more}. | same base line; money only |
| `top_line_both` | new | Your land and money are not enough; you would need {area} and {more}. | Eneo lako na pesa zako havitoshi; ungehitaji {area} na {more}. | same base line; land and money both short (FR-019: X is the land, the money "or both") |
| `top_land_area` | new | about {area} {area_unit} more | takriban {area} {area_unit} zaidi | FR-019/"How much fits": "about X more", the land as an area in the farmer's unit |
| `top_land_longer` | new | about {amount} {unit} longer (about {area} {area_unit} more) | urefu zaidi wa takriban {amount} {unit} (takriban {area} {area_unit} zaidi) | "How much fits": "about N m longer" (or feet), "with the area after it"; same words as the space check |
| `top_land_wider` | new | about {amount} {unit} wider (about {area} {area_unit} more) | upana zaidi wa takriban {amount} {unit} (takriban {area} {area_unit} zaidi) | "How much fits": "about N m wider" (or feet), "with the area after it"; same words as the space check |
| `fixed_line_money` | new | These costs are for the birds you asked for. Your money does not cover them. | Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia. | FR-019/Q-156, word for word: "These costs are for the birds you asked for. Your money does not cover them." |
| `checked_in` | new | Last checked in {month}. | Ilikaguliwa mwisho mwezi {month}. | FR-020, "Months last checked" (Q-128): "last checked in March 2026" |
| `old_range_flag` | new | This range may be out of date. | Kiwango hiki huenda kimepitwa na wakati. | FR-020: "a fixed line (Q-070) saying it may be out of date"; no words given |
| `no_figure` | new Swahili (English unchanged) | No reliable published figure was found. | Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. | FR-020: "a fixed line saying no reliable published figure was found"; English is TASK-018's line, unchanged |
<!-- END GENERATED reading-table -->

| Entry | komy's reading (reads naturally, says the same) |
| --- | --- |
| `county_note` | |
| `top_line` | |
| `top_line_both` | |
| `top_land_area` | |
| `top_land_longer` | |
| `top_land_wider` | |
| `fixed_line_money` | |
| `checked_in` | |
| `old_range_flag` | |
| `no_figure` | |

Pass 3 adds the three top-line forms (`top_line_land`, `top_line_money`, `top_line_both`) in place of the one `top_line` entry. Points for komy: (a) the side forms now read "about N m longer / wider (about A m² more)", the requirements' and the space check's own words. (b) The old-range flag and the month form have no exact words in the requirements; the English is a draft. (c) The Swahili of `no_figure` is new: until now a Swahili page showed the English line.

## Sample step 1 pages (screen text; the printed form for the case 3 pages)

Every page below is what the page's own layout function writes for made-up answers (a test proves this document holds exactly these pages). The printed form is the same text with the other-language link left out and the top block repeated at the head of every sheet. TASK-019's samples are re-laid here with the new lines (the dated tables' months are December 2026, so no flag shows until the dated samples).

<!-- BEGIN GENERATED step1-samples -->
#### Fits: land and money hold all 300 layers (committed made-up tables)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 2000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Land holds only part: 300 layers asked on a 20 m by 10 m piece of land

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need to be about 5 m longer (about 50 m² more).
  The figures below are for 240 of the 300 birds you asked for, the most that your land and your budget hold.
  - Layers: 240 of 300 birds
  This is a rough check of whether your land holds 240 birds and the other places they need.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 2000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 271,200
    Typical case: KES 262,200
    Good case: KES 253,200
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 47,700
    Typical case: KES 47,700
    Good case: KES 47,600
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 15,300
    Typical case: KES 21,400
    Good case: KES 25,800
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 47,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 31,900
    Good case: KES 81,900
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 11 to 24 months. It may come back around month 12 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 210,100 to 234,900 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 210,100 to 234,900 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Nothing holds: 300 layers asked on a 12 m by 8 m piece of land

```
Your land is not enough; you would need about 13 m longer (about 104 m² more).

Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need to be about 13 m longer (about 104 m² more).
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 2000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Money cuts the birds: 200 layers, KES 15,000 (money fixture, linear)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 200 birds you asked for.
  The figures below are for 125 of the 200 birds you asked for, the most that your land and your budget hold.
  - Layers: 125 of 200 birds
  This is a rough check of whether your land holds 125 birds and the other places they need.

Budget check
  Your budget of KES 15,000 does not cover the money needed at its high end. For the 200 birds you asked for you would need about KES 5,000 to 9,000 more.
  This is a rough check of whether your budget of KES 15000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 3,800
    Typical case: KES 3,100
    Good case: KES 2,500
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 25,500
    Typical case: KES 24,700
    Good case: KES 23,800
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 7,400
    Typical case: KES 9,500
    Good case: KES 12,000
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: KES 172,500
    Typical case: KES 188,800
    Good case: KES 212,500
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 1 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 87,800 to 104,100 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 87,800 to 104,100 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Budget between the low and high ends: 200 layers, KES 22,000 (linear)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 200 birds you asked for.
  The figures below are for 183 of the 200 birds you asked for, the most that your land and your budget hold.
  - Layers: 183 of 200 birds
  This is a rough check of whether your land holds 183 birds and the other places they need.

Budget check
  Your budget of KES 22,000 does not cover the money needed at its high end. For the 200 birds you asked for you would need up to about KES 2,000 more.
  This is a rough check of whether your budget of KES 22000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 5,500
    Typical case: KES 4,600
    Good case: KES 3,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 37,300
    Typical case: KES 36,200
    Good case: KES 34,900
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 10,900
    Typical case: KES 13,900
    Good case: KES 17,600
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: KES 252,500
    Typical case: KES 276,300
    Good case: KES 311,100
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 1 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 128,600 to 152,400 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 128,600 to 152,400 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Budget at the high end: 200 layers, KES 24,000 (linear)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 200 birds you asked for.
  This is a rough check of whether your land holds 200 birds and the other places they need.

Budget check
  Your budget of KES 24,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 24000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 6,000
    Typical case: KES 5,000
    Good case: KES 4,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 40,700
    Typical case: KES 39,500
    Good case: KES 38,100
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 11,900
    Typical case: KES 15,200
    Good case: KES 19,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: KES 276,000
    Typical case: KES 302,000
    Good case: KES 340,000
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 1 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 140,500 to 166,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 140,500 to 166,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dip fixture (i): layers from day-old chicks

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    Last checked in December 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Ready-to-lay gap fixture (ii): layers bought ready to lay

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,700,000
    Typical case: KES 1,600,000
    Good case: KES 1,500,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 206,600
    Typical case: KES 200,100
    Good case: KES 192,800
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 56,600
    Typical case: KES 73,500
    Good case: KES 94,100
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,100,000  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 830,000  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 500,000  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Two-dip variant (iv)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,160,000
    Good case: KES 1,100,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    Last checked in December 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 941,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 664,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 24 to 32 months. It may come back around month 17 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Broiler setup-dipped check (iii)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 550,000
    Typical case: KES 550,000
    Good case: KES 550,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 40,000
    Typical case: KES 40,000
    Good case: KES 40,000
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 43,300
    Typical case: KES 43,300
    Good case: KES 43,300
    Last checked in December 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 30,000  Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
    Typical case: -KES 30,000  Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
    Good case: -KES 30,000  Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 14 months. It may come back around month 11 but drop below again while you raise new birds.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Setup fixture: profit above zero, first year below zero

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 600,000
    Typical case: KES 500,000
    Good case: KES 400,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 197,900
    Typical case: KES 195,100
    Good case: KES 191,800
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    Last checked in December 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 716,700  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 372,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 21,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No-payback fixture

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,000,000
    Good case: KES 900,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 197,900
    Typical case: KES 195,100
    Good case: KES 191,800
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    Last checked in December 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,516,700  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 872,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 521,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Late-payback fixture

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,100,000
    Typical case: KES 1,000,000
    Good case: KES 700,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 197,900
    Typical case: KES 195,100
    Good case: KES 191,800
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    Last checked in December 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,216,700  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 872,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 321,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Loss fixture: broilers with a bad batch

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 400,000
    Typical case: KES 350,000
    Good case: KES 300,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 174,900
    Typical case: KES 162,700
    Good case: KES 146,600
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: -KES 4,900  You could lose money: in a bad case this farm costs more than it earns.
    Typical case: KES 58,900
    Good case: KES 106,600
    Last checked in December 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 459,000  You could lose money: in a bad case this farm costs more than it earns.
    Typical case: KES 357,200
    Good case: KES 978,800
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 4 to 9 months, or not within 3 years in a bad case. In a typical case, it may come back around month 7 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Mixed fixture: layers and broilers

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 2000 birds you asked for.
  This is a rough check of whether your land holds 2000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,500,000
    Typical case: KES 1,350,000
    Good case: KES 1,200,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 372,800
    Typical case: KES 357,900
    Good case: KES 338,400
    Last checked in December 2026.
  Profit per month, Layers (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    Last checked in December 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Profit per month, Broilers (KES)
    Bad case: -KES 4,900  You could lose money: in a bad case this farm costs more than it earns.
    Typical case: KES 58,900
    Good case: KES 106,600
    Last checked in December 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  Profit per month once the birds produce (KES)
    Bad case: KES 33,300
    Typical case: KES 121,600
    Good case: KES 193,800
    Last checked in December 2026.
    (Whole plan, per month from about month 5, when the layers start laying: the average over each type's cycle)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,675,700  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 515,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: KES 457,500
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 11 to 16 months, or not within 3 years in a bad case.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Kienyeji fixture: improved kienyeji from day-old chicks

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 400,000
    Typical case: KES 350,000
    Good case: KES 300,000
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 158,300
    Typical case: KES 150,100
    Good case: KES 141,300
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 17,000
    Typical case: KES 32,900
    Good case: KES 48,400
    Last checked in December 2026.
    (per month from about month 6, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,092,600  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 937,900  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 783,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 29 to 36 months, or not within 3 years in a bad case. It may come back around month 18 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

No published figure for how long improved kienyeji lay was found. These figures are borrowed from layers and may be wrong for your birds.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### A Kiswahili page (the fits case); the count's own lines stay English

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 2,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 2000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### A Kiswahili page: land holds only part (20 m by 10 m)

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Ili kutosha ndege 300 uliowaomba, eneo lako lingehitaji kuwa na urefu zaidi wa takriban 5 m (takriban 50 m² zaidi).
  Takwimu zilizo hapa chini ni za ndege 240 kati ya 300 uliowaomba, wengi zaidi ambao eneo lako na bajeti yako vinatosha.
  - Tabaka: ndege 240 kati ya 300
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 240 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 2,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 2000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 271,200
    Hali ya kawaida: KES 262,200
    Hali nzuri: KES 253,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 47,700
    Hali ya kawaida: KES 47,700
    Hali nzuri: KES 47,600
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 15,300
    Hali ya kawaida: KES 21,400
    Hali nzuri: KES 25,800
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 47,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 31,900
    Hali nzuri: KES 81,900
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 11 to 24 months. It may come back around month 12 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 210,100 to 234,900 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 210,100 to 234,900 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### A Kiswahili page: money cuts the birds (linear fixture, KES 15,000)

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 200 uliowaomba.
  Takwimu zilizo hapa chini ni za ndege 125 kati ya 200 uliowaomba, wengi zaidi ambao eneo lako na bajeti yako vinatosha.
  - Tabaka: ndege 125 kati ya 200
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 125 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 15,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 200 uliowaomba ungehitaji takriban KES 5,000 hadi 9,000 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 15000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 3,800
    Hali ya kawaida: KES 3,100
    Hali nzuri: KES 2,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 25,500
    Hali ya kawaida: KES 24,700
    Hali nzuri: KES 23,800
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 7,400
    Hali ya kawaida: KES 9,500
    Hali nzuri: KES 12,000
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: KES 172,500
    Hali ya kawaida: KES 188,800
    Hali nzuri: KES 212,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money comes back in about 1 months.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 87,800 to 104,100 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 87,800 to 104,100 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### A Kiswahili page: the dip fixture

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 59,100
    Hali ya kawaida: KES 73,500
    Hali nzuri: KES 94,800
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali nzuri: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

### TASK-020 pages (screen, then the printed form of the case 3 pages)

#### Case 3, land short: 300 layers asked on a 6 m by 4 m piece of land (English, on screen)

```
Your land is not enough; you would need about 151 m² more.

Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need about 151 m² more.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 2000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land short: 300 layers asked on a 6 m by 4 m piece of land (English, printed form)

```
[head of every printed sheet]
Your land is not enough; you would need about 151 m² more.

Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need about 151 m² more.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 2000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land short: 300 layers asked on a 6 m by 4 m piece of land (Kiswahili, on screen)

```
Eneo lako halitoshi; ungehitaji takriban 151 m² zaidi.

English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Ili kutosha ndege 300 uliowaomba, eneo lako lingehitaji takriban 151 m² zaidi.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 2,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 2000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land short: 300 layers asked on a 6 m by 4 m piece of land (Kiswahili, printed form)

```
[head of every printed sheet]
Eneo lako halitoshi; ungehitaji takriban 151 m² zaidi.

Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Ili kutosha ndege 300 uliowaomba, eneo lako lingehitaji takriban 151 m² zaidi.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 2,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 2000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, money short: 300 layers asked, a budget of KES 5,000 (English, on screen)

```
Your money is not enough; you would need about KES 524,600 to 557,400 more.
These costs are for the birds you asked for. Your money does not cover them.

Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 300 birds you asked for.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 5,000 does not cover the money needed at its high end. For the 300 birds you asked for you would need about KES 524,600 to 557,400 more.
  This is a rough check of whether your budget of KES 5000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, money short: 300 layers asked, a budget of KES 5,000 (English, printed form)

```
[head of every printed sheet]
Your money is not enough; you would need about KES 524,600 to 557,400 more.
These costs are for the birds you asked for. Your money does not cover them.

Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 300 birds you asked for.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 5,000 does not cover the money needed at its high end. For the 300 birds you asked for you would need about KES 524,600 to 557,400 more.
  This is a rough check of whether your budget of KES 5000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, money short: 300 layers asked, a budget of KES 5,000 (Kiswahili, on screen)

```
Pesa zako hazitoshi; ungehitaji takriban KES 524,600 hadi 557,400 zaidi.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.

English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 300 uliowaomba ungehitaji takriban KES 524,600 hadi 557,400 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 5000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, money short: 300 layers asked, a budget of KES 5,000 (Kiswahili, printed form)

```
[head of every printed sheet]
Pesa zako hazitoshi; ungehitaji takriban KES 524,600 hadi 557,400 zaidi.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.

Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 300 uliowaomba ungehitaji takriban KES 524,600 hadi 557,400 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 5000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land and money short: 300 layers on 6 m by 4 m, a budget of KES 5,000 (English, on screen)

```
Your land and money are not enough; you would need about 151 m² more and about KES 524,600 to 557,400 more.
These costs are for the birds you asked for. Your money does not cover them.

Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need about 151 m² more.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 5,000 does not cover the money needed at its high end. For the 300 birds you asked for you would need about KES 524,600 to 557,400 more.
  This is a rough check of whether your budget of KES 5000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land and money short: 300 layers on 6 m by 4 m, a budget of KES 5,000 (English, printed form)

```
[head of every printed sheet]
Your land and money are not enough; you would need about 151 m² more and about KES 524,600 to 557,400 more.
These costs are for the birds you asked for. Your money does not cover them.

Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need about 151 m² more.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.
  This is a rough check of whether your land holds 300 birds and the other places they need.

Budget check
  Your budget of KES 5,000 does not cover the money needed at its high end. For the 300 birds you asked for you would need about KES 524,600 to 557,400 more.
  This is a rough check of whether your budget of KES 5000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
    Last checked in December 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land and money short: 300 layers on 6 m by 4 m, a budget of KES 5,000 (Kiswahili, on screen)

```
Eneo lako na pesa zako havitoshi; ungehitaji takriban 151 m² zaidi na takriban KES 524,600 hadi 557,400 zaidi.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.

English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Ili kutosha ndege 300 uliowaomba, eneo lako lingehitaji takriban 151 m² zaidi.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 300 uliowaomba ungehitaji takriban KES 524,600 hadi 557,400 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 5000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, land and money short: 300 layers on 6 m by 4 m, a budget of KES 5,000 (Kiswahili, printed form)

```
[head of every printed sheet]
Eneo lako na pesa zako havitoshi; ungehitaji takriban 151 m² zaidi na takriban KES 524,600 hadi 557,400 zaidi.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.

Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 300 uliowaomba.
  Ili kutosha ndege 300 uliowaomba, eneo lako lingehitaji takriban 151 m² zaidi.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 300 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 300 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 300 uliowaomba ungehitaji takriban KES 524,600 hadi 557,400 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 5000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, a mix in feet: 200 layers and 200 broilers on 20 ft by 13 ft, KES 5,000 (English, on screen)

```
Your land and money are not enough; you would need about 1936 ft² more and about KES 509,900 to 556,300 more.
These costs are for the birds you asked for. Your money does not cover them.

Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 400 birds you asked for.
  To hold the 400 birds you asked for, your land would need about 1936 ft² more.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 400 birds you asked for.
  This is a rough check of whether your land holds 400 birds and the other places they need.

Budget check
  Your budget of KES 5,000 does not cover the money needed at its high end. For the 400 birds you asked for you would need about KES 509,900 to 556,300 more.
  This is a rough check of whether your budget of KES 5000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,200
    Typical case: KES 309,200
    Good case: KES 296,300
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 72,100
    Typical case: KES 71,100
    Good case: KES 68,400
    Last checked in December 2026.
  Profit per month, Layers (KES)
    Bad case: KES 12,800
    Typical case: KES 17,900
    Good case: KES 21,500
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Profit per month, Broilers (KES)
    Bad case: KES 10,000
    Typical case: KES 13,000
    Good case: KES 26,900
    Last checked in December 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  Profit per month once the birds produce (KES)
    Bad case: KES 22,700
    Typical case: KES 30,900
    Good case: KES 48,500
    Last checked in December 2026.
    (Whole plan, per month from about month 2, when the broilers are first sold: the average over each type's cycle)
  First-year figure after the setup cost (KES)
    Bad case: -KES 34,900  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 92,100
    Good case: KES 156,800
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 9 to 22 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, a mix in feet: 200 layers and 200 broilers on 20 ft by 13 ft, KES 5,000 (English, printed form)

```
[head of every printed sheet]
Your land and money are not enough; you would need about 1936 ft² more and about KES 509,900 to 556,300 more.
These costs are for the birds you asked for. Your money does not cover them.

Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 400 birds you asked for.
  To hold the 400 birds you asked for, your land would need about 1936 ft² more.
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 400 birds you asked for.
  This is a rough check of whether your land holds 400 birds and the other places they need.

Budget check
  Your budget of KES 5,000 does not cover the money needed at its high end. For the 400 birds you asked for you would need about KES 509,900 to 556,300 more.
  This is a rough check of whether your budget of KES 5000 covers the building, the equipment and the running costs until the birds start to earn.
  Last checked in December 2026.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,200
    Typical case: KES 309,200
    Good case: KES 296,300
    Last checked in December 2026.
  Running cost per month (KES)
    Bad case: KES 72,100
    Typical case: KES 71,100
    Good case: KES 68,400
    Last checked in December 2026.
  Profit per month, Layers (KES)
    Bad case: KES 12,800
    Typical case: KES 17,900
    Good case: KES 21,500
    Last checked in December 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Profit per month, Broilers (KES)
    Bad case: KES 10,000
    Typical case: KES 13,000
    Good case: KES 26,900
    Last checked in December 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  Profit per month once the birds produce (KES)
    Bad case: KES 22,700
    Typical case: KES 30,900
    Good case: KES 48,500
    Last checked in December 2026.
    (Whole plan, per month from about month 2, when the broilers are first sold: the average over each type's cycle)
  First-year figure after the setup cost (KES)
    Bad case: -KES 34,900  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 92,100
    Good case: KES 156,800
    Last checked in December 2026.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 9 to 22 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in December 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in December 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, a mix in feet: 200 layers and 200 broilers on 20 ft by 13 ft, KES 5,000 (Kiswahili, on screen)

```
Eneo lako na pesa zako havitoshi; ungehitaji takriban 1936 ft² zaidi na takriban KES 509,900 hadi 556,300 zaidi.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.

English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 400 uliowaomba.
  Ili kutosha ndege 400 uliowaomba, eneo lako lingehitaji takriban 1936 ft² zaidi.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 400 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 400 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 400 uliowaomba ungehitaji takriban KES 509,900 hadi 556,300 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 5000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,200
    Hali ya kawaida: KES 309,200
    Hali nzuri: KES 296,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 72,100
    Hali ya kawaida: KES 71,100
    Hali nzuri: KES 68,400
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi, Tabaka (KES)
    Hali mbaya: KES 12,800
    Hali ya kawaida: KES 17,900
    Hali nzuri: KES 21,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Faida kwa mwezi, Broileri (KES)
    Hali mbaya: KES 10,000
    Hali ya kawaida: KES 13,000
    Hali nzuri: KES 26,900
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 22,700
    Hali ya kawaida: KES 30,900
    Hali nzuri: KES 48,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (Whole plan, per month from about month 2, when the broilers are first sold: the average over each type's cycle)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 34,900  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 92,100
    Hali nzuri: KES 156,800
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money comes back in about 9 to 22 months.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Case 3, a mix in feet: 200 layers and 200 broilers on 20 ft by 13 ft, KES 5,000 (Kiswahili, printed form)

```
[head of every printed sheet]
Eneo lako na pesa zako havitoshi; ungehitaji takriban 1936 ft² zaidi na takriban KES 509,900 hadi 556,300 zaidi.
Gharama hizi ni za ndege uliowaomba. Pesa zako hazitoshi kuzigharamia.

Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege 400 uliowaomba.
  Ili kutosha ndege 400 uliowaomba, eneo lako lingehitaji takriban 1936 ft² zaidi.
  Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege 400 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 400 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 5,000 haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege 400 uliowaomba ungehitaji takriban KES 509,900 hadi 556,300 zaidi.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 5000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.
  Ilikaguliwa mwisho mwezi Desemba 2026.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,200
    Hali ya kawaida: KES 309,200
    Hali nzuri: KES 296,300
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 72,100
    Hali ya kawaida: KES 71,100
    Hali nzuri: KES 68,400
    Ilikaguliwa mwisho mwezi Desemba 2026.
  Faida kwa mwezi, Tabaka (KES)
    Hali mbaya: KES 12,800
    Hali ya kawaida: KES 17,900
    Hali nzuri: KES 21,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Faida kwa mwezi, Broileri (KES)
    Hali mbaya: KES 10,000
    Hali ya kawaida: KES 13,000
    Hali nzuri: KES 26,900
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 22,700
    Hali ya kawaida: KES 30,900
    Hali nzuri: KES 48,500
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (Whole plan, per month from about month 2, when the broilers are first sold: the average over each type's cycle)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 34,900  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 92,100
    Hali nzuri: KES 156,800
    Ilikaguliwa mwisho mwezi Desemba 2026.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money comes back in about 9 to 22 months.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Desemba 2026.
  By about month 29 (counted from when your first birds arrive) you will need about KES 175,000 to 195,700 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Desemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 12 December 2026 (values last checked from March to November 2026) (English, on screen)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in March 2026.
    [flag] This range may be out of date.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in September 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    Last checked in May 2026.
    [flag] This range may be out of date.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in March 2026.
    [flag] This range may be out of date.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in September 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in September 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in March 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 12 December 2026 (values last checked from March to November 2026) (English, printed form)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in March 2026.
    [flag] This range may be out of date.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in September 2026.
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    Last checked in May 2026.
    [flag] This range may be out of date.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in March 2026.
    [flag] This range may be out of date.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in September 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in September 2026.

Before you build
  All prices, costs and profits are estimates from published sources last checked in March 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 12 December 2026 (values last checked from March to November 2026) (Kiswahili, on screen)

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Septemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 59,100
    Hali ya kawaida: KES 73,500
    Hali nzuri: KES 94,800
    Ilikaguliwa mwisho mwezi Mei 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali nzuri: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Septemba 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Septemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Machi 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 12 December 2026 (values last checked from March to November 2026) (Kiswahili, printed form)

```
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Septemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 59,100
    Hali ya kawaida: KES 73,500
    Hali nzuri: KES 94,800
    Ilikaguliwa mwisho mwezi Mei 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali nzuri: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Septemba 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Septemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Machi 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 1 April 2027: more figures are old (English, on screen)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in March 2026.
    [flag] This range may be out of date.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in September 2026.
    [flag] This range may be out of date.
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    Last checked in May 2026.
    [flag] This range may be out of date.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in March 2026.
    [flag] This range may be out of date.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in September 2026.
    [flag] This range may be out of date.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in September 2026.
    [flag] This range may be out of date.

Before you build
  All prices, costs and profits are estimates from published sources last checked in March 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 1 April 2027: more figures are old (English, printed form)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in March 2026.
    [flag] This range may be out of date.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in September 2026.
    [flag] This range may be out of date.
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    Last checked in May 2026.
    [flag] This range may be out of date.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Last checked in March 2026.
    [flag] This range may be out of date.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Last checked in September 2026.
    [flag] This range may be out of date.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Last checked in September 2026.
    [flag] This range may be out of date.

Before you build
  All prices, costs and profits are estimates from published sources last checked in March 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 1 April 2027: more figures are old (Kiswahili, on screen)

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Septemba 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 59,100
    Hali ya kawaida: KES 73,500
    Hali nzuri: KES 94,800
    Ilikaguliwa mwisho mwezi Mei 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali nzuri: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Septemba 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Septemba 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Machi 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### Dated figures on 1 April 2027: more figures are old (Kiswahili, printed form)

```
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Septemba 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 59,100
    Hali ya kawaida: KES 73,500
    Hali nzuri: KES 94,800
    Ilikaguliwa mwisho mwezi Mei 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali nzuri: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Ilikaguliwa mwisho mwezi Machi 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Septemba 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Septemba 2026.
    [flag] Kiwango hiki huenda kimepitwa na wakati.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Machi 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the egg price: the figures that need it show the no-figure line (English, on screen)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in November 2026.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in November 2026.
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

Before you build
  All prices, costs and profits are estimates from published sources last checked in November 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the egg price: the figures that need it show the no-figure line (English, printed form)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in November 2026.
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
    Last checked in November 2026.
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

Before you build
  All prices, costs and profits are estimates from published sources last checked in November 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the egg price: the figures that need it show the no-figure line (Kiswahili, on screen)

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Novemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Novemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Pesa yako ya kuanzisha inarudi lini
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Novemba 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Novemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Novemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the egg price: the figures that need it show the no-figure line (Kiswahili, printed form)

```
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Bajeti yako ya KES 50,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Novemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 202,900
    Hali ya kawaida: KES 200,100
    Hali nzuri: KES 192,900
    Ilikaguliwa mwisho mwezi Novemba 2026.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Pesa yako ya kuanzisha inarudi lini
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Kununua ndege wapya baadaye
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
    Ilikaguliwa mwisho mwezi Novemba 2026.
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)
    Ilikaguliwa mwisho mwezi Novemba 2026.

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Novemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the chick price: the money needed has no figure (English, on screen)

```
Kiswahili
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  No reliable published figure was found.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in November 2026.
  Running cost per month (KES)
    No reliable published figure was found.
  Profit per month once the birds produce (KES)
    No reliable published figure was found.
  First-year figure after the setup cost (KES)
    No reliable published figure was found.

When your setup money comes back
  No reliable published figure was found.

Buying new birds later
  No reliable published figure was found. (the money from selling your old hens is not taken off)
  No reliable published figure was found. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in November 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the chick price: the money needed has no figure (English, printed form)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.
  This is a rough check of whether your land holds 1000 birds and the other places they need.

Budget check
  No reliable published figure was found.
  This is a rough check of whether your budget of KES 50000000 covers the building, the equipment and the running costs until the birds start to earn.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
    Last checked in November 2026.
  Running cost per month (KES)
    No reliable published figure was found.
  Profit per month once the birds produce (KES)
    No reliable published figure was found.
  First-year figure after the setup cost (KES)
    No reliable published figure was found.

When your setup money comes back
  No reliable published figure was found.

Buying new birds later
  No reliable published figure was found. (the money from selling your old hens is not taken off)
  No reliable published figure was found. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in November 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  Bird numbers, sizes, feed, water and materials are estimates from published sources. They have not yet been checked by a vet or a fundi.
  The structure must be designed and checked by a qualified builder or engineer.
  Check with your county about building approval and distances from neighbours, boundaries and water sources before building.

Your private link to come back to this plan. Keep it safe and do not share it.
testserver/planner/en/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the chick price: the money needed has no figure (Kiswahili, on screen)

```
English
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Novemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Pesa yako ya kuanzisha inarudi lini
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Kununua ndege wapya baadaye
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. (the money from selling your old hens is not taken off)
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Novemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```

#### No source for the chick price: the money needed has no figure (Kiswahili, printed form)

```
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 1000 uliowaomba.
  Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege 1000 na sehemu nyingine wanazohitaji.

Ukaguzi wa bajeti
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Huu ni ukaguzi wa awali wa kama bajeti yako ya KES 50000000 inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 1,400,000
    Hali ya kawaida: KES 1,350,000
    Hali nzuri: KES 1,250,000
    Ilikaguliwa mwisho mwezi Novemba 2026.
  Gharama ya uendeshaji kwa mwezi (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Pesa yako ya kuanzisha inarudi lini
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana.

Kununua ndege wapya baadaye
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. (the money from selling your old hens is not taken off)
  Hakuna takwimu ya kuaminika iliyochapishwa iliyopatikana. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Novemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba za ndege, vipimo, chakula, maji na vifaa ni makadirio kutoka vyanzo vilivyochapishwa. Bado havijakaguliwa na daktari wa mifugo au fundi.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
  Wasiliana na kaunti yako kuhusu idhini ya ujenzi na umbali kutoka kwa majirani, mipaka na vyanzo vya maji kabla ya kujenga.

Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu.
testserver/planner/sw/p/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff/
```
<!-- END GENERATED step1-samples -->

## AC5: the full run

Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest tests -q --create-db` at the working tree of this pass (base 32d530e plus this task's changes, nothing committed). Result (pass 3): 1648 tests, 0 failures, 0 errors, 4 skipped (no skip added by this task). The new file adds the AC1 to AC3 tests; no kept test file is changed (`git status` lists only the files named above).

## Test run (tester)

- Date: 2026-12-12. Head: 1c97b1434a4fcacfcda5ca74ee09366201d94289 (tree clean at the start).
- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest tests -q -rs --create-db`.
- Full suite: 1648 collected, 1644 passed, 0 failed, 0 errors, 4 skipped (the four pre-existing opt-ins; no skip added by this task).
- Step 1 tests by name (`-k "planner_step1"`): 239 passed, 1409 deselected, 0 failed/skipped.
- CI: run 48948384713 on head 1c97b14, completed/success: 1643 passed, 5 skipped. Base main at 32d530e run 48939598333: 1477 passed, 5 skipped. Skips unchanged (5 at base, 5 at head); the fifth CI skip is the root-only logrotate test (`test_log_limits_deploy.py`), which runs locally as root (hence 4 local skips). Local and CI totals both 1648.
- Scope (AC5): `git diff --name-status 32d530e 1c97b14` lists exactly the 8 in-scope files (`apps/planner/step1.py`, `views.py`, `wording.json`, `templates/planner/plan.html`, `tests/planner_step1_evidence.py`, `tests/test_planner_step1_evidence.py`, `tests/test_planner_step1_lines.py`, `docs/evidence/TASK-020-evidence.md`); the frozen-path diff is empty (kept tests, partials, migrations, fit_*, money_*, templates/web, shared styles).

| AC | Covering test (tests/test_planner_step1_lines.py::...) | Result |
| --- | --- | --- |
| AC1 | test_ac1_a_far_too_small_plan_opens_with_the_top_line_and_its_fixed_lines; test_ac1_no_top_line_or_fixed_line_when_the_plan_is_not_case_3; test_ac1_the_print_rules_show_the_top_block_and_hide_nothing_the_farmer_must_read; test_the_top_line_says_which_is_short_land_money_or_both | PASS |
| AC2 | test_ac2_every_step_1_shows_the_county_note_word_for_word_and_no_siting_distance; test_ac2_the_county_note_is_the_requirements_proposed_wording_and_the_printed_form_keeps_it | PASS |
| AC3 | test_ac3_every_range_shows_its_month_and_exactly_the_old_ranges_are_flagged; test_ac3_the_boundary_is_more_than_6_whole_months; test_ac3_the_money_warning_names_the_plans_oldest_month_and_follows_the_clock_free_tables; test_ac3_the_warning_month_moves_with_the_tables_it_used; test_ac3_a_figure_needing_a_no_source_value_shows_the_no_figure_line_and_no_number; test_ac3_a_no_source_value_in_the_money_needed_shows_the_no_figure_line_in_the_budget_check; test_ac3_a_plan_stored_before_the_dates_existed_still_opens; test_ac3_the_budget_checks_about_a_to_b_more_range_carries_its_month_and_flag; test_ac3_up_to_about_n_more_and_the_typed_budget_carry_no_month; test_ac3_each_no_source_figure_shows_the_no_figure_line_exactly_once; test_ac3_a_new_plan_reopened_later_shows_its_months_and_the_flags_of_that_day; test_the_budget_ranges_month_is_the_asked_birds_own_oldest_month_when_the_plan_is_cut | PASS |
| AC5 | Full suite at head (1648 collected, 1644 passed, 0 failed, 4 skipped; CI 1643 passed, 5 skipped) + the scope diff above | PASS |

Tester finding (test class, not a product failure): the case-2 test `test_the_budget_ranges_month_is_the_asked_birds_own_oldest_month_when_the_plan_is_cut` passes but does not pin the fix -- on its fixture the asked and placed money-needed months are both 2026-04 (`market_bird_price` 2026-01 and `egg_price` 2026-08 are income values, not money-needed), and the test has no `assert asked_month != placed_month`. Reviewer pass 3 finding 4's required check therefore fails; the fix belongs to the implementer/lead (test file is allowed to change). The printed half of AC1/AC2 is proved at page-text + CSS level; the real browser print check remains the lead's at test time.

## Test run 2 (tester)

- Date: 2026-12-12. Head 1baba5cce0d0e3ed163ef485a49c31f0268ab9bb, tree clean at the start.
- Changed since 1c97b14: only `tests/test_planner_step1_lines.py` (one appended wiring test) and this document; no product file.
- Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest tests -q -v -rs --create-db`. Full suite: 1649 collected, 1645 passed, 0 failed, 0 errors, 4 skipped (the four pre-existing opt-ins; no skip added).
- Restore drill `tests/test_task006_restore_drill.py::test_ac5_restore_drill_passes` passed in the suite (the reported flake did not recur; no isolated rerun needed).
- The new wiring test `test_the_budget_ranges_month_comes_from_the_asked_plans_count_not_the_placed_one` passes alone and in the suite, and discriminates: it forces the asked count's money-needed month to 2026-01 and any other count's to 2026-09, and asserts `case == 2` with `birds_total < 2000`, so the placed plan's count cannot get January; the pre-1c97b14 build (which read the placed plan's `mp.figures["money_needed"].oldest_month`) would show September and fail both the outputs and page assertions. The earlier pass-2 finding (non-discriminating case-2 test) is resolved; that test is kept as a regression guard.
- CI: run 48954525983 on head 1baba5c, completed/success (job "test" success).
- AC1-AC3 covering tests pass; AC5 full run and scope diff hold. AC4's komy reading column and the real browser print check remain the lead's, unchanged.

