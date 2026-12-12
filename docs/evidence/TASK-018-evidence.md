# TASK-018 (T-037) evidence: one 36-month money count, its lines and labels, and the money side of what fits

- Task: T-037 / I-002 TASK-018 (SLICE-009), branch `t-037-task018`, base `578b62f2b07b5ee0596f00a4e586ffeeb03bd8bb` (TASK-017 merged).
- Data: made-up tables, fixtures and text only (CON-004). Nothing real, nothing from the 14 TikTok images, the 7 labelled pictures or the Ghanaian plan. Every amount below is made up. Nothing reaches a page, view, URL, job or setting; no database change; no Swahili line and no template (the lines are English, from the requirements' proposed wording).
- The old `engine.py`, `tables.py`, `rules/`, `ranges/`, `fit_engine.py`, `fit_tables.py`, every table file of TASK-017 and every existing test are byte-identical. The combined land-and-money cut lives in a new module, so no line of `fit_engine.py` or `fit_tables.py` was touched.
- Where things are (all new):
  - `apps/planner/money_tables.py` reads a money table set and checks it is well formed. `apps/planner/money_count.py` is the count. `apps/planner/money_lines.py` holds the lines, the labels and the display rounding. `apps/planner/money_fit.py` holds the money needed, the money fit, the combined cut and the case-order test.
  - `apps/planner/made_up_money_tables/`: the money tables, three tables with three files each (`<name>.csv`, `<name>.sources.csv`, `<name>.approval.csv`): `money_setup`, `money_prices`, `money_performance`.
  - Tests: `tests/test_planner_money_count.py` (AC1, AC2), `test_planner_money_fit.py` (AC3, AC5), `test_planner_money_order.py` (AC4 and the table files), `test_planner_money_dates.py` (AC6), `test_planner_money_rules.py` (deaths, young birds, shared costs, out of order), `test_planner_money_evidence.py` (this file's generated parts equal the code). Helpers: `tests/planner_money_tables.py`, `tests/planner_money_fixtures.py`, `tests/planner_money_evidence.py`.

## How the count works, in plain words

1. Day 0 is the day the first birds arrive. A month is 365 / 12 days. An event on day d falls in month floor(d / (365 / 12)) + 1; a day on a month's edge falls in the later month.
2. Every running cost and every egg or batch income is a daily amount (the table's monthly amount divided by 365 / 12) added up exactly over the days of each phase inside each month, so a month that is part rearing and part laying is split by days. One-off amounts (birds bought, hens sold, a batch sold) land on their own day. Nothing is rounded until it is shown.
3. The three cases read the table's ends: the bad case takes high costs, low prices, poor results, the earlier spent age and the longer empty time; the good case the opposite; the typical case the typical end.
4. Layers and improved kienyeji: rearing to the first egg, laying, the hens sold on the day they reach the spent age (counted from the age they arrived at), the house empty for the empty days, new day-old chicks, and so on until month 36. Birds bought ready to lay lay from the day they arrive (the table's lag is 0). Broilers: the first batch sold at the weeks to market, then one batch every 365 / (batches a year) days. Kienyeji use the layer cycle values, copied into the kienyeji rows, marked borrowed and low, with their own one first-egg age of 22 weeks.
5. From the monthly series come the running total, the first-reach month, the back-to-stay (payback) month, the first-year figure (running total at month 12 less the setup cost), whether a case dips, the profit per month (the average over one whole cycle from the first sales), the restock lines, the lines and the labels.
6. Money needed is every outflow up to and including each type's first sales: the setup cost, the birds or chicks bought on day 0, and the daily running costs up to the first sales. Nothing is taken off for income. The money fits only if the budget covers the bad case's need; "about X more" is one range from the good case's need less the budget (not below 0) to the bad case's need less the budget.
7. The cut is the largest share, at most 1, at which every type's floor(share x asked) birds fit the land and the money together and each type has at least 20 birds and at least its smallest house. It is found with TASK-017's own `decide_cut`, given a `fits` that asks both.

## Decisions and differences the reviewer should know

1. **Table folder.** The spec put the new money tables in `apps/planner/made_up_tables/`. TASK-017's `tests/test_planner_fit_tables.py` lists that folder's files exactly (`files == sorted(...)`) and `table_names()` reads every `*.csv` in it, so any new file there fails a TASK-017 test, and AC7 forbids changing it. The money tables are therefore in a sibling folder, `apps/planner/made_up_money_tables/`, still under `apps/planner/`, same ADR-003 format. No existing file changed.
2. **Which tables are committed.** One set (money version 1: every bird type, every flock start, all made-up values). The requirements' fixture tables (dip, ready-to-lay gap, two-dip, broiler check, VER-214 (6) and the others) are written by `tests/planner_money_tables.py` into a temporary folder in exactly the same file format and read by the same loader, so the build runs the fixtures on "made-up tables holding exactly the requirements' fixture values" without 120 more committed files. A test proves the committed set is byte-for-byte what the writer writes.
3. **Fixture size.** The month-table fixtures are 1,000 birds, so a per-bird table value in KES equals the requirements' figure in thousands (a chick at 80 is KES 80,000 in all). The money-needed fixtures of VER-214 (6) are 20 birds and read in KES, so "1,660.27" is literally KES 1,660.27. Setup cost per fixture is solved from the engine's own house floor (a house cost per square metre and an equipment cost per bird), with the places costing nothing, so each fixture's setup is exactly the requirements' total.
4. **Tolerance.** Event months are exact. The requirements' part-month figures are hand-rounded; the exact count rounds to the same figure in every cell but one. Each month's net is compared strictly within KES 1,000 of the requirements' figure, and equals it after rounding to the nearest thousand in every cell but one: the ready-to-lay gap fixture's typical month 36 is -56 in the requirements and -56.507 in the exact count, which rounds to -57. (The four cells that print as ties, 77.5, 377.5, 476.5 and -56.5, are genuinely off the tie: 77.466, 377.452, 476.493 and -56.507.) Running totals are compared within KES 2,000 (the requirements add up their rounded nets; the largest gap is 1.2). No expected value was changed (S2); every line is the requirements' word for word.
5. **Fixtures the requirements give only by their properties.** The setup, no-payback, late-payback, loss, mixed and kienyeji fixtures have no month tables in v026. Their values are made up here to have exactly the stated properties, and each property is a test: setup (profit above zero, first-year below zero in every case); no-payback (profit zero or more in every case, bad never reaches its setup cost, typical and good do); late-payback (typical pays back at month 28, after the first hens are sold at month 18, where with hens that keep laying it would at month 20; the bad case would pay back at month 25 if the hens kept laying but not under the cycle); loss (the bad broiler batch with 15 per cent deaths at a low price loses money); mixed (the bad broiler loses, the bad whole plan does not); kienyeji. The cycle fixtures with no deaths are also checked against a step-by-step count (`oracle_totals`). That is a second implementation of the same specification, not an independent source of truth: it shares the fixture's values, so an error in a value would not show in it. The requirements-sourced checks are `DIP_TOTALS` and `READY_TOTALS` (the requirements' own month tables), which the dip, two-dip and ready-to-lay fixtures are compared with.
6. **Payback line forms the requirements do not word.** The forms with a dip are pinned word for word. For no dip the requirements give only the shape ("about 14 to 30 months"), so the plain forms are the same sentences with "comes back" for "is back to stay": "Your setup money comes back in about N to M months." / "... in about N months, or not within 3 years in a bad case." / "On these figures your setup money does not come back within 3 years." One case the requirements do not cover (the good case pays back, the typical and bad do not) reads "..., or not within 3 years in a typical or bad case". These are my wording, to be read with the rest of the wording release.
7. **Start-month labels (komy's ruling, 2026-12-12; review finding F1 and F2).** A label's start month is the month the first sales fall in (ADR-017 (2)), for every type's label and for the mix label, so a label never names a start earlier than the first sales: layers at 18, 19 or 20 weeks give month 5, kienyeji at 22 weeks (day 154) give month 6, birds bought ready to lay give month 1, broilers stay "week 6" (5.5 weeks rounded). The mix label names the month from which every type sells (the last type's). This replaces my first reading (nearest whole month, which gave month 4 for layers); the earlier decision row stays in the task file.
8. **Display.** Money is rounded to the nearest KES 100 with a tie going away from zero; a two-ended range is rounded outward (low down, high up). "Up to about KES N more" is used when the exact good end is 0 or the shown good end is 0 (a good end of KES 40 would otherwise read "about KES 0 to ...").
9. **Restock.** X is the earliest case's chick-arrival month rounded down; A is the good case's own cost of the same restock number, also where the good case reaches it after month 36 (the dip fixture's second line); the label for months after the 3 years appears when any case's counted period ends after month 36.
10. **Shared cost.** A running cost held only for the whole farm is its own line, counted in the whole-plan total and the money needed (over the days to the last type's first sales), with each type's profit labelled "(before shared costs)". The committed set holds none; a test adds one.
11. **Deaths.** Rearing deaths fall evenly over the rearing days (for young birds, only the part of the rearing still to come); laying-year deaths fall evenly over the lay; sales count the survivors; the day-0 purchase counts every bird bought.
12. **Runtime out-of-order.** If a plan's cases are out of order the payback line is the no-figure line, with no dip sentence and no setup-loss line, and each first-year case keeps its own line (ADR-017 (10)); counting a table error and alerting komy is TASK-022 and not built here.
13. **No-figure line.** The words "No reliable published figure was found." are mine (FR-020 gives the sense, not the sentence).
14. **Clock.** The default clock is the date in Kenya (UTC+3, no daylight saving); a figure is old when its month is more than 6 whole months before the current month. Tests pass the date ("moved clock").

15. **Reads by phase (F7).** A figure is dated, and blocked by a no-source value, only by the values it reads: a restock covers the rearing only, the money needed runs to the first sales, so a laying-phase feed price older than the rest dates the running feed cost and the first-year figure but not those two. Tests: `test_ac6_a_value_of_a_phase_the_figure_does_not_use_does_not_date_it` and the no-source twin.
16. **Refused values (F6).** `money_tables.problems()` refuses a negative value, and a zero first-egg age, spent age, weeks to market, batches a year or feed bag size, so none can become a silent 0 or a crash; tested.
17. **Cut oracle (F5).** The plain scan in the AC5 test uses `fit_engine.smallest_birds` as each type's floor (20 birds or the smallest house, broilers 64) and a broiler mix fixture compares it with the cut search where the 20-bird floor alone would differ.

## Wording items that must not reach a page before komy approves them (Q-070 wording release)

These English strings are mine, not the requirements' words; TASK-019 must not lift them into a page, a template or the wording list until komy has read them. Nothing here is Swahili.

- No-dip payback line: "Your setup money comes back in about N to M months." / "Your setup money comes back in about N months." / "... or not within 3 years in a bad case." / "On these figures your setup money does not come back within 3 years."
- The one uncovered payback form: "..., or not within 3 years in a typical or bad case."
- The no-figure sentence: "No reliable published figure was found."
- The label sentences (layer, broiler, whole-plan, first-year, and the "(before shared costs)" suffix) as printed in the fixture blocks below, and the month or week each names (the rule is decision 7).
- The "up to about KES N more" and "about KES A to B more" phrasing and the restock notes (the requirements propose these; final words are the translator's and the lawyer's).

## How each acceptance criterion is proved

| AC | Where | What it proves |
| --- | --- | --- |
| AC1 | `tests/test_planner_money_count.py` | The dip, ready-to-lay gap, two-dip variant and broiler setup-dipped fixtures: every month's net and running total against the requirements' tables; the event months and their elapsed months in brackets; the payback lines word for word (dip: "In a good case" only, no setup-loss line; ready-to-lay: "In a bad case" with the setup-loss line; two-dip: no case named, R 17); the first-year lines; the restock lines (months 17 and 34, 12 and 29; the label past month 36 only on the second; A from the good case's own values); the made-up typical-only series gives "In a typical case, it may come back around month 7"; the broiler check's typical first-year line is the setup-dipped line. |
| AC2 | same file | The setup, no-payback, late-payback, loss, mixed and kienyeji fixtures: their properties, the loss, setup-loss, setup-not-yet-back and setup-dipped lines beside the right cases, the mix total label naming the month from which every type sells, the borrowed kienyeji values marked low with the borrowed line, the cycle fixtures against the separate step-by-step count. |
| AC3 | `tests/test_planner_money_fit.py` | (a) 2,300 / 2,450 / 2,600, does not fit 2,000, about 300 to 600 more; (b) 1,660.27 / 1,826.30 / 1,992.33 exact, does not fit 1,900, 0 to 92.33; (c) 3,960.27 / 4,276.30 / 4,592.33; (d) with the purchase left out the need is 1,700, it fits, and the build's "does not fit" assertion fails. |
| AC4 | `tests/test_planner_money_order.py` | The case-order test over every table version in the build (the committed set and every fixture set): each type and flock start at 20, 50, 100, 300, 1,000 and 5,000 birds and two mixes; one made-up version that breaks the order fails with a refusal. |
| AC5 | `tests/test_planner_money_fit.py` | Money-limited fixtures (budget below the low end, between the ends, above the high end), both-limited fixtures and a mix, against hand-worked figures and a plain scan that shares no code with the cut search; "about X more" as one KES range, "up to about KES N more" when the good end is 0. |
| AC6 | `tests/test_planner_money_dates.py` | Values checked in different months: each figure's oldest month; exactly the figures over 6 whole months old flagged on a moved clock; every feed price with its bag size; a no-source value gives no number for it and for every figure derived from it; KES 100 half up; ranges outward. |
| AC7 | the full run below | 0 failures; no existing test file changed. |

## The pinned lines (word for word)

- Dip fixture: Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.
- Ready-to-lay gap fixture: Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds. With the setup-loss line beside it: You could lose money: your setup money may not come back within 3 years.
- Two-dip variant: Your setup money is back to stay in about 24 to 32 months. It may come back around month 17 but drop below again while you raise new birds. No setup-loss line.
- Typical-only check: ... In a typical case, it may come back around month 7 but drop below again while you raise new birds.
- Restock: By about month X (counted from when your first birds arrive) you will need about KES A to B for new chicks and feed. With the notes "the money from selling your old hens is not taken off" and, past month 36, "this includes months after the 3 years shown above".
- First-year lines: the setup-not-yet-back line beside each dip and two-dip case; the setup-loss line beside the ready-to-lay bad case; the setup-dipped line beside the broiler check's typical case; the loss line beside a case whose profit per month is below zero.

## Money needed (VER-214 (6))

<!-- BEGIN GENERATED money-needed -->
Money needed, KES, good / typical / bad (exact value, then to the cent):
  (a) ready-to-lay layers: 2,300.00 / 2,450.00 / 2,600.00
      budget 2,000: money fits = False; about X more: 300.00 to 600.00 (shown: about KES 300 to 600 more)
  (b) day-old plan: 1,660.27 / 1,826.30 / 1,992.33
      budget 1,900: money fits = False; about X more: 0.00 to 92.33 (shown: up to about KES 100 more)
  (c) the mix of (a) and (b): 3,960.27 / 4,276.30 / 4,592.33
  (d) (a) with the purchase left out: bad case 1,700.00; with budget 2,000 money fits = True, so the build's assertion 'does not fit' fails and the count that drops the purchase is refused
<!-- END GENERATED money-needed -->

## Money-limited and both-limited worked examples (VER-025)

Money that is exactly linear in the birds (no house or place cost; birds bought ready to lay), per bird good / typical / bad: layers 100 / 110 / 120, kienyeji 120 / 130 / 140. For 200 layers asked the need is 20,000 / 22,000 / 24,000.

- Budget 15,000 (below the low end): the birds the money covers at the high end are floor(15,000 / 120) = 125, share 5/8, case 2. About X more: 20,000 less 15,000 = 5,000 to 24,000 less 15,000 = 9,000, shown "about KES 5,000 to 9,000 more".
- Budget 22,000 (between the low and high ends, so not enough): floor(22,000 / 120) = 183 birds, share 183/200, case 2. The good end is 22,000 less 22,000 taken as 0, the bad end 2,000: "up to about KES 2,000 more".
- Budget 24,000 or more: everything fits, case 1. Budget 23,999: 199 birds. Budget 1,000: not even 20 birds fit, case 3 for the 200 asked, "about KES 19,000 to 23,000 more".
- Both limited, land 15 m by 8 m (the land alone fits 180 of 200): budget 22,000 allows 183 by money, so the land decides and 180 are placed; budget 20,400 allows 170 by money, so the money decides (share 17/20). Both "about X more" lines are given (land: "about 2 m longer", money: the range).
- A mix of 200 layers and 100 kienyeji, budget 30,000: 157/200 of the asked gives 157 layers and 78 kienyeji, 18,840 + 10,920 = 29,760; the next share, 158/200, gives 30,020 and does not fit. "about KES 2,000 to 8,000 more".

## Case-order run summary (ADR-017 (10), VER-215 (1))

<!-- BEGIN GENERATED case-order -->
Case-order run (good payback month no later than typical, typical no later than bad; 'none' counts as later than any month):

  committed (money version 1): 48 checks, 48 in order, 0 out of order
  fixture dip: 6 checks, 6 in order, 0 out of order
  fixture ready: 12 checks, 12 in order, 0 out of order
  fixture two_dip: 6 checks, 6 in order, 0 out of order
  fixture broiler: 6 checks, 6 in order, 0 out of order
  fixture setup: 6 checks, 6 in order, 0 out of order
  fixture no_payback: 6 checks, 6 in order, 0 out of order
  fixture late: 6 checks, 6 in order, 0 out of order
  fixture loss: 6 checks, 6 in order, 0 out of order
  fixture mixed: 13 checks, 13 in order, 0 out of order
  fixture kienyeji: 6 checks, 6 in order, 0 out of order
  fixture money (VER-214 (6)): 18 checks, 18 in order, 0 out of order
  breaking version (made up to fail): 6 checks, 0 in order, 6 out of order -> refused: 6 case(s) out of order, first: layers {'layers': 20} day_old_chicks: good None, typical 36, bad 34

  checks over the table versions that must pass: 139

The committed version in full (months good / typical / bad, 'none' = not within 3 years):

  type              flock start      birds                          good typical  bad
  layers            day_old_chicks   layers 20                        none   none   none
  layers            day_old_chicks   layers 50                          30     34   none
  layers            day_old_chicks   layers 100                         27     30   none
  layers            day_old_chicks   layers 300                         24     27     32
  layers            day_old_chicks   layers 1000                        24     26     31
  layers            day_old_chicks   layers 5000                        16     26     30
  layers            young_birds      layers 20                        none   none   none
  layers            young_birds      layers 50                          28     32   none
  layers            young_birds      layers 100                         24     27   none
  layers            young_birds      layers 300                         22     24   none
  layers            young_birds      layers 1000                        13     24   none
  layers            young_birds      layers 5000                        13     23     28
  layers            ready_to_lay     layers 20                        none   none   none
  layers            ready_to_lay     layers 50                          24     27   none
  layers            ready_to_lay     layers 100                         20     23   none
  layers            ready_to_lay     layers 300                         10     20     24
  layers            ready_to_lay     layers 1000                        10     19     23
  layers            ready_to_lay     layers 5000                         9     19     22
  broilers          day_old_chicks   broilers 20                      none   none   none
  broilers          day_old_chicks   broilers 50                        20     31   none
  broilers          day_old_chicks   broilers 100                       13     21   none
  broilers          day_old_chicks   broilers 300                        9     14     22
  broilers          day_old_chicks   broilers 1000                       9     14     22
  broilers          day_old_chicks   broilers 5000                       9      9     17
  kienyeji          day_old_chicks   kienyeji 20                      none   none   none
  kienyeji          day_old_chicks   kienyeji 50                      none   none   none
  kienyeji          day_old_chicks   kienyeji 100                     none   none   none
  kienyeji          day_old_chicks   kienyeji 300                       34     36   none
  kienyeji          day_old_chicks   kienyeji 1000                      33     36   none
  kienyeji          day_old_chicks   kienyeji 5000                      32     36   none
  kienyeji          young_birds      kienyeji 20                      none   none   none
  kienyeji          young_birds      kienyeji 50                      none   none   none
  kienyeji          young_birds      kienyeji 100                       36   none   none
  kienyeji          young_birds      kienyeji 300                       32   none   none
  kienyeji          young_birds      kienyeji 1000                      30     34   none
  kienyeji          young_birds      kienyeji 5000                      30     34   none
  kienyeji          ready_to_lay     kienyeji 20                      none   none   none
  kienyeji          ready_to_lay     kienyeji 50                      none   none   none
  kienyeji          ready_to_lay     kienyeji 100                       29   none   none
  kienyeji          ready_to_lay     kienyeji 300                       25   none   none
  kienyeji          ready_to_lay     kienyeji 1000                      24   none   none
  kienyeji          ready_to_lay     kienyeji 5000                      24     29   none
  layers_broilers   day_old_chicks   layers 300, broilers 300           13     16     29
  layers_broilers   young_birds      layers 300, broilers 300           11     21     27
  layers_broilers   ready_to_lay     layers 300, broilers 300            9     11     22
  three_types       day_old_chicks   layers 100, broilers 100, kienyeji 100     18     28   none
  three_types       young_birds      layers 100, broilers 100, kienyeji 100     15     26   none
  three_types       ready_to_lay     layers 100, broilers 100, kienyeji 100     13     21   none
<!-- END GENERATED case-order -->

## The month tables, fixture by fixture (VER-214 (5))

Amounts are KES thousands, one decimal place (for printing; the count is exact). "net" is the month's income less running costs, "total" the running total at the month's end (the setup cost is not in it; the payback compares it with the setup cost).

<!-- BEGIN GENERATED fixture-dip -->
#### The dip fixture (i): layers from day-old chicks, 1,000 birds

```
good: setup 1250.0, first reach month 18, back to stay from month 25, first year -814.2, profit per month 94.8
typical: setup 1350.0, first reach month 29, back to stay from month 29, first year -1131.8, profit per month 73.5
bad: setup 1400.0, first reach month 32, back to stay from month 32, first year -1320.8, profit per month 59.1

Payback line: Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Restock line 1 (layers): By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Label, layers: per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -240.0 |   -240.0 |   -255.0 |   -255.0 |   -270.0 |   -270.0 | layers: chicks arrive
    2 |   -160.0 |   -400.0 |   -165.0 |   -420.0 |   -170.0 |   -440.0 | 
    3 |   -160.0 |   -560.0 |   -165.0 |   -585.0 |   -170.0 |   -610.0 | 
    4 |   -160.0 |   -720.0 |   -165.0 |   -750.0 |   -170.0 |   -780.0 | 
    5 |    105.8 |   -614.2 |     23.2 |   -726.8 |    -50.8 |   -830.8 | layers: first egg
    6 |    150.0 |   -464.2 |    135.0 |   -591.8 |    130.0 |   -700.8 | 
    7 |    150.0 |   -314.2 |    135.0 |   -456.8 |    130.0 |   -570.8 | 
    8 |    150.0 |   -164.2 |    135.0 |   -321.8 |    130.0 |   -440.8 | 
    9 |    150.0 |    -14.2 |    135.0 |   -186.8 |    130.0 |   -310.8 | 
   10 |    150.0 |    135.8 |    135.0 |    -51.8 |    130.0 |   -180.8 | 
   11 |    150.0 |    285.8 |    135.0 |     83.2 |    130.0 |    -50.8 | 
   12 |    150.0 |    435.8 |    135.0 |    218.2 |    130.0 |     79.2 | 
   13 |    150.0 |    585.8 |    135.0 |    353.2 |    130.0 |    209.2 | 
   14 |    150.0 |    735.8 |    135.0 |    488.2 |    130.0 |    339.2 | 
   15 |    150.0 |    885.8 |    135.0 |    623.2 |    130.0 |    469.2 | 
   16 |    150.0 |   1035.8 |    135.0 |    758.2 |    130.0 |    599.2 | 
   17 |    150.0 |   1185.8 |    135.0 |    893.2 |    408.1 |   1007.3 | 
   18 |    150.0 |   1335.8 |    296.4 |   1189.6 |   -264.9 |    742.4 | layers: hens sold; layers: new chicks
   19 |    294.2 |   1630.1 |   -165.0 |   1024.6 |   -170.0 |    572.4 | 
   20 |   -160.0 |   1470.1 |   -165.0 |    859.6 |   -170.0 |    402.4 | 
   21 |   -160.0 |   1310.1 |   -165.0 |    694.6 |   -170.0 |    232.4 | 
   22 |   -160.0 |   1150.1 |   -165.0 |    529.6 |    -59.9 |    172.5 | 
   23 |    -92.9 |   1057.2 |     77.5 |    607.1 |    130.0 |    302.5 | layers: first egg
   24 |    150.0 |   1207.2 |    135.0 |    742.1 |    130.0 |    432.5 | 
   25 |    150.0 |   1357.2 |    135.0 |    877.1 |    130.0 |    562.5 | 
   26 |    150.0 |   1507.2 |    135.0 |   1012.1 |    130.0 |    692.5 | 
   27 |    150.0 |   1657.2 |    135.0 |   1147.1 |    130.0 |    822.5 | 
   28 |    150.0 |   1807.2 |    135.0 |   1282.1 |    130.0 |    952.5 | 
   29 |    150.0 |   1957.2 |    135.0 |   1417.1 |    130.0 |   1082.5 | 
   30 |    150.0 |   2107.2 |    135.0 |   1552.1 |    130.0 |   1212.5 | 
   31 |    150.0 |   2257.2 |    135.0 |   1687.1 |    130.0 |   1342.5 | 
   32 |    150.0 |   2407.2 |    135.0 |   1822.1 |    130.0 |   1472.5 | 
   33 |    150.0 |   2557.2 |    135.0 |   1957.1 |    130.0 |   1602.5 | 
   34 |    150.0 |   2707.2 |    135.0 |   2092.1 |    412.0 |   2014.5 | 
   35 |    150.0 |   2857.2 |    135.0 |   2227.1 |   -259.8 |   1754.8 | 
   36 |    150.0 |   3007.2 |    242.1 |   2469.2 |   -170.0 |   1584.8 | layers: hens sold; layers: new chicks
```
<!-- END GENERATED fixture-dip -->

<!-- BEGIN GENERATED fixture-ready -->
#### The ready-to-lay gap fixture (ii): layers bought ready to lay, 1,000 birds

```
good: setup 1500.0, first reach month 23, back to stay from month 23, first year -500.0, profit per month 94.1
typical: setup 1600.0, first reach month 27, back to stay from month 27, first year -830.0, profit per month 73.5
bad: setup 1700.0, first reach month 30, back to stay from month None, first year -1100.0, profit per month 56.6

Payback line: Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
  beside it: You could lose money: your setup money may not come back within 3 years.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: You could lose money: your setup money may not come back within 3 years.
Restock line 1 (layers): By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Label, layers: per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -650.0 |   -650.0 |   -715.0 |   -715.0 |   -775.0 |   -775.0 | layers: birds bought; layers: laying from arrival
    2 |    150.0 |   -500.0 |    135.0 |   -580.0 |    125.0 |   -650.0 | 
    3 |    150.0 |   -350.0 |    135.0 |   -445.0 |    125.0 |   -525.0 | 
    4 |    150.0 |   -200.0 |    135.0 |   -310.0 |    125.0 |   -400.0 | 
    5 |    150.0 |    -50.0 |    135.0 |   -175.0 |    125.0 |   -275.0 | 
    6 |    150.0 |    100.0 |    135.0 |    -40.0 |    125.0 |   -150.0 | 
    7 |    150.0 |    250.0 |    135.0 |     95.0 |    125.0 |    -25.0 | 
    8 |    150.0 |    400.0 |    135.0 |    230.0 |    125.0 |    100.0 | 
    9 |    150.0 |    550.0 |    135.0 |    365.0 |    125.0 |    225.0 | 
   10 |    150.0 |    700.0 |    135.0 |    500.0 |    125.0 |    350.0 | 
   11 |    150.0 |    850.0 |    135.0 |    635.0 |    125.0 |    475.0 | 
   12 |    150.0 |   1000.0 |    135.0 |    770.0 |    125.0 |    600.0 | 
   13 |    150.0 |   1150.0 |    135.0 |    905.0 |    200.4 |    800.4 | 
   14 |    150.0 |   1300.0 |    184.6 |   1089.6 |   -170.0 |    630.4 | layers: hens sold; layers: new chicks
   15 |    178.7 |   1478.7 |   -165.0 |    924.6 |   -170.0 |    460.4 | 
   16 |   -160.0 |   1318.7 |   -165.0 |    759.6 |   -170.0 |    290.4 | 
   17 |   -160.0 |   1158.7 |   -165.0 |    594.6 |   -170.0 |    120.4 | 
   18 |   -160.0 |    998.7 |   -110.8 |    483.8 |     48.2 |    168.7 | layers: first egg
   19 |     22.6 |   1021.3 |    135.0 |    618.8 |    125.0 |    293.7 | 
   20 |    150.0 |   1171.3 |    135.0 |    753.8 |    125.0 |    418.7 | 
   21 |    150.0 |   1321.3 |    135.0 |    888.8 |    125.0 |    543.7 | 
   22 |    150.0 |   1471.3 |    135.0 |   1023.8 |    125.0 |    668.7 | 
   23 |    150.0 |   1621.3 |    135.0 |   1158.8 |    125.0 |    793.7 | 
   24 |    150.0 |   1771.3 |    135.0 |   1293.8 |    125.0 |    918.7 | 
   25 |    150.0 |   1921.3 |    135.0 |   1428.8 |    125.0 |   1043.7 | 
   26 |    150.0 |   2071.3 |    135.0 |   1563.8 |    125.0 |   1168.7 | 
   27 |    150.0 |   2221.3 |    135.0 |   1698.8 |    125.0 |   1293.7 | 
   28 |    150.0 |   2371.3 |    135.0 |   1833.8 |    125.0 |   1418.7 | 
   29 |    150.0 |   2521.3 |    135.0 |   1968.8 |    125.0 |   1543.7 | 
   30 |    150.0 |   2671.3 |    135.0 |   2103.8 |    209.3 |   1753.0 | 
   31 |    150.0 |   2821.3 |    476.5 |   2580.3 |   -170.0 |   1583.0 | layers: hens sold
   32 |    150.0 |   2971.3 |   -211.2 |   2369.2 |   -170.0 |   1413.0 | layers: new chicks
   33 |    377.5 |   3348.8 |   -165.0 |   2204.2 |   -170.0 |   1243.0 | 
   34 |   -160.0 |   3188.8 |   -165.0 |   2039.2 |   -170.0 |   1073.0 | 
   35 |   -160.0 |   3028.8 |   -165.0 |   1874.2 |     39.3 |   1112.3 | 
   36 |   -160.0 |   2868.8 |    -56.5 |   1817.7 |    125.0 |   1237.3 | layers: first egg
```
<!-- END GENERATED fixture-ready -->

<!-- BEGIN GENERATED fixture-two_dip -->
#### The two-dip variant (iv): the dip fixture with setup costs 1,100 / 1,160 / 1,400

```
good: setup 1100.0, first reach month 17, back to stay from month 24, first year -664.2, profit per month 94.8
typical: setup 1160.0, first reach month 18, back to stay from month 28, first year -941.8, profit per month 73.5
bad: setup 1400.0, first reach month 32, back to stay from month 32, first year -1320.8, profit per month 59.1

Payback line: Your setup money is back to stay in about 24 to 32 months. It may come back around month 17 but drop below again while you raise new birds.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Restock line 1 (layers): By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Label, layers: per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -240.0 |   -240.0 |   -255.0 |   -255.0 |   -270.0 |   -270.0 | layers: chicks arrive
    2 |   -160.0 |   -400.0 |   -165.0 |   -420.0 |   -170.0 |   -440.0 | 
    3 |   -160.0 |   -560.0 |   -165.0 |   -585.0 |   -170.0 |   -610.0 | 
    4 |   -160.0 |   -720.0 |   -165.0 |   -750.0 |   -170.0 |   -780.0 | 
    5 |    105.8 |   -614.2 |     23.2 |   -726.8 |    -50.8 |   -830.8 | layers: first egg
    6 |    150.0 |   -464.2 |    135.0 |   -591.8 |    130.0 |   -700.8 | 
    7 |    150.0 |   -314.2 |    135.0 |   -456.8 |    130.0 |   -570.8 | 
    8 |    150.0 |   -164.2 |    135.0 |   -321.8 |    130.0 |   -440.8 | 
    9 |    150.0 |    -14.2 |    135.0 |   -186.8 |    130.0 |   -310.8 | 
   10 |    150.0 |    135.8 |    135.0 |    -51.8 |    130.0 |   -180.8 | 
   11 |    150.0 |    285.8 |    135.0 |     83.2 |    130.0 |    -50.8 | 
   12 |    150.0 |    435.8 |    135.0 |    218.2 |    130.0 |     79.2 | 
   13 |    150.0 |    585.8 |    135.0 |    353.2 |    130.0 |    209.2 | 
   14 |    150.0 |    735.8 |    135.0 |    488.2 |    130.0 |    339.2 | 
   15 |    150.0 |    885.8 |    135.0 |    623.2 |    130.0 |    469.2 | 
   16 |    150.0 |   1035.8 |    135.0 |    758.2 |    130.0 |    599.2 | 
   17 |    150.0 |   1185.8 |    135.0 |    893.2 |    408.1 |   1007.3 | 
   18 |    150.0 |   1335.8 |    296.4 |   1189.6 |   -264.9 |    742.4 | layers: hens sold; layers: new chicks
   19 |    294.2 |   1630.1 |   -165.0 |   1024.6 |   -170.0 |    572.4 | 
   20 |   -160.0 |   1470.1 |   -165.0 |    859.6 |   -170.0 |    402.4 | 
   21 |   -160.0 |   1310.1 |   -165.0 |    694.6 |   -170.0 |    232.4 | 
   22 |   -160.0 |   1150.1 |   -165.0 |    529.6 |    -59.9 |    172.5 | 
   23 |    -92.9 |   1057.2 |     77.5 |    607.1 |    130.0 |    302.5 | layers: first egg
   24 |    150.0 |   1207.2 |    135.0 |    742.1 |    130.0 |    432.5 | 
   25 |    150.0 |   1357.2 |    135.0 |    877.1 |    130.0 |    562.5 | 
   26 |    150.0 |   1507.2 |    135.0 |   1012.1 |    130.0 |    692.5 | 
   27 |    150.0 |   1657.2 |    135.0 |   1147.1 |    130.0 |    822.5 | 
   28 |    150.0 |   1807.2 |    135.0 |   1282.1 |    130.0 |    952.5 | 
   29 |    150.0 |   1957.2 |    135.0 |   1417.1 |    130.0 |   1082.5 | 
   30 |    150.0 |   2107.2 |    135.0 |   1552.1 |    130.0 |   1212.5 | 
   31 |    150.0 |   2257.2 |    135.0 |   1687.1 |    130.0 |   1342.5 | 
   32 |    150.0 |   2407.2 |    135.0 |   1822.1 |    130.0 |   1472.5 | 
   33 |    150.0 |   2557.2 |    135.0 |   1957.1 |    130.0 |   1602.5 | 
   34 |    150.0 |   2707.2 |    135.0 |   2092.1 |    412.0 |   2014.5 | 
   35 |    150.0 |   2857.2 |    135.0 |   2227.1 |   -259.8 |   1754.8 | 
   36 |    150.0 |   3007.2 |    242.1 |   2469.2 |   -170.0 |   1584.8 | layers: hens sold; layers: new chicks
```
<!-- END GENERATED fixture-two_dip -->

<!-- BEGIN GENERATED fixture-broiler -->
#### The broiler setup-dipped check (iii): typical case only (all three cases equal)

```
good: setup 550.0, first reach month 11, back to stay from month 14, first year -30.0, profit per month 43.3
typical: setup 550.0, first reach month 11, back to stay from month 14, first year -30.0, profit per month 43.3
bad: setup 550.0, first reach month 11, back to stay from month 14, first year -30.0, profit per month 43.3

Payback line: Your setup money is back to stay in about 14 months. It may come back around month 11 but drop below again while you raise new birds.
First-year line, good: Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
First-year line, typical: Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
First-year line, bad: Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
Label, broilers: per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |    -40.0 |    -40.0 |    -40.0 |    -40.0 |    -40.0 |    -40.0 | broilers: chicks arrive
    2 |    160.0 |    120.0 |    160.0 |    120.0 |    160.0 |    120.0 | broilers: batch sold
    3 |    -40.0 |     80.0 |    -40.0 |     80.0 |    -40.0 |     80.0 | broilers: new batch
    4 |    160.0 |    240.0 |    160.0 |    240.0 |    160.0 |    240.0 | broilers: batch sold
    5 |    -40.0 |    200.0 |    -40.0 |    200.0 |    -40.0 |    200.0 | broilers: new batch
    6 |    -40.0 |    160.0 |    -40.0 |    160.0 |    -40.0 |    160.0 | 
    7 |    160.0 |    320.0 |    160.0 |    320.0 |    160.0 |    320.0 | broilers: batch sold
    8 |    -40.0 |    280.0 |    -40.0 |    280.0 |    -40.0 |    280.0 | broilers: new batch
    9 |    160.0 |    440.0 |    160.0 |    440.0 |    160.0 |    440.0 | broilers: batch sold
   10 |    -40.0 |    400.0 |    -40.0 |    400.0 |    -40.0 |    400.0 | broilers: new batch
   11 |    160.0 |    560.0 |    160.0 |    560.0 |    160.0 |    560.0 | broilers: batch sold
   12 |    -40.0 |    520.0 |    -40.0 |    520.0 |    -40.0 |    520.0 | 
   13 |    -40.0 |    480.0 |    -40.0 |    480.0 |    -40.0 |    480.0 | broilers: new batch
   14 |    160.0 |    640.0 |    160.0 |    640.0 |    160.0 |    640.0 | broilers: batch sold
   15 |    -40.0 |    600.0 |    -40.0 |    600.0 |    -40.0 |    600.0 | broilers: new batch
   16 |    160.0 |    760.0 |    160.0 |    760.0 |    160.0 |    760.0 | broilers: batch sold
   17 |    -40.0 |    720.0 |    -40.0 |    720.0 |    -40.0 |    720.0 | broilers: new batch
   18 |    -40.0 |    680.0 |    -40.0 |    680.0 |    -40.0 |    680.0 | 
   19 |    160.0 |    840.0 |    160.0 |    840.0 |    160.0 |    840.0 | broilers: batch sold
   20 |    -40.0 |    800.0 |    -40.0 |    800.0 |    -40.0 |    800.0 | broilers: new batch
   21 |    160.0 |    960.0 |    160.0 |    960.0 |    160.0 |    960.0 | broilers: batch sold
   22 |    -40.0 |    920.0 |    -40.0 |    920.0 |    -40.0 |    920.0 | broilers: new batch
   23 |    160.0 |   1080.0 |    160.0 |   1080.0 |    160.0 |   1080.0 | broilers: batch sold
   24 |    -40.0 |   1040.0 |    -40.0 |   1040.0 |    -40.0 |   1040.0 | 
   25 |    -40.0 |   1000.0 |    -40.0 |   1000.0 |    -40.0 |   1000.0 | broilers: new batch
   26 |    160.0 |   1160.0 |    160.0 |   1160.0 |    160.0 |   1160.0 | broilers: batch sold
   27 |    -40.0 |   1120.0 |    -40.0 |   1120.0 |    -40.0 |   1120.0 | broilers: new batch
   28 |    160.0 |   1280.0 |    160.0 |   1280.0 |    160.0 |   1280.0 | broilers: batch sold
   29 |    -40.0 |   1240.0 |    -40.0 |   1240.0 |    -40.0 |   1240.0 | broilers: new batch
   30 |    -40.0 |   1200.0 |    -40.0 |   1200.0 |    -40.0 |   1200.0 | 
   31 |    160.0 |   1360.0 |    160.0 |   1360.0 |    160.0 |   1360.0 | broilers: batch sold
   32 |    -40.0 |   1320.0 |    -40.0 |   1320.0 |    -40.0 |   1320.0 | broilers: new batch
   33 |    160.0 |   1480.0 |    160.0 |   1480.0 |    160.0 |   1480.0 | broilers: batch sold
   34 |    -40.0 |   1440.0 |    -40.0 |   1440.0 |    -40.0 |   1440.0 | broilers: new batch
   35 |    160.0 |   1600.0 |    160.0 |   1600.0 |    160.0 |   1600.0 | broilers: batch sold
   36 |    -40.0 |   1560.0 |    -40.0 |   1560.0 |    -40.0 |   1560.0 | 
```
<!-- END GENERATED fixture-broiler -->

<!-- BEGIN GENERATED fixture-setup -->
#### The setup fixture: profit per month above zero, first-year figure below zero in every case

```
good: setup 400.0, first reach month 13, back to stay from month 13, first year -21.3, profit per month 87.2
typical: setup 500.0, first reach month 16, back to stay from month 24, first year -372.5, profit per month 62.7
bad: setup 600.0, first reach month 17, back to stay from month 30, first year -716.7, profit per month 38.2

Payback line: Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
Restock line 1 (layers): By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Label, layers: per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -250.0 |   -250.0 |   -265.0 |   -265.0 |   -280.0 |   -280.0 | layers: chicks arrive
    2 |   -150.0 |   -400.0 |   -155.0 |   -420.0 |   -160.0 |   -440.0 | 
    3 |   -150.0 |   -550.0 |   -155.0 |   -575.0 |   -160.0 |   -600.0 | 
    4 |   -150.0 |   -700.0 |   -155.0 |   -730.0 |   -160.0 |   -760.0 | 
    5 |     98.7 |   -601.3 |     17.5 |   -712.5 |    -56.7 |   -816.7 | layers: first egg
    6 |    140.0 |   -461.3 |    120.0 |   -592.5 |    100.0 |   -716.7 | 
    7 |    140.0 |   -321.3 |    120.0 |   -472.5 |    100.0 |   -616.7 | 
    8 |    140.0 |   -181.3 |    120.0 |   -352.5 |    100.0 |   -516.7 | 
    9 |    140.0 |    -41.3 |    120.0 |   -232.5 |    100.0 |   -416.7 | 
   10 |    140.0 |     98.7 |    120.0 |   -112.5 |    100.0 |   -316.7 | 
   11 |    140.0 |    238.7 |    120.0 |      7.5 |    100.0 |   -216.7 | 
   12 |    140.0 |    378.7 |    120.0 |    127.5 |    100.0 |   -116.7 | 
   13 |    140.0 |    518.7 |    120.0 |    247.5 |    100.0 |    -16.7 | 
   14 |    140.0 |    658.7 |    120.0 |    367.5 |    100.0 |     83.3 | 
   15 |    140.0 |    798.7 |    120.0 |    487.5 |    100.0 |    183.3 | 
   16 |    140.0 |    938.7 |    120.0 |    607.5 |    100.0 |    283.3 | 
   17 |    140.0 |   1078.7 |    120.0 |    727.5 |    367.0 |    650.3 | 
   18 |    140.0 |   1218.7 |    250.8 |    978.4 |   -275.2 |    375.1 | layers: hens sold; layers: new chicks
   19 |    253.7 |   1472.4 |   -155.0 |    823.4 |   -160.0 |    215.1 | 
   20 |   -150.0 |   1322.4 |   -155.0 |    668.4 |   -160.0 |     55.1 | 
   21 |   -150.0 |   1172.4 |   -155.0 |    513.4 |   -160.0 |   -104.9 | 
   22 |   -150.0 |   1022.4 |   -155.0 |    358.4 |    -64.5 |   -169.5 | 
   23 |    -87.2 |    935.2 |     67.3 |    425.6 |    100.0 |    -69.5 | layers: first egg
   24 |    140.0 |   1075.2 |    120.0 |    545.6 |    100.0 |     30.5 | 
   25 |    140.0 |   1215.2 |    120.0 |    665.6 |    100.0 |    130.5 | 
   26 |    140.0 |   1355.2 |    120.0 |    785.6 |    100.0 |    230.5 | 
   27 |    140.0 |   1495.2 |    120.0 |    905.6 |    100.0 |    330.5 | 
   28 |    140.0 |   1635.2 |    120.0 |   1025.6 |    100.0 |    430.5 | 
   29 |    140.0 |   1775.2 |    120.0 |   1145.6 |    100.0 |    530.5 | 
   30 |    140.0 |   1915.2 |    120.0 |   1265.6 |    100.0 |    630.5 | 
   31 |    140.0 |   2055.2 |    120.0 |   1385.6 |    100.0 |    730.5 | 
   32 |    140.0 |   2195.2 |    120.0 |   1505.6 |    100.0 |    830.5 | 
   33 |    140.0 |   2335.2 |    120.0 |   1625.6 |    100.0 |    930.5 | 
   34 |    140.0 |   2475.2 |    120.0 |   1745.6 |    370.0 |   1300.5 | 
   35 |    140.0 |   2615.2 |    120.0 |   1865.6 |   -270.4 |   1030.2 | 
   36 |    140.0 |   2755.2 |    201.1 |   2066.7 |   -160.0 |    870.2 | layers: hens sold; layers: new chicks
```
<!-- END GENERATED fixture-setup -->

<!-- BEGIN GENERATED fixture-no_payback -->
#### The no-payback fixture: the bad case never gets its setup money back

```
good: setup 900.0, first reach month 16, back to stay from month 16, first year -521.3, profit per month 87.2
typical: setup 1000.0, first reach month 28, back to stay from month 28, first year -872.5, profit per month 62.7
bad: setup 1400.0, first reach month None, back to stay from month None, first year -1516.7, profit per month 38.2

Payback line: Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
  beside it: You could lose money: your setup money may not come back within 3 years.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: You could lose money: your setup money may not come back within 3 years.
Restock line 1 (layers): By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Label, layers: per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -250.0 |   -250.0 |   -265.0 |   -265.0 |   -280.0 |   -280.0 | layers: chicks arrive
    2 |   -150.0 |   -400.0 |   -155.0 |   -420.0 |   -160.0 |   -440.0 | 
    3 |   -150.0 |   -550.0 |   -155.0 |   -575.0 |   -160.0 |   -600.0 | 
    4 |   -150.0 |   -700.0 |   -155.0 |   -730.0 |   -160.0 |   -760.0 | 
    5 |     98.7 |   -601.3 |     17.5 |   -712.5 |    -56.7 |   -816.7 | layers: first egg
    6 |    140.0 |   -461.3 |    120.0 |   -592.5 |    100.0 |   -716.7 | 
    7 |    140.0 |   -321.3 |    120.0 |   -472.5 |    100.0 |   -616.7 | 
    8 |    140.0 |   -181.3 |    120.0 |   -352.5 |    100.0 |   -516.7 | 
    9 |    140.0 |    -41.3 |    120.0 |   -232.5 |    100.0 |   -416.7 | 
   10 |    140.0 |     98.7 |    120.0 |   -112.5 |    100.0 |   -316.7 | 
   11 |    140.0 |    238.7 |    120.0 |      7.5 |    100.0 |   -216.7 | 
   12 |    140.0 |    378.7 |    120.0 |    127.5 |    100.0 |   -116.7 | 
   13 |    140.0 |    518.7 |    120.0 |    247.5 |    100.0 |    -16.7 | 
   14 |    140.0 |    658.7 |    120.0 |    367.5 |    100.0 |     83.3 | 
   15 |    140.0 |    798.7 |    120.0 |    487.5 |    100.0 |    183.3 | 
   16 |    140.0 |    938.7 |    120.0 |    607.5 |    100.0 |    283.3 | 
   17 |    140.0 |   1078.7 |    120.0 |    727.5 |    367.0 |    650.3 | 
   18 |    140.0 |   1218.7 |    250.8 |    978.4 |   -275.2 |    375.1 | layers: hens sold; layers: new chicks
   19 |    253.7 |   1472.4 |   -155.0 |    823.4 |   -160.0 |    215.1 | 
   20 |   -150.0 |   1322.4 |   -155.0 |    668.4 |   -160.0 |     55.1 | 
   21 |   -150.0 |   1172.4 |   -155.0 |    513.4 |   -160.0 |   -104.9 | 
   22 |   -150.0 |   1022.4 |   -155.0 |    358.4 |    -64.5 |   -169.5 | 
   23 |    -87.2 |    935.2 |     67.3 |    425.6 |    100.0 |    -69.5 | layers: first egg
   24 |    140.0 |   1075.2 |    120.0 |    545.6 |    100.0 |     30.5 | 
   25 |    140.0 |   1215.2 |    120.0 |    665.6 |    100.0 |    130.5 | 
   26 |    140.0 |   1355.2 |    120.0 |    785.6 |    100.0 |    230.5 | 
   27 |    140.0 |   1495.2 |    120.0 |    905.6 |    100.0 |    330.5 | 
   28 |    140.0 |   1635.2 |    120.0 |   1025.6 |    100.0 |    430.5 | 
   29 |    140.0 |   1775.2 |    120.0 |   1145.6 |    100.0 |    530.5 | 
   30 |    140.0 |   1915.2 |    120.0 |   1265.6 |    100.0 |    630.5 | 
   31 |    140.0 |   2055.2 |    120.0 |   1385.6 |    100.0 |    730.5 | 
   32 |    140.0 |   2195.2 |    120.0 |   1505.6 |    100.0 |    830.5 | 
   33 |    140.0 |   2335.2 |    120.0 |   1625.6 |    100.0 |    930.5 | 
   34 |    140.0 |   2475.2 |    120.0 |   1745.6 |    370.0 |   1300.5 | 
   35 |    140.0 |   2615.2 |    120.0 |   1865.6 |   -270.4 |   1030.2 | 
   36 |    140.0 |   2755.2 |    201.1 |   2066.7 |   -160.0 |    870.2 | layers: hens sold; layers: new chicks
```
<!-- END GENERATED fixture-no_payback -->

<!-- BEGIN GENERATED fixture-late -->
#### The late-payback fixture: the typical case pays back only after the first hens are sold

```
good: setup 700.0, first reach month 15, back to stay from month 15, first year -321.3, profit per month 87.2
typical: setup 1000.0, first reach month 28, back to stay from month 28, first year -872.5, profit per month 62.7
bad: setup 1100.0, first reach month 34, back to stay from month None, first year -1216.7, profit per month 38.2

Payback line: Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
  beside it: You could lose money: your setup money may not come back within 3 years.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: You could lose money: your setup money may not come back within 3 years.
Restock line 1 (layers): By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Label, layers: per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -250.0 |   -250.0 |   -265.0 |   -265.0 |   -280.0 |   -280.0 | layers: chicks arrive
    2 |   -150.0 |   -400.0 |   -155.0 |   -420.0 |   -160.0 |   -440.0 | 
    3 |   -150.0 |   -550.0 |   -155.0 |   -575.0 |   -160.0 |   -600.0 | 
    4 |   -150.0 |   -700.0 |   -155.0 |   -730.0 |   -160.0 |   -760.0 | 
    5 |     98.7 |   -601.3 |     17.5 |   -712.5 |    -56.7 |   -816.7 | layers: first egg
    6 |    140.0 |   -461.3 |    120.0 |   -592.5 |    100.0 |   -716.7 | 
    7 |    140.0 |   -321.3 |    120.0 |   -472.5 |    100.0 |   -616.7 | 
    8 |    140.0 |   -181.3 |    120.0 |   -352.5 |    100.0 |   -516.7 | 
    9 |    140.0 |    -41.3 |    120.0 |   -232.5 |    100.0 |   -416.7 | 
   10 |    140.0 |     98.7 |    120.0 |   -112.5 |    100.0 |   -316.7 | 
   11 |    140.0 |    238.7 |    120.0 |      7.5 |    100.0 |   -216.7 | 
   12 |    140.0 |    378.7 |    120.0 |    127.5 |    100.0 |   -116.7 | 
   13 |    140.0 |    518.7 |    120.0 |    247.5 |    100.0 |    -16.7 | 
   14 |    140.0 |    658.7 |    120.0 |    367.5 |    100.0 |     83.3 | 
   15 |    140.0 |    798.7 |    120.0 |    487.5 |    100.0 |    183.3 | 
   16 |    140.0 |    938.7 |    120.0 |    607.5 |    100.0 |    283.3 | 
   17 |    140.0 |   1078.7 |    120.0 |    727.5 |    367.0 |    650.3 | 
   18 |    140.0 |   1218.7 |    250.8 |    978.4 |   -275.2 |    375.1 | layers: hens sold; layers: new chicks
   19 |    253.7 |   1472.4 |   -155.0 |    823.4 |   -160.0 |    215.1 | 
   20 |   -150.0 |   1322.4 |   -155.0 |    668.4 |   -160.0 |     55.1 | 
   21 |   -150.0 |   1172.4 |   -155.0 |    513.4 |   -160.0 |   -104.9 | 
   22 |   -150.0 |   1022.4 |   -155.0 |    358.4 |    -64.5 |   -169.5 | 
   23 |    -87.2 |    935.2 |     67.3 |    425.6 |    100.0 |    -69.5 | layers: first egg
   24 |    140.0 |   1075.2 |    120.0 |    545.6 |    100.0 |     30.5 | 
   25 |    140.0 |   1215.2 |    120.0 |    665.6 |    100.0 |    130.5 | 
   26 |    140.0 |   1355.2 |    120.0 |    785.6 |    100.0 |    230.5 | 
   27 |    140.0 |   1495.2 |    120.0 |    905.6 |    100.0 |    330.5 | 
   28 |    140.0 |   1635.2 |    120.0 |   1025.6 |    100.0 |    430.5 | 
   29 |    140.0 |   1775.2 |    120.0 |   1145.6 |    100.0 |    530.5 | 
   30 |    140.0 |   1915.2 |    120.0 |   1265.6 |    100.0 |    630.5 | 
   31 |    140.0 |   2055.2 |    120.0 |   1385.6 |    100.0 |    730.5 | 
   32 |    140.0 |   2195.2 |    120.0 |   1505.6 |    100.0 |    830.5 | 
   33 |    140.0 |   2335.2 |    120.0 |   1625.6 |    100.0 |    930.5 | 
   34 |    140.0 |   2475.2 |    120.0 |   1745.6 |    370.0 |   1300.5 | 
   35 |    140.0 |   2615.2 |    120.0 |   1865.6 |   -270.4 |   1030.2 | 
   36 |    140.0 |   2755.2 |    201.1 |   2066.7 |   -160.0 |    870.2 | layers: hens sold; layers: new chicks
```
<!-- END GENERATED fixture-late -->

<!-- BEGIN GENERATED fixture-loss -->
#### The loss fixture: broilers whose bad case (15 per cent deaths, low price) loses money

```
good: setup 300.0, first reach month 4, back to stay from month 4, first year 978.8, profit per month 106.6
typical: setup 350.0, first reach month 7, back to stay from month 9, first year 357.2, profit per month 58.9
bad: setup 400.0, first reach month None, back to stay from month None, first year -459.0, profit per month -4.9

Payback line: Your setup money is back to stay in about 4 to 9 months, or not within 3 years in a bad case. In a typical case, it may come back around month 7 but drop below again while you raise new birds.
  beside it: You could lose money: your setup money may not come back within 3 years.
First-year line, good: (none: the figure is zero or more)
First-year line, typical: (none: the figure is zero or more)
First-year line, bad: You could lose money: in a bad case this farm costs more than it earns.
Loss line beside broilers profit per month, bad: You could lose money: in a bad case this farm costs more than it earns.
Loss line beside total profit per month, bad: You could lose money: in a bad case this farm costs more than it earns.
Label, broilers: per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -308.3 |   -308.3 |   -321.9 |   -321.9 |   -330.1 |   -330.1 | broilers: chicks arrive
    2 |    568.0 |    259.8 |    467.7 |    145.8 |    323.1 |     -7.0 | broilers: batch sold
    3 |   -229.4 |     30.4 |   -240.5 |    -94.7 |   -249.7 |   -256.7 | broilers: new batch
    4 |    489.1 |    519.5 |    386.3 |    291.7 |    242.7 |    -14.0 | broilers: batch sold
    5 |   -149.9 |    369.6 |   -157.8 |    133.8 |   -165.5 |   -179.5 | broilers: new batch
    6 |    409.7 |    779.3 |   -215.2 |    -81.4 |   -215.3 |   -394.8 | 
    7 |    -10.0 |    769.3 |    507.9 |    426.5 |    361.8 |    -33.0 | broilers: batch sold
    8 |   -268.9 |    500.4 |   -281.3 |    145.2 |   -290.4 |   -323.3 | broilers: new batch
    9 |    528.7 |   1029.1 |    427.2 |    572.3 |    283.4 |    -40.0 | broilers: batch sold
   10 |   -189.7 |    839.3 |   -199.3 |    373.0 |   -208.1 |   -248.1 | broilers: new batch
   11 |    449.5 |   1288.8 |    345.2 |    718.2 |    201.1 |    -47.0 | broilers: batch sold
   12 |    -10.0 |   1278.8 |    -11.0 |    707.2 |    -12.0 |    -59.0 | 
   13 |   -308.3 |    970.6 |   -321.9 |    385.3 |   -330.1 |   -389.0 | broilers: new batch
   14 |    568.0 |   1538.6 |    467.7 |    853.0 |    323.1 |    -66.0 | broilers: batch sold
   15 |   -229.4 |   1309.2 |   -240.5 |    612.5 |   -249.7 |   -315.7 | broilers: new batch
   16 |    489.1 |   1798.4 |    386.3 |    998.9 |    242.7 |    -73.0 | broilers: batch sold
   17 |   -149.9 |   1648.4 |   -157.8 |    841.0 |   -165.5 |   -238.5 | broilers: new batch
   18 |    409.7 |   2058.1 |   -215.2 |    625.8 |   -215.3 |   -453.8 | 
   19 |    -10.0 |   2048.1 |    507.9 |   1133.7 |    361.8 |    -92.0 | broilers: batch sold
   20 |   -268.9 |   1779.2 |   -281.3 |    852.4 |   -290.4 |   -382.3 | broilers: new batch
   21 |    528.7 |   2307.9 |    427.2 |   1279.5 |    283.4 |    -99.0 | broilers: batch sold
   22 |   -189.7 |   2118.2 |   -199.3 |   1080.2 |   -208.1 |   -307.1 | broilers: new batch
   23 |    449.5 |   2567.6 |    345.2 |   1425.4 |    201.1 |   -106.0 | broilers: batch sold
   24 |    -10.0 |   2557.6 |    -11.0 |   1414.4 |    -12.0 |   -118.0 | 
   25 |   -308.3 |   2249.4 |   -321.9 |   1092.5 |   -330.1 |   -448.0 | broilers: new batch
   26 |    568.0 |   2817.4 |    467.7 |   1560.2 |    323.1 |   -125.0 | broilers: batch sold
   27 |   -229.4 |   2588.0 |   -240.5 |   1319.7 |   -249.7 |   -374.7 | broilers: new batch
   28 |    489.1 |   3077.2 |    386.3 |   1706.0 |    242.7 |   -132.0 | broilers: batch sold
   29 |   -149.9 |   2927.2 |   -157.8 |   1548.2 |   -165.5 |   -297.5 | broilers: new batch
   30 |    409.7 |   3336.9 |   -215.2 |   1333.0 |   -215.3 |   -512.8 | 
   31 |    -10.0 |   3326.9 |    507.9 |   1840.9 |    361.8 |   -151.0 | broilers: batch sold
   32 |   -268.9 |   3058.0 |   -281.3 |   1559.5 |   -290.4 |   -441.3 | broilers: new batch
   33 |    528.7 |   3586.7 |    427.2 |   1986.7 |    283.4 |   -158.0 | broilers: batch sold
   34 |   -189.7 |   3397.0 |   -199.3 |   1787.4 |   -208.1 |   -366.0 | broilers: new batch
   35 |    449.5 |   3846.5 |    345.2 |   2132.6 |    201.1 |   -165.0 | broilers: batch sold
   36 |    -10.0 |   3836.5 |    -11.0 |   2121.6 |    -12.0 |   -177.0 | 
```
<!-- END GENERATED fixture-loss -->

<!-- BEGIN GENERATED fixture-mixed -->
#### The mixed fixture: layers and broilers, the bad-case broiler loses, the whole plan does not

```
good: setup 1200.0, first reach month 11, back to stay from month 11, first year 457.5, profit per month 193.8
typical: setup 1350.0, first reach month 16, back to stay from month 16, first year -515.3, profit per month 121.6
bad: setup 1500.0, first reach month None, back to stay from month None, first year -1675.7, profit per month 33.3

Payback line: Your setup money comes back in about 11 to 16 months, or not within 3 years in a bad case.
  beside it: You could lose money: your setup money may not come back within 3 years.
First-year line, good: (none: the figure is zero or more)
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: You could lose money: your setup money may not come back within 3 years.
Loss line beside broilers profit per month, bad: You could lose money: in a bad case this farm costs more than it earns.
Restock line 1 (layers): By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (layers): By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Mix label: Whole plan, per month from about month 5, when the layers start laying: the average over each type's cycle
Label, layers: per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away
Label, broilers: per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -558.3 |   -558.3 |   -586.9 |   -586.9 |   -610.1 |   -610.1 | layers: chicks arrive; broilers: chicks arrive
    2 |    418.0 |   -140.2 |    312.7 |   -274.2 |    163.1 |   -447.0 | broilers: batch sold
    3 |   -379.4 |   -519.6 |   -395.5 |   -669.7 |   -409.7 |   -856.7 | broilers: new batch
    4 |    339.1 |   -180.5 |    231.3 |   -438.3 |     82.7 |   -774.0 | broilers: batch sold
    5 |    -51.2 |   -231.7 |   -140.3 |   -578.6 |   -222.2 |   -996.2 | layers: first egg; broilers: new batch
    6 |    549.7 |    318.0 |    -95.2 |   -673.8 |   -115.3 |  -1111.5 | 
    7 |    130.0 |    448.0 |    627.9 |    -46.0 |    461.8 |   -649.7 | broilers: batch sold
    8 |   -128.9 |    319.1 |   -161.3 |   -207.3 |   -190.4 |   -840.1 | broilers: new batch
    9 |    668.7 |    987.7 |    547.2 |    339.9 |    383.4 |   -456.7 | broilers: batch sold
   10 |    -49.7 |    938.0 |    -79.3 |    260.5 |   -108.1 |   -564.8 | broilers: new batch
   11 |    589.5 |   1527.5 |    465.2 |    725.7 |    301.1 |   -263.7 | broilers: batch sold
   12 |    130.0 |   1657.5 |    109.0 |    834.7 |     88.0 |   -175.7 | 
   13 |   -168.3 |   1489.2 |   -201.9 |    632.9 |   -230.1 |   -405.7 | broilers: new batch
   14 |    708.0 |   2197.3 |    587.7 |   1220.6 |    423.1 |     17.3 | broilers: batch sold
   15 |    -89.4 |   2107.9 |   -120.5 |   1100.0 |   -149.7 |   -132.4 | broilers: new batch
   16 |    629.1 |   2737.0 |    506.3 |   1606.4 |    342.7 |    210.3 | broilers: batch sold
   17 |     -9.9 |   2727.1 |    -37.8 |   1568.6 |    201.5 |    411.8 | broilers: new batch
   18 |    549.7 |   3276.8 |     35.6 |   1604.2 |   -490.4 |    -78.7 | layers: hens sold; layers: new chicks
   19 |    243.7 |   3520.5 |    352.9 |   1957.1 |    201.8 |    123.1 | broilers: batch sold
   20 |   -418.9 |   3101.6 |   -436.3 |   1520.7 |   -450.4 |   -327.2 | broilers: new batch
   21 |    378.7 |   3480.3 |    272.2 |   1792.9 |    123.4 |   -203.9 | broilers: batch sold
   22 |   -339.7 |   3140.5 |   -354.3 |   1438.6 |   -272.6 |   -476.5 | broilers: new batch
   23 |    362.3 |   3502.8 |    412.4 |   1851.0 |    301.1 |   -175.4 | layers: first egg; broilers: batch sold
   24 |    130.0 |   3632.8 |    109.0 |   1960.0 |     88.0 |    -87.4 | 
   25 |   -168.3 |   3464.5 |   -201.9 |   1758.1 |   -230.1 |   -317.5 | broilers: new batch
   26 |    708.0 |   4172.6 |    587.7 |   2345.8 |    423.1 |    105.6 | broilers: batch sold
   27 |    -89.4 |   4083.2 |   -120.5 |   2225.3 |   -149.7 |    -44.1 | broilers: new batch
   28 |    629.1 |   4712.3 |    506.3 |   2731.7 |    342.7 |    298.6 | broilers: batch sold
   29 |     -9.9 |   4702.4 |    -37.8 |   2693.8 |    -65.5 |    233.1 | broilers: new batch
   30 |    549.7 |   5252.1 |    -95.2 |   2598.6 |   -115.3 |    117.8 | 
   31 |    130.0 |   5382.1 |    627.9 |   3226.5 |    461.8 |    579.6 | broilers: batch sold
   32 |   -128.9 |   5253.2 |   -161.3 |   3065.2 |   -190.4 |    389.2 | broilers: new batch
   33 |    668.7 |   5921.9 |    547.2 |   3612.3 |    383.4 |    772.6 | broilers: batch sold
   34 |    -49.7 |   5872.1 |    -79.3 |   3533.0 |    161.9 |    934.5 | broilers: new batch
   35 |    589.5 |   6461.6 |    465.2 |   3998.2 |    -69.3 |    865.2 | broilers: batch sold
   36 |    130.0 |   6591.6 |    190.1 |   4188.3 |   -172.0 |    693.2 | layers: hens sold; layers: new chicks
```
<!-- END GENERATED fixture-mixed -->

<!-- BEGIN GENERATED fixture-kienyeji -->
#### The kienyeji fixture: improved kienyeji from day-old chicks, cycle borrowed from layers

```
good: setup 300.0, first reach month 19, back to stay from month 29, first year -783.2, profit per month 48.4
typical: setup 350.0, first reach month 18, back to stay from month 36, first year -937.9, profit per month 32.9
bad: setup 400.0, first reach month 34, back to stay from month None, first year -1092.6, profit per month 17.0

Payback line: Your setup money is back to stay in about 29 to 36 months, or not within 3 years in a bad case. It may come back around month 18 but drop below again while you raise new birds.
  beside it: You could lose money: your setup money may not come back within 3 years.
First-year line, good: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, typical: Below zero because your setup money has not yet come back in the first year. See when it comes back below.
First-year line, bad: You could lose money: your setup money may not come back within 3 years.
Restock line 1 (kienyeji): By about month 17 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed.  [the money from selling your old hens is not taken off]
Restock line 2 (kienyeji): By about month 34 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed.  [the money from selling your old hens is not taken off; this includes months after the 3 years shown above]
Borrowed line: No published figure for how long improved kienyeji lay was found. These figures are borrowed from layers and may be wrong for your birds.
Label, kienyeji: per month from about month 6, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away

month | good net | good total | typical net | typical total | bad net | bad total | typical events
--------------------------------------------------------------------------------------------------
    1 |   -290.0 |   -290.0 |   -305.0 |   -305.0 |   -320.0 |   -320.0 | kienyeji: chicks arrive
    2 |   -150.0 |   -440.0 |   -155.0 |   -460.0 |   -160.0 |   -480.0 | 
    3 |   -150.0 |   -590.0 |   -155.0 |   -615.0 |   -160.0 |   -640.0 | 
    4 |   -150.0 |   -740.0 |   -155.0 |   -770.0 |   -160.0 |   -800.0 | 
    5 |   -150.0 |   -890.0 |   -155.0 |   -925.0 |   -160.0 |   -960.0 | 
    6 |     46.8 |   -843.2 |     37.1 |   -887.9 |     27.4 |   -932.6 | kienyeji: first egg
    7 |     60.0 |   -783.2 |     50.0 |   -837.9 |     40.0 |   -892.6 | 
    8 |     60.0 |   -723.2 |     50.0 |   -787.9 |     40.0 |   -852.6 | 
    9 |     60.0 |   -663.2 |     50.0 |   -737.9 |     40.0 |   -812.6 | 
   10 |     60.0 |   -603.2 |     50.0 |   -687.9 |     40.0 |   -772.6 | 
   11 |     60.0 |   -543.2 |     50.0 |   -637.9 |     40.0 |   -732.6 | 
   12 |     60.0 |   -483.2 |     50.0 |   -587.9 |     40.0 |   -692.6 | 
   13 |     60.0 |   -423.2 |     50.0 |   -537.9 |     40.0 |   -652.6 | 
   14 |     60.0 |   -363.2 |     50.0 |   -487.9 |     40.0 |   -612.6 | 
   15 |     60.0 |   -303.2 |     50.0 |   -437.9 |     40.0 |   -572.6 | 
   16 |     60.0 |   -243.2 |     50.0 |   -387.9 |     40.0 |   -532.6 | 
   17 |     60.0 |   -183.2 |     50.0 |   -337.9 |    822.8 |    290.2 | 
   18 |     60.0 |   -123.2 |    746.5 |    408.6 |   -315.2 |    -25.0 | kienyeji: hens sold; kienyeji: new chicks
   19 |    830.8 |    707.6 |   -155.0 |    253.6 |   -160.0 |   -185.0 | 
   20 |   -150.0 |    557.6 |   -155.0 |     98.6 |   -160.0 |   -345.0 | 
   21 |   -150.0 |    407.6 |   -155.0 |    -56.4 |   -160.0 |   -505.0 | 
   22 |   -150.0 |    257.6 |   -155.0 |   -211.4 |   -160.0 |   -665.0 | 
   23 |   -150.0 |    107.6 |   -130.8 |   -342.3 |     21.4 |   -643.6 | kienyeji: first egg
   24 |    -87.9 |     19.7 |     50.0 |   -292.3 |     40.0 |   -603.6 | 
   25 |     60.0 |     79.7 |     50.0 |   -242.3 |     40.0 |   -563.6 | 
   26 |     60.0 |    139.7 |     50.0 |   -192.3 |     40.0 |   -523.6 | 
   27 |     60.0 |    199.7 |     50.0 |   -142.3 |     40.0 |   -483.6 | 
   28 |     60.0 |    259.7 |     50.0 |    -92.3 |     40.0 |   -443.6 | 
   29 |     60.0 |    319.7 |     50.0 |    -42.3 |     40.0 |   -403.6 | 
   30 |     60.0 |    379.7 |     50.0 |      7.7 |     40.0 |   -363.6 | 
   31 |     60.0 |    439.7 |     50.0 |     57.7 |     40.0 |   -323.6 | 
   32 |     60.0 |    499.7 |     50.0 |    107.7 |     40.0 |   -283.6 | 
   33 |     60.0 |    559.7 |     50.0 |    157.7 |     40.0 |   -243.6 | 
   34 |     60.0 |    619.7 |     50.0 |    207.7 |    824.0 |    580.4 | 
   35 |     60.0 |    679.7 |     50.0 |    257.7 |   -310.4 |    270.0 | 
   36 |     60.0 |    739.7 |    709.4 |    967.2 |   -160.0 |    110.0 | kienyeji: hens sold; kienyeji: new chicks
```
<!-- END GENERATED fixture-kienyeji -->

## Test result

Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q --create-db` (implementer's own run after review pass 1, informational, not the tester's evidence). Result: 1,522 tests, 0 failures, 0 errors, 4 skipped (the four opt-in long runs, as before). 102 of the tests are new. No existing file, test or table changed (AC7); the fee and money-path build checks pass over the new code. No new dependency.

## Test run (tester)

Date 2026-12-12. Head `aa179bd135e6bb8e0ef7a9469813a3924a3f87ce` on `t-037-task018` (clean tree before this append); base `578b62f2b07b5ee0596f00a4e586ffeeb03bd8bb`.

Local command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db` — **blocked by environment**: PostgreSQL 16 is not running (`127.0.0.1:5432` connection refused), so the session fixture `tests/conftest.py::ledger_databases` errors for every database test; the four opt-in skips are still reported. The tester session's allowed shell commands cannot start a service. The new money tests are pure arithmetic and were run without the DB fixture: `… pytest …/tests -k planner_money --create-db --noconftest` → **102 passed, 0 failed, 0 skipped, 0 errors, 1,420 deselected in 18.22 s**.

Counts and CI: head CI **run 48915207798** at `aa179bd` is `completed / success` (test job success, pytest step success); base CI **run 48908799361** at `578b62f` is `completed / success`. Head collects **1,522** tests (102 new money tests); base collects **1,420**; with five CI skips that is **1,517 passed at head and 1,415 at base** (derived). Skips: **base and head identical — no difference.** The four declared opt-in long runs (`test_planner_concurrency.py:350`, `:394`, `test_planner_logs.py:409`, `test_planner_threads.py:199`) are unchanged. In CI (non-root `runner`), `test_log_limits_deploy.py:381` also skips at runtime (`os.geteuid() != 0`), so the CI total is **5 skipped at both shas**; the implementer's local run as root shows 4. The fifth skip is byte-identical at base and head (no test file changed), so it cannot create a difference. The exact pytest summary line inside `gh run view --log` could not be isolated (it precedes the PostgreSQL `Stop containers` log block; the tester's shell policy allows no pipes/redirects); the 5 is derived from the unchanged workflow (no `container:`) and the standard non-root runner. Both CI jobs are green.

AC7 diff: 23 paths, **all `A`**; `git diff --name-status --diff-filter=MDR 578b62f HEAD` is empty; `fit_engine.py`, `fit_tables.py` and `made_up_tables/` diff empty. Tables: approval fingerprint equals `hashlib.sha256` of the committed `.csv` bytes for **all 3** (`money_setup` c9f46f00…9e674, `money_prices` 2ff3d943…f0dab, `money_performance` d25eb252…befb); tests `test_a_made_up_approval_names_the_fingerprint[money_*]` pass. Label rule: `test_a_label_never_names_a_start_earlier_than_the_first_sales` passes (layers month 5, kienyeji month 6, mix month 5; ready-to-lay month 1, broilers week 6).

| AC | Covering test (representative; all in the new money files) | Result |
| --- | --- | --- |
| AC1 | `test_planner_money_count.py::test_ac1_month_by_month_net_and_total_match_the_requirements[…dip/two_dip/ready]`, `::test_ac1_event_months_equal_the_requirements[…]`, the three pinned payback/first-year/restock tests, `::test_a_label_never_names_a_start_earlier_than_the_first_sales` | pass |
| AC2 | `test_planner_money_count.py::test_ac2_*` (13 tests/cases: setup, no-payback, late, 4-case oracle, loss, mixed, mix label, kienyeji borrowed, kienyeji first egg, figure dates) | pass |
| AC3 | `test_planner_money_fit.py::test_ac3_*` (5 tests: day-0 purchase, 2,300/2,450/2,600, 1,660.27/1,826.30/1,992.33, mix, purchase-left-out build failure) | pass |
| AC4 | `test_planner_money_order.py::test_ac4_the_committed_table_version_keeps_the_cases_in_order`, `::test_ac4_every_fixture_table_version_in_the_build_keeps_the_cases_in_order`, `::test_ac4_a_none_counts_as_later_than_any_month`, `::test_ac4_a_made_up_version_that_breaks_the_order_fails_the_build` | pass |
| AC5 | `test_planner_money_fit.py::test_ac5_*` (10 tests incl. both-limited, 9-case scan, mix, broiler-mix floor, range, no-source) | pass |
| AC6 | `test_planner_money_dates.py::test_ac6_*` (14 tests: oldest month, >6 months, moved clock, bag size, no-source spread, KES 100 half up, outward ranges, per-phase dating) | pass |
| AC7 | CI run 48915207798 at `aa179bd` (full suite, success) + all-added diff with empty `MDR`; local full-suite rerun environment-blocked only | pass |

Tests authored by: implementer this task (all 102 new money tests). Failures: none in any test that could run; the only failure is the local full-suite environment (PostgreSQL not running), not a product or test defect.
