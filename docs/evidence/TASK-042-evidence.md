# TASK-042 (T-071) evidence: the reviewed word lists as data, and the money mark

Base: main 162f377 (TASK-041 merged). Made-up text only (CON-004). No real entry is offered or filed; the three new lists ship empty.

## 1. Each file's fields

The five reviewed lists are `apps/planner/lists/allow_list.json`, `safe_phrases.json`, `time_words.json`, `ordinal_phrases.json`, `trigger_list.json`. Each keeps the old keys `approval`, `en`, `sw` (so `check._ALLOW`, `check._words` and the other kept names work as before) and gains `entries`. An entry holds:

| Field | Meaning |
| --- | --- |
| `words` | the entry's words, exactly as in `en` or `sw` |
| `language` | `en` or `sw` |
| `match_kind` | `whole_word` or `word_part` |
| `reference` | komy's approval reference: `by`, `date`, `record` (his words or the record id) |
| `group` (trigger list only) | `health`, `money`, `restocking`, `laying_end`, `short_form` |
| `mark` (ordinal phrases only) | `phrase` or `step_opener` |

### What the build enforces on a reference

An entry passes only if all of these hold; the refusal names the file, the entry and the part that failed:

- `reference.by` is exactly `komy` (any other text, blank, or a missing field fails).
- `reference.date` is a real calendar date written YYYY-MM-DD (for example 2026-12-18; 2026-02-30 fails).
- `reference.record` is at least 12 characters once trimmed and holds none of these whole words, case ignored: TODO, TBD, TBA, n/a, na, x (any run of x), placeholder, made-up (or made up), test, testing, unknown, none, null, fixme, dummy, sample, fake, lorem.
- In `allow_list.json` and `safe_phrases.json` the match kind must be `whole_word` (those lists are matched by whole words only); `word_part` is refused there.

The build cannot tell whether a well-formed record is true: it checks the shape, not the history. Whether a record really cites komy's words stays a human review. A file that is not a JSON object, or whose `entries` is not a list, is refused by name.

`en` and `sw` must equal the entries' words per language, in order (checked). The guard is `apps/planner/list_review.py` (build side only; no running page reads it, `check.py` and `plans.py` are unchanged).

## 2. References given to existing entries (words unchanged)

| Entries | Reference | Source |
| --- | --- | --- |
| "at once", "mara moja" | Q-106 (komy 2026-12-06) and Q-184 (komy 2026-12-18), as ADR-004 (3a) names them | MANIFEST.md Q-106, Q-184 |
| 13 T-069 entries | T-069 proposal row E1 to E4, E6 to E14, approved by komy 2026-12-18; spec approval 2026-12-18; "Merge t-069" (PR 56, merge 372a70f) | T-069 task record |
| 11 safe phrases | T-067 spec approval by komy 2026-12-17; "Merge T-067" 2026-12-18 (PR 55, merge 2b70b12); Q-197 2026-12-18; approved as one list | T-067 task record, MANIFEST.md Q-197 |

komy accepted these references as written (2026-12-18). "one another" stays absent. The existing `approval` notes and statuses ("unchecked") are untouched.

## 3. Fingerprints (sha256 of each file's bytes)

| File | Old (162f377) | New |
| --- | --- | --- |
| allow_list.json | bf7f421439bbb65729d3b142d065d4ec51050f881bbee2432f7e6bae4107e84c | d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d |
| safe_phrases.json | 412f2f0ef73bd36e5be330ccb258aaa66dc8dc3e14a53ede0f42aea81ddc4860 | 2620feaee7ecc7bf918998574ee17220432c35187817d2373a4f2bc6d51d9aec |
| time_words.json | (new) | 861b3ac00fc8883df1f8efe8618d35057430f07942807c6181c246530f85116d |
| ordinal_phrases.json | (new) | 30a7090a98839dac124096894c2dd0f12d14f90d1004fe348381a7604dc31c9f |
| trigger_list.json | (new) | 37d320ef5cdec981798f014cf67f26aec5e3d496da53398ef4a2858e6cbbdb07 |

All five are pinned in `tests/test_planner_t071_reviewed_lists.py`; the scored NFR-006 run is in the same build run (`tests/test_planner_check.py`).

## 4. Existing test lines changed (pin value only; property: a reviewed list changes only as a reviewed step)

| Line | Change | Covered now by |
| --- | --- | --- |
| tests/test_planner_task026.py 225 | `ALLOW_LIST_FINGERPRINT` to the new allow-list fingerprint | the same test, and `test_ac3_*` in the new file |
| tests/test_planner_t067_safe_phrases.py 30 | `SAFE_PHRASES_FINGERPRINT` to the new safe-phrase fingerprint | the same test, and `test_ac3_*` |
| tests/test_planner_t070_one_reading_rule.py 306, 307 | the two pin values to the same new fingerprints (komy allowed 2026-12-18) | the same test, and `test_ac3_*` |

No other existing line changed.

## 5. The slot list and each slot's money mark

The slot list is `plans._SLOTS` (unchanged), shared by step 1 and step 2, plus the check-only name `warmth_method`. The mark is in a separate structure (`list_review.slot_list`, `slot_marks`), derived from the filling source; a source the build cannot classify counts as money.

| Slot | Filled from | Source kind | Money |
| --- | --- | --- | --- |
| land_length | step 1 output land_length | land_measure | no |
| land_width | step 1 output land_width | land_measure | no |
| asked | step 1 output asked_total | bird_count | no |
| birds | step 1 output birds_total | bird_count | no |
| budget | the typed budget | typed_budget | yes |
| warmth_method | a name from a table text | table_text | no (proposal, see below) |

Proposals for the lead (design is silent, S9): (a) `warmth_method` is marked not money because it is a way of warming named from a table text, never an amount; marking it money would only withhold more once TASK-043 reads the mark. (b) "Unclassifiable" means any source not in `SOURCE_KINDS`, or an output key not in `OUTPUT_SOURCES`; both count as money. (c) A money slot may fill only as `three_case`, `two_ended` or `typed` (the figure the farmer typed, which is the budget slot); `single_case` and `single_price` fail the build, and so does a fill the build does not know. The real list has no price, cost, income, profit, payback, restock, money-still-needed or month slot, so those marks are proven with made-up slot lists (tests `test_ac5_*`).

## 6. Overlap listing for made-up offers

| Offered (made-up) | For list | Listed words |
| --- | --- | --- |
| "first dose" | ordinal_phrases | dose (held by the dose list) |
| "in the end" | ordinal_phrases | none |
| "pay back soon" | allow_list | pay, back (held by payback_claim) |

The ordinal list is not counted as "another list": an ordinal phrase holds an ordinal by design, and the build already refuses an ordinal in the allow-list. The lead confirmed this reading (reviewer finding 2). The phrase path reads text the same way the token path does (the text, then its hyphen-joined twin, as `check._seen`).

Carried to TASK-046 (reviewer finding 7): the safe-phrase list takes an entry holding an ordinal without a build refusal, because the packet's AC2 asks for that refusal on the allow-list only. It is a question for komy when real entries are offered.

## 7. Results

Full suite at the head (throwaway local PostgreSQL, planner switch off, no key): 5705 passed, 6 skipped, 0 failed (pytest summary line: "5705 passed, 6 skipped in 1955.63s (0:32:35)") (local environment; CI counted 7 skipped at T-070's head). The new file holds 154 tests. The three new lists' notes now say plainly they are shipped empty, not test copies (reviewer finding 5); this changed their pins only. The scored NFR-006 run: en bad withheld 158/158, good withheld 0/111; sw bad withheld 143/143, good withheld 0/105. Every one of the 517 set texts has the same withheld or shown result as at 162f377. `plans.py`, `client.py`, `check.py`, both instruction texts and the request are untouched (empty diff).
