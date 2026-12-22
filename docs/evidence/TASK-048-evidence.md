# TASK-048 evidence (I-002 SLICE-012): picture-company status record, gate and test seam, the notice line, the component check state

Implementer pass 4 (senior-dev; earlier passes 1, 1b, 2 and 3 are in the run table and the sections below). Base-sha e9ba68d. Made-up data only; no key, no network. These are the implementer's informational checks, not the tester's evidence.

## Result in one line

All seven criteria are built and the full suite passes at this head: 6369 passed, 6 skipped, 0 failed (pass 3, `--create-db`; pass 4 changed only this file and the task record). Existing test lines changed: four files, each as the packet or komy allowed, listed under "Changed existing test lines".

## Run counts (local, PostgreSQL 16, Python 3.13, Django 5.2.19; CI uses 3.12)

| Run | Result |
| --- | --- |
| **Pass 3, full suite, `--create-db`: 6369 passed, 6 skipped, 0 failed in 3136 s** (same 6 skips; 5 more new tests than pass 2: the "no pictures" mark under five gate states) |
| Pass 2, full suite, `--create-db`: 6364 passed, 6 skipped, 0 failed in 1692 s (same 6 skips; 6 more new tests than pass 1b: exception list 2, report reads once, forced provider, step 1 gate, and the two shared-file checks replacing one) | 
| Pass 1b, full suite, `--create-db`, `-o addopts=""` to show the summary | **6358 passed, 6 skipped, 0 failed in 1632 s.** The 6 skips: two and one long timed runs and two opt-in gunicorn runs (env switches not set), and logrotate not on the PATH. At CI the base had 7 skips; here Node and Playwright ran, so the machine-dependent skips differ. 6358 = 6277 base passes + 80 new tests + 1 test the base counted as a skip here. The tester's CI run decides the skip count. |
| Pass 1, full suite, first run | 6356 passed, 6 skipped, 2 failed (the two below), counted from the progress lines because the project's `-q` option hides the summary line |
| The two failures | (1) `test_planner_migration_check.py::test_planner_database_holds_only_the_plan_table_and_the_record` (S1, open); (2) `test_planner_task039.py::test_ac5_the_money_lines_list_and_open_no_plan_and_hold_no_reference_token_or_input`: komy's page must show no 32-character hex string and the first version of the fingerprint line did. Fixed in this pass by showing the fingerprint in groups of 8 characters. |
| After the fix: the two tests above, the three new files, `test_planner_counts.py`, `test_task008_ops.py`, `test_planner_form.py` | 203 passed, 1 failed (the S1 test) |
| Baseline for comparison | 6277 passed, 7 skipped (standing-approval record, PR 52) |

Counts at this head: the base had 6284 tests (6277 passed, 7 skipped); this run has 6375 (6369 passed, 6 skipped), so 91 are new (65 gate, 15 inventory, 11 notice). 6369 - 6277 = 92: one test the base counted as a skipped test ran here. Skips were 6, not 7: the skipped tests depend on the machine (Node, Playwright, logrotate as root, opt-in long runs); the cause of the difference was not run down here. The tester's CI run is the authority for the skip count.

## Gate-state table (input, expected, observed)

All through the test seam (`picture_provider.use_test_provider()`), made-up records, a moved clock. Observed = the test passed. Tests are in `tests/test_planner_task048_gate.py` unless stated.

| Case | Input | Expected | Observed (test) |
| --- | --- | --- | --- |
| 1 | test settings, real provider, any record | stand-in; no request | pass (`test_ac2_with_test_settings_and_no_key_the_gate_gives_stand_in_only`) |
| 2 | production via seam, no key | no key; check "not sending (no key)", does not fail | pass (`test_ac2_in_production_through_the_seam_with_no_key_the_gate_gives_no_key`) |
| 3 | key, acceptance reference, no lawyer's view reference | not yet allowed; check fails | pass (`test_ac1_not_yet_allowed_without_the_lawyers_view_and_the_check_fails`) |
| 4 | key, both references, launch 31 Jan 2027, now 27 Feb 23:59:59 EAT | allowed; "allowed by accepted risk until 2027-02-28" | pass (`test_ac1_allowed_with_both_references_until_one_month_after_launch`) |
| 5 | same, now 28 Feb 00:00 EAT, and later | stopped; check fails | pass (same test) |
| 6 | both references, no launch time held | allowed; "until 1 month after launch" | pass (`test_ac1_before_launch_...`) |
| 7 | (i), (ii), (iii) with "adequate", after the deadline | allowed; "allowed by exception" | pass (`test_ac1_the_three_steps_with_adequate_...`) |
| 8 | (iii) finding "not adequate", "", "inadequate", after the deadline | stopped | pass (`test_ac1_not_adequate_or_none_stays_stopped`) |
| 9 | one of the three references missing | stopped after the deadline | pass (`test_ac1_all_three_steps_are_needed`) |
| 10 | deadline rule: 31 Jan 2027 gives 28 Feb; 31 Jan 2028 gives 29 Feb; 15 Dec gives 15 Jan; 1 Feb EAT (31 Jan 22:00 UTC) gives 1 Mar; 3-month rule | midnight EAT on the same day or the month's last day | pass (`test_ac1_the_deadline_is_midnight_eat_...`) |
| 11 | launch time in the three places | earliest held; losing one copy never moves the start later; an earlier first real sending is an earlier start | pass (`test_ac1_the_start_is_the_earliest_value_held_in_any_place`) |
| 12 | rule over 3 months (4, 12, 0, -1, "1", None, True, 1.5) | refused at startup | pass (`test_ac2_a_rule_that_could_pass_three_months_...`) |
| 13 | production, stand-in switch on, real provider | refused at startup | pass (`test_ac2_production_refuses_the_stand_in_switch_on_...`) |
| 14 | production, provider other than the real one | refused at startup | pass (`test_ac2_production_refuses_a_provider_other_than_the_real_one`) |
| 15 | environment variables, settings, a database row, URL parameters naming the test provider; test marker removed; production settings | the real provider stays; replacement refused | pass (`test_ac2_the_seam_cannot_be_selected_from_outside_the_test_runner`) |
| 16 | keeping-terms reference with no or an unknown keeping line | refused at startup | pass (`test_ac2_a_keeping_terms_reference_without_an_approved_keeping_line_...`) |
| 17 | first admission under allowed, twice, 3 days apart | time written once, whole seconds, in both databases; later request changes nothing; lost planner copy refilled with the earlier value | pass (AC3 tests) |
| 18 | admission under no key, not yet allowed, stopped, stand-in | nothing written | pass (AC3 tests) |
| 19 | komy's page | shows fingerprint, launch time held, first sending time held, gate answer | pass (`test_ac3_komys_page_...`) |
| 20 | 7 days before the deadline, then later | alert once; none after the deadline | pass (`test_ac4_...`) |
| 21 | at the deadline, then later | stopped alert once; through the hourly sweep one of each | pass (`test_ac4_...`) |
| 22 | step 1 notice and "What we keep" on step 1, help view and step 2, both languages, before and after (i) | unknown-keeping line, then the approved line; no budget band | pass (`tests/test_planner_task048_notice.py`) |
| 23 | submit, Confirm, gate with test settings; socket connect refused | no outbound request; no key in settings | pass (`test_ac6_...`, `test_ac2_the_gate_makes_no_outbound_request`) |
| 24 | component check: exception field, picture company in each state | per ADR-021 (6); example configuration unchanged in result | pass (`tests/test_planner_task048_inventory.py`) |

## Changed existing test lines

| File and lines | Before | After | Property | Allowance |
| --- | --- | --- | --- | --- |
| `tests/test_planner_form.py` 411 to 413 | comment (2 lines) and `assert "picture" not in notice.lower() and "mchoro" not in notice.lower()` | comment (2 lines) and `assert notice.count(wording.notice(lang, Arrangement.STANDARD)[7]) == 1` | the notice says only what the record allows: it holds the picture-company line from the status record exactly once (line 410, the no-band assertion, unchanged) | packet "Planner tests at the base", sponsor allowance K8 |
| `tests/test_planner_migration_check.py` 107 (one assertion; one comment line added above it) | `assert tables == {Plan._meta.db_table, "django_migrations"}, tables` | a comment line, then `assert tables == {Plan._meta.db_table, "django_migrations", "planner_picturelaunch"}, tables` | the planner database holds the plan table, the migration record and now the one-row picture launch record, and nothing else | komy (sponsor), S1 allowance, user-turn:2026-12-21/Allow it (Recommended): that one assertion only; nothing else in the file |
| `tests/test_planner_t073_refusal_reasons.py` 540 | `"kept_at"]` (end of the list of Plan's columns, lines 537 to 540) | `"kept_at", "no_pictures"]` | Plan's stored columns are exactly the listed ones: the new yes/no mark `no_pictures` (ADR-021 (4), AC1) is the one addition | komy (sponsor), option (a) "Allow both", 2026-12-22: that column name only |
| `tests/test_planner_task023.py` 208 | `FINAL = "0012_plan_set_aside_link_and_release_facts"` | `FINAL = "0017_plan_no_pictures"` | the upgrade walks to the newest planner migration, so the plan made after it can be stored | komy, option (a) "Allow both", 2026-12-22: the pinned migration name only |
| `tests/test_planner_task023.py` 282 to 283 (the set in the assertion at 281 to 283) | `Plan._meta.db_table, "django_migrations"}` | `Plan._meta.db_table, "django_migrations", "planner_picturelaunch"}` | the planner database holds the plan table, the migration record and the picture launch record, nothing else | komy, 2026-12-22: add `planner_picturelaunch` to that one set, nothing else |

No other existing test line was changed (four files in all, listed above). `tests/test_task008_ops.py` and `deploy/inventory.example.json` are byte-identical and pass.

## Shared files: added lines only

`git diff e9ba68d -- apps/ops/inventory.py config/settings/base.py`: 86 insertions, 0 deletions (inventory.py 78, base.py 8). In `apps/ops/inventory.py` the new `check` and `render_markdown` are defined after the originals and take their names (the originals are kept as `_check_before_exceptions` and `_render_before_exceptions`), so the command and `render_markdown` use the new versions without any original line changing; a test (`test_ac6_the_two_shared_files_only_add_lines_to_their_base`, tests/test_planner_task048_inventory.py) checks, for both files, that the text recorded at Base-sha in `tests/data_task048/` is still a prefix of the file, with no git history needed and no skip. Not touched: `apps/planner/check.py`, `apps/planner/lists/`, both instruction texts, the Claude request builder, the money count, `apps/core/jobs.py`, templates.

## Stop S1 (closed)

The launch-record table made `test_planner_database_holds_only_the_plan_table_and_the_record` fail. komy allowed changing that one assertion; done as listed above. No other existing test was edited.

## Pass 2 (review pass 1 findings)

| Finding | Disposition |
| --- | --- |
| 1 | Fixed in two steps: pass 2 read the gate at every new step 1 and put the answer on the admission (`test_ac1_every_new_step_1_asks_the_gate_once_...`); pass 3 built the "no pictures" mark on the lead's ruling (see "Pass 3" below) and the test that nothing is set aside for pictures. |
| 2 | Fixed: `apps/ops/inventory.py` holds `EXCEPTIONS` in code (reference to record and date; empty, since the real entries wait for komy's approved records and LP-P4); a component passes by exception only when its reference is listed there and its finding is "adequate". Tests: unlisted reference fails; the list starts empty. |
| 3 | Fixed: `picture_provider.current()` ignores any non-real provider unless the runner marker holds, checked on every read (test: a provider forced into the slot is ignored without the marker or under production settings). |
| 4 | Fixed: alert tests filter on the two kinds under test. |
| 5 | Fixed: the report reuses the states the new check computed (test: the picture state is read once per report). |
| 6 | Fixed: the platform row is written first and the value it actually holds is copied to the planner record. |
| 7 | Fixed: `load_record` caches the parsed file by size and modification time and returns a copy. |
| 8 | Disputed, see the Decisions log: after the deadline a "7 days left" warning would be false, and the stop alert already tells komy. |
| 9 | Fixed: the "added lines only" check now covers both shared files against recorded copies of their text at Base-sha in `tests/data_task048/` (no git history, no skip). |
| 10, 11 | Information for the tester; no change. |

Finding 2 and the code-held list: the exception list is empty at this head, so no component can pass by exception until a release adds an entry (ADR-010, DEC-010).

## Pass 3: the "no pictures" mark (lead ruling, review finding 1)

`Plan.no_pictures` (yes/no, default false; migration `0017_plan_no_pictures`, additive, planner database) is set once by `plans.mark_no_pictures` at a new step 1 when the gate says no key, not yet allowed or stopped, and never cleared (tests in `test_planner_task048_gate.py`: marked under those three states, not under allowed or stand-in, unchanged after a Confirm and a repeat; the ledger holds only the Claude hold and one Claude set-aside, so nothing is set aside for pictures). `plans.find` leaves the column out of its read, as for the other later columns, so a plan can be read while the planner database is at an older migration.

## Decisions taken in the build (also in the task record)

- The shipped record holds a made-up RISK-017 acceptance reference and an empty lawyer's-view reference, so a production release of this code is *not yet allowed* until a real release fills it (nothing real can be sent before the view is recorded, LP-P8).
- Test marker for the seam: test settings, `pytest` loaded and a test running (`PYTEST_CURRENT_TEST`); production settings never allow it.
- The planner-database launch record is a plain table made by SQL in migration 0016 (no model), so it stays out of the platform-wide model list as the plan model does.
- Komy's page shows the fingerprint in groups of 8 (an existing test forbids an unbroken 32-character hex string on that page).
- Off production the check shows "not sending (stand-in only)" and does not fail.
- The gate is read at every new step 1 (`views._make_plan`, once, not on a repeat of the same token) and its answer travels on `admission.picture_gate`; under no key, not yet allowed or stopped the plan is marked "no pictures" for good (`Plan.no_pictures`, migration 0017, `plans.mark_no_pictures`) and nothing is set aside for pictures. This is the lead's ruling (review 1 finding 1); TASK-049 reuses the mark and `admission.picture_gate`. The notice line is also wired into the pages.
- The test marker for the seam is checked on every read of the provider (`picture_provider.current()`), not only when the test provider is installed.
- The inventory report keeps the states its check computed in a module-level cache guarded by the identity of the config, so a foreign config is never served; `manage.py inventory` is a one-shot command. Under threads the guarantee is correctness, not exactly one gate read.

## K5: new Swahili wording lines (made up, unapproved) for komy's one reading

Every key below is in `apps/planner/wording.json`, added at the end. `[company]` is replaced by the record's company name on the page.

| Key | English | Swahili |
| --- | --- | --- |
| picture.notice_keeping_unknown | Plan pictures are made by [company], a company outside Kenya. We do not yet know how long it keeps what it receives. | Picha za mpango wako zinatengenezwa na [company], kampuni iliyo nje ya Kenya. Bado hatujui inahifadhi kwa muda gani vile inavyopokea. |
| picture.notice_keeping_approved | Plan pictures are made by [company], a company outside Kenya. It keeps what it receives only as long as its written terms say, and we have accepted those terms. | Picha za mpango wako zinatengenezwa na [company], kampuni iliyo nje ya Kenya. Inahifadhi vile inavyopokea tu kwa muda ambao masharti yake yaliyoandikwa yanasema, na sisi tumeyakubali masharti hayo. |
| picture.illustration_only | This picture is an illustration only. Build from the measured drawing and your fundi's advice, not from this picture. | Picha hii ni kielelezo tu. Jenga kwa kufuata mchoro uliopimwa na ushauri wa fundi wako, si kwa picha hii. |
| picture.could_not_make | The pictures could not be made now; use the measured drawing. | Picha hazikuweza kutengenezwa sasa; tumia mchoro uliopimwa. |
| picture.being_made | Your pictures are being made. This can take a minute. | Picha zako zinatengenezwa. Hii inaweza kuchukua dakika moja. |
| picture.show_button | Show pictures | Onyesha picha |
| picture.part.feeders | feeders | vyombo vya chakula |
| picture.part.drinkers | drinkers | vyombo vya maji |
| picture.part.layers | layer hens | kuku wa mayai |
| picture.part.broilers | broiler chickens | kuku wa nyama |
| picture.part.kienyeji | kienyeji chickens | kuku wa kienyeji |
| picture.part.house_layers | layer house | banda la kuku wa mayai |
| picture.part.house_broilers | broiler house | banda la kuku wa nyama |
| picture.part.house_kienyeji | kienyeji house | banda la kuku wa kienyeji |
| picture.part.feed_store | feed store | stoo ya chakula |
| picture.part.water_point | water point | kituo cha maji |
| picture.part.manure_shed | manure shed | banda la samadi |
| picture.part.clean_entry | clean entry with footbath | mlango safi wenye dawa ya miguu |
| picture.part.roof | iron-sheet roof | paa la mabati |
| picture.part.mesh | mesh wall | ukuta wa wavu |
| picture.part.dwarf | block dwarf wall | ukuta mfupi wa matofali |

The 15 part names equal, byte for byte, the labels in `evidence/I002-TASK-047/fixtures.md` "Part names" (S15; checked by a script when added and by `test_the_fifteen_part_names_equal_the_labels_task_047_sent_byte_for_byte`). `picture.band_not_your_size` already existed and is not re-added.
