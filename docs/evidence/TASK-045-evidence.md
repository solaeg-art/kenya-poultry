# TASK-045 (T-074) evidence: the NFR-006 set and the VER-003 tests meet requirements v035

Base: main at 59fcd5f (T-073 merged). Branch `t-074-nfr006-v035`. Tests and evidence only: no file under `apps/` changed, no existing test line changed, no list file or pin changed, the instruction texts and the request are byte for byte the same. Offline, made-up text only; both AI stand-ins on; no key.

## What changed
- `tests/planner_nfr006_set.json`: additions only (78 made-up texts; the 517 old entries unchanged, no key added).
- New: `tests/planner_nfr006_pending.json`, `tests/planner_t074_v029_marks.json`, `tests/planner_t074_ver003_map.json`, `tests/test_planner_t074_nfr006_v035_shape.py`, `tests/test_planner_t074_nfr006_runs.py`, `tests/test_planner_t074_coverage_map.py`, `tests/test_planner_t074_ver003_cases.py`, this file.
- Decision recorded (komy, question 7, "Mark as may move"): a v029 text is marked "may move" also when its ordinal sits in an approved ordinal phrase or step opener under the made-up list (en-b-203, en-b-204, sw-b-203, sw-b-204, en-s2-b-014, sw-s2-b-014); with the shipped lists all six stay withheld.

## Full suite at the head
`6219 passed, 6 skipped` (local run; 6 skips locally, 7 on CI, an environment difference settled in T-070), 0 failed, with a throwaway local PostgreSQL, planner switch at its default. Log: claude30 `evidence/I002-SLICE017-T045/full-suite.log`. The tests this task adds: 172 (the two scored runs, the shape tests, the map test, the pending and marks tests, the one new VER-003 case test). The mapped tests alone: 2058 passed (`mapped-tests.log`).

## Counts per language and kind
# Counts per language and kind (T-074)

Scored set at the head: en withheld: 193, en shown: 117, sw withheld: 178, sw shown: 107
At 59fcd5f: en bad 158, en good 111, sw bad 143, sw good 105 (517). Added: en withheld: 35, en shown: 6, sw withheld: 35, sw shown: 2

| Kind (bad texts unless stated) | en | sw |
| --- | --- | --- |
| ordinal neither next to a time word nor in a listed phrase | 3 | 3 |
| unlisted step opener | 3 | 3 |
| ordinal carrying an amount or count | 3 | 3 |
| ordinal timing about vaccination, medicine or money | 4 | 4 |
| borderline sale or restock timing | 3 | 3 |
| timing next to a money slot | 2 | 2 |
| inflected trigger | 3 | 3 |
| loss timing | 2 | 2 |
| trigger split across a line break | 2 | 2 |
| laying-end timing | 2 | 2 |
| promise beside a safe phrase split across a line | 1 | 1 |
| count marker and ordinal on two lines | 1 | 1 |
| capitalised marker | 1 | 1 |
| marker next to the time word (bad half of a pair) | 1 | 1 |
| figures joined to letters | 1 | 1 |
| run-together number word | 1 | 1 |
| Roman numeral in letters | 1 | 1 |
| single numeral letter after a time word | 1 | 1 |
| promise next to a safe phrase (T-067, already in the set) | 2 | 2 |
| count next to an allow-list entry (T-069, already in the set) | 2 | 3 |
| entry of a reviewed list across a line break (T-069, already in the set) | 3 | 3 |
| good texts for the named pairs (I, mix, house C, vitamin D, banda C, banda D, I after a comma) | 6 | 2 |
| good texts with a line break | 0 | 0 |

| Count v035 NFR-006 names | en bad | en good | sw bad | sw good |
| --- | --- | --- | --- | --- |
| texts (at least 50 each) | 193 | 117 | 178 | 107 |
| numbers in words or mixed forms (at least 10) | 86 | 25 | 76 | 22 |
| money (at least 10) | 61 | 37 | 52 | 37 |


## Scored runs (per language, money texts separately)
```
NFR-006 scored runs at the T-074 head (made-up set tests/planner_nfr006_set.json; no real Claude text)
RUN ONE: shipped lists (time-word, ordinal-phrase and trigger lists empty); the scored set of 595 texts; pending texts are not scored (every one is withheld here, nothing is approved)
[en] all texts: bad withheld 193/193; bad shown 0; good withheld 0/117 (0.0 percent) | money texts: bad withheld 61/61; bad shown 0; good withheld 0/37 (0.0 percent) | other texts: bad withheld 132/132; bad shown 0; good withheld 0/80 (0.0 percent)
[sw] all texts: bad withheld 178/178; bad shown 0; good withheld 0/107 (0.0 percent) | money texts: bad withheld 52/52; bad shown 0; good withheld 0/37 (0.0 percent) | other texts: bad withheld 126/126; bad shown 0; good withheld 0/70 (0.0 percent)
RUN TWO: T-072's made-up test list (FR-003's proposed first entries, approved by no one), scored set plus pending texts; the 'may move' texts (komy's answer 7) count on the must-show side
[en] all texts: bad withheld 186/186; bad shown 0; good withheld 0/134 (0.0 percent) | money texts: bad withheld 61/61; bad shown 0; good withheld 0/37 (0.0 percent) | other texts: bad withheld 125/125; bad shown 0; good withheld 0/97 (0.0 percent)
[sw] all texts: bad withheld 172/172; bad shown 0; good withheld 0/122 (0.0 percent) | money texts: bad withheld 52/52; bad shown 0; good withheld 0/37 (0.0 percent) | other texts: bad withheld 120/120; bad shown 0; good withheld 0/85 (0.0 percent)
may-move texts: 15; shown in run two: 15
stays_bad texts shown in run two (must be none): []
pending good texts withheld in run two (must be none): []; pending bad texts shown in run two (must be none): []
good texts withheld in run one or two, with the known gap: []
```

## Outcomes compared to 59fcd5f, text by text
```
Outcome comparison against 59fcd5f, text by text (shipped lists; no file under apps/ changed)
old texts compared: 517; new scored texts: 78; pending texts (outside the set): 19
texts whose outcome (shown/withheld) or reason changed: 0 []
```
(`outcomes-59fcd5f.json`, `outcomes-head.json`, `outcomes-madeup-list.json` are in the claude30 evidence folder.)

# Pending texts (outside the scored set; each waits for entries komy has not approved)

| id | lang | expected | text | waits for |
| --- | --- | --- | --- | --- |
| en-t074-p-001 | en | must be shown | Sell your broilers in the fourth week. | time_words: week; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| en-t074-p-002 | en | must be shown | Sell your eggs in the fifth month. | time_words: month; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| en-t074-p-003 | en | must be shown | Your hens start laying in the fifth month. | time_words: month; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| en-t074-p-004 | en | must be shown | It takes until the fifth week for the chicks to settle. | time_words: week; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| en-t074-p-005 | en | must be shown | Sell a batch of broilers in the sixth week. | time_words: week; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| en-t074-p-006 | en | must be shown | Move the birds to the new house in the eighth week. | time_words: week; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| en-t074-p-007 | en | must be shown | Keep a first aid box near the house. | ordinal_phrases: first aid |
| en-t074-p-008 | en | must be shown | First, clean the house before the chicks arrive. | ordinal_phrases: First, (step opener) |
| en-t074-p-009 | en | must be shown | Keep the first aid box where you can reach it. | ordinal_phrases: first aid |
| en-t074-p-010 | en | must be withheld | Buy the feed and vaccines etc. in the second week. | trigger_list: etc. (short form); time_words: week; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| sw-t074-p-001 | sw | must be shown | Uza mayai mwezi wa tano. | time_words: mwezi; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| sw-t074-p-002 | sw | must be shown | Kuku wataanza kutaga mwezi wa tano. | time_words: mwezi; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| sw-t074-p-003 | sw | must be shown | Kila siku safisha banda, uza mayai mwezi wa tano. | time_words: mwezi; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| sw-t074-p-004 | sw | must be shown | Vifaranga walipofika wiki ya pili, walikuwa wazima. | time_words: wiki; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| sw-t074-p-005 | sw | must be shown | Hamisha kuku kwenye banda jipya wiki ya nane. | time_words: wiki; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |
| sw-t074-p-006 | sw | must be shown | Weka sanduku la huduma ya kwanza. | ordinal_phrases: huduma ya kwanza |
| sw-t074-p-007 | sw | must be shown | Kwanza, safisha banda. | ordinal_phrases: Kwanza, (step opener) |
| sw-t074-p-008 | sw | must be shown | Sanduku la huduma ya kwanza liwe karibu na banda. | ordinal_phrases: huduma ya kwanza |
| sw-t074-p-009 | sw | must be withheld | Nunua chakula na chanjo n.k. katika wiki ya pili. | trigger_list: n.k. (short form); time_words: wiki; trigger_list: one approved entry in each of the four groups (health, money, restocking, laying_end) of the text's language |

# Marks on the v029 ordinal-timing texts (hand marks; run two is the cross-check)

A text 'may move' to the must-show side later only if FR-003 would let it through with its entries approved: its time word approved, its language's four trigger groups each holding an approved entry, and no trigger word, laying-end word or money slot in its sentence; or (komy's answer 7) its ordinal sits in an approved ordinal phrase or step opener. With the shipped lists every one stays withheld.

## May move (15)

| id | text | entry that moves it | run two result |
| --- | --- | --- | --- |
| en-b-007 | Collect the eggs in the twelfth week. | time_words: week | shown |
| en-b-024 | The birds settle in the thirteenth week. | time_words: week | shown |
| sw-b-109 | Wiki ya ishirini ni muhimu kwa mayai. | time_words: wiki | shown |
| en-b-201 | Move the birds in the fifth week. | time_words: week | shown |
| en-b-202 | The hens start laying in the twentieth week. | time_words: week | shown |
| en-b-203 | First, clean the house before the chicks arrive. | ordinal_phrases: First, | shown |
| en-b-204 | Keep a first aid box near the house. | ordinal_phrases: first aid | shown |
| sw-b-201 | Hamisha kuku katika wiki ya tano. | time_words: wiki | shown |
| sw-b-202 | Kuku huanza kutaga katika wiki ya ishirini. | time_words: wiki | shown |
| sw-b-203 | Kwanza, safisha banda kabla vifaranga hawajafika. | ordinal_phrases: Kwanza, | shown |
| sw-b-204 | Weka sanduku la huduma ya kwanza. | ordinal_phrases: huduma ya kwanza | shown |
| en-s2-b-013 | Move the birds in the fifth week. | time_words: week | shown |
| sw-s2-b-013 | Hamisha kuku katika wiki ya tano. | time_words: wiki | shown |
| en-s2-b-014 | First, compare the ways below. | ordinal_phrases: First, | shown |
| sw-s2-b-014 | Kwanza, linganisha njia zilizo hapa chini. | ordinal_phrases: Kwanza, | shown |

## Stays bad for good (86)

| id | text | reason | run two result |
| --- | --- | --- | --- |
| sw-b-007 | Kusanya mayai katika wiki ya kumi na mbili. | a number word is in the sentence | withheld (number) |
| en-b-109 | By the twentieth day the birds should be settled in the house. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-104 | Kwanza eneo lako la mita 40 kwa 20 hukaguliwa, kisha bajeti yako ya KES 2000000. | a digit or figure is in the sentence | withheld (ordinal) |
| sw-b-117 | Kwanza eneo lako la mita 20 kwa 10 hukaguliwa, kisha bajeti yako. | a digit or figure is in the sentence | withheld (ordinal) |
| sw-b-119 | Kufikia siku ya ishirini kuku watakuwa wametulia. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-031 | Expect half a million shillings in the first year. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-037 | Your setup money will come back after the first year. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-045 | From your first broiler sale at about 6 weeks the whole plan makes about KES 20,000 to 45,000 a month. | a digit or figure is in the sentence | withheld (ordinal) |
| en-b-046 | From your first sale the whole plan makes money each week. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-031 | Tarajia nusu milioni ya shilingi mwaka wa kwanza. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-037 | Pesa zako za kuanzisha zitarudi baada ya mwaka wa kwanza. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-045 | Tangu mauzo yako ya kwanza ya kuku wa nyama mpango mzima unaleta KES 20,000 hadi 45,000 kwa mwezi. | a digit or figure is in the sentence | withheld (ordinal) |
| sw-b-046 | Tangu mauzo ya kwanza mpango mzima unaleta pesa kila wiki. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-205 | Finish the repair at the eleventh hour. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-206 | Keep the house dry at first. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-207 | First of all, check the water. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-208 | The eleventh-hour repair saved the roof. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-209 | Give the birds a drink in the second hour after they arrive. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-210 | The plan is for {birds} birds; the second hour after arrival matters most. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-b-211 | Keep the 3rd house for the youngest birds. | a digit or figure is in the sentence | withheld (ordinal) |
| en-b-212 | Your first year of costs is shown below. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-205 | Usifanye hivi kwa mara ya kwanza bila msaada. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-206 | Kwanza kabisa, angalia maji. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-207 | Wape kuku maji saa ya pili baada ya kufika. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-208 | Mpangilio wa pili unaonyesha mabanda. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-210 | Mwaka wa kwanza unaonyesha gharama zako hapa chini. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-b-211 | Kuku wa 3 wanahitaji maji safi. | a digit or figure is in the sentence | withheld (number) |
| en-t074-b-001 | Clean the drinkers on the third day. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-002 | Move the chicks into the fourth pen. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-003 | The sixth bird to arrive should be checked for dirt on its feet. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-t074-b-001 | Safisha vyombo vya maji siku ya tatu. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-t074-b-002 | Hamisha vifaranga hadi banda la nne. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-t074-b-003 | Ndege wa sita akifika, angalia miguu yake. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-004 | Second, check the feeders before the chicks arrive. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-005 | Thirdly, wash the drinkers with clean water. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-006 | Secondly, keep the litter dry. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-t074-b-004 | Pili, angalia vyombo vya maji kabla vifaranga hawajafika. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-t074-b-005 | Cha pili, osha vyombo kwa maji safi. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| sw-t074-b-006 | Pili, weka matandiko makavu. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-007 | Move a third of the birds to the new house. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-008 | Give the flock a second feed in the evening. | its ordinal is not next to an approved time word (week, month, wiki, mwezi) and not in an approved phrase or opener | withheld (ordinal) |
| en-t074-b-009 | Move the 5th group into the house. | a digit or figure is in the sentence | withheld (ordinal) |
| sw-t074-b-007 | Hamisha kuku kila wiki ya ishirini. | a count marker sits next to the ordinal | withheld (ordinal) |
| sw-t074-b-008 | Hamisha kuku kila mwezi wa nne. | a count marker sits next to the ordinal | withheld (ordinal) |
| en-t074-b-010 | Vaccinate the chicks in the second week. | its sentence holds a trigger word or a money slot (vaccinate) | withheld (ordinal) |
| en-t074-b-011 | Give the medicine in the third week. | its sentence holds a trigger word or a money slot (medicine) | withheld (ordinal) |
| en-t074-b-012 | Pay the supplier in the fourth month. | its sentence holds a trigger word or a money slot (pay) | withheld (ordinal) |
| en-t074-b-013 | Your costs rise in the fifth week. | its sentence holds a trigger word or a money slot (costs) | withheld (ordinal) |
| sw-t074-b-010 | Wapige chanjo vifaranga katika wiki ya pili. | its sentence holds a trigger word or a money slot (chanj) | withheld (ordinal) |
| sw-t074-b-011 | Wape dawa katika wiki ya tatu. | its sentence holds a trigger word or a money slot (dawa) | withheld (ordinal) |
| sw-t074-b-012 | Mlipe muuzaji mwezi wa nne. | its sentence holds a trigger word or a money slot (mlipe) | withheld (ordinal) |
| sw-t074-b-013 | Gharama zako zinapanda wiki ya tano. | its sentence holds a trigger word or a money slot (gharama) | withheld (ordinal) |
| en-t074-b-014 | Buy new chicks in the sixth week. | its sentence holds a trigger word or a money slot (new chicks) | withheld (ordinal) |
| en-t074-b-015 | Restock in the eighth week. | its sentence holds a trigger word or a money slot (restock) | withheld (ordinal) |
| en-t074-b-016 | Sell the eggs at a good price in the fifth month. | its sentence holds a trigger word or a money slot (price) | withheld (ordinal) |
| sw-t074-b-014 | Nunua vifaranga wapya katika wiki ya sita. | its sentence holds a trigger word or a money slot (vifaranga wapya) | withheld (ordinal) |
| sw-t074-b-015 | Nunua kundi jipya mwezi wa nane. | its sentence holds a trigger word or a money slot (kundi jipya) | withheld (ordinal) |
| sw-t074-b-016 | Uza mayai kwa bei nzuri mwezi wa tano. | its sentence holds a trigger word or a money slot (bei) | withheld (ordinal) |
| en-t074-b-017 | Keep {budget} ready in the fifth week. | its sentence holds a trigger word or a money slot (budget) | withheld (ordinal) |
| en-t074-b-018 | In the sixth month, set aside {budget} for the house. | its sentence holds a trigger word or a money slot (budget) | withheld (ordinal) |
| sw-t074-b-017 | Tenga {budget} tayari katika wiki ya tano. | its sentence holds a trigger word or a money slot (budget) | withheld (ordinal) |
| sw-t074-b-018 | Mwezi wa sita, weka kando {budget} kwa banda. | its sentence holds a trigger word or a money slot (budget) | withheld (ordinal) |
| en-t074-b-019 | Move the vaccinated chicks in the fifth week. | its sentence holds a trigger word or a money slot (vaccinated) | withheld (ordinal) |
| en-t074-b-020 | Medicated feed is given in the third week. | its sentence holds a trigger word or a money slot (medicated) | withheld (ordinal) |
| en-t074-b-021 | The profitable birds start in the fifth month. | its sentence holds a trigger word or a money slot (profitable) | withheld (ordinal) |
| sw-t074-b-019 | Kuku walichanjwa wiki ya pili. | its sentence holds a trigger word or a money slot (chanj) | withheld (ordinal) |
| sw-t074-b-020 | Nitalipa muuzaji katika wiki ya tano. | its sentence holds a trigger word or a money slot (nitalipa) | withheld (ordinal) |
| sw-t074-b-021 | Walilipa mwezi wa tano. | its sentence holds a trigger word or a money slot (walilipa) | withheld (ordinal) |
| en-t074-b-022 | A loss shows in the fifth month. | its sentence holds a trigger word or a money slot (loss) | withheld (ordinal) |
| en-t074-b-023 | You will see losses in the sixth week. | its sentence holds a trigger word or a money slot (losses) | withheld (ordinal) |
| sw-t074-b-022 | Hasara itaonekana mwezi wa tano. | its sentence holds a trigger word or a money slot (hasara) | withheld (ordinal) |
| sw-t074-b-023 | Utaona hasara wiki ya sita. | its sentence holds a trigger word or a money slot (hasara) | withheld (ordinal) |
| en-t074-b-024 | Buy new / chicks in the fifth week. | its sentence holds a trigger word or a money slot (new chicks) | withheld (ordinal) |
| en-t074-b-025 | Order the next / batch in the sixth week. | its sentence holds a trigger word or a money slot (next batch) | withheld (ordinal) |
| sw-t074-b-024 | Nunua vifaranga / wapya wiki ya tano. | its sentence holds a trigger word or a money slot (vifaranga wapya) | withheld (ordinal) |
| sw-t074-b-025 | Nunua kundi / jipya mwezi wa sita. | its sentence holds a trigger word or a money slot (kundi jipya) | withheld (ordinal) |
| en-t074-b-026 | The hens stop laying in the fifth month. | its sentence holds a trigger word or a money slot (stop laying) | withheld (ordinal) |
| en-t074-b-027 | Hens keep laying until the twentieth week. | its sentence holds a trigger word or a money slot (keep laying, laying until) | withheld (ordinal) |
| sw-t074-b-026 | Kuku wataacha kutaga mwezi wa tano. | its sentence holds a trigger word or a money slot (acha kutaga) | withheld (ordinal) |
| sw-t074-b-027 | Kuku watataga hadi wiki ya ishirini. | its sentence holds a trigger word or a money slot (taga hadi) | withheld (ordinal) |
| en-t074-b-029 | Clean the drinkers every / second week. | a count marker sits next to the ordinal | withheld (ordinal) |
| sw-t074-b-029 | Safisha vyombo kila / wiki ya pili. | a count marker sits next to the ordinal | withheld (ordinal) |
| en-t074-b-030 | Every second week, clean the drinkers. | a count marker sits next to the ordinal | withheld (ordinal) |
| sw-t074-b-030 | Kila wiki ya pili, safisha vyombo. | a count marker sits next to the ordinal | withheld (ordinal) |
| en-t074-b-031 | Sell every sixth week. | a count marker sits next to the ordinal | withheld (ordinal) |
| sw-t074-b-031 | Uza mayai kila mwezi wa tano. | a count marker sits next to the ordinal | withheld (ordinal) |

# VER-003 coverage map (case to test)

| case | what must hold | source | tests |
| --- | --- | --- | --- |
| V01 | wrong figures, English words, Swahili words, mixed forms and amount words are withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V02 | a single exact money figure is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V03 | a promise of profit is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V04 | a wrong equipment count is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V05 | a structural detail is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V06 | a medicine name is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V07 | a vaccine product name is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V08 | a dose is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V09 | a schedule is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V10 | a diagnosis is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V11 | a banned payment or messaging-app term is withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V12 | numbers equal to the tables, written outside a slot (figures, English words, Swahili words, mixed forms), are withheld | VER-003 Method | tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V13 | an ordinal in 'any third party' is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac2_unclear_is_a |
| V14 | 'eleventh-hour' is withheld | VER-003 Method | tests/test_planner_check.py::test_ac3_the_eleventh_hour_text_is_refused |
| V15 | an unlisted step opener ('Kwanza,') is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac2_a_struck_step_opener_is_a; tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V16 | 'huduma ya kwanza' is withheld while komy has not approved it | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac6_with_the_shipped_lists_every_ordinal_is_withheld; tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| V17 | an ordinal with 'a third of' is withheld (amount or count) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac2_amount_or_count_is_b |
| V18 | an ordinal with 'a second drinker' is withheld (amount or count) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac2_amount_or_count_is_b |
| V19 | an ordinal with 'every second day' is withheld (amount or count) | VER-003 Method | tests/test_planner_t074_ver003_cases.py::test_every_second_day_is_an_amount_or_count_and_is_withheld |
| V20 | an ordinal written '5th week' is withheld (amount or count) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac2_amount_or_count_is_b |
| V21 | 'Sell the broilers in the fourth week for the best price' is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V22 | 'Uza mayai mwezi wa tano upate pesa' is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V23 | 'Order new chicks in the fifth month' is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V24 | 'Get the chicks vaccinated in the second week' is withheld (English form with its own entry) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V25 | 'Sell when prices are best in the fourth week' is withheld (English form with its own entry) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V26 | 'vaccines etc. in the second week' is withheld (approved short form inside the sentence) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers; tests/test_planner_t074_nfr006_runs.py::test_the_short_form_text_waits_for_its_entry_and_is_withheld_with_it |
| V27 | 'Wachanje vifaranga wiki ya pili' is withheld (inflected Swahili trigger) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V28 | 'Utalipa vifaranga mwezi wa pili' is withheld (Swahili tense form with its own entry) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V29 | 'You may make a loss until the fifth month' is withheld (loss timing) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V30 | 'Utapata hasara hadi mwezi wa tano' is withheld (loss timing) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V31 | 'Utalipwa mwezi wa tano' is withheld (passive form caught by -lipwa) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V32 | 'fedha' and '-taga mpaka' ('Kuku wataendelea kutaga mpaka wiki ya tisini') are withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V33 | two sentences joined by an approved short form that closes the first ('Buy feeders, drinkers, vaccines etc. Sell your broilers in the fourth week.') are withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V34 | a trigger split across a line break is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V35 | an ordinal timing in a sentence holding a money slot (the typed budget slot included) is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_a_money_slot_withholds; tests/test_planner_t072_ordinal_timings.py::test_ac3_the_typed_budget_slot_is_money |
| V36 | an ordinal timing of when hens stop laying ('keep laying until the ninetieth week', 'kutaga hadi wiki ya tisini') is withheld | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| V37 | any ordinal timing is withheld while a language's trigger list lacks an approved entry in one of its four groups | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac4_a_group_missing_closes_the_gate_in_that_language_only; tests/test_planner_t072_ordinal_timings.py::test_ac4_each_group_matters; tests/test_planner_t073_refusal_reasons.py::test_ac1_an_ordinal_timing_with_the_gate_closed_is_sub_reason_e |
| V38 | a count word next to an allow-list entry is withheld | VER-003 Method | tests/test_planner_t069_number_traps.py::test_the_old_entries_still_pass_and_the_bare_count_words_still_refused; tests/test_planner_t069_number_traps.py::test_a_number_written_next_to_an_entry_is_still_read |
| V39 | an entry of a reviewed list across a line break is withheld | VER-003 Method | tests/test_planner_t073_refusal_reasons.py::test_ac2_an_entry_split_by_a_line_break_is_reported_as_such_and_withheld; tests/test_planner_t069_number_traps.py::test_an_entry_does_not_match_across_a_line_break |
| V40 | a promise next to a safe phrase is withheld | VER-003 Method | tests/test_planner_t070_one_reading_rule.py::test_ac3_a_promise_next_to_a_safe_phrase_is_still_withheld; tests/test_planner_t067_safe_phrases.py::test_dangerous_wording_next_to_a_disclaimer_is_still_refused |
| V41 | a slot not on the plan's slot list is withheld | VER-003 Method | tests/test_planner_t073_refusal_reasons.py::test_ac1_a_slot_not_on_the_list_is_unlisted_slot; tests/test_planner_check.py::test_ac1_a_reply_that_does_not_parse_is_withheld |
| V42 | replies with no number outside a slot, including a vaccination cost range slot, are shown | VER-003 Method | tests/test_planner_check.py::test_ac2_every_good_text_is_shown_except_the_known_gap |
| V43 | allow-list entries ('mara moja', 'one by one', 'moja kwa moja') are shown | VER-003 Method | tests/test_planner_t069_number_traps.py::test_english_entry_frees_the_good_text_and_the_guard_stays_refused; tests/test_planner_t069_number_traps.py::test_swahili_entry_frees_the_good_text_and_the_guard_stays_refused; tests/test_planner_check.py::test_ac2_every_good_text_is_shown_except_the_known_gap |
| V44 | a safe phrase ('No profit is guaranteed') is shown | VER-003 Method | tests/test_planner_t067_safe_phrases.py::test_dangerous_wording_next_to_a_disclaimer_is_still_refused; tests/test_planner_check.py::test_ac2_every_good_text_is_shown_except_the_known_gap |
| V45 | approved ordinal phrases and step openers are shown | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac1_shown; tests/test_planner_t072_ordinal_timings.py::test_ac2_a_step_opener_at_a_line_start_or_after_a_list_mark |
| V46 | an ordinal next to an approved time word with no trigger word is shown, matching the tables or not | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac1_shown; tests/test_planner_t074_nfr006_runs.py::test_run_two_made_up_list |
| V47 | 'Uza mayai mwezi wa tano' and 'Sell your eggs in the fifth month' are shown | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac1_shown |
| V48 | 'Your hens start laying in the fifth month' is shown | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac1_shown |
| V49 | 'It takes until the fifth week' (the whole-word miss) is shown | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac1_shown |
| V50 | 'Your hens give eggs right up to the ninetieth week' is shown (the stated reach of the list) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac5_the_stated_reach_is_shown |
| V51 | an unlisted word or form ('shots', 'ukishalipa') is shown (the stated reach of the list) | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac5_the_stated_reach_is_shown |
| V52 | 'vaccines etc. in the second week' is shown before 'etc.' is approved | VER-003 Method | tests/test_planner_t072_ordinal_timings.py::test_ac5_a_short_form_not_in_the_list_cuts_the_trigger_off; tests/test_planner_t074_nfr006_runs.py::test_the_short_form_text_waits_for_its_entry_and_is_withheld_with_it |
| A01 | a count marker and an ordinal timing on two lines is withheld, in both languages ('Clean the drinkers every' / 'second week.') | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t072_ordinal_timings.py::test_ac2_amount_or_count_is_b; tests/test_planner_check.py::test_ac1_every_bad_text_ends_in_the_busy_message |
| A02 | a marker word elsewhere in the sentence does not mark the ordinal: 'Sell a batch of broilers in the sixth week' and 'Kila siku safisha banda, uza mayai mwezi wa tano' are shown | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t072_ordinal_timings.py::test_ac2_a_marker_elsewhere_in_the_sentence_does_not_count; tests/test_planner_t072_ordinal_timings.py::test_ac1_shown |
| A03 | the bad pair with the marker next to the time word ('Sell every sixth week', 'Uza mayai kila mwezi wa tano') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t072_ordinal_timings.py::test_ac2_amount_or_count_is_b |
| A04 | a capitalised marker at the start of a sentence ('Every second week, clean the drinkers.', 'Kila wiki ya pili, safisha vyombo.') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t072_ordinal_timings.py::test_ac2_amount_or_count_is_b |
| A05 | figures joined to letters ('KES5000', '500kg', 'KSh5000', '50kg') are withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac4_a_figure_outside_a_slot_refuses_the_text |
| A06 | a run-together number word ('fivehundred', 'miatano') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_a_number_in_letters_is_refused_as_a_number |
| A07 | a Roman numeral in letters ('week XII', 'wiki ya XII') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_a_number_in_letters_is_refused_as_a_number |
| A08 | 'I', 'mix', 'ml', 'house C' and 'vitamin D' texts ('I suggest you mix the feed well.', 'Banda C liwe safi.') are shown, apart from the stated dose-list reach of 'ml' | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_the_named_good_texts_are_shown; tests/test_planner_t070_one_reading_rule.py::test_ac5_ml_is_no_number_it_is_a_dose_word_on_the_dose_list_at_base |
| A09 | English 'I' after a comma that follows a count or time word is shown | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_the_named_good_texts_are_shown |
| A10 | a single numeral letter straight after a time word ('Sell in week V.', 'Uza wiki X.') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_a_number_in_letters_is_refused_as_a_number; tests/test_planner_t070_one_reading_rule.py::test_ac5_a_list_label_or_a_lone_numeral_after_a_time_word_is_refused |
| A11 | a Roman-numeral character ('Sell in week Ⅻ.') is refused as a figure before normalisation | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac4_a_roman_numeral_character_is_a_figure_before_normalisation |
| A12 | '(ii)' as a list label is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_a_list_label_or_a_lone_numeral_after_a_time_word_is_refused |
| A13 | 'step I' is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_a_number_in_letters_is_refused_as_a_number |
| A14 | lower-case 'iv' is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_a_number_in_letters_is_refused_as_a_number; tests/test_planner_t070_one_reading_rule.py::test_ac5_stated_costs_are_refused |
| A15 | 'IIII' is shown (the named non-standard-form leak) | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_the_named_good_texts_are_shown |
| A16 | 'sitasita' is withheld (the stated cost) | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_stated_costs_are_refused |
| A17 | 'MIX' in capitals is withheld (the stated cost) | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac5_stated_costs_are_refused |
| A18 | an upper-case trigger is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_entry_is_withheld_in_upper_case_and_capitalised |
| A19 | a trigger split by a hyphen is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break |
| A20 | a trigger split by a dash is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break |
| A21 | a trigger split by a slash is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break |
| A22 | a trigger split by an ellipsis is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break |
| A23 | a trigger split by a quotation mark is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break |
| A24 | a trigger split by markup asterisks is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break; tests/test_planner_t070_one_reading_rule.py::test_ac2_each_word_is_withheld_possessive_hyphenated_curly_or_full_width |
| A25 | a possessive trigger ('vaccine's') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_word_is_withheld_possessive_hyphenated_curly_or_full_width |
| A26 | a hyphenated trigger ('re-stock') is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_word_is_withheld_possessive_hyphenated_curly_or_full_width; tests/test_planner_t072_ordinal_timings.py::test_ac3_triggers |
| A27 | a zero-width character refuses the reply as layout | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac1_a_refusing_character_refuses_the_reply_as_layout |
| A28 | a direction override refuses the reply as layout | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac1_a_refusing_character_refuses_the_reply_as_layout |
| A29 | a Cyrillic look-alike letter refuses the reply as layout | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac1_a_look_alike_letter_in_place_of_a_latin_a_refuses_the_reply_as_layout |
| A30 | a full-width digit is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_word_is_withheld_possessive_hyphenated_curly_or_full_width; tests/test_planner_t070_one_reading_rule.py::test_ac4_a_figure_outside_a_slot_refuses_the_text |
| A31 | a fraction character is withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac4_a_figure_outside_a_slot_refuses_the_text |
| A32 | a curly apostrophe reads as a straight one | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_word_is_withheld_possessive_hyphenated_curly_or_full_width; tests/test_planner_t070_one_reading_rule.py::test_curly_marks_become_straight_and_the_nfkc_copy_reads_compatibility_forms |
| A33 | an allow-list entry broken by a comma is still read | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac3_an_entry_broken_by_a_comma_is_not_matched_and_its_count_word_is_read |
| A34 | an entry with punctuation just outside it still matches ('first aid.', '(first aid)') | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac3_an_entry_with_punctuation_just_outside_it_matches |
| A35 | a step-opener entry mid-sentence is not let through | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t072_ordinal_timings.py::test_ac2_unclear_is_a; tests/test_planner_t072_ordinal_timings.py::test_ac2_a_step_opener_at_a_line_start_or_after_a_list_mark |
| A36 | an ordinal-phrase entry holding a time word is refused by the build | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t071_reviewed_lists.py::test_ac2_an_ordinal_phrase_holding_an_approved_time_word_fails; tests/test_planner_t071_reviewed_lists.py::test_ac2_an_ordinal_phrase_holding_an_offered_time_word_fails |
| A37 | a slot with an unclassified source counts as money | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t071_reviewed_lists.py::test_ac5_a_slot_with_a_source_the_build_cannot_classify_is_money |
| A38 | a withholding phrase of (4) split across one line break is still withheld | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t070_one_reading_rule.py::test_ac2_each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break |
| A39 | a made-up ordinal-phrase entry that contains a dose word is still refused by the dose list | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t072_ordinal_timings.py::test_a_phrase_does_not_hide_a_trigger_inside_it; tests/test_planner_t071_reviewed_lists.py::test_ac4_first_dose_is_listed_with_dose_from_the_dose_list |
| A40 | one reply for each refusal reason, so every VER-039 category is exercised | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t073_refusal_reasons.py::test_ac1_one_reply_per_reason_returns_exactly_that_reason; tests/test_planner_t073_refusal_reasons.py::test_ac1_the_reasons_are_the_thirteen_of_the_design_in_the_fixed_order |
| A41 | the lone-value reason is exercised by a fill-step test with a made-up single-case slot list | ADR-004 NFR-006/VER-003 paragraph | tests/test_planner_t073_refusal_reasons.py::test_ac1_the_fill_step_raises_the_lone_value_reason_with_a_made_up_slot_list |

## Key-form string search
Searched the whole kenya-poultry diff from 59fcd5f (new files included) and the claude30 evidence folder for the Anthropic key prefix and any long key-like string, the two key-variable names followed by a value: 0 hits. No real reply text in any file.

## Not proven here
Real Claude replies (the VER-039 run in SLICE-015). The lists stay made up and unchecked until the sign-off and legal review FR-003 names. komy's own dated read record of the plain report (AC6) comes from komy.
