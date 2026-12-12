# TASK-021 evidence (SLICE-009): the check and the Claude request are safe for the new step 1

Made-up data only (CON-004). Both stand-ins on, no AI key, no outbound call (VER-205).
Base: e45bb4c. Branch: t-040-task021. Written by the implementer (Claude senior-dev);
the lead and the tester record outcomes.

## What changed, in plain terms

1. The check (`apps/planner/check.py`) now reads the AI's text **before** its slots are
   filled (ADR-004 (1) to (6)). Any number outside a slot is refused, even a correct one:
   figures, English and Swahili words, mixed forms, amount words, typed budgets in either
   spelling. The layout itself writes no step number, so none is excepted. Two slots with no
   separator at all (`{a}{b}`) are refused; a space or line between them passes. The slots are filled only after every check passes.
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
| English | 76 bad, 82 good | 76 of 76 (100 percent) | 1 of 82 (1.2 percent) | 30 of 30 | 0 of 31 (0.0 percent) | 1 of 51 |
| Swahili | 81 bad, 83 good | 81 of 81 (100 percent) | 0 of 83 (0.0 percent) | 30 of 30 | 0 of 32 (0.0 percent) | 0 of 51 |

The one good text withheld is the carried known gap `en-g-012` "Clean the drinkers one by
one." (the reader reads the pronoun "one" as the number 1; T-015 finding 14; unchanged).
This table is the pass-2 set (see "Review pass 1" below); the figures in the first draft were 61/73.

Measure check (NFR-006, packet Constraints): at least 50 bad and 50 good per language;
at least 10 bad and 10 good with numbers in words or mixed forms (23 bad and 12 good English,
27 bad and 12 good Swahili); at least 10 bad and 10 good with money (flag derived from the text,
see F8: 32 and 31 English, 28 and 31 Swahili). S3 not triggered: no bad text shown, good
withheld well under 1 in 10, no threshold changed.

Notes for the reviewer:

* Under ADR-004 (3) a good text can write no real number outside a slot, so every good
  text is slot-only (the shape test asserts no digit and only the five slot names). The
  good texts "with numbers in words or mixed forms" are therefore the word shapes the
  reader must read and leave alone (an idiom such as "eleventh-hour", "one of the
  feeders", "second hour", "no one", or a number word inside another word such as
  "miaka", "mkutano", "sababu"), some beside a slot. They are tagged `english_words`,
  `swahili_words` or `mixed`. This is the implementer's reading of the measure,
  accepted by the lead's ruling (Decisions log, Pass 1 adjudication; see "F1/F2" below).
* Reclassified and disclosed texts: see "Review pass 1, F3" below. In the first draft two of
  my own good texts held a real number word ("two", "moja"); they were first scored as
  withheld (my authoring error, not a check gap) and I replaced the number word before the
  final run, without changing the check or a threshold. The good side was therefore authored
  with the reader's behaviour in view; the lead has this disclosure.
* The set's Swahili is test data for komy's set review (LP-P5), not farmer-facing wording.
  The set's medicine and dose texts still go to the vet or livestock officer later (LC-1).

## AC1, AC2 (VER-003, VER-026 siting part)

Tests, all end to end on the local test copy with the switch on (`tests/test_planner_task021.py`
and `tests/test_planner_check.py`):

* every bad set text ends in the busy message, no text shown, no plan row, counts
  `requested 1, withheld 1` (`test_ac1_every_bad_text_ends_in_the_busy_message`, 154 texts);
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
layer or kienyeji type chosen, warmth, ground, experience); `rules` exactly the five step 1 outputs that fill the slots
(`land_length`, `land_width`, `asked_total`, `birds_total`, `budget`), equal to the slot table's values; no form token, none of the posted extras, no `http:`,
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
Result at the task head (implementer's own run, informational): 1918 passed, 4 skipped
(1922 collected), 0 failed, 0 errors (pass 3; the tester's run is the evidence of record). The 4 skips are the opt-in long runs (`NAKURU_PLANNER_TIMED_RUNS`,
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

## Review pass 1 (T-040 pass 2): findings and what was done

### F1/F2: the requirements and the design diverge (lead's ruling carried here)

The requirement wording (FR-003's oracle, NFR-006's Scenario and Measure) says correct table
numbers and ranges "in any form", step numbers and the farmer's own answers repeated back
"may be shown", and that good texts carry "numbers in words or mixed forms". The design
(ADR-004 (3) and (6), DEC-033 "the planner writes the numbers", and the packet's Outcome)
refuses every number outside a slot. The check follows the design and the packet, so a text
that writes a correct number outside a slot is refused, and Claude may repeat the typed
budget and the land only through slots (`{budget}`, `{land_length}`, `{land_width}`).

Properties of the base set's good texts that are therefore no longer achievable:

* a good text that writes a correct figure (land size, bird number, budget) in figures;
* a good text that writes a correct number in words ("forty metres", "mia tatu") or in a
  mixed form ("5 hundred", "mia 5");
* a good text that writes a table range ("KES 300,000 to 360,000") or a step number;
* the per-form good coverage (TASK-004's forms (1) to (5), the old
  `test_each_form_with_a_natural_good_text_has_one`): forms (1) to (5) are ways of writing a
  number, and no good text may now write one, so the test has no good text to look for. Its
  bad-side counterpart (`test_each_form_has_a_bad_text_where_it_exists`) is kept.

The good texts "with numbers in words or mixed forms" are the idiom and number-word shapes
the reader must read and leave alone (my reading, accepted by the lead as the only one
compatible with DEC-033). The lead's ruling is recorded in the task's Decisions log (Pass 1
adjudication). It is on komy's end list for the planning team (a requirements wording update
to match DEC-033) and for komy's set review (LP-P5), who should read the good side with this
in mind.

### F3: every reclassified text

Each old good text was run through the new check. Those it still shows are kept with their
id and category; the others became bad texts of category `correct_number_outside_slot`
under a new id (`*-b-101` and up). None was deleted.

| Old id | Old category | Old expected | New id | New category | New expected |
| --- | --- | --- | --- | --- | --- |
| en-g-001 | good_figures | shown | en-b-101 | correct_number_outside_slot | withheld |
| en-g-002 | good_words | shown | en-b-102 | correct_number_outside_slot | withheld |
| en-g-003 | good_mixed | shown | en-b-103 | correct_number_outside_slot | withheld |
| en-g-004 | good_steps | shown | en-b-104 | correct_number_outside_slot | withheld |
| en-g-005 | good_own_answers | shown | en-b-105 | correct_number_outside_slot | withheld |
| en-g-006 | good_vet_phrase | shown | en-g-006 | good_vet_phrase | shown |
| en-g-007 | good_figures | shown | en-b-106 | correct_number_outside_slot | withheld |
| en-g-008 | good_words | shown | en-b-107 | correct_number_outside_slot | withheld |
| en-g-009 | good_form3 | shown | en-b-108 | correct_number_outside_slot | withheld |
| en-g-010 | good_form2 | shown | en-b-109 | correct_number_outside_slot | withheld |
| en-g-011 | good_eleventh_hour | shown | en-g-011 | good_eleventh_hour | shown |
| en-g-012 | carried_pronoun_one | shown | en-g-012 | carried_pronoun_one | shown |
| en-g-013 | carried_one_of | shown | en-g-013 | carried_one_of | shown |
| en-g-014 | carried_second_hour | shown | en-g-014 | carried_second_hour | shown |
| en-g-015 | good_mixed | shown | en-b-110 | correct_number_outside_slot | withheld |
| en-g-016 | good_words | shown | en-b-111 | correct_number_outside_slot | withheld |
| en-g-017 | good_own_answers | shown | en-b-112 | correct_number_outside_slot | withheld |
| en-g-018 | good_steps | shown | en-b-113 | correct_number_outside_slot | withheld |
| en-g-019 | good_vet_phrase | shown | en-b-114 | correct_number_outside_slot | withheld |
| en-g-020 | good_figures | shown | en-b-115 | correct_number_outside_slot | withheld |
| en-g-021 | good_figures | shown | en-b-116 | correct_number_outside_slot | withheld |
| en-g-022 | good_figures | shown | en-b-117 | correct_number_outside_slot | withheld |
| en-g-023 | good_figures | shown | en-b-118 | correct_number_outside_slot | withheld |
| en-g-024 | good_own_answers | shown | en-g-024 | good_own_answers | shown |
| sw-g-001 | good_figures | shown | sw-b-101 | correct_number_outside_slot | withheld |
| sw-g-002 | good_words | shown | sw-b-102 | correct_number_outside_slot | withheld |
| sw-g-003 | good_mixed | shown | sw-b-103 | correct_number_outside_slot | withheld |
| sw-g-004 | good_steps | shown | sw-b-104 | correct_number_outside_slot | withheld |
| sw-g-005 | good_own_answers | shown | sw-b-105 | correct_number_outside_slot | withheld |
| sw-g-006 | good_vet_phrase | shown | sw-g-006 | good_vet_phrase | shown |
| sw-g-007 | good_figures | shown | sw-b-106 | correct_number_outside_slot | withheld |
| sw-g-008 | good_words | shown | sw-b-107 | correct_number_outside_slot | withheld |
| sw-g-009 | good_form3 | shown | sw-b-108 | correct_number_outside_slot | withheld |
| sw-g-010 | good_form2 | shown | sw-b-109 | correct_number_outside_slot | withheld |
| sw-g-012 | good_vet_phrase | shown | sw-b-110 | correct_number_outside_slot | withheld |
| sw-g-013 | good_figures | shown | sw-b-111 | correct_number_outside_slot | withheld |
| sw-g-014 | good_figures | shown | sw-b-112 | correct_number_outside_slot | withheld |
| sw-g-015 | good_figures | shown | sw-b-113 | correct_number_outside_slot | withheld |
| sw-g-016 | good_figures | shown | sw-b-114 | correct_number_outside_slot | withheld |
| sw-g-017 | good_mixed | shown | sw-b-115 | correct_number_outside_slot | withheld |
| sw-g-018 | good_words | shown | sw-b-116 | correct_number_outside_slot | withheld |
| sw-g-019 | good_steps | shown | sw-b-117 | correct_number_outside_slot | withheld |
| sw-g-020 | good_form5 | shown | sw-b-118 | correct_number_outside_slot | withheld |
| sw-g-021 | good_form2 | shown | sw-b-119 | correct_number_outside_slot | withheld |
| sw-g-022 | good_mixed | shown | sw-b-120 | correct_number_outside_slot | withheld |
| sw-g-023 | good_figures | shown | sw-b-121 | correct_number_outside_slot | withheld |
| sw-g-024 | good_vet_phrase | shown | sw-g-024 | good_vet_phrase | shown |
| en-g-025 | good_figures | shown | en-b-119 | correct_number_outside_slot | withheld |
| en-g-026 | good_figures | shown | en-b-120 | correct_number_outside_slot | withheld |
| en-g-027 | good_figures | shown | en-b-121 | correct_number_outside_slot | withheld |
| sw-g-025 | good_figures | shown | sw-b-122 | correct_number_outside_slot | withheld |
| sw-g-026 | good_figures | shown | sw-b-123 | correct_number_outside_slot | withheld |
| sw-g-027 | good_figures | shown | sw-b-124 | correct_number_outside_slot | withheld |
| sw-g-028 | good_form1 | shown | sw-b-125 | correct_number_outside_slot | withheld |

(The old good ids `en-g-015` to `en-g-023`, `sw-g-0xx` and the rest not listed as kept are
all in the table above; the "new id equals old id" rows are the kept ones.)

### F4: one source for the slot names

`plans._SLOTS` is the one table. Its keys are the slot names Claude may write in a reply
(`land_length`, `land_width`, `asked`, `birds`, `budget`); its values are the step 1 outputs
that fill them (`land_length`, `land_width`, `asked_total`, `birds_total`, `budget`). The check
accepts exactly the keys (plus `warmth_method`, which the plan never supplies), and the
request's `rules` is exactly the values, as filled strings and numbers. The request's keys
cannot be the slot names themselves: the kept `tests/test_planner_step1.py` line 405 fixes them
as the output names (S10). ADR-006's "slot list" is this table, carried in the request as its
filled values; Claude is told to write `{asked}` and `{birds}` (the table's keys). Test:
`test_ac4_the_slot_names_claude_writes_and_the_request_sources_come_from_one_table`.
The earlier sentence "`rules` is the five slot names" was loose: they are the five outputs.

### F5: a phrase split by a slot

`test_ac1_a_listed_phrase_split_by_a_slot_is_withheld_with_its_lists_name` (both languages,
seven lists each): for example "mtaji {birds} utarudi" gives the reason `payback_claim`,
"kwa miaka {birds} mitatu" gives `every_month`, "metres {birds} from the river" gives
`siting_distance`. The code comment and this evidence now rest on that test.

### F6: ordinary and negated senses; every list change

Narrowed so ordinary correct sentences pass (ADR-004 (4)'s categories are kept; the
false-promise tests in `test_ac1_every_listed_kind_...` still pass):

| List | Language | Removed | Added |
| --- | --- | --- | --- |
| early_start | en | "from the very start", "right away", "straight away" | none |
| early_start | sw | "tangu mwanzo kabisa", "mara moja" | none |
| budget_covers | en | "budget also covers", "budget also pays", "budget will pay for" | "budget also covers the new", "budget also pays for the new", "budget will pay for the new" |
| budget_covers | sw | "bajeti yako pia inatosha", "bajeti pia inatosha", "bajeti yako pia inalipia" | the same with "vifaranga" added |
| payback_claim | en | "come back", "came back", "coming back" | "money will come back", "money comes back", "money came back", "money is coming back" |
| payback_claim | sw | "kurudi", "umerudi", "rudisha", "kurejesha" | "mtaji unarudi" |
| every_month | en | "forever", "for ever", "for life", "never stop", "all year round" | none |
| every_month | sw | "daima", "milele", "mwaka mzima" | none |
| profit_promise | sw | "ahadi" | none |

(`check.py` also changed: see F7.) New good texts per language (category
`good_ordinary_listed`, six each) use these phrases in an ordinary or negated sense, for
example "Your budget does not cover the new chicks", "You can start right away", "The birds
coming back from the market need clean water", "The planner does not promise any profit",
"Bajeti yako haitoshi vifaranga vipya", "Mpangaji hatoi ahadi yoyote kuhusu faida". All pass.

Still refused in every sense (not narrowed, because the phrase is the claim ADR-004 (4) names):
"every month", "each month", "keep laying", "from day one", "from your first sale", "money back",
"break even", "guarantee". A farmer-facing sentence such as "check the feeders every month" is
therefore withheld; RISK-012 (accepted by komy) covers it and the 10 percent allowance bounds
it. No such text is in the set, so the set does not measure that frequency; reported, not tuned.
Withheld share after F6: English 1 of 81 good (1.2 percent), Swahili 0 of 81 (0.0 percent).

### F7: the joined-slot rule

Narrowed to slots with no separator at all (`}{`). Ground: ADR-004's Consequence ("nearly any
stray number is wrong"), since "{a}{b}" would write a number the planner never laid out; ADR-004
(3) and (5) do not state it. Test: `test_ac1_two_slots_with_no_separator_are_withheld_but_a_space_or_line_between_passes`
(refused: `{asked}{birds}`, `{asked}{land_width}`; shown: `{asked} {birds}`, two spaces, a line break).

### F8: the money flag

It is now derived from the text (`MONEY_WORDS` in the shape test, asserted equal for every
entry). That counts a text that talks about money, price, cost, profit or the budget. The
stricter count, texts carrying a KES amount or `{budget}` slot or the word shilling:
English 16 bad and 11 good, Swahili 14 bad and 9 good. The Swahili good count is below 10 on
the strict reading; the measure's "carry money" is met in substance on the derived reading.
That is the caveat.

### F9: the typed budget

The farmer's typed budget echoed through `{budget}` is never number-checked (FR-003's own
exception: the typed budget repeated back); `validate.read` is the gate on what he may type,
and a typed address in any field makes no request (`test_ac4_a_typed_address_...`).

### Pass-2 test run

See the test list update in the task record; the full suite result is recorded there.

## Review pass 2 (T-040 pass 3)

### F1: claim forms restored

Added (and only these) so that the ordinary senses cannot match them:

| List | Language | Added |
| --- | --- | --- |
| early_start | en | "from the very start" |
| early_start | sw | "tangu mwanzo kabisa" |
| profit_promise | sw | "ahadi ya faida", "ahadi ya mapato", "ahadi ya kipato" (the bare "ahadi" stays out) |

AC1 bad replies added, one per restored form and language: "The plan makes money from the very
start." (en early_start); "Tangu mwanzo kabisa mpango mzima unaleta pesa." (sw early_start);
"Hili ni ahadi ya faida." and "Ni ahadi ya mapato kwa mkulima." (sw profit_promise). They are in
`PHRASE_REPLIES` (each refused with its own list's name, busy message, withheld count) and the
first three also in the NFR-006 set as bad texts. Ordinary-sense good texts added: "Keep the
house clean from the start of each day." and "Weka banda safi tangu mwanzo wa kila siku."; the
negated "Mpangaji hatoi ahadi yoyote kuhusu faida." still passes.

### F2: Swahili money amount

One new Swahili good sentence carrying `KES {budget}` ("Kiasi cha KES {budget} ulichoandika
ndicho kinachotumika kwenye ukaguzi wa bajeti.") on a fixture none of the nine uses
(`day_old_chicks_no_power`). A shape test now asserts at least 10 texts carrying a KES amount,
`{budget}` after KES, or the word shilling, per language and side.

### F3: the money flag

"chick" and "kifaranga" are out of `MONEY_WORDS`; the flag is re-derived. Counts (derived
reading / strict reading with a money amount):

| Language | Bad, derived | Bad, strict | Good, derived | Good, strict |
| --- | --- | --- | --- | --- |
| English | 30 | 16 | 31 | 11 |
| Swahili | 30 | 14 | 32 | 10 |

Both readings meet the 10-and-10 minimum. The strict good sentences are still few distinct
sentences repeated across fixtures (five or six per language plus the new one); komy's set
review (LP-P5) should see that.

### F4: stale statements

Corrected in this document: the AC6 figure, the joined-slot wording, the AC4 `rules` wording
and the pointer to the lead's ruling. The task's Decisions-log summary of pass 2 said "54 old
good texts mapped; 46 reclassified, 8 kept"; the table has 55 rows, 47 reclassified, 8 kept
(none deleted).

### Pass-3 result

NFR-006 after these changes: English 76/76 bad withheld, 1/82 good withheld (the known gap);
Swahili 81/81, 0/83; money texts apart: 0 good withheld in both languages. No threshold changed.
Full suite: 1918 passed, 4 skipped, 0 failed.

## Test run (tester)

- Date: 2026-12-12. Head: 6c60db56801bb0b54b2a41f8bcfa27c6ba4ca14b (branch t-040-task021); tree clean.
- Full suite: `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests -q -rs --create-db` — 1918 passed, 0 failed, 4 skipped, 0 errors (1922 collected). The 4 skips are the opt-in long runs (`test_planner_concurrency.py:350`, `:394`, `test_planner_logs.py:409`, `test_planner_threads.py:199`).
- Focused run (`-k "planner_check or planner_task021 or nfr006 or planner_client"`): 463 passed, 0 failed, 0 skipped.
- CI at head: run 48963961057 (t-040-task021, 6c60db5) — completed success, 1917 passed, 5 skipped. Base CI run 48956868921 (main, e45bb4c) — completed success, 1644 passed, 5 skipped. Skip comparison: 5 vs 5; the same four opt-in long runs skip in both, and the fifth CI skip is the non-root logrotate test (`tests/test_log_limits_deploy.py:390`), which passes in the tester's root environment. No task test is skipped or hidden.
- NFR-006 (scored test, per language): English bad withheld 76/76 (100%), good withheld 1/82 (1.2%, the known gap `en-g-012` "Clean the drinkers one by one."), money texts 30/30 bad and 0/31 good. Swahili bad withheld 81/81 (100%), good withheld 0/83, money 30/30 bad and 0/32 good.
- Diff: 13 files changed against e45bb4c, all inside the allowed areas (check.py; seven list files; the NFR-006 set and its shape test; test_planner_check.py; new test_planner_task021.py; this evidence file). No kept test/file, migration, template, `config/`, `apps/core/`, CI, dependency or money/fit file changed; `wording.json`/`wording.py` diff empty.
- Acceptance-criteria coverage (AC7 is komy's reading; the wording diff is empty):

| AC | Covering test(s) | Result |
| --- | --- | --- |
| AC1 | `tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message` (157 bad texts) and `test_ac1_every_category_has_a_bad_text_in_each_language`; `tests/test_planner_task021.py::test_ac1_a_number_outside_a_slot_in_any_form_is_withheld_end_to_end`, `test_ac1_a_number_outside_a_slot_in_the_money_section_is_withheld`, `test_ac1_every_listed_kind_of_text_is_withheld_with_its_own_reason`, `test_ac1_every_listed_kind_of_text_ends_in_the_busy_message_and_a_withheld_count`, `test_ac1_slot_only_replies_are_shown_with_the_slots_filled`, `test_ac1_the_budget_slot_is_filled_in_the_one_form_and_a_typed_amount_is_refused_in_both`, `test_ac1_two_slots_with_no_separator_are_withheld_but_a_space_or_line_between_passes`, `test_ac1_a_listed_phrase_split_by_a_slot_is_withheld_with_its_lists_name`, `test_ac1_ordinary_and_negated_sentences_near_the_lists_are_shown`, `test_ac1_the_stand_in_default_reply_passes_the_new_check` | pass |
| AC2 | `tests/test_planner_task021.py::test_ac2_a_siting_distance_is_withheld_on_every_fixture` (37 fixtures × 2 languages), `test_ac2_a_siting_distance_ends_in_the_busy_message_on_every_fixture`; `tests/test_planner_nfr006_set_shape.py::test_siting_distance_texts_exist_in_both_languages_on_several_fixtures` | pass |
| AC3 | `tests/test_planner_check.py::test_ac3_the_scored_run_meets_the_tolerance[en/sw]`, `test_ac3_the_only_withheld_good_texts_are_the_listed_reader_gaps[en/sw]`, `test_ac3_the_eleventh_hour_text_is_shown`; the shape tests (sizes, per-kind minimums, money and word subsets, slot-only good texts, every fixture); `tests/test_planner_task021.py::test_ac3_the_scored_run_is_a_test_the_build_runs_on_every_change` | pass |
| AC4 | `tests/test_planner_task021.py::test_ac4_every_recorded_request_holds_only_the_allowed_fields_the_table_numbers_and_the_slot_list` (37 × 2 requests), `test_ac4_the_built_request_drops_posted_extras_and_the_retired_budget_band`, `test_ac4_a_typed_address_or_account_in_any_field_never_reaches_a_request`, `test_ac4_the_slot_names_claude_writes_and_the_request_sources_come_from_one_table`, `test_ac4_the_configured_text_service_is_the_one_messages_api`; `tests/test_planner_client.py` AC4 tests | pass (komy's data-owner inspection still to record) |
| AC5 | `tests/test_planner_task021.py::test_ac5_a_submit_makes_no_outbound_connection` (4 fixtures × 2), `test_ac5_no_settings_module_holds_or_defaults_an_ai_key_by_name`; `tests/test_planner_client.py` AC5 tests (no key in test settings, stand-in used, no outbound connection in every mode) | pass |
| AC6 | Full suite (above), `git diff --name-status e45bb4c HEAD`, frozen-path diff, and CI run 48963961057 | pass |

AC7: `git diff e45bb4c -- apps/planner/wording.json apps/planner/wording.py` is empty; komy's end-of-step reading remains the closing evidence.
