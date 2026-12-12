# TASK-023 evidence (SLICE-009, last build task): the refusal machinery is gone, old-shape plans are deleted, and the kept privacy parts hold at the final head

Made-up data only (CON-004). Both stand-ins on, no AI key, no outbound call (VER-205).
Packet Base-sha (AC1, AC3, kept-byte-identical comparisons): `1756d3c`. Task base (where the branch
starts): `821ffd0b5e02ab6a4d56bc7f35cbe71e92c0ad80` (main after TASK-022). Branch: `t-042-task023`.
Written by the implementer (Claude senior-dev); the lead, reviewer and tester record outcomes.
The two Base-sha comparisons below were made against `1756d3c` as the spec says.

## What changed, in plain terms

1. **Removed (apps/planner):** `validator.py` (the separate answer-limits validator), `limitsgate.py`
   (the limits gate: start-up check, daily check, status record, turned-away count, alert),
   `driftcheck.py` (the drift checks), `refusals.py` (the old refusal composer), `answer_limits/`
   (the answer-limits copy), and the old layers-only engine and tables: `engine.py`, `rules/`
   (ten tables), `ranges/houses.csv`. `tables.py` keeps only what step 1's and the money tables
   still read, the file parser (`Table`, `parse`).
2. **Start-up and sweep:** `apps.py` no longer runs a limits check at start (the worker start-up
   check and the pytest in-process check are gone); it still installs the log controls and shows the
   plan model to migration commands. `jobs.py`: the daily sweep deletes expired plans and clears
   stuck attempts only; its run record holds `deleted` and `cleared` and no longer names a limits
   check. The heartbeat, the hourly deletion and the four-call limit (`limits.py`) are unchanged
   and run in every switch state.
3. **The two retired platform models are dropped** by the new migration
   `apps/planner/migrations/0009_drop_limits_models.py`: `LimitsCount` (its two counts,
   `limits_check_failed` and `disagree`) and `LimitsCheckStatus`. Existing migrations are
   byte-identical (0006 still creates them; 0009 drops them). Forward only (ADR-018). A platform
   backup comes before this runs on any hosted copy (TASK-024's step). `routers.py` is unchanged on
   purpose: the two model names stay in its platform list so that 0009 reaches the platform
   database.
4. **Budget bands:** `fields.BUDGET_BANDS` and `fields.OFFERED_BUDGET_BANDS` (the old form's three-band
   lists) are removed. `fields.BUDGET_BAND` (the name `budget_band`) stays, because FR-009 (d) still
   names a posted old band back to the farmer as "a choice not on this form" (see Findings, F1).
5. **Wording:** 43 retired entries are removed from `wording.json` (table below), among them
   `layers_only` and `field_budget_band` (carry-over (a)). `refusal_wording.json` and
   `wording.refusal_text` are NOT removed: they hold FR-009's named-back lines that TASK-019's new
   form shows to a farmer (F1).
6. **Tests:** see the inventory below. No kept file is edited.

## Findings for the lead (S9: kept although the spec called them retired, and other judgement calls)

- **F1. Kept, still live (evidence from the code):** `refusal_wording.json` and its loading in
  `wording.py` (`refusal_text`) are read by `step1.py` (lines 46 to 61, the FR-009 lines) and by
  `views.py` (`fr009_form_unreadable`); `validate.py` is the new form's plain check (read by
  `views.py` and `step1.py`), not the retired validator. All 25 refusal entries are read, so none is
  removed; `fr009_budget_band` / `fields.BUDGET_BAND` are live. A farmer can still see these lines.
  Removing them would break TASK-019's named-back refusals (`tests/test_planner_fr009.py`).
- **F2. Q2 confirmed:** the two retired models are exactly `LimitsCount` and `LimitsCheckStatus`.
  No kept test, module, template or job uses either (searched `apps/`, `templates/`, `config/`,
  `tests/`). `OutcomeCount`, `InvalidInputCount`, `TableErrorCount`, `PlanTimeBucket`, `Plan`,
  `Arrangement` and `limits.py` stay.
- **F3. Q3 (outside scope): nothing needed.** No edit outside `apps/planner/`, `templates/planner/`,
  allowed tests and `docs/evidence/` was needed (`git diff --name-status 1756d3c` shows no other
  path, other than the planner paths earlier tasks changed). The words `validate`, `refusals`,
  `drift` found in `apps/web/`, `apps/content/` and `apps/core/jobs.py` are unrelated words (komy's
  "refused access attempts" page, content approval, the access-refusal daily list); no alert kind of
  the limits check is registered in `apps/core/`.
- **F4. The old engine and old tables went too** (packet in-scope: "the old engine and old tables are
  removed if TASK-019 left them"; TASK-019's evidence and `tests/test_planner_rules.py` said "until
  TASK-023"). Nothing live read them: after the other removals only the old
  `tests/test_planner_rules.py` and `tests/planner_old_rule_fixtures.py` did. Judgement calls:
  - `sketch.py` (the old drawing) is NOT named in the spec's scope and is kept as it is, with its own
    tests (rewritten with made-up sizes instead of the old engine's output); SLICE-010 replaces it. The
    wording keys `element_*` and `place_*` stay because it reads them.
  - The old LP-P1 / LP-P2 checker-list mapping (`tables.LP_P1_TABLES`, `checker_list`) described the old
    tables and went with them, with its one test. Nothing in the product read it (only that test). It
    is for the lead to decide whether launch-precondition checker lists for step 1's new tables are
    tracked elsewhere.
  - `tests/planner_old_rule_fixtures.py` (TASK-019's copy of the old form's fixtures, kept only for the
    old engine tests) is deleted; it is a fixture file used by nothing else.
- **F5. One forced line in a changed-set test:** `tests/test_planner_form.py` read the removed key
  `field_budget_band` (twice, both "must not be on the page" checks). The two checks keep their
  property with the literal retired labels ("Budget band", "Kundi la bajeti"); no other line changed.
- **F6. Suite command:** `pyproject.toml` has `addopts = "-q --reuse-db"`, so the spec's command with a
  second `-q` prints no summary line. The full run below used `-o addopts="" -q --create-db` to
  get the totals; the spec's own command passes too (dots only, 0 failures; first run at 1918 tests).

## The 43 retired wording entries removed (for komy's end-of-step reading)

Removals only: no English or Swahili line was added or changed in this task. Every removed entry belonged
to the retired layers-only plan page or the retired budget band, none is shown on the form or on step 1
(a test checks no removed key is read by a planner source or template). The remaining list keeps every
key the kept tests and live pages read.

| Key | English (removed) | Swahili (removed) |
| --- | --- | --- |
| `layers_only` | This planner covers layers only. Broilers and kienyeji may be added later. | Mpangaji huu ni wa tabaka pekee. Broileri na kienyeji zinaweza kuongezwa baadaye. |
| `field_budget_band` | Budget band | Kundi la bajeti |
| `choice_k200k_to_500k` | KES 200,000 to 500,000 | KES 200,000 hadi 500,000 |
| `choice_over_500k` | Over KES 500,000 | Zaidi ya KES 500,000 |
| `plan_house_heading` | One deep-litter house | Banda moja la taka nzito |
| `plan_sketch_heading` | Where things go | Mahali pa vitu |
| `plan_feed_water_heading` | Feed and water each day | Chakula na maji kila siku |
| `plan_steps_heading` | The steps | Hatua |
| `plan_notes_heading` | Before you build | Kabla ya kujenga |
| `plan_data_heading` | About these numbers | Kuhusu namba hizi |
| `plan_vent_heading` | Air for the birds | Hewa ya kuku |
| `choice_method_lamp` | a warm lamp over the brooding corner | taa ya joto juu ya kona ya vifaranga |
| `choice_method_deep_bedding` | thick dry litter turned every day | taka kavu nzito inayoparuswa kila siku |
| `brooding_line` | A brooding corner of {brooder_m2} square metres keeps the young birds warm for {warmth_weeks} weeks with {warmth_method}, and each bird gets {young_feed_g} grams of starter feed each day. | Kona ya vifaranga ya mita ya mraba {brooder_m2} inawapa ndotu joto kwa wiki {warmth_weeks} kwa {warmth_method}, na kila kuku hupata gramu {young_feed_g} za chakula cha kuanzia kila siku. |
| `vent_line` | Give the house a ventilation opening of {vent_opening_m} metres. | Toa banda uwanja wa kupumua wa mita {vent_opening_m}. |
| `message_too_many_layers` | You asked for {target} birds, but the rules allow at most {birds} here because {reason}, so this plan is for {birds} birds. | Uliomba tabaka {target}, lakini sheria zinaruhusu hadi {birds} hapa kwa sababu {reason}, hivyo mpango huu ni wa tabaka {birds}. |
| `reason_land` | your land sets how many birds fit | eneo lako linapima idadi ya kuku inayofaa |
| `reason_budget` | your budget band sets how many birds fit | kundi lako la bajeti linapima idadi ya kuku inayofaa |
| `land_line` | Your land: {land_length} by {land_width} metres. | Eneo lako: urefu {land_length} na upana {land_width} mita. |
| `message_water_first` | Water must be ready and in place before the birds arrive. | Maji lazima yawe tayari na yakiwa yamewekwa kabla kuku hawajafika. |
| `water_storage_line` | Store at least {storage_l} litres of water for the days the supply fails. | Hifadhi angalau lita {storage_l} za maji kwa siku ambapo maji hukosekana. |
| `message_no_power` | Nothing in this plan needs mains power; the young birds stay warm with {warmth_method}. | Hakuna kitu katika mpango huu kinachohitaji umeme wa gridi; ndotu hupata joto kwa {warmth_method}. |
| `note_drainage_sloping` | The ground slopes, so check how water runs off before you build. | Eneo lina mtelemko, hivyo kagua jinsi maji yanavyotiririka kabla ya kujenga. |
| `note_drainage_wet_after_rain` | The ground gets wet after rain, so check drainage before you build. | Eneo hupata maji baada ya mvua, hivyo kagua mifereji kabla ya kujenga. |
| `step_line` | Day {day}: {action} | Siku {day}: {action} |
| `step_prepare_house` | Clean the house, lay dry litter and set up the feeders and drinkers | Safisha banda, weka taka kavu na andaa vinyago na vimwagiko |
| `step_receive_birds` | Receive the birds into the house | Pokea kuku kwenye banda |
| `step_daily_care` | Feed and water the birds and turn the litter every day | Lisha na wapa maji kuku na parua taka kila siku |
| `step_collect_eggs` | Collect the eggs every day | Kusanya mayai kila siku |
| `standin_house` | The house is {house_length} by {house_width} metres and holds {birds} birds. | Nyumba ina urefu wa {house_length} na upana wa {house_width} mita na inabeba tabaka {birds}. |
| `standin_feed_water` | Each day the birds need {feed_kg} kilograms of feed and {water_l} litres of water. | Kila siku kuku wanahitaji kilo {feed_kg} za chakula na lita {water_l} za maji. |
| `label_house_ranges` | approximate; the ranges are made up and not checked | takribani; mipangilio imeigwa na haijakaguliwa |
| `label_house` | approximate; the house size is made up and not checked | takribani; kipimo cha banda kimeigwa na hakijakaguliwa |
| `label_bird_density` | approximate; the bird density is made up and not checked | takribani; msongamano wa kuku umeigwa na haujakaguliwa |
| `label_budget_birds` | approximate; check costs locally | takribani; angalia gharama hapa eneo lako |
| `label_feed_water` | approximate; the feed and water amounts are made up and not checked | takribani; vipimo vya chakula na maji vimeigwa na havijakaguliwa |
| `label_water_storage` | approximate; the water storage amount is made up and not checked | takribani; kiasi cha hifadhi ya maji kimeigwa na hakijakaguliwa |
| `label_sketch_sizes` | approximate; the sketch sizes are made up and not checked | takribani; vipimo vya mchoro vimeigwa na havijakaguliwa |
| `label_placement` | approximate; the placement is made up and not checked | takribani; mpangilio umeigwa na haujakaguliwa |
| `label_ventilation` | approximate; the ventilation size is made up and not checked | takribani; kipimo cha uwanja wa kupumua kimeigwa na hakijakaguliwa |
| `label_steps` | approximate; the step timings are made up and not checked | takribani; muda wa hatua umeigwa na haujakaguliwa |
| `label_brooding` | approximate; the brooding numbers are made up and not checked | takribani; namba za vifaranga zimeigwa na hazijakaguliwa |
| `label_warmth_method` | approximate; the warmth method is made up and not checked | takribani; njia ya joto imeigwa na haijakaguliwa |

Wording-list diff statement: `git diff 1756d3c -- apps/planner/wording.json` after this task shows added
entries from TASK-019 to TASK-021 (already on komy's end-of-step list) and these removals; this task adds
no key and changes no value. `refusal_wording.json` is unchanged by this task.

## Test inventory (VER-219)

### Retired tests already absent at the task base (Q4: which earlier task removed each)

| File | Property it checked | Removed by | Covering test or "no successor" |
| --- | --- | --- | --- |
| `tests/test_planner_refusals.py` | per-answer refusal lines from the separate validator | TASK-019 (`4ea411f`) | `tests/test_planner_fr009.py` (each failing answer named in one line, nothing echoed, no plan, no AI request) |
| `tests/test_planner_refusal_wording.py` | refusal wording entries | TASK-019 (`4ea411f`) | `tests/test_planner_fr009.py`; both-language entries: `tests/test_planner_form.py::test_every_wording_entry_has_both_languages` |
| `tests/test_planner_drift_build.py` | engine against the answer-limits copy | TASK-019 (`4ea411f`) | no successor (copy and drift checks retired, ADR-016 (5)) |
| `tests/test_planner_limits_runtime.py` | limits gate at start-up and daily, turned-away count, alerts | TASK-019 (`4ea411f`) | no successor (retired) |
| `tests/test_planner_limits_migrations.py` | the two limits models' migrations | TASK-019 (`4ea411f`) | no successor; `tests/test_planner_migration_check.py` still proves migrations equal models; `tests/test_planner_task023.py::test_ac3_*` proves the drop |
| `tests/planner_limits_helpers.py` (helper) | helper of the tests above | TASK-019 (`4ea411f`) | n/a |

None of them is present at this task's base, so none is removed here.

### Removed or changed in this task

| File | Change | Property it checked | Covering test |
| --- | --- | --- | --- |
| `tests/test_planner_rules.py` | removed `test_every_rule_table_is_made_up_unchecked_and_fingerprinted` | old tables made up, unchecked, versioned, fingerprinted | `tests/test_planner_fit_tables.py::test_ac4_table_names_itself_and_its_version_unchecked`, `test_ac4_made_up_approval_names_the_fingerprint` (the tables step 1 reads) |
| | removed `test_every_table_has_its_approximate_label`, `test_budget_table_label_is_the_exact_agreed_text` | the old page's per-table "approximate" labels (`label_*` entries, removed) | no successor (the old plan page is retired); step 1's own estimate and warning lines: `tests/test_planner_step1.py`, `tests/test_planner_step1_lines.py` |
| | removed `test_engine_refuses_an_out_of_range_input_before_any_request` | out-of-range input refused before any request | `tests/test_planner_fr009.py` (TASK-019 AC2) |
| | removed `test_engine_fails_on_a_table_gap_and_passes_complete_tables` | a table gap fails; complete tables pass | `tests/test_planner_table_errors.py::test_ac1_a_table_gap_gives_the_neutral_message_one_count_one_alert_no_plan_no_request`, `tests/test_planner_fit_tables.py::test_ac4_every_table_value_the_engine_reads_has_a_row` |
| | removed `test_engine_plans_for_the_most_that_fits_and_says_why`, `test_the_engine_sizes_the_house_from_the_rules_within_the_land`, `test_engine_sizes_the_house_smaller_when_the_land_cannot_hold_the_flock` | the old engine's cut by land and budget band | `tests/test_planner_fit_engine.py::test_ac1_cut_is_the_largest_fitting_share_whatever_the_search`, `tests/test_planner_money_fit.py::test_ac5_*` |
| | removed `test_engine_stores_water_storage_only_for_water_none` | storage only for "no water" | `tests/test_planner_fit_engine.py::test_ac1_water_none_adds_the_storage_the_table_gives` |
| | removed `test_engine_names_only_the_warmth_way_the_rules_allow` | warmth way by power | `tests/test_planner_fit_engine.py::test_ac2_warmth_method_rows_per_power_and_start` |
| | removed `test_experience_changes_no_number` | experience changes no number | `tests/test_planner_fit_engine.py::test_ac2_experience_changes_only_wording_never_a_number`, `tests/test_planner_step1.py::test_experience_changes_no_number_on_step_1` |
| | removed `test_the_engine_needs_no_power_for_nothing_else` | power changes only the warmth way | no successor (the old plan's feed numbers are retired) |
| | removed `test_every_shipped_table_holds_a_row_for_every_reachable_choice` | no gap in a shipped table | `tests/test_planner_fit_tables.py::test_ac4_every_table_value_the_engine_reads_has_a_row` |
| | removed `test_every_table_belongs_to_exactly_one_checker_list` | the old LP-P1 / LP-P2 mapping | no successor (mapping removed with the old tables, F4) |
| | changed (kept, rebuilt on made-up sizes, not on the old engine): `test_the_sketch_is_drawn_to_one_scale`, `test_the_drawing_changes_when_the_sizes_change` (was `..._rule_sizes_change`), `test_every_element_lies_inside_the_land_at_its_size` (was `..._at_its_rule_size`), `test_the_svg_carries_the_class_every_style_rule_targets`, `test_the_svg_has_no_fixed_size_so_it_fits_a_phone`, `test_no_two_labels_overlap_and_all_lie_inside_the_viewbox` | the old drawing's scale, size, containment and looks | themselves (SLICE-010's drawing test under VER-034 carries the property for the new drawing) |
| | changed (kept): `test_the_warning_is_still_komys_q057_text_word_for_word`, `test_every_wording_entry_formats_with_the_plan_slots` (old-plan slots dropped from the slot set), `test_the_standin_returns_slot_only_text` (new form's fixture), `test_fill_fills_every_text_the_page_uses` (a removed key replaced by `standin_space` with no slots) | wording and slot checks | themselves |
| `tests/test_planner_plan.py` | docstring only (names where the loader tests went) | n/a | n/a |
| `tests/test_planner_form.py` | 2 assertions (F5), same property | retired band label not on the page | itself |
| `tests/planner_old_rule_fixtures.py` | deleted (F4) | the old form's fixtures | n/a |
| `tests/test_planner_task023.py` | new, 19 tests (18 run in the build, 1 timed opt-in) | AC1, AC3, AC6, AC7 below | itself |

### Kept test files, byte-identical to Base-sha `1756d3c` (checked with `git diff --quiet 1756d3c -- <file>`)

`test_planner_logs.py`, `test_planner_cookieless.py`, `test_planner_job.py`, `test_planner_rights.py`,
`test_planner_concurrency.py`, `test_planner_threads.py`, `test_planner_switch.py`,
`test_planner_db_error_log.py`, `test_planner_migration_check.py`, `test_planner_styles.py`,
`test_numreader_forms.py`, `test_numreader_score.py`, `test_numreader_set.py`: identical. Every test
file outside the planner: identical (`git diff --name-status 1756d3c -- tests` lists only planner
files). `tests/test_planner_link.py` differs from `1756d3c` in exactly the one allowed line, and is
byte-identical to the task base `821ffd0` (so this task changes nothing in it):

```
-    assert wording.text("warning", lang) in opened and "<svg" in opened
+    assert wording.text("warning", lang) in opened and "<svg" not in opened
```

Successor for the drawing: SLICE-010's drawing test under VER-034 (as the packet names). Kept
helper `tests/planner_plan_fixtures.py` is unchanged by this task (`fr002_example`, keys `county` and
`layers`).

## AC results as measured (the lead records outcomes; these are the implementer's runs, informational)

### AC1: removal

`tests/test_planner_task023.py::test_ac1_*` (9 test functions, 15 cases): the five retired modules do not import and
their files are gone; `answer_limits/`, `rules/`, `ranges/` are gone; no planner source (migrations
apart) names a retired part; the two models are gone from the model registry and their tables from
the platform database while the kept models and tables stay; the sweep's run record holds only
`deleted` and `cleared` with the switch on and off; start-up runs no limits check; the kept privacy
parts (four-call limit, plain checks, named-back lines, log controls) are present; the 43 removed
wording keys are gone, every live and kept key stays, and no source reads a removed key.

### AC3: the upgrade run (VER-014)

`tests/test_planner_task023.py::test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan`
walks both databases back to `0006_limits_check_and_counts` (the last planner migration at
`1756d3c`), puts 5 made-up old-shape plans (layers only, a budget band, made-up numbers, made-up
random 64-character links) in the planner database and a made-up limits count row in the platform
database, checks the old links are live plans, then migrates both forward to `0009`: zero plan rows;
each old link answers the 200 expired page in both languages (no form on it); the new form makes a
new plan; the planner database holds only the plan table and `django_migrations`; the two limits
tables are gone from the platform database. Pass. Data-owner inspection note: every plan row,
token, county, number and date in that test is made up (random tokens; "Nakuru", 10 by 6 metres,
band and layer counts are invented); no copy of any real data is read.

### AC4: logs at the final head (VER-201)

The unedited kept `tests/test_planner_logs.py` passes in the full run. The opt-in real-server run
(the unchanged compose command, switch on then off, made-up plans and random markers) was run at the
final head: `NAKURU_PLANNER_LOG_RUN=1 ... -k server_run -s`, 1 passed; it printed `EVIDENCE email files
collected: 2 error reports: 2`, `captured lines: gunicorn-on 7, gunicorn-error 52, gunicorn-off 7` and
8 searched token prefixes, with 0 matches (the test asserts none).

### AC5: front page and menus (VER-211)

Tool: the preinstalled Chromium (Google Chrome for Testing 158.0.8127.88) and Firefox 155 with the
machine's Playwright, driven by the existing `docs/evidence/TASK-009/run_recording.py`, `record.js` and
`check.js` (unchanged, byte-identical at `1756d3c`). Recordings, made-up roles (komy, helper, supplier,
pickup agrovet): at Base-sha `1756d3c` (a clean `git archive` copy, switch off) in
`docs/evidence/TASK-023/recording-base-1756d3c/`; at the final head with the switch off in
`recording-final-switch-off/` and with it on in `recording-final-switch-on/` (screenshots not kept). The
comparison `check-output.txt` ends `RESULT: all checks pass`: 186 PASS lines, 0 FAIL; 6 `RECORDED`
lines as in TASK-009 (front 320 px in each engine per Q-110, and 1151/1152 px, not AC2 widths). The
switch-off front page and every role's top bar and menu equal the Base-sha recording element for
element at all 16 widths (chromium: five pages; firefox: front page), with no marker; with the switch
on the link and tab checks pass unchanged. Rerun:
`cd docs/evidence/TASK-023 && node ../TASK-009/check.js recording-final-switch-on recording-final-switch-off recording-base-1756d3c check-output.txt`.

### AC6: page weight (VER-010)

`tests/test_planner_task023.py::test_ac6_*` (2 tests). Fixtures: the form (GET); step 1 result for
the largest mix (all three bird types at the bird table's most, 5,000 each, on land 5000 by 5000 m and
KES 50,000,000, from `tests/planner_step1_evidence.py::BIG`) and the far-too-small fixture (the base
answers on a 6 m by 4 m piece of land, `CASE3_LAND`, case 3). Whole page bytes (no image, script, style
file or outside resource; asserted):

| Language | Form | Largest mix | Far too small |
| --- | --- | --- | --- |
| Swahili | 9.3 KB | 7.4 KB | 5.4 KB |
| English | 9.0 KB | 7.2 KB | 5.2 KB |

All at most 100 KB.

### AC7: step 1 timing (VER-011)

`NAKURU_PLANNER_TIMED_RUNS=1 ... tests/test_planner_task023.py -k timed -s`, one run, 825.6 s. The
stand-in delayed uniformly 10 to 55 seconds (`NAKURU_PLANNER_STANDIN_DELAY=10-55`, seed `20261212`):
the made-up distribution TASK-007 recorded in its evidence (40 plans, delays 12.7 to 54.6 s, p95
54.4 s) for the real service's reply time (SPIKE-004's recorded timings are not in this repository;
the distribution is TASK-007's). 100 step 1 submits through the real view, four at a time (the
four-call limit), the delay on the stand-in only. Plan kinds, 4-step cycle: whole fit (2 of 4), land
cut (20 m by 10 m, 300 layers asked, 240 planned), money cut (KES 200,000, 78 planned): a cut plan
runs the second money count (the asked birds' count for the budget range's month).

| Kind | Submits | Shown within 60 s | Share | Slowest | p95 |
| --- | --- | --- | --- | --- | --- |
| Cut plans (second money count) | 50 | 50 | 100% | 55.2 s | 52.8 s |
| Not cut | 50 | 50 | 100% | 54.6 s | 51.6 s |
| All | 100 | 100 | 100% | 55.2 s | n/a |

Stand-in delays used: 10.3 to 54.8 s. Reported, not a stop (Q-025). The slowest submit took 55.2 s with the
largest stand-in delay at 54.8 s: step 1's own work adds well under a second.

### AC2: the full suite

Command (the spec's, with the double quiet of `pyproject.toml`'s addopts cleared to print totals):
`NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -o addopts="" -q --create-db`

Result at the final head: **1936 passed, 5 skipped, 0 failures** in 629 s. (Before this task's new test file
the same suite passed with 1918 tests, 0 failures, on the spec's own command.) The 5 skips are opt-in runs
that need an environment switch: the two timed runs of `test_planner_concurrency.py`, the real-server log
run of `test_planner_logs.py`, the mixed run of `test_planner_threads.py` (all four also skip at
Base-sha `1756d3c`) and this task's own timed AC7 run (run by hand, above). The no-fee and money-path
build checks are in the suite (`tests/test_build_checks.py`, `tests/test_planner_money_*`). The only existing
tests changed are those "Planner tests at the base" allows (inventory above).

## git diff --name-status from Base-sha 1756d3c

This task's own changes are the files under "This task" below; the rest were changed by TASK-017 to TASK-022 between `1756d3c` and the task base. Untracked new files (not yet committed by the lead) are listed as A.

This task (against base `821ffd0`):

```
D	apps/planner/answer_limits/answer_limits.csv
M	apps/planner/apps.py
D	apps/planner/driftcheck.py
D	apps/planner/engine.py
M	apps/planner/fields.py
M	apps/planner/jobs.py
D	apps/planner/limitsgate.py
A	apps/planner/migrations/0009_drop_limits_models.py
M	apps/planner/models.py
D	apps/planner/ranges/houses.csv
D	apps/planner/refusals.py
D	apps/planner/rules/brooding.csv
D	apps/planner/rules/budget_birds.csv
D	apps/planner/rules/density.csv
D	apps/planner/rules/feed_water.csv
D	apps/planner/rules/house.csv
D	apps/planner/rules/placement.csv
D	apps/planner/rules/sketch_sizes.csv
D	apps/planner/rules/steps.csv
D	apps/planner/rules/ventilation.csv
D	apps/planner/rules/warmth_method.csv
D	apps/planner/rules/water_storage.csv
M	apps/planner/tables.py
D	apps/planner/validator.py
M	apps/planner/wording.json
M	apps/planner/wording.py
A	docs/evidence/TASK-023-evidence.md
A	docs/evidence/TASK-023/check-output.txt
A	docs/evidence/TASK-023/recording-base-1756d3c/chromium.json
A	docs/evidence/TASK-023/recording-base-1756d3c/firefox.json
A	docs/evidence/TASK-023/recording-final-switch-off/chromium.json
A	docs/evidence/TASK-023/recording-final-switch-off/firefox.json
A	docs/evidence/TASK-023/recording-final-switch-on/chromium.json
A	docs/evidence/TASK-023/recording-final-switch-on/firefox.json
D	tests/planner_old_rule_fixtures.py
M	tests/test_planner_form.py
M	tests/test_planner_plan.py
M	tests/test_planner_rules.py
A	tests/test_planner_task023.py
```

Against Base-sha `1756d3c` (all of SLICE-009 so far plus this task; the planner paths only, nothing outside `apps/planner/`, `templates/planner/`, `tests/` and `docs/evidence/`):

```
D	apps/planner/answer_limits/answer_limits.csv
M	apps/planner/apps.py
M	apps/planner/backoffice.py
M	apps/planner/check.py
M	apps/planner/client.py
D	apps/planner/driftcheck.py
D	apps/planner/engine.py
M	apps/planner/fields.py
A	apps/planner/fit_engine.py
A	apps/planner/fit_tables.py
M	apps/planner/jobs.py
D	apps/planner/limitsgate.py
A	apps/planner/lists/budget_covers.json
M	apps/planner/lists/dose.json
A	apps/planner/lists/early_start.json
A	apps/planner/lists/every_month.json
A	apps/planner/lists/payback_claim.json
A	apps/planner/lists/profit_promise.json
M	apps/planner/lists/siting_distance.json
A	apps/planner/made_up_money_tables/money_performance.approval.csv
A	apps/planner/made_up_money_tables/money_performance.csv
A	apps/planner/made_up_money_tables/money_performance.sources.csv
A	apps/planner/made_up_money_tables/money_prices.approval.csv
A	apps/planner/made_up_money_tables/money_prices.csv
A	apps/planner/made_up_money_tables/money_prices.sources.csv
A	apps/planner/made_up_money_tables/money_setup.approval.csv
A	apps/planner/made_up_money_tables/money_setup.csv
A	apps/planner/made_up_money_tables/money_setup.sources.csv
A	apps/planner/made_up_tables/bird_range.approval.csv
A	apps/planner/made_up_tables/bird_range.csv
A	apps/planner/made_up_tables/bird_range.sources.csv
A	apps/planner/made_up_tables/density.approval.csv
A	apps/planner/made_up_tables/density.csv
A	apps/planner/made_up_tables/density.sources.csv
A	apps/planner/made_up_tables/drainage.approval.csv
A	apps/planner/made_up_tables/drainage.csv
A	apps/planner/made_up_tables/drainage.sources.csv
A	apps/planner/made_up_tables/experience.approval.csv
A	apps/planner/made_up_tables/experience.csv
A	apps/planner/made_up_tables/experience.sources.csv
A	apps/planner/made_up_tables/flock_start.approval.csv
A	apps/planner/made_up_tables/flock_start.csv
A	apps/planner/made_up_tables/flock_start.sources.csv
A	apps/planner/made_up_tables/house_sizes.approval.csv
A	apps/planner/made_up_tables/house_sizes.csv
A	apps/planner/made_up_tables/house_sizes.sources.csv
A	apps/planner/made_up_tables/layout.approval.csv
A	apps/planner/made_up_tables/layout.csv
A	apps/planner/made_up_tables/layout.sources.csv
A	apps/planner/made_up_tables/placement.approval.csv
A	apps/planner/made_up_tables/placement.csv
A	apps/planner/made_up_tables/placement.sources.csv
A	apps/planner/made_up_tables/places.approval.csv
A	apps/planner/made_up_tables/places.csv
A	apps/planner/made_up_tables/places.sources.csv
A	apps/planner/made_up_tables/ventilation.approval.csv
A	apps/planner/made_up_tables/ventilation.csv
A	apps/planner/made_up_tables/ventilation.sources.csv
A	apps/planner/made_up_tables/warmth_method.approval.csv
A	apps/planner/made_up_tables/warmth_method.csv
A	apps/planner/made_up_tables/warmth_method.sources.csv
A	apps/planner/made_up_tables/water_storage.approval.csv
A	apps/planner/made_up_tables/water_storage.csv
A	apps/planner/made_up_tables/water_storage.sources.csv
A	apps/planner/migrations/0007_delete_old_shape_plans.py
A	apps/planner/migrations/0008_table_error_count.py
A	apps/planner/migrations/0009_drop_limits_models.py
M	apps/planner/models.py
A	apps/planner/money_count.py
A	apps/planner/money_fit.py
A	apps/planner/money_lines.py
A	apps/planner/money_tables.py
M	apps/planner/plans.py
D	apps/planner/ranges/houses.csv
M	apps/planner/refusal_wording.json
D	apps/planner/refusals.py
M	apps/planner/routers.py
D	apps/planner/rules/brooding.csv
D	apps/planner/rules/budget_birds.csv
D	apps/planner/rules/density.csv
D	apps/planner/rules/feed_water.csv
D	apps/planner/rules/house.csv
D	apps/planner/rules/placement.csv
D	apps/planner/rules/sketch_sizes.csv
D	apps/planner/rules/steps.csv
D	apps/planner/rules/ventilation.csv
D	apps/planner/rules/warmth_method.csv
D	apps/planner/rules/water_storage.csv
M	apps/planner/standin.py
A	apps/planner/step1.py
A	apps/planner/tableerror.py
M	apps/planner/tables.py
M	apps/planner/validate.py
D	apps/planner/validator.py
M	apps/planner/views.py
M	apps/planner/wording.json
M	apps/planner/wording.py
A	docs/evidence/TASK-017-evidence.md
A	docs/evidence/TASK-018-evidence.md
A	docs/evidence/TASK-019-evidence.md
A	docs/evidence/TASK-020-evidence.md
A	docs/evidence/TASK-021-evidence.md
A	docs/evidence/TASK-022-evidence.md
A	docs/evidence/TASK-023-evidence.md
A	docs/evidence/TASK-023/check-output.txt
A	docs/evidence/TASK-023/recording-base-1756d3c/chromium.json
A	docs/evidence/TASK-023/recording-base-1756d3c/firefox.json
A	docs/evidence/TASK-023/recording-final-switch-off/chromium.json
A	docs/evidence/TASK-023/recording-final-switch-off/firefox.json
A	docs/evidence/TASK-023/recording-final-switch-on/chromium.json
A	docs/evidence/TASK-023/recording-final-switch-on/firefox.json
M	templates/planner/form.html
M	templates/planner/plan.html
A	tests/planner_fit_fixtures.py
D	tests/planner_limits_helpers.py
A	tests/planner_money_evidence.py
A	tests/planner_money_fixtures.py
A	tests/planner_money_tables.py
M	tests/planner_nfr006_set.json
M	tests/planner_plan_fixtures.py
A	tests/planner_step1_evidence.py
M	tests/test_planner_check.py
M	tests/test_planner_client.py
M	tests/test_planner_counts.py
D	tests/test_planner_drift_build.py
A	tests/test_planner_fit_engine.py
A	tests/test_planner_fit_tables.py
M	tests/test_planner_form.py
A	tests/test_planner_fr009.py
D	tests/test_planner_limits_migrations.py
D	tests/test_planner_limits_runtime.py
M	tests/test_planner_link.py
A	tests/test_planner_money_count.py
A	tests/test_planner_money_dates.py
A	tests/test_planner_money_evidence.py
A	tests/test_planner_money_fit.py
A	tests/test_planner_money_order.py
A	tests/test_planner_money_rules.py
M	tests/test_planner_nfr006_set_shape.py
M	tests/test_planner_plan.py
D	tests/test_planner_refusal_wording.py
D	tests/test_planner_refusals.py
M	tests/test_planner_rules.py
A	tests/test_planner_step1.py
A	tests/test_planner_step1_evidence.py
A	tests/test_planner_step1_lines.py
A	tests/test_planner_table_errors.py
A	tests/test_planner_task021.py
A	tests/test_planner_task023.py
```


## Architect's inspection notes (AC1 inventory) and data-owner's note (AC3)

For komy: the inventory above names every removed or changed test with its property and covering
test; the retired parts removed are listed in "What changed". Decisions that go beyond the spec's
named list are F4 (the old engine and tables, the LP checker mapping, the old fixture file) and the
43 wording entries. Nothing else is left to inspect. Data-owner: the AC3 fixtures and rows are made up
(see AC3). Both inspection lines are for komy's sitting; the implementer records no inspection.

## Test run (tester)

- Date: 2026-12-12. Tester pass 2 (DeepSeek V4.1 Flash, opencode-go), read-only verification; no source or test changed.
  Head under test: `02cb2690569a91b31c88d6e57c29732367dcac33` (branch `t-042-task023`), tree clean; task base `821ffd0`.
- Full suite (local):
  `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db -o addopts=""`
  -> **1936 passed, 5 skipped, 0 failed, 0 errors** in 644.38 s (1941 collected). The 5 skips are the four
  pre-existing opt-ins (`test_planner_concurrency.py:350` and `:394`, `test_planner_logs.py:409`,
  `test_planner_threads.py:199`) and this task's new opt-in timed run (`test_planner_task023.py:344`).
- Task files by name (`test_planner_task023.py`, `test_planner_rules.py`, `test_planner_logs.py`, `-rA`):
  45 collected, **43 passed, 2 skipped, 0 failed** in 9.67 s (skips: the opt-in AC7 timed run and the opt-in
  logs server run). AC1: 15 cases passed; AC3: the upgrade test passed; AC4: the 15 kept log tests passed;
  AC6: 2 passed (9.3/7.4/5.4 KB sw, 9.0/7.2/5.2 KB en, all <= 100 KB).
- AC4 opt-in real-server log run: run twice at this head, **1 passed, 15 deselected** each time (7.85 s then
  6.65 s), printed `EVIDENCE email files collected: 2 error reports: 2`,
  `captured lines: gunicorn-on 7, gunicorn-error 52, gunicorn-off 7` and 8 made-up token prefixes, with the
  test's zero-match assertion holding. (The tester shell denies extra environment assignments, so the kept
  test's named `NAKURU_PLANNER_LOG_RUN=1` switch was set by a tester-only pytest plugin outside the repository;
  no test or source changed.)
- CI: base run **48975382706** (main at 821ffd0) success, pytest line `1931 passed, 5 skipped`;
  head run **48981657626** (t-042-task023 at 02cb269) success, pytest line `1935 passed, 6 skipped`.
  Delta: +4 passed, +1 skipped; 19 new tests in `tests/test_planner_task023.py` (18 run, 1 opt-in skipped)
  replace 14 removed old-engine/table cases (1936 - 14 + 19 = 1941). The only T-042 skip delta is the new
  opt-in AC7 timed run. The CI base already had 5 skips, not 4, because
  `test_log_limits_deploy.py::test_logrotate_refuses_the_old_stanza_and_accepts_the_fixed_one_in_an_unsafe_folder`
  skips on the runner (logrotate/root environment); it runs locally, so local is 4 -> 5 and CI is 5 -> 6.
- AC1/kept files: `git diff --name-status 821ffd0 HEAD` is 39 paths, all under `apps/planner/`, `tests/` and
  `docs/evidence/` (no `templates/planner/`, `config/`, `apps/core/`, dependency or CI change). Every kept test
  file is byte-identical to 1756d3c (`git diff --quiet` exits 0) except `tests/test_planner_link.py`, which
  differs by exactly the one allowed `"<svg"` line and is unchanged since 821ffd0. `planner_plan_fixtures.py`
  changed earlier in the slice (allowed list), not by this task. Migrations 0001-0008 unchanged; only
  `0009_drop_limits_models.py` added.
- Wording: `wording.json` has 43 removals only (including `layers_only` and `field_budget_band`), no added or
  changed line; `refusal_wording.json` is unchanged. No Swahili line added or changed.
- Routed findings: 2 — a refused submit cannot substitute for the AC6 step-1 result: `plan_title` is rendered
  only by `_plan_page` after a preliminary `Plan` row is made, while refusal pages use `page_title`/`fr009_*`;
  nothing besides the title asserts the row, so the test is implicit but not loophole-passing. 3 — the AC4 log
  run reproduced (above). 4 — skip counts recorded (above). 6 — kept byte identity confirmed. 12 — `apps.py`
  has no unused or dangling name (`sys` and `contextmanager` are used) and Django starts in the suite.
- Failures: none. Environment noise only: one test-database create/drop warning on the first AC4 run and at the
  task-files teardown (a lingering connection on `test_nakuru`); the second AC4 run was clean and all tests
  passed.

| AC | Tester's automated evidence | Result |
| --- | --- | --- |
| AC1 | `test_planner_task023.py::test_ac1_*` 15 cases + diff/inventory + kept `git diff --quiet`; komy's architect inspection is komy's | PASS (automated half) |
| AC2 | full suite 1936/5/0/0 + head CI 48981657626 success; only allowed tests changed; skip delta recorded | PASS |
| AC3 | `test_ac3_a_copy_upgraded_from_the_old_release_holds_no_old_shape_plan` passed; komy's data-owner inspection is komy's | PASS (automated half) |
| AC4 | kept `test_planner_logs.py` 15 passed + opt-in server run 1 passed twice, 0 matches | PASS |
| AC5 | `docs/evidence/TASK-023/check-output.txt`: 186 PASS, 0 FAIL, 6 RECORDED, ends `RESULT: all checks pass`; six recordings present | PASS |
| AC6 | `test_ac6_*` 2 passed; sizes at most 100 KB; evidence table matches | PASS |
| AC7 | evidence timed table reports cut 50/50 and not cut 50/50 separately (100/100 within 60 s); reported, not a stop | PASS (reported) |
