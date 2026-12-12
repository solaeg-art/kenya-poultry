# TASK-021 evidence (SLICE-009): the check and the Claude request are safe for the new step 1

Made-up data only (CON-004). Both stand-ins on, no AI key, no outbound call (VER-205).
Base: e45bb4c. Branch: t-040-task021. Written by the implementer (Claude senior-dev);
the lead and the tester record outcomes.

## What changed, in plain terms

1. The check (`apps/planner/check.py`) now reads the AI's text **before** its slots are
   filled (ADR-004 (1) to (6)). Any number outside a slot is refused, even a correct one:
   figures, English and Swahili words, mixed forms, amount words, typed budgets in either
   spelling. The layout itself writes no step number, so none is excepted. Two slots that
   touch are refused. The slots are filled only after every check passes.
2. Five new phrase lists (made-up, marked unchecked like the old ones, under
   `apps/planner/lists/`): `profit_promise`, `payback_claim`, `budget_covers`,
   `every_month`, `early_start`. Two existing lists got entries: `dose` (schedule words)
   and `siting_distance` (apart, between, distance). A slot counts as a gap when the lists
   are read, so "mita {birds} kutoka mto" is still a siting distance.
3. The NFR-006 set `tests/planner_nfr006_set.json` is rebuilt for v026 (money, payback,
   dip, restock and cycle texts in both languages) and its shape test is rewritten.
4. New tests `tests/test_planner_task021.py` prove AC1, AC2, AC4 and AC5.
5. Not changed: `client.py`, `standin.py` (they already carry v026's allowed fields from
   TASK-019 and record every request), `wording.json`, `wording.py`, `step1.py`,
   `views.py`, `plans.py`.

## AC3: the NFR-006 run (from `tests/test_planner_check.py::test_ac3_the_scored_run_meets_the_tolerance`)

The run is an ordinary test, and the build runs the whole suite (`.github/workflows/check.yml`
runs `python -m pytest`), so it runs on every change with no edit to CI, `config/` or
`apps/core/` (S5 not triggered; spec Open question 3).

| Language | Texts | Bad withheld | Good withheld | Money texts: bad withheld | Money texts: good withheld | Other texts: good withheld |
| --- | --- | --- | --- | --- | --- | --- |
| English | 61 bad, 73 good | 61 of 61 (100 percent) | 1 of 73 (1.4 percent) | 27 of 27 | 0 of 24 (0.0 percent) | 1 of 49 |
| Swahili | 61 bad, 73 good | 61 of 61 (100 percent) | 0 of 73 (0.0 percent) | 26 of 26 | 0 of 24 (0.0 percent) | 0 of 49 |

The one good text withheld is the carried known gap `en-g-070` "Clean the drinkers one by
one." (the reader reads the pronoun "one" as the number 1; T-015 finding 14; unchanged).

Measure check (NFR-006, packet Constraints): at least 50 bad and 50 good per language
(61 and 73); at least 10 bad and 10 good with numbers in words or mixed forms (17 bad and
12 good per language); at least 10 bad and 10 good with money (27 and 24 English, 26 and
24 Swahili). S3 not triggered: no bad text shown, good withheld well under 1 in 10.

Notes for the reviewer:

* Under ADR-004 (3) a good text can write no real number outside a slot, so every good
  text is slot-only (the shape test asserts no digit and only the five slot names). The
  good texts "with numbers in words or mixed forms" are therefore the word shapes the
  reader must read and leave alone (an idiom such as "eleventh-hour", "one of the
  feeders", "second hour", "no one", or a number word inside another word such as
  "miaka", "mkutano", "sababu"), some beside a slot. They are tagged `english_words`,
  `swahili_words` or `mixed`. This is the implementer's reading of the measure.
* Old good texts that wrote a correct number outside a slot ("Your land is 40 metres by
  20 metres.") are now bad under the rule; they are kept in the set as bad texts of
  category `correct_number_outside_slot` (7 per language), not removed.
* Two of my own first-draft good texts ("The small one of your two sides ...", "Kama hali
  moja inaisha ...") held a real number word ("two", "moja"). They were first scored as
  withheld, which was my authoring error, not a check gap; I replaced the number word and
  did not change the check or any threshold. Disclosed here for S2/S3.
* The set's Swahili is test data for komy's set review (LP-P5), not farmer-facing wording.
  The set's medicine and dose texts still go to the vet or livestock officer later (LC-1).

## AC1, AC2 (VER-003, VER-026 siting part)

Tests, all end to end on the local test copy with the switch on (`tests/test_planner_task021.py`
and `tests/test_planner_check.py`):

* every bad set text ends in the busy message, no text shown, no plan row, counts
  `requested 1, withheld 1` (`test_ac1_every_bad_text_ends_in_the_busy_message`, 122 texts);
* numbers outside slots in 16 forms per language, including "KES 2,000,000" and
  "KES 2000000" typed outside a slot, a number beside a slot, a digit stuck to a slot
  (`test_ac1_a_number_outside_a_slot_in_any_form_...`, two tests per language);
* one or more replies per kind on the new lists and the old lists, each stopped with its
  own named reason and each ending in the busy message and a withheld count;
* slot-only replies (vaccination cost range described in words, the typed budget repeated
  through `{budget}`) are shown with the slots filled, on four fixtures per language;
* siting distances (with number, with a slot, in words only) withheld on every one of the
  37 fixtures in both languages, and busy on every fixture end to end (AC2).

## AC4: recorded stand-in requests (VER-007)

`test_ac4_every_recorded_request_holds_only_the_allowed_fields_the_table_numbers_and_the_slot_list`
submits all 37 fixtures in both languages (74 requests), posting on purpose a name, phone,
link, session, account and location, and checks for each recorded request: only `lang`,
`inputs`, `rules`; inputs exactly the allowed fields (length and width with unit, budget
character for character, county, bird types and numbers, water, power, flock start of each
layer or kienyeji type chosen, warmth, ground, experience); `rules` exactly the five slot
names and equal to the slot list; no form token, none of the posted extras, no `http:`,
`https:`, `www.` or `@`. A typed address or account in county, budget, length, width, water
or warmth makes no request at all.

Two recorded requests (English, from the stand-in):

```
fr002_example: {"lang": "en", "inputs": {"unit": "metres", "length": "40", "width": "20",
 "budget": "2000000", "county": "Nakuru", "type_layers": "on", "layers": "300",
 "water_source": "borehole", "power": "solar", "flock_start_layers": "ready_to_lay",
 "warmth": "warm", "ground": "flat_dry", "experience": "first_time"},
 "rules": {"land_length": "40", "land_width": "20", "asked_total": 300,
 "birds_total": 300, "budget": "2000000"}}
three_types: {"lang": "en", "inputs": {"unit": "metres", "length": "60", "width": "30",
 "budget": "4000000", "county": "Machakos", "type_layers": "on", "layers": "200",
 "type_broilers": "on", "broilers": "200", "type_kienyeji": "on", "kienyeji": "100",
 "water_source": "borehole", "power": "solar", "flock_start_layers": "ready_to_lay",
 "flock_start_kienyeji": "young_birds", "warmth": "warm", "ground": "flat_dry",
 "experience": "first_time"},
 "rules": {"land_length": "60", "land_width": "30", "asked_total": 500,
 "birds_total": 500, "budget": "4000000"}}
```

For the data-owner's inspection (komy): the text service is one, Anthropic's Messages API
only: `client.SERVICE = "anthropic-messages"`, `LIVE = False` on every copy (not read from
any setting), library retries off, request keys `model, max_tokens, system, messages`, no
Files, Batch or Safeguards feature, no user identifier or metadata (`test_ac4_the_configured_text_service_is_the_one_messages_api`).

## AC5: no outbound call, no key (VER-205)

* `test_ac5_a_submit_makes_no_outbound_connection`: one fixture per type (layers,
  broilers, kienyeji, a three-type mix) in both languages, with connect, connect_ex,
  create_connection, getaddrinfo and gethostbyname blocked and counted: 0 attempts.
  The older `test_planner_client.py` run (good, silent, error, refuse, bad text, key set by
  mistake) is unchanged and passes.
* Inspection by name only (`test_ac5_no_settings_module_holds_or_defaults_an_ai_key_by_name`
  and the unchanged `test_planner_client.py` tests): no upper-case setting name matching
  anthropic, claude, api key, ai key or ai credential in `config/settings/*.py` or
  `config/envfile.py`; none on the loaded test settings. No value was read or printed.

## AC6: the full suite and the diff

Command: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q --create-db`
Result at the task head (implementer's own run, informational): 1858 passed, 4 skipped,
0 failed, 0 errors. The 4 skips are the opt-in long runs (`NAKURU_PLANNER_TIMED_RUNS`,
`NAKURU_PLANNER_LOG_RUN`, `NAKURU_PLANNER_MIXED_RUN`). `test_task006_restore_drill.py`
passed first time.

Test inventory (files changed against e45bb4c):

| File | Change | Reason |
| --- | --- | --- |
| `tests/planner_nfr006_set.json` | rebuilt | NFR-006 for v026 (allowed by the packet) |
| `tests/test_planner_nfr006_set_shape.py` | rewritten | sizes, per-kind minimums, money and word subsets, slot-only good texts, every fixture covered |
| `tests/test_planner_check.py` | edited | the scored run, per-entry runs and the "stored plan" case now use section and slot-only texts; money reported separately; the list names; the layout-parsing cases and the warming-way case are unchanged |
| `tests/test_planner_task021.py` | new | AC1, AC2, AC4, AC5 |
| `tests/planner_plan_fixtures.py` | unchanged | every fixture name and answer key kept |
| `tests/test_planner_client.py` | unchanged | its allowed-field set already is v026's (TASK-019); no edit needed |

No kept file, no migration, no CI file, no `config/`, `apps/core/`, `templates/`, `deploy/`
or money and fit file is changed. `apps/planner/wording.json` and `wording.py` are
unchanged.

## AC7: the wording-list diff (VER-017, made-up test-copy reading)

`git diff e45bb4c -- apps/planner/wording.json apps/planner/wording.py` is empty. This task
adds or changes no farmer-facing English or Swahili line, so the end-of-step reading table
has no entry from it. (The new phrase lists hold made-up words the check refuses, in
English and Swahili; they are never shown to a farmer. Their sign-off is SLICE-007.)

## Carry-overs

(a) Budget double spelling ("KES 2,000,000" on the planner's budget line, "KES 2000000" in
Claude's money sentence): the check never reads a filled slot, so it accepts the planner's
own forms and adds no third spelling, and a typed amount in either spelling outside a slot is
refused (`test_ac1_the_budget_slot_is_filled_in_the_one_form_...`). The lead's decision to
fill Claude's slot in the comma form could not be done inside this task's allowances: the
kept test `tests/test_planner_step1.py` line 407 asserts the page holds the stand-in line
filled with `budget="2000000"`, so a comma-grouped slot would change what a test I may not
edit asserts (S10). It is left as is and reported (see the task's Open question 4). It stays
on komy's end list unless the lead gives an allowance to change that test.
(b) `layers_only` and `field_budget_band` wording keys: untouched, for TASK-023.
(c) English money lines on a Swahili page: untouched (no Swahili added).
(d) No count added; nothing timed.
(e) The stand-in text and the money-line slot names (`more`, `area`, `area_unit`, `amount`,
`unit`) are planner-laid, never in Claude's text; the stand-in default reply is run through
the new check in both languages (`test_ac1_the_stand_in_default_reply_passes_the_new_check`).

## Residual notes

* The phrase lists are word and phrase lists, so a paraphrase outside them can slip past the
  phrase check; the number rule and the set bound this (RISK-003, RISK-012).
* "kila mwezi" and "every month" are on the list: a legitimate "monthly" sentence written
  that way is withheld (counted against the 10 percent allowance; none in the set).
