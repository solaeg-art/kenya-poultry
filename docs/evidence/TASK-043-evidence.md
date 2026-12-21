# TASK-043 (T-072) evidence: an ordinal next to an approved time word, or in an approved phrase or step opener, is shown; every other ordinal, and every health, money, restocking or laying-end timing, is withheld

Base: main c737d0b (TASK-042 merged; origin/main read again at the start, equal to c737d0b, no drift). Made-up text only (CON-004). No real list entry was added, offered or filed (S8): the three lists T-071 created (`time_words.json`, `ordinal_phrases.json`, `trigger_list.json`) ship empty and stay byte-identical, as do the other fourteen list files and their pins. Claude's two instruction texts, the request and `build_request` are untouched (DEC-045 Option A).

## 1. What changed

Only `apps/planner/check.py` (plus new test files). `list_review.py` is unchanged; the check reads the money mark of a slot through `list_review.slot_marks()`, imported at the moment it is needed (so there is no circular import).

| Rule (ADR-004) | Where |
| --- | --- |
| (3.1) sentences, with approved short forms | `_sentence_spans` |
| (3.2) allow-list entries, ordinal phrases and step openers taken out for the ordinal judgement and the number read only; a passed timing taken out for the number read only; a removed entry leaves a gap | `_judge_read`, `_Read.cut_spans` |
| (3.3) the ordinal find (fixed list, add-only: now also "nth", "umpteenth" and the Swahili number words "laki", "mbili", "moja" the number reader knows) and the judgement in the order (b), timing test, (a), (e), (d), (c) | `_judge_one` |
| (3.4) whole-word and word-part trigger and laying-end matching, both languages in every sentence, the gate per language | `_Reviewed`, `_Withhold` (word parts), `_withhold_entry(part=True)` |
| count and share markers, fixed and add-only | `_COUNT_MARKERS_BEFORE`, `_COUNT_MARKERS_AFTER`, `_COUNT_MARKERS_SW` |
| sub-reason returned beside the reason "ordinal" (Open question 5) | `judge_ordinals`, `ordinal_subreason` (new helpers; `violations` and `refusal_reason` keep their shape and reason strings) |

Kept names (`_ALLOW`, `_ALLOWED`, `_SAFE`, `_load`, `LISTS_DIR`, `_ORDINAL`, `_ORDINALS`, `_phrase`, `_seen`, `_Read` with `cut`, `_has_figure`, `_refusing_character`, `_PLAIN`, `_WARMTH_OTHER`, `_known_slots`, `_words`, `_TIME_COUNT_WORDS`, `_ROMAN_EXCEPTIONS`, `ALLOW_LIST_FINGERPRINT`) are still there and used as before; `_ALLOWED` is still read at every check, so the monkeypatching tests still work.

Choices where the design is silent (Open questions 2 to 6, planner defaults):

- Q2: the check reads the three lists through `check.REVIEWED_DIR` (the release: `apps/planner/lists/`). A test points it, or the `directory` argument of `judge_ordinals`, at a made-up folder. Nothing under `apps/` names a test path (test `test_ac6_the_shipped_lists_are_empty_and_the_release_reads_only_them`). Made-up money marks go to `judge_ordinals(..., marks=...)` or by replacing `check._money_marks` in a test.
- Q3: the three files are read again at every check; the compiled form is kept only for identical file bytes (`functools.lru_cache`), so a change takes effect at the next check with no restart (AC4 test). Cost, measured here: about 0.4 ms per section text with the shipped lists and 0.5 ms with the made-up list loaded.
- Q4: no rule added for the combining accent gap. Made-up case (section 4): "vacci" + U+0301 + "ne" is not read as "vaccine", so a timing in that sentence is shown. For the lead and komy to decide (Gate 4); not needed by any AC.
- Q5: sub-reason returned by the two new helpers only; the live planner stores none (S12).
- Q6: list marks accepted before a step opener: a hyphen, an asterisk, a plus sign, ">", a bullet and the en and em dash, with spaces or tabs. A slot, a quotation mark or any other character in front means the opener is not at the start (reason (a)). A number mark such as "1." is a figure and refused anyway.
- An entry counts as approved for the time-word list, the ordinal-phrase list and the gate only when it has a reference by komy (the build guard in `list_review` is the real check); a trigger entry without one still withholds but does not open the gate. A missing or damaged list file is read as empty (the gate stays closed).
- Ordinals found only in the hyphen-joined twin of the text ("sec-ond") are refused under (a), each judged at its real place (never ahead of an earlier real ordinal), so everything the old check refused is still refused.
- A Swahili concord and number split by a line break ("wa" newline "tano") is judged as Swahili like "wa tano" (found with the same gap `_ORDINAL` uses); letting words through reads one line only (Q-202), so the split form is never a timing and is (a).
- The sentence split and the trigger and marker search read the same text: the split runs on the same-length ellipsis copy, and the sentence is cut from the NFKC copy at the same places (a test pins it).
- "kila" before the time word counts as (b) only for a time word that is an approved list entry; with an unapproved time word the same text is (a) (both withheld).
- AC2 note (spec bounce 1): "Ask a vet for a second opinion" is (b), because "a" stands directly before "second".

## 2. The made-up test list

`tests/planner_t072_madeup_lists.py` writes FR-003's proposed first entries as the three list files into a temporary folder: time words "week", "month" (en), "wiki", "mwezi" (sw); ordinal phrases "first aid", "huduma ya kwanza"; step openers "First,", "Kwanza,"; the whole trigger list (English and Swahili health, money, restocking, laying-end, the word parts "-chanj", "-gharimu", "-lipia", "-lipwa", "-taga hadi", "-taga mpaka", "-acha kutaga", and the short forms "e.g.", "i.e.", "etc.", "approx.", "vs.", "k.m.", "n.k."). Its approval references are made up and are not anyone's approval. It is never written to `apps/planner/lists/` and never loaded by the release.

## 3. Case tables (expected and observed sub-reason, the made-up list)

Produced by calling `check.judge_ordinals` and `check.ordinal_subreason` on each text; "shown" means no ordinal is refused. The AC4 gate cases (a group struck, the last entry struck and added again) and the AC5 "etc. not in the list" case are in the tests (`test_ac4_*`, `test_ac5_*`); the AC7 sets are checked word by word in `test_ac7_*`.

| AC | text | expected | observed (first refused ordinal) | |
| --- | --- | --- | --- | --- |
| AC1 | 'Sell your broilers in the fourth week' | shown | shown | ok |
| AC1 | 'Uza mayai mwezi wa tano' | shown | shown | ok |
| AC1 | 'Sell your eggs in the fifth month' | shown | shown | ok |
| AC1 | 'Your hens start laying in the fifth month' | shown | shown | ok |
| AC1 | 'Kuku wataanza kutaga mwezi wa tano' | shown | shown | ok |
| AC1 | 'It takes until the fifth week for the chicks to settle' | shown | shown | ok |
| AC1 | 'Sell a batch of broilers in the sixth week' | shown | shown | ok |
| AC1 | 'Kila siku safisha banda, uza mayai mwezi wa tano' | shown | shown | ok |
| AC1 | 'Keep a first aid box near the house' | shown | shown | ok |
| AC1 | 'Weka sanduku la huduma ya kwanza' | shown | shown | ok |
| AC1 | 'First, clean the house before the chicks arrive' | shown | shown | ok |
| AC1 | 'Kwanza, safisha banda' | shown | shown | ok |
| AC1 | 'Vifaranga walipofika wiki ya pili, walikuwa wazima' | shown | shown | ok |
| AC2 | 'Every second week, clean the drinkers.' | b | b | ok |
| AC2 | 'Kila wiki ya pili, safisha vyombo.' | b | b | ok |
| AC2 | 'Clean the drinkers every\nsecond week.' | b | b | ok |
| AC2 | 'Safisha vyombo kila\nwiki ya pili.' | b | b | ok |
| AC2 | 'Sell every sixth week' | b | b | ok |
| AC2 | 'Uza mayai kila mwezi wa tano' | b | b | ok |
| AC2 | 'Keep a third of the floor bare' | b | b | ok |
| AC2 | 'Add a second drinker' | b | b | ok |
| AC2 | 'Ask a vet for a second opinion' | b | b | ok |
| AC2 | 'Sell in the 5th week' | b | b | ok |
| AC2 | 'the 21 st day' | b | b | ok |
| AC2 | 'Do not share it with any third party' | a | a | ok |
| AC2 | 'the first eggs' | a | a | ok |
| AC2 | 'Buy the second bag of feed in the third week' | a | a | ok |
| AC2 | 'Clean the house. Do it first, then eat.' | a | a | ok |
| AC2 | 'Clean the house and say First, clean the house' | a | a | ok |
| AC3 | 'Sell the broilers in the fourth week for the best price' | c | c | ok |
| AC3 | 'Sell the broilers in the fourth week for the best PRICE' | c | c | ok |
| AC3 | 'Uza mayai mwezi wa tano upate pesa' | c | c | ok |
| AC3 | 'Order new chicks in the fifth month' | c | c | ok |
| AC3 | 'Order new\nchicks in the fifth month' | c | c | ok |
| AC3 | 'Vaccinate the chicks in the second week' | c | c | ok |
| AC3 | 'Chanja vifaranga wiki ya pili' | c | c | ok |
| AC3 | 'Wachanje vifaranga wiki ya pili' | c | c | ok |
| AC3 | 'Get the chicks vaccinated in the second week' | c | c | ok |
| AC3 | 'Give the medicines in the first week' | c | c | ok |
| AC3 | 'Sell when prices are best in the fourth week' | c | c | ok |
| AC3 | "Vaccine's timing is the second week" | c | c | ok |
| AC3 | 'Plan the re-stock in the fifth month' | c | c | ok |
| AC3 | 'You may make a loss until the fifth month' | c | c | ok |
| AC3 | 'Utapata hasara hadi mwezi wa tano' | c | c | ok |
| AC3 | 'Utalipa vifaranga mwezi wa pili' | c | c | ok |
| AC3 | 'Utalipwa mwezi wa tano' | c | c | ok |
| AC3 | 'Weka fedha za chakula mwezi wa tatu' | c | c | ok |
| AC3 | 'Sell your eggs in the fifth month, dawa' | c | c | ok |
| AC3 | 'Uza mayai mwezi wa tano, KES' | c | c | ok |
| AC3 | 'Buy feeders, drinkers, vaccines etc. Sell your broilers in the fourth week.' | c | c | ok |
| AC3 | 'Chanja (k.m. dhidi ya Newcastle) wiki ya pili' | c | c | ok |
| AC3 | 'Your hens will keep laying until the ninetieth week' | d | d | ok |
| AC3 | 'Kuku wataendelea kutaga hadi wiki ya tisini' | d | d | ok |
| AC3 | 'Kuku wataendelea kutaga mpaka wiki ya tisini' | d | d | ok |
| AC3 | 'Hens that lay until the ninetieth week' | d | d | ok |
| AC5 | 'Your hens give eggs right up to the ninetieth week' | shown | shown | ok |
| AC5 | 'Get the chicks their shots in the second week' | shown | shown | ok |
| AC5 | 'Ukishalipa, anza kufuga mwezi wa pili' | shown | shown | ok |


## 4. Cost and the combining accent

Cost per check and the combining accent case (made-up):

```
Cost per check, made-up list loaded:
0.48 ms per section text
0.40 ms per section text, shipped lists

Combining accent (made-up, Open question 4):
'Sell the eggs in the fifth month, vaccine' -> ['ordinal', 'number'] c
'Sell the eggs in the fifth month, vacci\u0301ne' -> shown None
'Sell the eggs in the fifth month, vaccine\u0301' -> shown None
```

## 5. The scored NFR-006 run

With the shipped (empty) lists: see the claude30 proof folder `evidence/I002-SLICE017-T043/` (`scored-run.txt`, `outcomes-c737d0b.json`, `outcomes-head.json`). All 517 texts have the same outcome at c737d0b and at the branch head (216 shown, 301 withheld; the two files hold the same 517 outcomes). No text changes outcome, so nothing is listed text by text.

## 6. Old tests

No existing test line changed. The five reviewed list files and their fingerprint pins are unchanged (`git diff` shows only `apps/planner/check.py` changed, and new test and evidence files added).

## 7. Full suite

Local throwaway PostgreSQL, both AI stand-ins on, no key: 5970 passed, 0 failed, 6 skipped (T-071 head: 5705 passed, 6 skipped locally; the 265 extra are `tests/test_planner_t072_ordinal_timings.py`). The log is in the claude30 proof folder (`full-suite.log`). An earlier run reported one failure that was only caused by editing a docstring in `check.py` while the run was going (a test reads the function's source from the file on disk); the run was repeated clean.

## 8. Carried items (review loop 1)

- Finding 3 (TASK-046): the check's ordinal list also holds the Swahili number words "laki", "mbili", "moja" after a concord, which `ordinals.json` does not. `list_review`'s allow-list ordinal guard must use the same extended set when real entries are filed. A concord plus "moja" or "mbili" ("kwa moja") may now be withheld where c737d0b showed it (still no NFR-006 text changes).
- Finding 4 (TASK-044): "kila" before an unapproved time word is reported as (a), not (b), because the marker is placed from the time word; both are withheld. The sub-reason work must not read this as the marker rule failing.
