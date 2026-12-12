# TASK-019 (T-038) evidence: the free-entry form, FR-009's refusals, its statements and notice, and step 1 from the new engine and the new money count

- Task: T-038 / I-002 TASK-019 (SLICE-009), branch `t-038-task019`, base `f06e557cd5b9288dacdf40816bebb21564261ab8` (TASK-017 as PR #30 and TASK-018 as PR #31 merged). Implementer: Claude senior-dev, pass 1.
- Data: made-up tables, fixtures and text only (CON-004). Nothing real. Every amount, month and name below is made up.
- Nothing reaches the hosted test copy (S4, S11): no deploy file, setting or dependency changed. Production unchanged: the planner switch stays off by default and every planner address answers the same 200 page with it off.
- Unchanged and byte-identical: `templates/planner/_front_link.html`, `_marker.html` and `_tab.html`; every existing migration; `fit_engine.py`, `fit_tables.py`, `money_*.py`, `engine.py`, `tables.py`; every kept test except the one line in AC5.

## Where things are

- `apps/planner/fields.py`: FR-001's fields (a typed number for length, width and budget; a tick box and a typed whole number for each bird type; a flock-start question for layers and kienyeji only; the other choices). The old budget-band names stay only because the old modules TASK-023 deletes still read them.
- `apps/planner/validate.py`: the plain checks (ADR-016 (2)) and FR-009's list of failing answers, in fixed order. No validator copy, no engine run.
- `apps/planner/step1.py` (new): the wiring. The FR-009 lines (`refusal_lines`), the bird range from the bird table, the allowed inputs, the engine with a flock start for each type (`plan`), the JSON-safe step 1 result (`build`), the numbers Claude may write (`claude_outputs`).
- `apps/planner/views.py`, `templates/planner/form.html`, `plan.html`: the form, the submit, step 1 and "Open my plan". `page.html` and `link.html` are unchanged.
- `apps/planner/wording.json`, `refusal_wording.json`, `wording.py`: the new lines, English and Swahili (the reading table below lists every one).
- `apps/planner/client.py`, `check.py`, `standin.py`, `plans.py`: only what step 1 needs (the allowed names, two section names `space` and `money`, the slot list).
- `apps/planner/migrations/0007_delete_old_shape_plans.py`: deletes the plans of the old answer shape (ADR-018). No column changed: the new answer shape and the step 1 outputs with the version and fingerprint of every table used are kept in the existing JSON columns.
- Tests: new `tests/test_planner_fr009.py` (AC2), `tests/test_planner_step1.py` (AC4), `tests/test_planner_step1_evidence.py` with `tests/planner_step1_evidence.py` (this file's sample pages equal the layout); rewritten `tests/test_planner_form.py` (AC1, AC3) and `tests/planner_plan_fixtures.py`.

## Decisions and differences the reviewer should know

1. **The flock start for each type (ADR-024 (7), FR-001).** TASK-017's engine takes one flock-start answer for layers and kienyeji together. `step1.layout` hands it each type's own start, in turn, without changing `fit_engine.py`: the engine reads `answers["flock_start"]` once for each type above zero that is not broilers, in the order layers, kienyeji, and the wrapper answers with that type's start (it raises if the engine reads fewer starts than were given). `step1.plan` is `money_fit.plan` with this layout and nothing else different. Two tests prove it: with the same start for both types the whole result equals `money_fit.plan` (all four starts, two lands); with different starts each type's sizes equal the engine's own for that type alone. This leans on how `_layout` reads its answers; a later change to that function needs the first test to be rerun. If the lead would rather the engine take a start per type, that is a TASK-017 follow-up, not done here.
2. **No budget band on the form; the old band value.** A posted `budget_band` (an old form opened before this change) is named as a choice that is not on this form, on its own line after the budget line. An old whole answer set (the kept cookie-free test's) is named by its missing budget, the band, and the missing bird type.
3. **Which answers are refused (FR-009):** length, width and budget that are empty, not a plain decimal (no sign, exponent or thousands comma), zero or below, or above the storage bound 10^12 (named as unreadable); no bird type ticked; a ticked bird type whose number is empty, not whole, or outside the bird table's 20 to 5,000; a fixed choice missing or not on its list (an empty "choose one" option comes first on every list); a flock start missing for a ticked layers or kienyeji type. Nothing is refused for size.
4. **The slot-only text and what Claude may write.** Claude writes two sections, `[space]` and `[money]`; the stand-in's fixed text uses the slots `asked`, `birds`, `land_length`, `land_width` and `budget`. The check is given only those five numbers (plus the farmer's own typed numbers), not every number on the page, so a figure the planner lays out is never a number Claude may write. The check's phrase lists and the request audit are TASK-021's. The word "first" in a text is read as the number 1 by TASK-004's reader (`first sales` would be withheld), so the stand-in's money sentence says "until the birds start to earn".
5. **The count's English lines on a Swahili page.** Every sentence the money count produces (TASK-018's, and the requirements-worded ones it holds) is English only. On a Swahili page they stay English, marked `lang="en"`, and are listed below as "Swahili needed". Only the two "about X more" phrases have a Swahili draft (they sit in the budget check's own sentence).
6. **The new Swahili is made up and unchecked.** The old wording list's every Swahili value is already made up and unchecked. The Swahili below is the implementer's draft from the English and the existing list's own words, to be read by komy (AC7). It was not sourced from a translator.
7. **No top line, county note, dates or flags.** Those are TASK-020. Step 1 shows the money warning with the month the oldest value was last checked (so the line is whole), but no old-range flag. The form's money warning names the oldest month of the committed money tables.
8. **No gap path or count.** A gap or an unreadable table (any exception while the plain checks or the count run) gives the neutral "not planned" message with no plan row and no request (the old behaviour), counted nowhere. TASK-022 owns the counts and the case-order alert.
9. **The limits check is bypassed.** The form and the submit no longer call `limitsgate`; the module, its models and its start-up run stay until TASK-023 (retired behaviour, ADR-016 (5)).
10. **Answer cost.** The cut search of TASK-017 scans from the whole share down. A submit with a huge bird number on land or money that cannot hold it takes up to about 10 seconds on this machine (5,000 layers, 20 m by 10 m: about 9 seconds); the plan is made inside the 90-second budget. Measured, not changed.

## How each acceptance criterion is proved

| AC | Where | What it proves |
| --- | --- | --- |
| AC1 | `tests/test_planner_form.py` | The form's field names in order, in both languages; each choice list exactly (with the empty first option); a tick box and a typed number per bird type; one flock-start question for layers and one for kienyeji, none for broilers; experience once with the Q-141 choices; no budget band; the range 20 to 5,000 beside each of the three bird fields; each of lengths and widths 0.5, 3 and 5,000 in metres and in feet, budgets 1, 150,000 and 50,000,000, and 20 and 5,000 birds of each type gives step 1, not a refusal. |
| AC2 | `tests/test_planner_fr009.py` | FR-009 fixtures (1) to (13) in English and Swahili: the heading and exactly the listed lines in order, no plan row, no stand-in request, one invalid-input count, nothing typed repeated; 19 and 5,001 of each type named with 20 to 5,000 and 20 and 5,000 accepted; `9999999` layers named; an old band value named; every fixed choice missing or off its list; the sweep of length, width and budget (0.000001 up to 10^12) refuses none for size and gives a result; one number above 10^12 is named as unreadable; a refusal stores only the one count. |
| AC3 | `tests/test_planner_form.py` | Before the submit button, in both languages, word for word from the wording list: the coverage statement, the warning, the money warning and the notice with the Anthropic sentence for the recorded arrangement; the English warning, money warning and Anthropic sentence equal the requirements' text; the notice names the new answers, no band, no picture-company line. |
| AC4 | `tests/test_planner_step1.py` | For each fixture of VER-002 (dip, two-dip, ready-to-lay gap, broiler setup-dipped, setup, no-payback, late-payback, loss, mixed, kienyeji): every row and every line beside a case, the payback line and the line beside it, the restock lines with their notes, the labels and the borrowed line equal what TASK-018's count gives for the same tables; the requirements' pinned lines word for word; the space check (fits, land part, nothing holds, feet, area), the budget check at the high end (below, between the ends, at the end, below the smallest plan) with "about X more" as one range; Claude's two sections slot-only; the warning, money warning, estimate line, structure note and private link; no drawing, picture, button or Confirm; "Open my plan" gives the same page. |
| AC5 | the diff below | One line of `tests/test_planner_link.py` changed. |
| AC6 | the full run below | 0 failures. |
| AC7 | the reading table below | Every new Swahili line beside its English line, and every TASK-018 English line with its Swahili state. komy's reading is to be recorded in the last column. |

## AC5: the one changed line of `tests/test_planner_link.py`

```diff
diff --git a/tests/test_planner_link.py b/tests/test_planner_link.py
index 260bdb3..64cc9a9 100644
--- a/tests/test_planner_link.py
+++ b/tests/test_planner_link.py
@@ -200 +200 @@ def test_open_my_plan_shows_the_plan_and_open_for_help_shows_what_the_farmer_see
-    assert wording.text("warning", lang) in opened and "<svg" in opened
+    assert wording.text("warning", lang) in opened and "<svg" not in opened
```

- What it checked before: that a drawing (`<svg`) was shown on the plan page reopened by "Open my plan" (the old plan page carried a drawing).
- What it checks now: the same reopened page still shows the warning, and now shows no drawing, because step 1 has no drawing (design flow 2 (i)).
- Its successor for the drawing: SLICE-010's drawing test under VER-034, which checks the drawing on step 2.
- Every other line of the file and every other kept test file is byte-identical to the base (the lead's diff proves it).

## AC6: the test files removed, changed or added

Removed with the retired behaviour (ADR-016 (5), ADR-018), each allowed by the packet:

| Removed | Property it held | Covering test |
| --- | --- | --- |
| `tests/test_planner_refusals.py` | The v014 refusal lines per answer (length, width, land size, budget band, layers) decided by the separate validator and the engine, with their ranges, order and the disagreement count. | FR-009's property (each failing answer named in one line, nothing echoed, no plan, no AI request, one count) is covered by `tests/test_planner_fr009.py` (AC2). The range, land-size and band-range lines and the disagreement count are retired and have no successor. |
| `tests/test_planner_refusal_wording.py` | The v014 refusal wording entries (16 per language), their slots and the "no range" fallbacks. | The new FR-009 entries have both languages (`test_every_wording_entry_has_both_languages` in `tests/test_planner_form.py`) and their lines are compared word for word in `tests/test_planner_fr009.py`. The slot and fallback cases are retired, no successor. |
| `tests/test_planner_drift_build.py` | The engine against the answer-limits copy (drift checks). | None: the copy and the drift checks are retired (ADR-016 (5)); deleting their code is TASK-023. |
| `tests/test_planner_limits_runtime.py` | The limits gate at start-up and daily, the turned-away count and its alerts. | None: retired (module stays until TASK-023). |
| `tests/test_planner_limits_migrations.py` | The two limits models' migrations. | None: retired (TASK-023 drops the models). `tests/test_planner_migration_check.py` still proves the migrations match the models. |
| `tests/planner_limits_helpers.py` | A helper only the four files above used. | n/a |

Changed to the new behaviour (allowed by the packet):

| File | What changed and why |
| --- | --- |
| `tests/planner_plan_fixtures.py` | Rewritten to the new answer shape (`fr002_example` kept and valid; keys `county` and `layers` kept; 37 or more fixture names kept for the NFR-006 shape test). |
| `tests/test_planner_form.py` | Rewritten for FR-001 v026 and FR-009 v026. Kept as equivalent cases: wording list marked unapproved and made up; both languages in every entry; the Q-057 warning text; the notice entries and order; the Anthropic sentence and the arrangement cases; no 31-day claim; fields exactly FR-001's; link to the other language; page weight; same token twice; two submits at once; switch off; the plan model's boundary; a submit with no token refused and counted. Removed with the retired behaviour: `test_ac1_form_fields_are_exactly_the_twelve` (now `test_ac1_form_fields_are_exactly_fr001s`), `test_ac3_inputs_that_do_not_fit_get_the_plain_message` and `test_ac3_every_refused_submit_counts_once` (the v014 range refusals; the FR-009 equivalents are in `tests/test_planner_fr009.py`), `test_ranges_table_is_made_up_unchecked_and_complete` (the form no longer reads the old ranges table; its loader, version and fingerprint cases stay in `tests/test_planner_rules.py`). |
| `tests/test_planner_plan.py` | Removed the old layers-only page tests: `test_ac1_plan_page_shows_only_rule_numbers`, `test_ac2_the_rule_answers_show`, `test_ac3_every_extra_answer_changes_the_plan_only_through_the_rules`, `test_ac3_changing_only_the_experience_answer_changes_no_number`, `test_ac4_every_plan_shows_the_county_note_and_no_siting_distance`, `test_ac5_an_unchecked_table_shows_its_label_a_checked_one_shows_none`. Their properties (every page number is a table number; the extra answers act only through the tables; experience changes no number; no siting distance; labels of unchecked tables) are covered for step 1 by `tests/test_planner_step1.py` (the rows and lines equal the count; `test_experience_changes_no_number_on_step_1`; `test_step_1_names_no_siting_distance_and_no_medicine`) and, for the engine, by `tests/test_planner_fit_engine.py`. The county note and the old-range flags are TASK-020's. Kept: the page weight test (now on step 1), the GET-on-submit rule, the migrations-match-columns test. Added: the migration deletes old-shape plans. |
| `tests/test_planner_check.py` | Only the old layout markers (`[house]`, `[feed_water]` become `[space]`, `[money]`), the old plan numbers (the numbers a text may carry are now step 1's slot numbers) and the warming-way test (the check's rule is unchanged and tested with the way named directly). Layout-parsing and number-reading cases are kept as they were. |
| `tests/planner_nfr006_set.json` | The 21 English and 23 Swahili good texts whose numbers were the old plan's (house size, feed, water, steps) now say the numbers of step 1 (land, birds asked and planned, budget). Bad texts, categories, forms and expected outcomes are unchanged. The rebuilt set is TASK-021's. |
| `tests/test_planner_client.py` | Only the allowed-field set: the fields of the new form for the types chosen, the request's rules equal step 1's slot numbers. The "Anthropic only, no key, retries off, no outbound connection" cases are unchanged (the stand-in's bad-text script uses the new markers). |
| `tests/test_planner_rules.py` | The old engine's tests now read the old form's fixtures from the new file `tests/planner_old_rule_fixtures.py` (the old helper, copied unchanged), because the helper was rewritten to the new answer shape. Every loader, version and fingerprint case is kept as it was. Changed with the wording and the slots: `test_every_wording_entry_formats_with_the_plan_slots` (the slot list gains step 1's slots), `test_the_standin_returns_slot_only_text` (the stand-in's two sections `[space]` and `[money]`, their slots, no digit), `test_fill_fills_every_text_the_page_uses` (step 1's slot numbers; a needed slot that is not supplied still raises a clear ValueError). `test_the_svg_carries_the_class_every_style_rule_targets` no longer reads drawing styles from `templates/planner/plan.html` (step 1 shows no drawing): it keeps the class check and asserts the page has no drawing and no drawing style; the drawing's styles and their test return with SLICE-010 (VER-034). |
| `tests/test_planner_counts.py`, `tests/test_planner_nfr006_set_shape.py`, `tests/test_planner_money_*.py`, `tests/test_planner_fit_*.py` | Not changed: they pass as they are. (TASK-018's `test_the_count_is_not_wired_to_any_page_or_setting` forbids the words `money_count` and `money_fit` in `views.py`; the wiring is therefore in `apps/planner/step1.py`, and the page's output key is `money_enough`.) |

Added: `tests/test_planner_fr009.py`, `tests/test_planner_step1.py`, `tests/test_planner_step1_evidence.py`, `tests/planner_step1_evidence.py`, `tests/planner_old_rule_fixtures.py`.

Kept and byte-identical, all passing: `tests/test_planner_link.py` (except the one line), `test_planner_logs.py`, `test_planner_cookieless.py` (its old-shape answer set is now an FR-009 answer), `test_planner_job.py`, `test_planner_rights.py`, `test_planner_concurrency.py`, `test_planner_threads.py`, `test_planner_switch.py`, `test_planner_db_error_log.py`, `test_planner_migration_check.py`, `test_planner_styles.py`, the three `tests/test_numreader_*.py` files, and every test outside the planner.

### The full run (AC6, implementer's own check; not independent test evidence)

Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q --create-db` at the pass 1 head (uncommitted working tree on `f06e557`).

Result: 1,460 passed, 4 skipped, 0 failed. The four skips are the opt-in skips of kept tests: the local gunicorn run in `tests/test_planner_logs.py` (`NAKURU_PLANNER_LOG_RUN`), the one in `tests/test_planner_threads.py` (`NAKURU_PLANNER_MIXED_RUN`) and the two long timed runs in `tests/test_planner_concurrency.py` (`NAKURU_PLANNER_TIMED_RUNS`); none comes from a test this task removed or changed. The count counts each parameter of a test once.

## AC7: komy's reading table

komy (or a Swahili speaker he trusts) reads every line below before this task merges. "Reads naturally" and "says the same" are for the Swahili beside its English line. A line marked wrong is fixed and read again. All English lines the task adds come from the requirements' wording where the requirements give it (the warning, the money warning, the coverage statement, the FR-009 heading and the length and layers lines) and are the implementer's draft otherwise. Every Swahili line here is a draft, not from a translator.

### wording.json

#### The form: headings, statements, field labels, choices, ranges

| # | Entry | English | Swahili | Read by komy: reads naturally? says the same? (to fill) |
| --- | --- | --- | --- | --- |
| 1 | `form_heading` (changed) | Plan your poultry farm | Panga shamba lako la kuku | |
| 2 | `choice_kept_layers` (changed) | Kept chickens as a business before | Nimewahi kufuga kuku kama biashara | |
| 3 | `coverage_statement` | This planner covers layers, broilers and improved kienyeji, on deep litter only. | Mpangaji huu ni wa tabaka, broileri na kienyeji walioboreshwa, kwa taka nzito pekee. | |
| 4 | `field_budget` | Your budget in Kenya shillings (KES) | Bajeti yako kwa shilingi za Kenya (KES) | |
| 5 | `field_types` | Bird types you want to keep | Aina za ndege unaotaka kufuga | |
| 6 | `type_layers` | Layers | Tabaka | |
| 7 | `type_broilers` | Broilers | Broileri | |
| 8 | `type_kienyeji` | Improved kienyeji | Kienyeji walioboreshwa | |
| 9 | `field_count_layers` | Number of layers | Idadi ya tabaka | |
| 10 | `field_count_broilers` | Number of broilers | Idadi ya broileri | |
| 11 | `field_count_kienyeji` | Number of improved kienyeji | Idadi ya kienyeji walioboreshwa | |
| 12 | `field_flock_start_layers` | How the layers start | Jinsi tabaka wanavyoanza | |
| 13 | `field_flock_start_kienyeji` | How the improved kienyeji start | Jinsi kienyeji walioboreshwa wanavyoanza | |
| 14 | `range_birds` | Allowed: a whole number from {low} to {high} | Inaruhusiwa: namba nzima kuanzia {low} hadi {high} | |
| 15 | `choose_one` | Choose one | Chagua moja | |

#### The notice and the two money statements

| # | Entry | English | Swahili | Read by komy: reads naturally? says the same? (to fill) |
| --- | --- | --- | --- | --- |
| 16 | `notice_kept` (changed) | What we keep: your answers (the length and width of your land and the budget you type, your county, the bird types and numbers, and your other choices) and the plans made from them. | Tunahifadhi nini: majibu yako (urefu na upana wa eneo lako na bajeti unayoandika, kaunti yako, aina na idadi ya ndege, na machaguo yako mengine) na mipango inayotokana nayo. | |
| 17 | `money_warning` | All prices, costs and profits are estimates from published sources last checked in {month}. They change. Check prices locally before you spend money. We do not promise any profit. | Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi {month}. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote. | |
| 18 | `estimate_line` | These numbers are estimates from published sources that a vet and a fundi have not yet checked. | Namba hizi ni makadirio kutoka vyanzo vilivyochapishwa ambavyo daktari wa mifugo na fundi bado hawajavikagua. | |

#### Month names for the money warning

| # | Entry | English | Swahili | Read by komy: reads naturally? says the same? (to fill) |
| --- | --- | --- | --- | --- |
| 19 | `month_1` | January | Januari | |
| 20 | `month_2` | February | Februari | |
| 21 | `month_3` | March | Machi | |
| 22 | `month_4` | April | Aprili | |
| 23 | `month_5` | May | Mei | |
| 24 | `month_6` | June | Juni | |
| 25 | `month_7` | July | Julai | |
| 26 | `month_8` | August | Agosti | |
| 27 | `month_9` | September | Septemba | |
| 28 | `month_10` | October | Oktoba | |
| 29 | `month_11` | November | Novemba | |
| 30 | `month_12` | December | Desemba | |

#### Step 1: headings, space check, budget check, row names, case names

| # | Entry | English | Swahili | Read by komy: reads naturally? says the same? (to fill) |
| --- | --- | --- | --- | --- |
| 31 | `step1_space_heading` | Space check | Ukaguzi wa nafasi | |
| 32 | `step1_budget_heading` | Budget check | Ukaguzi wa bajeti | |
| 33 | `step1_money_heading` | Rough money figures | Makadirio ya fedha | |
| 34 | `step1_payback_heading` | When your setup money comes back | Pesa yako ya kuanzisha inarudi lini | |
| 35 | `step1_restock_heading` | Buying new birds later | Kununua ndege wapya baadaye | |
| 36 | `step1_notes_heading` | Before you build | Kabla ya kujenga | |
| 37 | `space_fits` | Your land holds the houses and the other places for the {asked} birds you asked for. | Eneo lako linatosha mabanda na sehemu nyingine kwa ndege {asked} uliowaomba. | |
| 38 | `space_type_line` | {name}: {birds} of {asked} birds | {name}: ndege {birds} kati ya {asked} | |
| 39 | `space_more_longer` | To hold the {asked} birds you asked for, your land would need to be about {amount} {unit} longer (about {area} {area_unit} more). | Ili kutosha ndege {asked} uliowaomba, eneo lako lingehitaji kuwa na urefu zaidi wa takriban {amount} {unit} (takriban {area} {area_unit} zaidi). | |
| 40 | `space_more_wider` | To hold the {asked} birds you asked for, your land would need to be about {amount} {unit} wider (about {area} {area_unit} more). | Ili kutosha ndege {asked} uliowaomba, eneo lako lingehitaji kuwa na upana zaidi wa takriban {amount} {unit} (takriban {area} {area_unit} zaidi). | |
| 41 | `space_more_area` | To hold the {asked} birds you asked for, your land would need about {area} {area_unit} more. | Ili kutosha ndege {asked} uliowaomba, eneo lako lingehitaji takriban {area} {area_unit} zaidi. | |
| 42 | `budget_fits` | Your budget of KES {budget} covers the money needed, even at its high end. | Bajeti yako ya KES {budget} inatosha pesa zinazohitajika, hata kwa upande wa juu. | |
| 43 | `budget_short` | Your budget of KES {budget} does not cover the money needed at its high end. For the {asked} birds you asked for you would need {more}. | Bajeti yako ya KES {budget} haitoshi pesa zinazohitajika kwa upande wa juu. Kwa ndege {asked} uliowaomba ungehitaji {more}. | |
| 44 | `money_more_range` | about KES {low} to {high} more | takriban KES {low} hadi {high} zaidi | |
| 45 | `money_more_up_to` | up to about KES {high} more | hadi takriban KES {high} zaidi | |
| 46 | `case_bad` | Bad case | Hali mbaya | |
| 47 | `case_typical` | Typical case | Hali ya kawaida | |
| 48 | `case_good` | Good case | Hali nzuri | |
| 49 | `row_setup` | Setup cost (KES) | Gharama ya kuanzisha (KES) | |
| 50 | `row_running` | Running cost per month (KES) | Gharama ya uendeshaji kwa mwezi (KES) | |
| 51 | `row_profit_total` | Profit per month once the birds produce (KES) | Faida kwa mwezi ndege wakianza kuzalisha (KES) | |
| 52 | `row_profit_type` | Profit per month, {name} (KES) | Faida kwa mwezi, {name} (KES) | |
| 53 | `row_first_year` | First-year figure after the setup cost (KES) | Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES) | |
| 54 | `space_short` | Your land does not hold the houses and the other places for the {asked} birds you asked for. | Eneo lako halitoshi mabanda na sehemu nyingine kwa ndege {asked} uliowaomba. | |
| 55 | `plan_cut` | The figures below are for {birds} of the {asked} birds you asked for, the most that your land and your budget hold. | Takwimu zilizo hapa chini ni za ndege {birds} kati ya {asked} uliowaomba, wengi zaidi ambao eneo lako na bajeti yako vinatosha. | |
| 56 | `plan_all` | Your land or your budget does not hold even the smallest plan, so the figures below are for the {asked} birds you asked for. | Eneo lako au bajeti yako haitoshi hata mpango mdogo zaidi, hivyo takwimu zilizo hapa chini ni za ndege {asked} uliowaomba. | |

#### Step 1: the sentences Claude writes around the slots (the stand-in's fixed text)

| # | Entry | English | Swahili | Read by komy: reads naturally? says the same? (to fill) |
| --- | --- | --- | --- | --- |
| 57 | `standin_space` | This is a rough check of whether your land holds {birds} birds and the other places they need. | Huu ni ukaguzi wa awali wa kama eneo lako linatosha ndege {birds} na sehemu nyingine wanazohitaji. | |
| 58 | `standin_money` | This is a rough check of whether your budget of KES {budget} covers the building, the equipment and the running costs until the birds start to earn. | Huu ni ukaguzi wa awali wa kama bajeti yako ya KES {budget} inatosha jengo, vifaa na gharama za uendeshaji hadi kuku waanze kuingiza pesa. | |

### refusal_wording.json

#### FR-009: heading and one line per answer that is missing or cannot be read

| # | Entry | English | Swahili | Read by komy: reads naturally? says the same? (to fill) |
| --- | --- | --- | --- | --- |
| 59 | `fr009_heading` (changed) | Some answers are missing or cannot be read, so the planner makes no plan: | Baadhi ya majibu hayapo au hayasomeki, hivyo mpangaji hautoi mpango: | |
| 60 | `fr009_name_length` | Length | Urefu | |
| 61 | `fr009_name_width` | Width | Upana | |
| 62 | `fr009_name_budget` | Budget | Bajeti | |
| 63 | `fr009_name_budget_band` | Budget band | Kundi la bajeti | |
| 64 | `fr009_name_bird_types` | Bird types | Aina za ndege | |
| 65 | `fr009_name_layers` | Layers | Tabaka | |
| 66 | `fr009_name_broilers` | Broilers | Broileri | |
| 67 | `fr009_name_kienyeji` | Improved kienyeji | Kienyeji walioboreshwa | |
| 68 | `fr009_name_unit` | Unit | Kipimo | |
| 69 | `fr009_name_county` | County | Kaunti | |
| 70 | `fr009_name_water_source` | Water source | Chanzo cha maji | |
| 71 | `fr009_name_power` | Power | Umeme | |
| 72 | `fr009_name_flock_start_layers` | How the layers start | Jinsi tabaka wanavyoanza | |
| 73 | `fr009_name_flock_start_kienyeji` | How the improved kienyeji start | Jinsi kienyeji walioboreshwa wanavyoanza | |
| 74 | `fr009_name_warmth` | How warm the area is | Jinsi eneo likivyo joto | |
| 75 | `fr009_name_ground` | What the ground is like | Hali ya eneo | |
| 76 | `fr009_name_experience` | Experience with chickens | Uzoefu wa kufuga kuku | |
| 77 | `fr009_number` | {name}: type a number greater than 0. | {name}: andika namba kubwa kuliko 0. | |
| 78 | `fr009_types` | Bird types: choose at least one of layers, broilers and improved kienyeji. | Aina za ndege: chagua angalau moja kati ya tabaka, broileri na kienyeji walioboreshwa. | |
| 79 | `fr009_count` | {name}: type a whole number from {low} to {high}. | {name}: andika namba nzima kuanzia {low} hadi {high}. | |
| 80 | `fr009_choice` | {name}: choose one of the listed choices. | {name}: chagua moja ya machaguo yaliyoorodheshwa. | |
| 81 | `fr009_budget_band` (changed) | Budget band: this is not one of the choices on this form. Type your budget in KES instead. | Kundi la bajeti: hili si chaguo kwenye fomu hii. Andika bajeti yako kwa KES badala yake. | |

### The English lines TASK-018 listed as wording-release items (the owner's ruling of 2026-12-12: komy reads these before merge)

These are the money count's own sentences. They reach the page in English only (also on a Swahili page, marked `lang="en"`). No Swahili exists for them: **Swahili needed**. N and M are whole months, A and B whole KES, X a month.

| # | English line | Where on step 1 | Swahili | Read by komy (to fill) |
| --- | --- | --- | --- | --- |
| E1 | Your setup money comes back in about N to M months. | the payback line, no case dips | Swahili needed | |
| E2 | Your setup money comes back in about N months. | the same, one month for every case | Swahili needed | |
| E3 | Your setup money comes back in about N to M months, or not within 3 years in a bad case. | the same, the bad case does not pay back | Swahili needed | |
| E4 | Your setup money comes back in about N to M months, or not within 3 years in a typical or bad case. (the one form the requirements do not cover) | the same, only the good case pays back | Swahili needed | |
| E5 | On these figures your setup money does not come back within 3 years. | the same, no case pays back | Swahili needed | |
| E6 | On these figures your setup money is not back to stay within 3 years. | the same, no case is back to stay but one dips | Swahili needed | |
| E7 | No reliable published figure was found. | in place of any figure that has a value with no source, and of the payback line when the cases are out of order | Swahili needed | |
| E8 | per month from about month X, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about N months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away | the profit label of layers and kienyeji (X is the month the first sales fall in: layers 5, kienyeji 6; ready-to-lay birds 1) | Swahili needed | |
| E9 | per month from about week X, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away | the profit label of broilers (week 6) | Swahili needed | |
| E10 | Whole plan, per month from about month X, when the layers start laying (or: the kienyeji start laying; the broilers are first sold): the average over each type's cycle | the profit label of the whole plan in a mix | Swahili needed | |
| E11 | first year: income less running costs and less the setup cost | the first-year label | Swahili needed | |
| E12 | (before shared costs) | added to a type's label when a cost is held only for the whole farm | Swahili needed | |
| E13 | the money from selling your old hens is not taken off | the note on every restock line | Swahili needed | |
| E14 | this includes months after the 3 years shown above | the note on a restock line that reaches past month 36 | Swahili needed | |
| E15 | up to about KES N more / about KES A to B more | the budget check's "about X more" | Swahili drafted in the table above (`money_more_up_to`, `money_more_range`) | |

Lines the requirements word themselves (pinned word for word by TASK-018's tests and by this task's tests); English only on a Swahili page, **Swahili needed**:

| # | English line |
| --- | --- |
| R1 | Your setup money is back to stay in about N to M months. (and the forms ", or not within 3 years in a bad case.") |
| R2 | In a good case, it may come back around month R but drop below again while you raise new birds. (also "In a typical case", "In a bad case", and "It may come back around month R but drop below again while you raise new birds." naming no case) |
| R3 | You could lose money: in a bad case this farm costs more than it earns. |
| R4 | You could lose money: your setup money may not come back within 3 years. |
| R5 | You could lose money: on these figures your setup money does not come back within 3 years, even in a good case. |
| R6 | Below zero because your setup money has not yet come back in the first year. See when it comes back below. |
| R7 | Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below. |
| R8 | No published figure for how long improved kienyeji lay was found. These figures are borrowed from layers and may be wrong for your birds. |
| R9 | By about month X (counted from when your first birds arrive) you will need about KES A to B for new chicks and feed. |

## Sample step 1 pages (made-up fixtures)

The text of each page in page order, in English unless said. The last page is Kiswahili. The money tables of each fixture are written in the same file format as the committed made-up tables (`tests/planner_money_fixtures.py`); the dated figures and the money warning's month are as at the fixed test date 2027-01-11.

<!-- BEGIN GENERATED step1-samples -->
#### Fits: land and money hold all 300 layers (committed made-up tables)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 300 birds you asked for.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Land holds only part: 300 layers asked on a 20 m by 10 m piece of land

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need to be about 5 m longer (about 50 m² more).
  The figures below are for 240 of the 300 birds you asked for, the most that your land and your budget hold.
  - Layers: 240 of 300 birds

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 271,200
    Typical case: KES 262,200
    Good case: KES 253,200
  Running cost per month (KES)
    Bad case: KES 47,700
    Typical case: KES 47,700
    Good case: KES 47,600
  Profit per month once the birds produce (KES)
    Bad case: KES 15,300
    Typical case: KES 21,400
    Good case: KES 25,800
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 47,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 31,900
    Good case: KES 81,900
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 11 to 24 months. It may come back around month 12 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 210,100 to 234,900 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 210,100 to 234,900 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Nothing holds: 300 layers asked on a 12 m by 8 m piece of land

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land does not hold the houses and the other places for the 300 birds you asked for.
  To hold the 300 birds you asked for, your land would need to be about 13 m longer (about 104 m² more).
  Your land or your budget does not hold even the smallest plan, so the figures below are for the 300 birds you asked for.

Budget check
  Your budget of KES 2,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 322,400
    Typical case: KES 312,000
    Good case: KES 301,700
  Running cost per month (KES)
    Bad case: KES 59,700
    Typical case: KES 59,700
    Good case: KES 59,500
  Profit per month once the birds produce (KES)
    Bad case: KES 19,100
    Typical case: KES 26,800
    Good case: KES 32,300
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: KES 55,700
    Good case: KES 117,200
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Money cuts the birds: 200 layers, KES 15,000 (money fixture, linear)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 200 birds you asked for.
  The figures below are for 125 of the 200 birds you asked for, the most that your land and your budget hold.
  - Layers: 125 of 200 birds

Budget check
  Your budget of KES 15,000 does not cover the money needed at its high end. For the 200 birds you asked for you would need about KES 5,000 to 9,000 more.

Rough money figures
  Setup cost (KES)
    Bad case: KES 3,800
    Typical case: KES 3,100
    Good case: KES 2,500
  Running cost per month (KES)
    Bad case: KES 25,500
    Typical case: KES 24,700
    Good case: KES 23,800
  Profit per month once the birds produce (KES)
    Bad case: KES 7,400
    Typical case: KES 9,500
    Good case: KES 12,000
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: KES 172,500
    Typical case: KES 188,800
    Good case: KES 212,500
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 1 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 87,800 to 104,100 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 87,800 to 104,100 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Budget between the low and high ends: 200 layers, KES 22,000 (linear)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 200 birds you asked for.
  The figures below are for 183 of the 200 birds you asked for, the most that your land and your budget hold.
  - Layers: 183 of 200 birds

Budget check
  Your budget of KES 22,000 does not cover the money needed at its high end. For the 200 birds you asked for you would need up to about KES 2,000 more.

Rough money figures
  Setup cost (KES)
    Bad case: KES 5,500
    Typical case: KES 4,600
    Good case: KES 3,700
  Running cost per month (KES)
    Bad case: KES 37,300
    Typical case: KES 36,200
    Good case: KES 34,900
  Profit per month once the birds produce (KES)
    Bad case: KES 10,900
    Typical case: KES 13,900
    Good case: KES 17,600
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: KES 252,500
    Typical case: KES 276,300
    Good case: KES 311,100
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 1 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 128,600 to 152,400 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 128,600 to 152,400 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Budget at the high end: 200 layers, KES 24,000 (linear)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 200 birds you asked for.

Budget check
  Your budget of KES 24,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 6,000
    Typical case: KES 5,000
    Good case: KES 4,000
  Running cost per month (KES)
    Bad case: KES 40,700
    Typical case: KES 39,500
    Good case: KES 38,100
  Profit per month once the birds produce (KES)
    Bad case: KES 11,900
    Typical case: KES 15,200
    Good case: KES 19,300
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: KES 276,000
    Typical case: KES 302,000
    Good case: KES 340,000
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 1 months.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 140,500 to 166,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 140,500 to 166,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Dip fixture (i): layers from day-old chicks

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,350,000
    Good case: KES 1,250,000
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 1,131,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 814,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 25 to 32 months. In a good case, it may come back around month 18 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Ready-to-lay gap fixture (ii): layers bought ready to lay

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,700,000
    Typical case: KES 1,600,000
    Good case: KES 1,500,000
  Running cost per month (KES)
    Bad case: KES 206,600
    Typical case: KES 200,100
    Good case: KES 192,800
  Profit per month once the birds produce (KES)
    Bad case: KES 56,600
    Typical case: KES 73,500
    Good case: KES 94,100
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,100,000  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 830,000  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 500,000  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 23 to 27 months, or not within 3 years in a bad case. In a bad case, it may come back around month 30 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 12 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Two-dip variant (iv)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,160,000
    Good case: KES 1,100,000
  Running cost per month (KES)
    Bad case: KES 202,900
    Typical case: KES 200,100
    Good case: KES 192,900
  Profit per month once the birds produce (KES)
    Bad case: KES 59,100
    Typical case: KES 73,500
    Good case: KES 94,800
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,320,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 941,800  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 664,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 24 to 32 months. It may come back around month 17 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 742,700 to 882,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Broiler setup-dipped check (iii)

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 550,000
    Typical case: KES 550,000
    Good case: KES 550,000
  Running cost per month (KES)
    Bad case: KES 40,000
    Typical case: KES 40,000
    Good case: KES 40,000
  Profit per month once the birds produce (KES)
    Bad case: KES 43,300
    Typical case: KES 43,300
    Good case: KES 43,300
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 30,000  Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
    Typical case: -KES 30,000  Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
    Good case: -KES 30,000  Below zero because your setup money came back but dropped again while you raise new birds. See when it is back to stay below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 14 months. It may come back around month 11 but drop below again while you raise new birds.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Setup fixture: profit above zero, first year below zero

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 600,000
    Typical case: KES 500,000
    Good case: KES 400,000
  Running cost per month (KES)
    Bad case: KES 197,900
    Typical case: KES 195,100
    Good case: KES 191,800
  Profit per month once the birds produce (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 716,700  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Typical case: -KES 372,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 21,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 13 to 30 months. It may come back around month 16 but drop below again while you raise new birds.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### No-payback fixture

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,400,000
    Typical case: KES 1,000,000
    Good case: KES 900,000
  Running cost per month (KES)
    Bad case: KES 197,900
    Typical case: KES 195,100
    Good case: KES 191,800
  Profit per month once the birds produce (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,516,700  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 872,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 521,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 16 to 28 months, or not within 3 years in a bad case.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Late-payback fixture

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,100,000
    Typical case: KES 1,000,000
    Good case: KES 700,000
  Running cost per month (KES)
    Bad case: KES 197,900
    Typical case: KES 195,100
    Good case: KES 191,800
  Profit per month once the birds produce (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,216,700  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 872,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 321,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 15 to 28 months, or not within 3 years in a bad case. In a bad case, it may come back around month 34 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Loss fixture: broilers with a bad batch

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 400,000
    Typical case: KES 350,000
    Good case: KES 300,000
  Running cost per month (KES)
    Bad case: KES 174,900
    Typical case: KES 162,700
    Good case: KES 146,600
  Profit per month once the birds produce (KES)
    Bad case: -KES 4,900  You could lose money: in a bad case this farm costs more than it earns.
    Typical case: KES 58,900
    Good case: KES 106,600
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 459,000  You could lose money: in a bad case this farm costs more than it earns.
    Typical case: KES 357,200
    Good case: KES 978,800
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 4 to 9 months, or not within 3 years in a bad case. In a typical case, it may come back around month 7 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Mixed fixture: layers and broilers

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 2000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 1,500,000
    Typical case: KES 1,350,000
    Good case: KES 1,200,000
  Running cost per month (KES)
    Bad case: KES 372,800
    Typical case: KES 357,900
    Good case: KES 338,400
  Profit per month, Layers (KES)
    Bad case: KES 38,200
    Typical case: KES 62,700
    Good case: KES 87,200
    (per month from about month 5, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Profit per month, Broilers (KES)
    Bad case: -KES 4,900  You could lose money: in a bad case this farm costs more than it earns.
    Typical case: KES 58,900
    Good case: KES 106,600
    (per month from about week 6, the first sale: the average over a year of batches, empty weeks included; income less running costs; the setup cost is not taken away)
  Profit per month once the birds produce (KES)
    Bad case: KES 33,300
    Typical case: KES 121,600
    Good case: KES 193,800
    (Whole plan, per month from about month 5, when the layers start laying: the average over each type's cycle)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,675,700  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 515,300  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: KES 457,500
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money comes back in about 11 to 16 months, or not within 3 years in a bad case.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 721,300 to 856,500 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### Kienyeji fixture: improved kienyeji from day-old chicks

```
Your preliminary plan (draft)
This is a preliminary guide, not a construction or veterinary plan. Have it checked by a qualified fundi, engineer and vet before building. We are not responsible for how it is built or used.

Space check
  Your land holds the houses and the other places for the 1000 birds you asked for.

Budget check
  Your budget of KES 50,000,000 covers the money needed, even at its high end.

Rough money figures
  Setup cost (KES)
    Bad case: KES 400,000
    Typical case: KES 350,000
    Good case: KES 300,000
  Running cost per month (KES)
    Bad case: KES 158,300
    Typical case: KES 150,100
    Good case: KES 141,300
  Profit per month once the birds produce (KES)
    Bad case: KES 17,000
    Typical case: KES 32,900
    Good case: KES 48,400
    (per month from about month 6, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  First-year figure after the setup cost (KES)
    Bad case: -KES 1,092,600  You could lose money: your setup money may not come back within 3 years.
    Typical case: -KES 937,900  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Good case: -KES 783,200  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    (first year: income less running costs and less the setup cost)

When your setup money comes back
  Your setup money is back to stay in about 29 to 36 months, or not within 3 years in a bad case. It may come back around month 18 but drop below again while you raise new birds.
  You could lose money: your setup money may not come back within 3 years.

Buying new birds later
  By about month 17 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 34 (counted from when your first birds arrive) you will need about KES 899,400 to 970,100 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

No published figure for how long improved kienyeji lay was found. These figures are borrowed from layers and may be wrong for your birds.

Before you build
  All prices, costs and profits are estimates from published sources last checked in December 2026. They change. Check prices locally before you spend money. We do not promise any profit.
  These numbers are estimates from published sources that a vet and a fundi have not yet checked.
  The structure must be designed and checked by a qualified builder or engineer.
```

#### A Kiswahili page (the fits case); the count's own lines stay English

```
Mpango wako wa awali (rasimu)
Hii ni mwongozo wa awali, si mpango wa ujenzi wala wa daktari wa mifugo. Ipelekezwe kwa fundi mtaalamu, mhandisi na daktari wa mifugo kabla ya kujenga. Hatusimamii jinsi inavyojengwa au kutumika.

Ukaguzi wa nafasi
  Eneo lako linatosha mabanda na sehemu nyingine kwa ndege 300 uliowaomba.

Ukaguzi wa bajeti
  Bajeti yako ya KES 2,000,000 inatosha pesa zinazohitajika, hata kwa upande wa juu.

Makadirio ya fedha
  Gharama ya kuanzisha (KES)
    Hali mbaya: KES 322,400
    Hali ya kawaida: KES 312,000
    Hali nzuri: KES 301,700
  Gharama ya uendeshaji kwa mwezi (KES)
    Hali mbaya: KES 59,700
    Hali ya kawaida: KES 59,700
    Hali nzuri: KES 59,500
  Faida kwa mwezi ndege wakianza kuzalisha (KES)
    Hali mbaya: KES 19,100
    Hali ya kawaida: KES 26,800
    Hali nzuri: KES 32,300
    (per month from about month 1, when the hens start laying: the average over a whole flock cycle (laying, selling the old hens, about 5 months rearing a new flock with no eggs); income less running costs; the setup cost is not taken away)
  Takwimu ya mwaka wa kwanza baada ya gharama ya kuanzisha (KES)
    Hali mbaya: -KES 42,500  Below zero because your setup money has not yet come back in the first year. See when it comes back below.
    Hali ya kawaida: KES 55,700
    Hali nzuri: KES 117,200
    (first year: income less running costs and less the setup cost)

Pesa yako ya kuanzisha inarudi lini
  Your setup money is back to stay in about 10 to 24 months. It may come back around month 11 but drop below again while you raise new birds.

Kununua ndege wapya baadaye
  By about month 12 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off)
  By about month 29 (counted from when your first birds arrive) you will need about KES 262,600 to 293,600 for new chicks and feed. (the money from selling your old hens is not taken off) (this includes months after the 3 years shown above)

Kabla ya kujenga
  Bei zote, gharama zote na faida zote ni makadirio kutoka vyanzo vilivyochapishwa vilivyokaguliwa mwisho mwezi Desemba 2026. Hubadilika. Angalia bei hapa kwenye eneo lako kabla ya kutumia pesa. Hatuahidi faida yoyote.
  Namba hizi ni makadirio kutoka vyanzo vilivyochapishwa ambavyo daktari wa mifugo na fundi bado hawajavikagua.
  Muundo unatakiwa kubuniwa na kukaguliwa na fundi mtaalamu au mhandisi aliyefaa.
```
<!-- END GENERATED step1-samples -->
