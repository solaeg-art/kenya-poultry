# TASK-006 (T-017) evidence — the preliminary plan

- Date: 2026-12-07
- Task: T-017 / I-002 TASK-006 (SLICE-002)
- Branch: `t-017-task006`
- Head commit: `de6dad5` — “T-017: preliminary plan from rule tables inside the farmer's land, site plan to scale, warning and notes (I-002 TASK-006; final review PASS)”
- Base: `55268a9` (main; T-015 and T-016 merges only, excluded by S7)
- Data: made-up rule tables, wording and fixtures only (CON-004). No real name, phone, plan text or personal data. The sketch is code-drawn from rule numbers (CON-005); no image asset and no reference image is described or reproduced here.

## Suite results

### Local

Command:

```
NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -v -rA
```

Result: **636 passed, 0 failed** in 141.93 s (0:02:21). Expected total 636 met. No failures, so no isolation rerun was needed.

### GitHub CI (authoritative for AC1–AC6)

- Run: `47801346103`, workflow `check`, job `146567928502`, event `push`, branch `t-017-task006`.
- Head SHA: `de6dad5752a75d4a6f43a7c640fa491250d92801`.
- Conclusion: **success** (job 1m50s). Only annotation: Node.js 20 deprecation warning, not a test failure.
- Pytest summary from the job log: **`636 passed in 84.68s (0:01:24)`**.

### Scope check

`git -C /home/user/nakuru-poultry-platform diff --name-status 55268a9 HEAD` shows 25 paths, all inside `apps/planner/**`, `templates/planner/**`, `tests/test_planner_*.py` or `tests/planner_*.py`:

- `apps/planner/engine.py` (new), `migrations/0003_plan_outputs.py` (new), `models.py`, `plans.py`, `sketch.py` (new), `standin.py`, `tables.py`, `validate.py`, `views.py`, `wording.json`
- `apps/planner/rules/brooding.csv`, `budget_birds.csv`, `density.csv`, `feed_water.csv`, `house.csv`, `placement.csv`, `sketch_sizes.csv`, `steps.csv`, `ventilation.csv`, `warmth_method.csv`, `water_storage.csv` (all new)
- `templates/planner/plan.html` (new)
- `tests/planner_plan_fixtures.py` (new), `tests/test_planner_plan.py` (new), `tests/test_planner_rules.py` (new)

`requirements.txt`, `tests/test_planner_form.py` and `tests/test_planner_cookieless.py` are absent from the diff; a path-limited `diff --name-status 55268a9 HEAD -- requirements.txt tests/test_planner_form.py tests/test_planner_cookieless.py` returns no output, so the three are unchanged.

## Acceptance criteria — result and evidence

### AC1 — pass (automated)

Covering test: `tests/test_planner_plan.py::test_ac1_plan_page_shows_only_rule_numbers`, parameterised over 14 `AC1_FIXTURES` × 2 languages (`sw`, `en`) = 28 cases, including `fr002_example` (10 m × 6 m, Nakuru, KES 200,000–500,000, 300 layers, borehole, solar, ready to lay, warm, flat/dry, first time), `komy_land_10_by_20` (20 m × 10 m) and `feet_answer` (33 ft × 20 ft).

What it asserts per case:

- the page has the deep-litter house heading, the warning in both languages (English is komy's Q-057 text word for word, separately asserted by `tests/test_planner_rules.py::test_the_warning_is_still_komys_q057_text_word_for_word` against `tests/test_planner_form.Q057`), the structure note and the county note;
- no `cage` or `kafasi` appears;
- the land line carries the farmer's own length and width, and the house line carries the rule-sized house with its bird number;
- all four sketch elements (feed store, water point, manure shed, clean entry) are labelled with their rule sizes;
- feed and water amounts come from the rules, and every step day from `steps.csv` is on the page;
- the digit audit finds no page number outside the rule outputs, the step days or the farmer's own answers (`_page_numbers(page) - _allowed_numbers(expected)` is empty);
- the stored plan row is `preliminary`, with attempt 1 and its start time, the stand-in text filled from the same rule outputs, and the stored `tables_used` records each used table's version, fingerprint and checked flag.

Supporting: `tests/test_planner_rules.py::test_the_standin_returns_slot_only_text` — the stand-in text contains named slots (`{house_length}`, `{birds}`, `{feed_kg}`, `{water_l}`) and no digit; `plans.fill` fills only named slots.

Known limit carried: review pass 3 finding 6 — the digit audit strips the SVG, so the scale bar's “5 m” is outside the audit.

### AC2 — pass (automated)

Covering test: `tests/test_planner_plan.py::test_ac2_the_rule_answers_show`, parameterised over 8 `AC2_FIXTURES` × 2 languages = 16 cases:

- too-many-layers, land-limited: `too_many_for_the_land` (500 asked, 133 fit, reason land) and `too_many_for_the_land_b` (300 asked, 80 fit, reason land);
- too-many-layers, budget-limited: `too_many_for_the_budget` and `too_many_for_the_budget_b` (400 fit, reason budget);
- water “none”: `water_none_a` and `water_none_b`;
- power “none”: `power_none_a` and `power_none_b`.

What it asserts: the full formatted too-many message with the correct reason text (and the other reason absent); the water-first message plus the exact storage amount from `water_storage.csv`; the no-power message naming the rules' no-power warmth method, with the lamp method absent; for other powers, the lamp method appears only when the brooding rule names it; the digit audit still finds no number outside the rule outputs.

Engine-level support: `tests/test_planner_rules.py::test_engine_plans_for_the_most_that_fits_and_says_why` (land 133, budget 400, `adjusted` true), `::test_engine_stores_water_storage_only_for_water_none` (99.75 L for 133 birds × 3 days), `::test_engine_names_only_the_warmth_way_the_rules_allow` (`none → deep_bedding`, mains → lamp).

### AC3 — pass (automated)

Covering tests:

- `tests/test_planner_plan.py::test_ac3_every_extra_answer_changes_the_plan_only_through_the_rules`, 15 `AC3_FIXTURES` × 2 languages = 30 cases. The set covers every flock-start choice (`day_old_chicks`, `young_birds`, `ready_to_lay`, `not_sure`), every warmth choice (`hot`, `warm` via the base, `cool_highland`, `not_sure`), every ground choice (`flat_dry`, `sloping`, `wet_after_rain`, `not_sure`) and every experience choice (`first_time`, `few_home_chickens`, `kept_layers`), plus `day_old_chicks_no_power`.
- `tests/test_planner_plan.py::test_ac3_changing_only_the_experience_answer_changes_no_number` (2 languages): changing only experience leaves the page's set of numbers identical.
- `tests/test_planner_rules.py::test_experience_changes_no_number`: the whole engine output is identical across the three experience answers.
- `tests/test_planner_rules.py::test_the_engine_needs_no_power_for_nothing_else`: power “none” changes only the warmth method.

What the page test asserts: the digit audit passes for every extra answer; sloping and wet ground add the drainage-check note and the other grounds do not; no `foundation`, `raised` or `msingi` appears; the warmth method named is only the rules' method.

### AC4 — pass (automated)

Covering test: `tests/test_planner_plan.py::test_ac4_every_plan_shows_the_county_note_and_no_siting_distance`, over every AC1+AC2+AC3 fixture (37 fixtures) × 2 languages. It asserts the county note appears on every plan and that none of the siting-distance markers (`neighbour`, `boundary`, `metres from the`, `jirani`, `mpaka`) appears.

Known limit carried: review pass 1 finding 12 / pass 3 finding 5 — the check is a marker list rather than a digit audit; the product holds no distance at all (the placement table holds a side, not a distance), so no distance figure exists to catch.

### AC5 — pass (automated)

Covering tests:

- `tests/test_planner_plan.py::test_ac5_an_unchecked_table_shows_its_label_a_checked_one_shows_none`: with `budget_birds` unchecked, the page shows the exact label “approximate; check costs locally” plus the other table's label; after `tables.set_override` marks `budget_birds` checked, that exact label is absent while the other label remains.
- `tests/test_planner_rules.py::test_budget_table_label_is_the_exact_agreed_text` — the budget label is exactly that text.
- `tests/test_planner_rules.py::test_every_table_has_its_approximate_label` — every shipped table has a made-up “approximate” label in both languages.

Labels are decided from each plan's stored checked flag, not from the file at render time.

### AC6 — pass (automated)

Covering tests:

- `tests/test_planner_rules.py::test_engine_refuses_an_out_of_range_input_before_any_request`: `layers=6000` and `length=31` raise `engine.RuleOutOfRange`, and `standin.count() == 0`.
- `tests/test_planner_rules.py::test_engine_fails_on_a_table_gap_and_passes_complete_tables`: an injected gap in `budget_birds` and an injected empty step outline each raise `engine.RuleTableGap` with no stand-in request; the complete tables then plan successfully (FR-002's land plans 133 birds).
- `tests/test_planner_rules.py::test_every_shipped_table_holds_a_row_for_every_reachable_choice`: the named build check. It walks every shipped table over every reachable choice — four flock starts with step numbers 1–4, three powers, four warmth choices, three budget bands, water storage “none”, the four sketch elements, four grounds × four placed elements, the density row, the house rules and the five ranges kinds — and fails when a shipped row is missing.

The plan row's migration-completeness check is also present and passing: `tests/test_planner_plan.py::test_plan_migrations_build_exactly_the_plan_models_columns` compares the migration-built plan columns with the model on name, type, null, default and unique.

### AC7 — product-owner inspection (not claimed by this tester)

AC7 is komy's own inspection; no worker or automated test may tick it. The record from the task's Decisions log is copied below.

**First inspection (2026-12-07).** 10 sample-plan screenshots were rendered (5 per language; fixtures `fr002_example`, `wide_house`, `small_flock`, `chicks_first`, `no_power_house`; files under `logs/T-017/samples/`). Komy's reply verbatim:

> “all 10 fine, but need to make the design more appealing and make more sense, lets say you receive in the inputs 10 meter by 20 meter land the design should follow the design within this measurements, also attached few layout for reference along with some” (user turn 2026-12-07), with 15 reference images (not described or reproduced here). AC7 was therefore not met at that point; re-inspection was required after the fix.

**Re-inspection (2026-12-07).** Komy viewed the 12 screenshots in `logs/T-017/samples3/` — 6 per language: `komy_land_10_by_20`, `too_many_for_the_land`, `fr002_example`, `wide_house`, `small_flock`, `no_power_house` — and answered verbatim:

> “All fine for now” (user turn 2026-12-07),

to the question whether they show his land as the outline, the house inside it, the four places with sizes, the warning, both notes and no cages. The lead told him: FR-002's 10 m × 6 m example plans 133 birds with the made-up rules, and noted the odd decimals and the empty space under the drawing.

## Owner's decisions recorded in this task

- **Spec approval:** “Approve with defaults (Recommended)” (user turn 2026-12-07) — class sensitive, branch `t-017-task006` from `55268a9`, task-only worker permissions probed live, minimal edits to T-016's own tests where the replaced page requires, pushes, and PR plus merge after CI once review, tests and komy's AC7 inspection pass.
- **Land-not-house correction from komy's AC7 reply:** FR-001/FR-002 define the farmer's length and width as the LAND, not the house; the original implementation used them as the house size. The fix sizes the house by the rules within the land and places the house and four elements inside the land outline, drawn to one scale. Reference images were not given to workers or put in the repository; no cage and nothing copied from them (CON-005).
- **Claude implementer for the last part:** “Use a Claude builder (Recommended)” (user turn 2026-12-07) after the OpenCode builder stalled repeatedly; the last part was implemented by a native Claude senior-dev subagent, with the lead's diff check and the independent MiniMax reviewer covering the change.
- **Continuing past the loop-cap check:** “Continue (Recommended)” (user turn 2026-12-07) — accept the final review pass 3 PASS and continue to testing and merge, carrying the reviewer's new findings. The `verify-state` loop-cap heading stays as recorded.

## Known limits carried

From review pass 3 (verdict PASS; findings 1–7 carried, not fixed in this task):

1. **Two made-up density rules contradict each other and `bird_density` is inert.** `density.csv` says 5 birds/m² of deep litter while `house.csv` says 0.15 m² per bird (≈6.67 birds/m²); the fit capacity is always the binding constraint, so `bird_density` never changes a number. Reconcile before the LP-P1 sign-off (VER-028).
2. **The sketch does not distinguish the `far` and `upslope` sides.** `far` and `upslope` elements are drawn at the same top-left corner, and the `place_*` wording is unused. The entry and beside sides are distinguished.
3. **The smallest plannable land is stricter than the ranges table.** The form advertises 2 m length / 1.5 m width, but the engine needs 8 m × 4 m for flat/dry or not-sure ground and 9 m × 4 m for sloping/wet ground after reserving room for the four places; a smaller in-range land is refused and counted as an invalid input.
4. **The SVG viewBox double-counts the land height**, leaving a large empty band under every drawing.
5. **The English ventilation sentence says “a ventilation opening of 1 metres.”**
6. **The scale bar's “5 m” is outside the AC1 digit audit** because the audit strips the SVG.
7. **The AC1 stored-table assertion excludes `water_storage` unconditionally**; correct for today's AC1 fixtures (none uses water “none”), but a future water-none fixture in AC1 would fail with a misleading set comparison.

From review pass 1, as recorded:

- **Finding 5 (low) — fixed:** `plans.jsonify`'s docstring now states that every Decimal becomes its exact display string and whole-number counts keep their int type.
- **Finding 10 (info) — withdrawn:** `tables.set_override` is test-only; no product path calls it and its docstring says so.
- **Finding 12 (info) — no change required:** AC4's “no siting distance” check is a marker list, not a digit audit; the reviewer recorded the residual as a test-strength note only, because the product holds no distance.

Other carried note:

- **T-016 review pass 2 finding 5 (info):** `apps/planner/migrations/0002_plan.py` has `initial = True` although it depends on `0001`; a merged migration is not edited in this slice.
- **FR-002's example with the made-up rules:** the 10 m × 6 m land plans **133 layers**, not the 300 asked, because the house sized by the rules must fit inside the land with the four places; the page gives the land as the reason. The lead told komy this, together with the odd decimals and the empty space under the drawing, before the AC7 re-inspection.

## Additional checks recorded

- `tests/test_planner_plan.py::test_a_get_on_the_submit_address_counts_nothing`: GET and PUT on the submit address answer with the post-only message, create no plan row, ask the stand-in nothing and do not count an invalid input.
- `tests/test_planner_plan.py::test_the_plan_page_stays_light_and_loads_nothing_outside`: each plan page is ≤ 100 KB, has no `<img>`, `<script>`, `<link>`, `src=`, `http://` or `https://`, and carries the same-origin referrer policy.
- Sketch tests: `test_the_sketch_is_drawn_to_one_scale`, `test_the_drawing_changes_when_the_rule_sizes_change`, `test_every_element_lies_inside_the_land_at_its_rule_size`, `test_the_engine_sizes_the_house_from_the_rules_within_the_land`, `test_engine_sizes_the_house_smaller_when_the_land_cannot_hold_the_flock`, `test_the_svg_carries_the_class_every_style_rule_targets`, `test_the_svg_has_no_fixed_size_so_it_fits_a_phone`, `test_no_two_labels_overlap_and_all_lie_inside_the_viewbox`.
- Rule-table and mapping checks: `test_every_rule_table_is_made_up_unchecked_and_fingerprinted`, `test_every_table_belongs_to_exactly_one_checker_list` (LP-P1 / LP-P2 mapping in `apps/planner/tables.py`).
