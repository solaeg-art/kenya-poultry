# SPIKE-002 evidence — a rule-based number reader for Swahili and English plan sentences

Task T-014, source packet I-002 v006 TASK-003 (AC1–AC7). Date: 2026-12-06.
Tester: tester-3, a fresh scoring session (it did not write the sentence set and
did not build the reader). All data below is made-up; no secrets and no real
farmer text.

## Summary and written SPIKE-002 result

**SPIKE-002 result: yes**, scoped to the frozen sentence set at commit f869375.

The reader returned exactly the expected numbers for all 113 English and all 113
Swahili sentences that contain numbers: zero missed, zero extra, zero wrong
value (AC2, AC3). It returned no number for any of the 56 + 56 number-free
sentences: zero numbers found (AC4). The Q-090 reading is recorded (reader
komy; 20 Swahili sentences; his words "all natural"; nothing corrected or
replaced) and was recorded before the first scored run. The set is unchanged
since the frozen commit f869375. AC5 holds: the branch diff from Base-sha is
added paths only and both CI runs passed (441 tests at Base-sha, 462 on the
branch head).

The rule for the written result is therefore met: AC2, AC3 and AC4 all hold on
the frozen set, and the Q-090 reading is recorded. The "yes" is scoped to the
frozen set; number forms outside the set remain the RISK-003 coverage gap
recorded under Known limits.

## Commits

| Item | Commit | Date (UTC) | Contents |
| --- | --- | --- | --- |
| Base-sha | `92c84b474287759a276fac1188cbcce53afbb25f` (`92c84b4`) | 2026-12-06 14:51:10 +0300 | The packet's base commit on main; no T-014 file exists here. |
| Set commit | `f8693757e60c135e25810250f86c83114178964c` (`f869375`) | 2026-12-06 16:34:25 +0000 | New files only: `apps/numreader/sentence_set/en.json`, `sw.json`, `tests/test_numreader_set.py`. No reader code. |
| Frozen commit | `f869375` | 2026-12-06 16:34:25 +0000 | The Q-090 reading found nothing unnatural, so the frozen commit is the set commit itself (unchanged). |
| Reader commit | `2e95fd02c3fc0c78a7c5b5f4196c558708313d68` (`2e95fd0`) | 2026-12-06 16:58:32 +0000 | New files only: `apps/numreader/__init__.py`, `apps/numreader/reader.py`, `tests/test_numreader_score.py`. |

Written-first order and freeze checks, run from the clone:

- `git log --format='%h %s' -- apps/numreader/sentence_set tests/test_numreader_set.py`
  returned exactly `f869375 T-014: SPIKE-002 sentence set and shape test (written before any reader code)`.
- `git log --format=%h -- apps/numreader/reader.py` returned exactly `2e95fd0`.
- `git diff f869375 HEAD -- apps/numreader/sentence_set tests/test_numreader_set.py`
  returned no output (the set is byte-identical to the frozen commit).
- `git rev-parse HEAD 92c84b4 f869375 2e95fd0` confirmed
  `2e95fd0… / 92c84b4… / f869375… / 2e95fd0…`; the set commit's timestamp
  (16:34:25) precedes the reader commit's (16:58:32), and no reader path exists
  in f869375.

## Sentence set counts

Committed set at f869375, inspected record by record. All values are counts of
sentences; one sentence may carry several classes or kinds.

| Measure | English (`en.json`) | Swahili (`sw.json`) | AC1 minimum |
| --- | --- | --- | --- |
| Sentences with numbers | 113 | 113 | 100 per language |
| Number-free sentences | 56 | 56 | 50 per language |
| Number-free sentences marked `trap` (a number word inside another word) | 17 | 16 | 10 per language |
| `q090` sentences | 0 | 20 | about 20 Swahili |

Form classes (sentences carrying the label):

| Class | English | Swahili | AC1 minimum |
| --- | --- | --- | --- |
| figures | 86 | 87 | 10 |
| number_words | 38 | 36 | 10 |
| mixed | 15 | 16 | 10 |
| amount_words | 32 | 30 | 10 |

Kinds of number (sentences carrying the label):

| Kind | English | Swahili | AC1 minimum |
| --- | --- | --- | --- |
| size_units | 18 | 18 | 5 |
| counts | 29 | 26 | 5 |
| ages_periods | 16 | 16 | 5 |
| steps | 14 | 14 | 5 |
| ranges | 10 | 10 | 5 |
| separators_currency | 15 | 15 | 5 |
| large_words | 14 | 16 | 5 |
| decimals_fractions | 19 | 17 | 5 |

Required forms (AC1 item 3 and the worked examples). The shape test
`tests/test_numreader_set.py::test_required_forms` passed for both languages;
independent text counts from the set are shown for the item-3 forms:

| Form | English hits | Swahili hits |
| --- | --- | --- |
| "5 hundred" (en) / "mia 5" (sw) | 4 | 4 |
| "half" (en) / "nusu" (sw) | 16 | 13 |
| "double" (en) / "mara mbili" (sw) | 6 | 6 |
| "a dozen" (en) / "dazeni" (sw) | 10 | 6 |
| "mia tatu na hamsini" | — | 4 |

Every AC1 worked example also appears at least once per language: "manure shed
3 m by 2 m", "60 square metres", "1 m high", "10 m downhill", "300 birds",
"8 feeders", "at 18 weeks", "for 3 weeks", "every 2 days", "Step 3 of 8", "the
third step", "KES 200,000 to 500,000", "between 5 and 8", "KES 1,500", "two
hundred thousand", "half a million", "1.5 m", "a quarter", "one third";
"mita 3 kwa mita 2", "mita za mraba 60", "kuku 300", "vyombo 8", "wiki ya 18",
"kwa wiki 3", "kila siku 2", "Hatua ya 3 kati ya 8", "hatua ya tatu", "KES
200,000 hadi 500,000", "kati ya 5 na 8", "laki mbili", "laki 5", "elfu
ishirini", "milioni moja", "mita 1.5", "robo", "theluthi moja". The set also
contains a thousands separator and a KES prefix in each language.

Hand-written values and labels: every sentence in `with_numbers` has an `id`, a
`text`, at least one class label from the fixed vocabulary, at least one kind
label from the fixed vocabulary, and a `numbers` list in text order. Every
number entry has exactly `surface`, `value` and `kind`; every value is an exact
string (whole number, decimal or fraction) and contains no thousands separator.
`tests/test_numreader_set.py::test_every_sentence[en|sw]` checks this shape,
that each surface appears in the text in order, and that ids and sentences are
unique. The 15 shape tests passed (see Scored run). The counts above are all
above the AC1 minimums.

Number-free traps: 17 English and 16 Swahili sentences are marked `trap` and
carry a number word inside a larger word (for example English "someone",
"often", "tone", "weight", "attention", "stone", "alone", "none", "done",
"gone", "prone", "shone", "extension"; Swahili "mkutano" (tano), "miaka"/"mia",
"sababu" (saba), "pilipili" (pili), "matatu" (tatu), "Nusura" (nusu),
"Sitasita"/"Alisita" (sita), "Kimbilio" (mbili)). More than 10 per language,
as AC1 requires.

`q090` ids (exactly 20, all Swahili, all true): sw-001, sw-002, sw-015,
sw-029, sw-043, sw-044, sw-055, sw-056, sw-058, sw-065, sw-073, sw-074,
sw-075, sw-076, sw-084, sw-086, sw-092, sw-095, sw-098, sw-102. They cover all
eight kinds and include the large-number words, ranges, "mia tatu na hamsini",
"nusu" and "mara mbili".

## Q-090 reading

Copied from the lead's Decisions log record (T-014, 2026-12-06), verbatim
(quotation marks added; the record is a block quote in the task file):

"Q-090 reading recorded: reader komy (product-owner, risk-owner); sentences
sw-001, sw-002, sw-015, sw-029, sw-043, sw-044, sw-055, sw-056, sw-058,
sw-065, sw-073, sw-074, sw-075, sw-076, sw-084, sw-086, sw-092, sw-095,
sw-098, sw-102 (20, shown to him as a numbered list with their text); his
reply verbatim: 'all natural' (user turn 2026-12-06). No sentence found
unnatural, so nothing was corrected or replaced. The frozen commit is
therefore f869375 (unchanged). The reading was recorded before any scored run
of the reader by the tester. The tester copies this record into
docs/evidence/SPIKE-002-evidence.md."

The reader is komy himself: the lead's earlier Q-090 record says "Q-090 reader:
komy, 'I will read them myself' (user turn 2026-12-06)". Nothing was changed,
so the frozen commit is the set commit f869375.

## Scored run

First scored run on the frozen set (tester-3), 2026-12-06. Run from the clone
with the venv interpreter:

```
/home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_numreader_set.py /home/user/nakuru-poultry-platform/tests/test_numreader_score.py -v -rA
```

Result: **21 passed in 0.07s**, exit 0. Interpreter: Python 3.13.18, pytest
9.2.0, pytest-django 4.14.0. That is 15 set-shape tests plus 6 scored/import
tests; no test failed, was skipped or was deselected. Final summary line:
`21 passed in 0.07s`.

Per-language totals:

| Language | Sentences with numbers scored | Missed | Extra | Wrong value | Number-free sentences scored | Numbers found in them |
| --- | --- | --- | --- | --- | --- | --- |
| English | 113 | 0 | 0 | 0 | 56 | 0 |
| Swahili | 113 | 0 | 0 | 0 | 56 | 0 |

The scored tests compare each returned number's `value` and `kind` with the
set's expected number at the same position, and fail on any missed, extra or
wrong entry. They do not compare `surface` (Known limits). Because the tests
passed, the reader's returned values are exactly the expected values below for
every sentence. Multipliers are marked `[multiplier]`.

### English per-sentence scored output

| id | expected values, in order | read values | match |
| --- | --- | --- | --- |
| en-001 | 3; 2 | 3; 2 | match |
| en-002 | 60 | 60 | match |
| en-003 | 1 | 1 | match |
| en-004 | 10 | 10 | match |
| en-005 | 2 | 2 | match |
| en-006 | 12; 6 | 12; 6 | match |
| en-007 | 1.5 | 1.5 | match |
| en-008 | 24 | 24 | match |
| en-009 | 8 | 8 | match |
| en-010 | 2 | 2 | match |
| en-011 | 3 | 3 | match |
| en-012 | 0.5 | 0.5 | match |
| en-013 | 45 | 45 | match |
| en-014 | 5 | 5 | match |
| en-015 | 300 | 300 | match |
| en-016 | 8 | 8 | match |
| en-017 | 120; 15 | 120; 15 | match |
| en-018 | 25 | 25 | match |
| en-019 | 240 | 240 | match |
| en-020 | 6 | 6 | match |
| en-021 | 3; 600 | 3; 600 | match |
| en-022 | 14 | 14 | match |
| en-023 | 40 | 40 | match |
| en-024 | 30 | 30 | match |
| en-025 | 2 | 2 | match |
| en-026 | 90 | 90 | match |
| en-027 | 480 | 480 | match |
| en-028 | 7 | 7 | match |
| en-029 | 18 | 18 | match |
| en-030 | 3 | 3 | match |
| en-031 | 2 | 2 | match |
| en-032 | 21 | 21 | match |
| en-033 | 4 | 4 | match |
| en-034 | 8 | 8 | match |
| en-035 | 6 | 6 | match |
| en-036 | 14 | 14 | match |
| en-037 | 10 | 10 | match |
| en-038 | 5 | 5 | match |
| en-039 | 2 | 2 | match |
| en-040 | 20 | 20 | match |
| en-041 | 12 | 12 | match |
| en-042 | 3 | 3 | match |
| en-043 | 3; 8 | 3; 8 | match |
| en-044 | 3 | 3 | match |
| en-045 | 1 | 1 | match |
| en-046 | 9 | 9 | match |
| en-047 | 5 | 5 | match |
| en-048 | 7; 12 | 7; 12 | match |
| en-049 | 2 | 2 | match |
| en-050 | 6 | 6 | match |
| en-051 | 10 | 10 | match |
| en-052 | 4; 6 | 4; 6 | match |
| en-053 | 8 | 8 | match |
| en-054 | 5 | 5 | match |
| en-055 | 200000; 500000 | 200000; 500000 | match |
| en-056 | 5; 8 | 5; 8 | match |
| en-057 | 1500; 2000 | 1500; 2000 | match |
| en-058 | 200; 250 | 200; 250 | match |
| en-059 | 28; 32 | 28; 32 | match |
| en-060 | 2; 3 | 2; 3 | match |
| en-061 | 800; 1200 | 800; 1200 | match |
| en-062 | 4; 6 | 4; 6 | match |
| en-063 | 40; 50 | 40; 50 | match |
| en-064 | 1; 2 | 1; 2 | match |
| en-065 | 200000 | 200000 | match |
| en-066 | 1500 | 1500 | match |
| en-067 | 45000 | 45000 | match |
| en-068 | 12500 | 12500 | match |
| en-069 | 150000 | 150000 | match |
| en-070 | 3200 | 3200 | match |
| en-071 | 2750 | 2750 | match |
| en-072 | 25000 | 25000 | match |
| en-073 | 200000 | 200000 | match |
| en-074 | 500000 | 500000 | match |
| en-075 | 100000 | 100000 | match |
| en-076 | 250000 | 250000 | match |
| en-077 | 1000000 | 1000000 | match |
| en-078 | 500000 | 500000 | match |
| en-079 | 300000 | 300000 | match |
| en-080 | 50000 | 50000 | match |
| en-081 | 120000 | 120000 | match |
| en-082 | 2000000 | 2000000 | match |
| en-083 | 1.5 | 1.5 | match |
| en-084 | 1/4 | 1/4 | match |
| en-085 | 1/3 | 1/3 | match |
| en-086 | 1/2 | 1/2 | match |
| en-087 | 0.75 | 0.75 | match |
| en-088 | 12 | 12 | match |
| en-089 | 2.5 | 2.5 | match |
| en-090 | 1/4 | 1/4 | match |
| en-091 | 3/4 | 3/4 | match |
| en-092 | 1/2 | 1/2 | match |
| en-093 | 0.5 | 0.5 | match |
| en-094 | 1/3 | 1/3 | match |
| en-095 | 500 | 500 | match |
| en-096 | 2 [multiplier]; 2 | 2 [multiplier]; 2 | match |
| en-097 | 12 | 12 | match |
| en-098 | 1/2 | 1/2 | match |
| en-099 | 2 [multiplier]; 3 | 2 [multiplier]; 3 | match |
| en-100 | 500 | 500 | match |
| en-101 | 12 | 12 | match |
| en-102 | 1/2 | 1/2 | match |
| en-103 | 300; 1/2 | 300; 1/2 | match |
| en-104 | 8; 12 | 8; 12 | match |
| en-105 | 5; 3 | 5; 3 | match |
| en-106 | 2 [multiplier]; 120 | 2 [multiplier]; 120 | match |
| en-107 | 2500; 1/2 | 2500; 1/2 | match |
| en-108 | 1.5; 1/4 | 1.5; 1/4 | match |
| en-109 | 60; 12 | 60; 12 | match |
| en-110 | 4; 200000 | 4; 200000 | match |
| en-111 | 200000; 150000 | 200000; 150000 | match |
| en-112 | 500000; 500000 | 500000; 500000 | match |
| en-113 | 300; 1/3 | 300; 1/3 | match |

Number-free: all 56 English sentences (en-nf-001 to en-nf-056) returned no
number; 17 of them are traps. Per sentence: 0 found, match.

### Swahili per-sentence scored output

| id | expected values, in order | read values | match |
| --- | --- | --- | --- |
| sw-001 | 3; 2 | 3; 2 | match |
| sw-002 | 60 | 60 | match |
| sw-003 | 1 | 1 | match |
| sw-004 | 10 | 10 | match |
| sw-005 | 2 | 2 | match |
| sw-006 | 12; 6 | 12; 6 | match |
| sw-007 | 1.5 | 1.5 | match |
| sw-008 | 24 | 24 | match |
| sw-009 | 8 | 8 | match |
| sw-010 | 2 | 2 | match |
| sw-011 | 3 | 3 | match |
| sw-012 | 50 | 50 | match |
| sw-013 | 45 | 45 | match |
| sw-014 | 5 | 5 | match |
| sw-015 | 300 | 300 | match |
| sw-016 | 8 | 8 | match |
| sw-017 | 120; 15 | 120; 15 | match |
| sw-018 | 25 | 25 | match |
| sw-019 | 240 | 240 | match |
| sw-020 | 6 | 6 | match |
| sw-021 | 3; 600 | 3; 600 | match |
| sw-022 | 14 | 14 | match |
| sw-023 | 40 | 40 | match |
| sw-024 | 30 | 30 | match |
| sw-025 | 2 | 2 | match |
| sw-026 | 90 | 90 | match |
| sw-027 | 480 | 480 | match |
| sw-028 | 7 | 7 | match |
| sw-029 | 18 | 18 | match |
| sw-030 | 3 | 3 | match |
| sw-031 | 2 | 2 | match |
| sw-032 | 21 | 21 | match |
| sw-033 | 4 | 4 | match |
| sw-034 | 8 | 8 | match |
| sw-035 | 6 | 6 | match |
| sw-036 | 14 | 14 | match |
| sw-037 | 10 | 10 | match |
| sw-038 | 5 | 5 | match |
| sw-039 | 2 | 2 | match |
| sw-040 | 20 | 20 | match |
| sw-041 | 12 | 12 | match |
| sw-042 | 3 | 3 | match |
| sw-043 | 3; 8 | 3; 8 | match |
| sw-044 | 3 | 3 | match |
| sw-045 | 1 | 1 | match |
| sw-046 | 9 | 9 | match |
| sw-047 | 5 | 5 | match |
| sw-048 | 7; 12 | 7; 12 | match |
| sw-049 | 2 | 2 | match |
| sw-050 | 6 | 6 | match |
| sw-051 | 10 | 10 | match |
| sw-052 | 4; 6 | 4; 6 | match |
| sw-053 | 8 | 8 | match |
| sw-054 | 5 | 5 | match |
| sw-055 | 200000; 500000 | 200000; 500000 | match |
| sw-056 | 5; 8 | 5; 8 | match |
| sw-057 | 1500; 2000 | 1500; 2000 | match |
| sw-058 | 200; 250 | 200; 250 | match |
| sw-059 | 28; 32 | 28; 32 | match |
| sw-060 | 2; 3 | 2; 3 | match |
| sw-061 | 800; 1200 | 800; 1200 | match |
| sw-062 | 4; 6 | 4; 6 | match |
| sw-063 | 40; 50 | 40; 50 | match |
| sw-064 | 1; 2 | 1; 2 | match |
| sw-065 | 200000 | 200000 | match |
| sw-066 | 1500 | 1500 | match |
| sw-067 | 45000 | 45000 | match |
| sw-068 | 12500 | 12500 | match |
| sw-069 | 150000 | 150000 | match |
| sw-070 | 3200 | 3200 | match |
| sw-071 | 2750 | 2750 | match |
| sw-072 | 25000 | 25000 | match |
| sw-073 | 200000 | 200000 | match |
| sw-074 | 500000 | 500000 | match |
| sw-075 | 20000 | 20000 | match |
| sw-076 | 1000000 | 1000000 | match |
| sw-077 | 2000000 | 2000000 | match |
| sw-078 | 300000 | 300000 | match |
| sw-079 | 50000 | 50000 | match |
| sw-080 | 45000 | 45000 | match |
| sw-081 | 100000 | 100000 | match |
| sw-082 | 3000000 | 3000000 | match |
| sw-083 | 1.5 | 1.5 | match |
| sw-084 | 1/4 | 1/4 | match |
| sw-085 | 1/3 | 1/3 | match |
| sw-086 | 1/2 | 1/2 | match |
| sw-087 | 0.75 | 0.75 | match |
| sw-088 | 12 | 12 | match |
| sw-089 | 2.5 | 2.5 | match |
| sw-090 | 1/4 | 1/4 | match |
| sw-091 | 3/4 | 3/4 | match |
| sw-092 | 1/2 | 1/2 | match |
| sw-093 | 0.5 | 0.5 | match |
| sw-094 | 1/3 | 1/3 | match |
| sw-095 | 350 | 350 | match |
| sw-096 | 500 | 500 | match |
| sw-097 | 1/2 | 1/2 | match |
| sw-098 | 2 [multiplier]; 2 | 2 [multiplier]; 2 | match |
| sw-099 | 12 | 12 | match |
| sw-100 | 350 | 350 | match |
| sw-101 | 500 | 500 | match |
| sw-102 | 2 [multiplier]; 300 | 2 [multiplier]; 300 | match |
| sw-103 | 300; 1/2 | 300; 1/2 | match |
| sw-104 | 8; 12 | 8; 12 | match |
| sw-105 | 5; 3 | 5; 3 | match |
| sw-106 | 2 [multiplier]; 120 | 2 [multiplier]; 120 | match |
| sw-107 | 2500; 1/2 | 2500; 1/2 | match |
| sw-108 | 1.5; 1/4 | 1.5; 1/4 | match |
| sw-109 | 60; 12 | 60; 12 | match |
| sw-110 | 4; 200000 | 4; 200000 | match |
| sw-111 | 200000; 150000 | 200000; 150000 | match |
| sw-112 | 500000; 500000 | 500000; 500000 | match |
| sw-113 | 300; 1/3 | 300; 1/3 | match |

Number-free: all 56 Swahili sentences (sw-nf-001 to sw-nf-056) returned no
number; 16 of them are traps. Per sentence: 0 found, match.

## Fixture corrections (AC7)

None. No expected value and no sentence has changed after the first scored run.

- `git log --format='%h %ad %s' --date=short f869375..HEAD -- apps/numreader/sentence_set tests/test_numreader_set.py`
  returned no output.
- `git log --format='%h %s' -- apps/numreader/sentence_set tests/test_numreader_set.py`
  shows exactly one commit, f869375, which precedes the reader commit and the
  scored run.
- The reader's builder never confirmed, wrote or edited any expected value or
  sentence, so no AC7 confirmation is required or possible here.

## AC5

`git -C /home/user/nakuru-poultry-platform diff --name-status 92c84b4 HEAD`
returned exactly six added paths, no modified, deleted or renamed path, and no
dependency file:

```
A	apps/numreader/__init__.py
A	apps/numreader/reader.py
A	apps/numreader/sentence_set/en.json
A	apps/numreader/sentence_set/sw.json
A	tests/test_numreader_score.py
A	tests/test_numreader_set.py
```

CI (GitHub Actions, `python -m pytest --create-db`, Python 3.12, postgres:16),
both runs read with `gh run view` and `gh run view --log`:

| Run | Commit | Result | Summary line |
| --- | --- | --- | --- |
| 47646013861 (main, baseline) | 92c84b4 | success | `441 passed in 137.13s (0:02:17)` |
| 47676263678 (branch `t-014-spike002`) | 2e95fd0 | success | `462 passed in 140.93s (0:02:20)` |

Both runs have zero failures. The branch total is 441 existing tests plus the
21 new numreader tests (15 shape + 6 scored/import), unchanged from Base-sha.
The Q-096 one-re-run rule was not triggered: the first run of each was green,
so no re-run is recorded. The scored and shape tests also need no database and
were run locally as shown above. No dependency was added, no outbound call was
made, and `apps.numreader` is not in `INSTALLED_APPS`, no URL, job or setting
references it (checked by `tests/test_numreader_score.py`).

## Known limits

The SPIKE-002 "yes" is scoped to the frozen set. The following limits are
carried from review pass 1 and its docs findings, unchanged:

- **Coverage gap (RISK-003).** The reader may not recognise a number written in
  a form or spelling the frozen set does not contain; a number it does not
  recognise is not compared. This is the packet's RISK-003, tested later by the
  NFR-006 set (VER-023, SLICE-002 and SLICE-007). It is not a reason to withhold
  the "yes" on the frozen set.
- **Swahili remainder under laki/elfu/milioni (review finding 1).** The Swahili
  scale rule applies the scale to the head of a unit-headed compound and adds
  the remainder unscaled, so "laki moja na tano" reads 100005 instead of 105000
  and "elfu moja na hamsini" reads 1000050 instead of 1050000. The frozen set
  contains no sentence of that shape (only unit-headed compounds under "mia"
  and tens-headed compounds under "elfu"), so the scored run cannot detect it.
- **Ordinals above tenth (review finding 2).** The ordinal word list covers
  first through tenth only. "eleventh", "twelfth", "twentieth" and higher are
  not read; en-nf-009 ("The eleventh-hour repair saved the roof.") passes AC4
  because "eleventh" is absent from the list, not because the idiom is
  recognised. This is a vocabulary-scope choice, not a value dispute.
- **Decimal figures under a scale word (review finding 3).** `_figure_value`
  converts through `float`, so a decimal figure under a scale word truncates
  ("elfu 1.5" yields 1000) and very large figures can lose precision. No frozen
  set sentence puts a decimal under a scale word, so AC2/AC3 pass.
- **Surface not compared.** The scored test compares each number's value and
  kind, not its surface text. The set and the reader both carry a surface per
  number and they agree on the cases checked; the read values above are the
  reader's values (equal to the expected values because the tests passed).
- **Data kept in `.json`.** The fee and money-path build checks read every
  `.py` file under `apps/`, so the sentence data is kept in `.json` files the
  checks do not read.
