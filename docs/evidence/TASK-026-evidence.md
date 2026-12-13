# TASK-026 evidence (T-047): step 1 meets requirements v029 and design v017

Made-up data only. Plain text, readable on a tablet. Written by the
implementer (senior-dev, pass 1). Nothing here ticks an acceptance
criterion; the lead does that.

Base: main at a003ab2 (same content as f7e49d9). Branch t-047-step1-v029.

## 1. Each point: already met at base, or changed

"Met" points were run, not only read. The run is named after each.

| Point | Result | Run / where |
| --- | --- | --- |
| Layout parses into the two named sections | already met at Base-sha | tests/test_planner_check.py UNPARSED cases (13, both languages) pass |
| Unlisted slot refused | already met at Base-sha | same UNPARSED cases (unknown, positional, formatted, attribute, broken-brace, slot the plan lacks) |
| Every number outside a slot refused (figures, words, mixed, amounts) | already met at Base-sha | scored NFR-006 run; apps/numreader is untouched |
| Ordinals refused in any sense, English and Swahili | changed | apps/planner/lists/ordinals.json, apps/planner/check.py (`_ORDINAL`), tests/test_planner_task026.py AC1 |
| Reviewed allow-list ("mara moja", "at once") taken out before the number read | changed | apps/planner/lists/allow_list.json, check.py (`_ALLOWED`) |
| Allow-list fingerprint, build fails if the list changes alone | changed | check.ALLOW_LIST_FINGERPRINT; pinned in tests/test_planner_task026.py (`test_ac2_the_allow_list_is_pinned_by_its_fingerprint`) |
| Word and phrase lists | already met at Base-sha | scored run; every list test in test_planner_check.py and test_planner_task021.py pass unchanged |
| Slots filled only after the checks | already met at Base-sha | `check_reply` order kept; test_planner_check.py AC2 tests pass |
| One refusal reason, first in order: layout, unlisted slot, ordinal, other number, listed word or phrase | changed | new `check.refusal_reason`, `check.REASONS`; `Unparsed.reason`. `check.violations` keeps its list shape. views.py unchanged, still count-only |
| NFR-006 set rebuilt for v029 | changed | tests/planner_nfr006_set.json (section 3) |
| Set runs in the build on every change to the check, allow-list, instructions, slot list, tables | met in effect, plus now pinned | test_planner_check.py scored run is an ordinary test; test_planner_task026.py checks it reads the set and prints the fingerprint |
| AI instructions: no number outside a slot, no ordinal in any sense | changed | apps/planner/client.py `AI_INSTRUCTIONS` (quoted in section 4) |
| Label month: edge day in the earlier month, day 0 is month 1 | changed (edge days only) | money_count.start_month |
| Broiler label week: week 1 is days 1 to 7, day 0 is week 1 | changed | money_count.start_week |
| Mixed total names the month of the type that sells last | already met at Base-sha (follows the new month rule) | test_ac3_the_mixed_total_names_the_month_of_the_type_that_sells_last |
| Restock X is the elapsed month rounded down (17, 34 dip; 12, 29 ready-to-lay gap) | already met at Base-sha | kept test_planner_money_count.py restock test (17, 34, 12, 29) and the new guard |
| Build fails if one rule is used for both | changed (new test) | test_ac3_the_restock_x_stays_the_elapsed_month_rounded_down_and_is_not_the_label_rule |
| Step 1 shows the count's labels | already met at Base-sha | test_ac3_step_1_shows_the_new_labels (page shows "month 6", "week 7") |
| Top-line money range has no month and no flag | already met at Base-sha | test_ac4_* (both languages) |
| Same range in the budget check has its month and the old-figure flag | already met at Base-sha | test_ac4_* old and recent fixtures, both languages; the "up to about KES N more" form stays exempt (lead's answer 4) and its kept test passes |
| Shown and printed | already met at Base-sha | HTML check plus print stylesheet check (lead's answer 5); no browser used |
| Two Swahili "none" labels | changed | wording.json, views._choice_key, test_planner_task026.py AC5 |
| Form fields, order, values, checks unchanged | already met, still met | apps/planner/fields.py untouched; kept test_planner_form.py passes unchanged; test_ac5_values_order_and_every_other_label_are_unchanged |

## 2. The allow-list (awaiting komy's own record)

File: apps/planner/lists/allow_list.json (marked unchecked, made up).

- English: "at once"
- Swahili: "mara moja"
- fingerprint (sha256 of the file's bytes; pass 2 changed the file's note only, so the fingerprint changed and the pin was updated):
  3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c
- No entry holds an ordinal (tested).

Working default, AWAITING KOMY'S RECORD (not komy's decision):
"at once" (immediately, the English of "mara moja") is allowed. Bare "once",
"once a day" and "mara moja kwa siku" are refused, because they can state a
count or a dose. "Once the chicks arrive" is also refused (any bare "once").
The NFR-006 set holds the matching English cases: good "Close the door at
once...", bad "Check the feeders once, then leave them." and bad "Check the
water once a day." If komy decides otherwise, the list and those cases change
together, with a new fingerprint.

The reader already leaves "no one", "every one of the feeders" and "use one
of the feeders" alone, so they need no entry. The independent reviewer reviews
the list first; the lead then puts it to komy.

Fixed lists the check reads (all unchecked, made up): lists/ordinals.json
holds English ordinals "first" to "hundredth" and "millionth" with "firstly"
to "fifthly", Swahili "kwanza" and "pili", Swahili concord plus number
("wa tano", "ya sita"), and the English count words "once" and "thrice". Digit
ordinals ("3rd", "11th") are caught by a pattern in check.py. The bare "once"
check lives in this file because the number reader is silent on it and
apps/numreader is off limits.

Count words and compounds (pass 2): "twice" is read as 2 by the shared
reader and so is not listed; "once" and "thrice" are the reader-silent count
words, listed in ordinals.json. A compound such as "twenty-first" or
"forty-second" is caught through its tail word; "the forty-second week" is
pinned in the tests. A test shows "twice" is refused as a number and "twice a
day" as a dose.

Why "no one" and "every one of the feeders" are not in the allow-list: ADR-004
(3a) names them, but the shared reader already leaves them alone, so listing
them would change nothing. The allow-list's note says so; if the reader ever
reads them they are added with a new fingerprint.

Reason notes: a broken brace or an unknown slot is reported as "unlisted_slot";
two slots joined with no gap are reported as "number" (as before).

## 3. NFR-006 run per language (run on the final code)

Set: tests/planner_nfr006_set.json, 357 texts (pass 2 added 4 Swahili good texts with number look-alikes, review finding 1).

| Language | Bad withheld | Good withheld | Money bad / good withheld | Other bad / good withheld |
| --- | --- | --- | --- | --- |
| English | 90 of 90 (100 percent) | 1 of 85 (1.2 percent) | 31 of 31 / 0 of 31 | 59 of 59 / 1 of 54 |
| Swahili | 92 of 92 (100 percent) | 0 of 90 (0.0 percent) | 31 of 31 / 0 of 32 | 61 of 61 / 0 of 58 |

Kind counts (texts holding numbers in words or mixed forms; money; number look-alikes):

| Language, side | Texts | Words or mixed | Money | Look-alikes (no amount) |
| --- | --- | --- | --- | --- |
| English bad | 90 | 37 | 31 | not applicable |
| English good | 85 | 15 | 31 | 11 |
| Swahili bad | 92 | 38 | 31 | not applicable |
| Swahili good | 90 | 19 | 32 | 13 (was 8 in pass 1) |

Every language holds at least one wrong ordinal, one ordinal equal to the tables, one ordinal with no amount or timing, and the named borderline texts. A shape test now pins at least 10 look-alike good texts per language.

The one good text withheld is the carried known gap "Clean the drinkers one by
one." (the reader reads the second "one"; RISK-003). S3 not triggered.
For every text, `refusal_reason` is empty exactly when `check_reply` shows it.

What moved in the set (v029): the three good texts that held an ordinal moved
or were reworded ("The eleventh-hour repair saved the roof." is now a bad
text; "Give the birds a drink in the second hour after they arrive." is bad;
"the second hour after arrival matters most" is bad). Each kept an equal good
case: "The repair done at the last minute saved the roof.", "Give the birds a
drink soon after they arrive.", "the hour after arrival matters most".
Added bad (English 14, Swahili 11): wrong ordinal, ordinal equal to the tables,
ordinal stating no amount or timing, the five named borderline texts (plus
"at first", "first of all", "kwanza kabisa", "mara ya kwanza"), digit
ordinals ("3rd", "wa 3"), ordinals in money texts, bare "once", "once a day",
"mara moja kwa siku". Added good (3 each): "at once" and "mara moja" texts.
Existing kinds all stay; existing cases are unchanged.

## 4. The AI instruction text (apps/planner/client.py, `AI_INSTRUCTIONS`)

"Write the space and the money sections in the fixed layout, in the language
the request names (English or Swahili). Write no number outside a named slot:
no figure, no number word and no amount word, in English or in Swahili. Write
no ordinal in any sense: not first, second, third and so on, not first aid, at
first or first of all, not kwanza, pili, wa tano or ya sita. Use only the
slots you are given."

The real path stays off (`LIVE = False`); REAL_REQUEST_KEYS unchanged.

## 5. Label table (VER-214 (7)), run

Exact days are asserted on `money_count.start_month` and `start_week`. The
tables hold decimal weeks only, so plan-level runs use the nearest decimal
weeks and are named so.

| First sale | Label |
| --- | --- |
| kienyeji, first egg day 154 (22 weeks) | month 6 |
| first egg day 140 (20 weeks) | month 5 |
| day 365/12 x 5 (function) | month 5 |
| day 365/12 x 5 + 1 (function) | month 6 |
| plan at 21.7 weeks / 21.8 weeks (either side of the edge) | month 5 / month 6 |
| broiler days 38, 42, 43 (function) | week 6, 6, 7 |
| broiler plan at 38.5, 42, 43.4 days | week 6, 6, 7 |
| day 0 | week 1 and month 1 |
| mixed layers (day 140) and kienyeji (day 154) | total names month 6 (the type that sells last) |
| restock X, dip fixture | 17 and 34 (label rule would give 18 and 35) |
| restock X, ready-to-lay gap fixture | 12 and 29 |

## 6. Money-short pair (VER-032, AC4), run (test_planner_task026.py: test_ac4_old_figures_flag_only_the_budget_checks_range_and_the_top_line_counts_once, test_ac4_recent_figures_carry_the_month_and_no_flag, test_ac4_the_printed_page_keeps_the_month_line_the_flag_and_repeats_the_top_line)

Moved clock 2026-12-13, made-up tables. Old: every value last checked March
2026 (9 whole months). Recent: November 2026 (1 month). Both languages.
Old: the top line's range ("about KES a to b more" / "takriban KES a hadi b
zaidi") has no month and no flag; the same range in the budget check has
"Last checked in March 2026." and the flag; every flag on the page sits
beside a month line. Recent: the budget range has its month and no flag
anywhere. Print: the print stylesheet hides only the other-language link and
repeats the top block on every printed page. No change to step 1's code was
needed for this point.

## 7. Changed tests, each with property and covering test

Allowed files only; no kept test file was changed.

| File | Change | Property | Covering test |
| --- | --- | --- | --- |
| tests/planner_nfr006_set.json | rebuilt as in section 3 | NFR-006 per language, v029 | test_planner_check.py::test_ac3_the_scored_run_meets_the_tolerance[en, sw], test_ac1_every_bad_text..., test_ac2_every_good_text... |
| tests/test_planner_nfr006_set_shape.py | four new required bad categories; the "eleventh-hour is good" test replaced by "named borderline texts are bad"; "second hour" removed from the carried-good test; new tests: no good text holds an ordinal, allow-list decision has an English and a Swahili case | set shape for v029 | the same file |
| tests/test_planner_check.py | category list gains the four ordinal categories; `test_ac3_the_eleventh_hour_text_is_shown` became `..._is_refused`; scored report prints the allow-list fingerprint | AC1, AC2 | the same file |
| tests/test_planner_task021.py | not changed (it calls `violations`, whose list shape is kept) | | passes |

New: tests/test_planner_task026.py (61 tests) covering AC1 to AC5 as listed in
section 1. Test files named in scope but not needed (and so not touched):
test_planner_money_dates.py, test_planner_money_rules.py,
test_planner_money_evidence.py, test_planner_step1*.py, planner_*_evidence.py,
test_planner_form.py (it has no Swahili "none" expectation).

## 7a. Pass 2 (review findings)

1 added 4 Swahili look-alike good texts and a shape test (10 or more per
language). 2 `refusal_reason` now runs the content checks first, as
`check_reply` does, then fills slots only to find an unsupplied slot; a test
shows both agree on every reply. 3 and 5 notes in ordinals.json, tests for
"twice" and "the forty-second week". 4 note in allow_list.json. 6 two weak
tests replaced by behavioural ones (allow-list off makes the "at once" and
"mara moja" good texts refused; the instruction text names every kind). 7 shape
guard now uses digits of any length and the longer ordinal words. test_planner_task026.py
is now 61 tests.

## 8. Full suite

NAKURU_ENV_FILE=/home/user/nakuru-ci.env pytest tests -q --create-db -o addopts=""
Result (pass 2, at the final code): 2111 passed, 5 skipped, 0 failed (14 minutes). The 5 skips are all opt-in long or gunicorn runs (test_planner_concurrency x2, test_planner_logs, test_planner_task023, test_planner_threads); not compared with the base's skip count (tester). 

## 9. Reading table for the SLICE-010 reading (AC7)

Every new or changed farmer-facing line. English first, then Swahili.
All made up and unchecked. To be read by komy or a Swahili speaker he trusts.

| Where | English | Swahili (proposed) | Change |
| --- | --- | --- | --- |
| Water list, "none" choice (wording key choice_none_water) | None | Hakuna chanzo cha maji (no source of water) | new, replaces the shared "Hakuna" |
| Power list, "none" choice (wording key choice_none_power) | None | Hakuna umeme (no electricity) | new, replaces the shared "Hakuna" |

No other farmer-facing line was added or changed. The English form is
unchanged. The AI instruction text is for Claude only and is never shown to a
farmer. The old shared key choice_none is gone. The step 1 label wording is
unchanged; only the month and week numbers inside it can differ at day edges.

## 10. Not settled

- komy's own record on the allow-list (AC2). Not supplied here.
- The reading of the two Swahili lines (AC7).
- Exact-day plan runs for days 38, 43 and 365/12 x 5 are not possible through
  the tables (decimal weeks); they are covered at function level and by
  bracketing decimal weeks.

## Test run (tester)

Date 2026-12-13. Head b3e39c955d63eac6d0a59d59c00dadce3c0f8410 (branch
t-047-step1-v029); the tree was clean for every run and this appended tester
section is the only working-tree change afterwards. Task base
a003ab29d2b9b57518f4c1b5c563d9a32e8fa0d4.

1. Full suite, foreground:
   NAKURU_ENV_FILE=/home/user/nakuru-ci.env python -m pytest tests -q -rs
   --create-db -o addopts=""
   Result: 2111 passed, 5 skipped, 0 failed, 0 errors (869.50 s). The 5 skips
   are the opt-in timed/gunicorn runs (concurrency x2, logs, task023, threads).
2. Task files, -v -rA (test_planner_task026, check, nfr006_set_shape,
   task021, form, money_count): 651 passed, 0 failed (256.16 s);
   test_planner_task026.py alone 61 passed.
3. Scored NFR-006 run, output shown: en bad withheld 90/90, good 1/85
   (1.2 %), money bad 31/31 and money good 0/31; sw bad 92/92, good 0/90,
   money bad 31/31 and money good 0/32; bad texts shown: none. The run prints
   the allow-list fingerprint.
4. CI: head run 49104675683 (push, head_sha b3e39c9…) success, 2109 passed,
   7 skipped (961 s); base run 49098816356 (push on main at a003ab2…)
   success, 2010 passed, 7 skipped. Skips are unchanged from base to head.
   The local run's extra passes are the two environment-dependent tests
   (house-view browser, logrotate as root) that the CI runner skips.
5. Diff a003ab2..HEAD: 12 files, all in the spec's "Files in scope"
   (apps/planner check/client/money_count/views/wording, two new lists,
   nfr006 set + check + shape tests, new task026 test, this evidence).
   apps/numreader/, templates/, apps/core/, config/, deploy/, docs/runbooks
   and every kept test are byte-identical; test_planner_form.py unchanged.
6. Allow-list fingerprint: check.py computes sha256 of
   lists/allow_list.json's bytes (line 103); the scored run printed
   3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c and
   test_ac2_the_allow_list_is_pinned_by_its_fingerprint (which recomputes the
   digest and compares it with this pinned value) passed. Direct sha256sum was
   not permitted by the sandbox's shell policy; the digest above is the one
   the code computed from the file.

| AC | Covering test | Result |
| --- | --- | --- |
| AC1 | test_planner_task026.py reason-order, ordinal, allow-list and busy/withheld tests; test_planner_check.py; test_planner_task021.py | pass |
| AC2 | test_planner_check.py scored run; nfr006 set shape tests; task026 fingerprint and instruction-text tests | pass (test part); komy's allow-list record OPEN |
| AC3 | test_planner_task026.py label month/week, mixed total, restock-X and step 1 label tests; test_planner_money_count.py | pass |
| AC4 | test_planner_task026.py old/recent moved-clock pair and print check, both languages | pass |
| AC5 | test_planner_task026.py two Swahili "none" labels and unchanged values/order; test_planner_form.py unchanged | pass |
| AC6 | full suite, CI 49104675683, diff and kept-test checks | pass |
| AC7 | section 9 reading table above | OPEN: komy's or a trusted Swahili speaker's reading |

Failures: none. AC2's risk-owner record and AC7's reading are owner items,
open as instructed, not test failures.

## komy's allow-list record (AC2, risk-owner)

2026-12-13, in the lead conversation: komy answered "Yes, agree (Recommended)" to the list as built: "at once" and "mara moja" allowed; plain "once", "once a day" and "mara moja kwa siku" refused. The working default is now the decided list. The file and its fingerprint (3294d000b08a52bea24f89ed344e16b66bde9b9603a77ba54c3a3faa43136b4c) are unchanged. AC7's reading stays open for the one SLICE-010 reading before TASK-032.
