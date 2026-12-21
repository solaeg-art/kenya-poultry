# TASK-044 (T-073) evidence: the check returns its first refusal reason in the fixed order, gives tests and the VER-039 run what they need, keeps nothing in the live planner, and leaves Claude's instructions unchanged

Base: main eea4f49 (TASK-043 merged; the move from the packet's Base-sha 372a70f is the merges of TASK-041, TASK-042 and TASK-043, PRs 57, 58 and 59, not drift). Made-up text only (CON-004); no real Claude reply was tested; no key, no network. No real list entry was added, offered or filed (S8): the eighteen shipped list files and the four old pin lines are untouched.

## 1. What changed

Only `apps/planner/check.py` in the code (plus new tests, this file and three old-test lines, section 5).

| Part of ADR-004 "Outcome and reasons" | Where |
| --- | --- |
| The thirteen reasons, in the design's order | `REASONS`: layout, unlisted_slot, ordinal, entry_across_a_line, number, promise, payback_or_timing_claim, structural, siting, warmth, medicine_or_dose, banned_term, lone_value |
| Each word-list rule as its own reason (the `violations` list names are unchanged and map to the reasons) | `_REASON_OF` (payback, budget-covers, every-month and early-start lists give payback_or_timing_claim; medicine, vaccine-product, dose and diagnosis lists give medicine_or_dose) |
| The first reason that applies, across all sections | `refusal_report` (and `refusal_reason`, which returns its reason) |
| The reporting rule "entry across a line" | `_section_reasons`: the same entries matched with one line break allowed (`_across`) are only used to see whether a refused ordinal or number would have been taken out; the text stays withheld |
| Caller data for an (a) refusal: the ordinal and its neighbouring word (English: after it; Swahili: before the concord) | `Report.ordinal`, `Report.neighbour` (`_neighbour`) |
| Caller data for a shown reply: each passed ordinal with its time word | `Report.passed` (`Judged.timings`) |
| The lone-value reason, raised only by the fill step | `fill_sections(..., slots=None)` raises `Unparsed(..., "lone_value")` for a slot whose fill is a single case or a single price; the real slot list holds none |

Kept names and shapes: `violations` keeps its list shape and list names (it gained optional `directory`, `marks` and a private `_into`); `check_reply` still raises `Unparsed` and `Withheld`; `judge_ordinals`, `ordinal_subreason`, `parse`, `fill_sections` keep their call forms (optional arguments added at the end); the reason strings "layout", "unlisted_slot", "ordinal" and "number" are unchanged.

Choices where the design is silent (spec Open questions 2 to 5, planner defaults confirmed by the lead):

- Reason names as above; `refusal_reason` still returns one string; the caller data comes from one additive function, `refusal_report`, returning a `Report(reason, ordinal_reason, ordinal, neighbour, passed)`.
- A refusing character is "layout" (parse). A slot of an unknown name or one the plan does not supply is "unlisted_slot", before any content reason. The lone value is last.
- "Entry across a line" covers the entries taken out for the ordinal judgement and the number read: the allow-list, ordinal phrases and step openers. The safe phrases never take out an ordinal or a number, so a promise split across a line stays "promise" (AC2). It is reported when a refused ordinal or number lies inside an entry that matches only across a line break; if the text also holds another, real number, the earlier reason in the order still wins (entry across a line comes before number, after ordinal).
- The neighbouring word is the next word in the same sentence: no slot and no sentence end between, none when there is none on that side; only an (a) refusal carries it.
- The lone-value check reads the made-up slot list through the new `slots=` argument; the real list is read through `list_review.slot_list()`. `plans.py`, `views.py` and the money step are untouched.
- T-072 reviewer finding 4 ("kila" before an unapproved time word is (a), not (b)): left as T-072 recorded it (spec decision), no AC needs a change.

## 2. One made-up reply per reason, caller data, order (AC1 to AC3)

The full tables (made-up replies, the made-up test list of `tests/planner_t072_madeup_lists.py`, a made-up allow-list entry "once the" and a made-up slot list with a single-case slot) are in claude30 `evidence/I002-SLICE017-T044/case-tables.md`, produced by calling `check.refusal_report`. In short: every one of the thirteen reasons is returned for its own made-up reply in English and Swahili where the reason has a Swahili reply; each ordinal sub-reason (a) to (d) has its reply in both languages and (e) has one per language with a made-up list whose gate is closed; two-fault replies return the earlier reason. Caller data: "Collect the first eggs." returns (a), "first", "eggs"; "Kusanya mayai ya kwanza." returns (a), "kwanza", "mayai"; "Sell your broilers in the fourth week." returns passed ("fourth", "week"); a reply with no ordinal returns none. The tests are `tests/test_planner_t073_refusal_reasons.py` (AC1 to AC3 sections).

## 3. Storage search result (AC4)

`test_ac4_withheld_and_shown_replies_leave_no_reason_ordinal_word_or_reply_text` runs four made-up withheld replies (an ordinal, a number, a promise, a structural word, each holding a made-up marker word) and one shown reply through step 1, and a withheld and a good attempt through step 2, on the stand-in with the test database. Result: each withheld reply shows the busy message, adds one to the withheld count and creates no plan row; the live path calls none of `refusal_report`, `refusal_reason`, `judge_ordinals`, `ordinal_subreason` (a spy counts 0 calls); the plan row's columns are those of the base and its text is exactly the shown plan; no table row, captured log line, back-office page (`/komy/planner/`, `/komy/refusals/`, `/komy/`) or file written during the run holds a reason name, an ordinal, a neighbouring word, the marker word or any withheld reply text. A source search also shows none of `views.py`, `plans.py`, `backoffice.py`, `jobs.py`, `client.py`, `standin.py` names the reporting functions. Limit: the shown plan's own text stays in its plan row, as it always did.

## 4. Instructions unchanged (AC5)

`AI_INSTRUCTIONS` (sha256 1bb9f8c2f06988f2640a0213ae4cf8eccbca31ea568404f73c5feebca3672752), `STEP2_INSTRUCTIONS` (ae36c3413eec36d1719c8c4987cf0d359952488b27574e5719c83b4eb3668a10) and the request built for the made-up plan "fr002_example" (en 0cde67a3718418d7aeb30a207cc2ff2e9851a3810114b371f5825720cb94e3be, sw 229f655f6f527283ca0215d87a3a193b238a23935cbda7b7c78324cb83329ecf) have the same hash at 372a70f (Base-sha) and at eea4f49 and at the head; `git diff 372a70f -- apps/planner/client.py` is empty. The test pins the hashes, and shows them unchanged after a made-up list change (a different list folder and a made-up allow-list entry).

## 5. Old-test lines changed (and only these)

| File and line (at eea4f49) | Property it served | Change | Test that now covers it |
| --- | --- | --- | --- |
| `tests/test_planner_task026.py` 94 to 124 (the table `REASON_REPLIES`, its parametrisation over `check.REASONS`, the five-reasons assertion at 123 to 124) | One reply per reason, in both languages, withheld with the busy message, one withheld count, no row; the reason list is the design's | The table holds a reply for each reason the shipped lists can reach (every earlier reply stays: the former "listed_word_or_phrase" reply is now "medicine_or_dose"; seven reasons added, each with an English and a Swahili reply); the two reasons that need made-up data (entry_across_a_line, lone_value) are named in `NEEDS_MADE_UP_DATA` and skipped there; the assertion is the thirteen reasons in the design's order (the test function is renamed accordingly) | The same test for eleven reasons; `test_ac1_one_reply_per_reason_returns_exactly_that_reason` and the lone-value and entry tests in `tests/test_planner_t073_refusal_reasons.py` |
| `tests/test_planner_task026.py` 205 | The Swahili dose-list reply "Safisha vinyago mara moja kwa siku." is refused | The expected reason "listed_word_or_phrase" is now "medicine_or_dose" (the same text, still withheld) | The same line; the grouped-reasons test in the new file |
| `tests/test_planner_t070_one_reading_rule.py` 258 (komy's allowance, "Allow that line", value only) | A safe phrase split by a line break is not set aside and the promise is read | The expected reason "listed_word_or_phrase" is now "promise" (the same texts, still withheld) | The same line; AC2 in the new file |

No other existing test line changed: `git diff eea4f49 --stat` lists exactly `apps/planner/check.py`, these two old test files (two hunks and one hunk), this file and the new test file.

## 6. Outcomes and reasons of the 517 NFR-006 texts against eea4f49

Text by text (`outcomes-eea4f49.json` and `outcomes-head.json` in claude30 `evidence/I002-SLICE017-T044/`): no text changes outcome (shown or withheld). Scored: English bad 158 of 158 withheld, good 0 of 111 withheld; Swahili bad 143 of 143 withheld, good 0 of 105 withheld. Reasons that changed, all of withheld texts and all as the packet requires: 110 "listed_word_or_phrase" become the specific rule (21 medicine_or_dose, 21 promise, 17 payback_or_timing_claim, 17 structural, 16 siting, 12 warmth, 6 banned_term; AC1); 9 "number" become "entry_across_a_line" (the T-069 trap texts en-t069-b-015 to -020 and sw-t069-b-004 to -006, each an allow-list entry split by a line break; AC2). Every other reason is identical. A reply is shown exactly when its reason is None, for all 517 (also asserted by `test_ac6_with_the_shipped_lists_every_outcome_of_the_nfr006_set_agrees_with_its_reason`).

## 7. Full suite

Full suite at the branch head `t-073-refusal-reasons` (from eea4f49), throwaway local PostgreSQL, `--create-db`, planner switch at its default: **6047 passed, 0 failed, 6 skipped** (T-072's local run: 5970 passed, 6 skipped; the 77 more are the new test file's cases; CI counts 7 skipped, an environment difference settled in T-070). The log ends with pytest's own summary line (claude30 `evidence/I002-SLICE017-T044/full-suite.log`). An earlier full run of the same branch had one failure, the kept test `tests/test_planner_t067_safe_phrases.py::test_the_safe_phrase_step_reads_the_promise_search_only`, which reads the source of `violations`; the logic was put back inside `violations` (so no kept test line changes) and the whole suite was run again.
