# T-015 — TASK-004 evidence: the number reader reads the five forms it was known to miss

Made-up sentences and made-up values only (CON-004): no real names, phone
numbers, locations or plans appear in the new sets.

| Item | Value |
| --- | --- |
| Task | T-015 — I-002 TASK-004 (SLICE-002), packet v009 (export 059e866, aggregate sha256 91b9d16c…fbd6b45d) |
| Repository | solaeg-art/kenya-poultry, clone `/home/user/nakuru-poultry-platform`, branch `t-015-task004` |
| Base-sha | `7d076b3f88de15704e8e3352cf4dde0948ad658b` (main; CI run 47682449343 passed) |
| Task head scored | `0da8ed2e490af4936b00963c7ec29a582dc1f24f` |
| Tester | opencode-go/deepseek-v4.1-flash (fresh scoring session; did not write the sentences, did not build the reader) |
| Date | 2026-12-07 |

## Result summary

| AC | Result | Basis |
| --- | --- | --- |
| AC1 | **Met** | Sentences and the forms test committed at `16bde7d`, added sentences at `b6ebbc2`, reader commit `0da8ed2` last: every sentence commit precedes the reader change. Counts and named examples inspected against the JSON; `git diff b6ebbc2 HEAD -- apps/numreader/forms_set` is empty. |
| AC2 | **Met** | Local scored run: 40 passed, 0 failed. English 32/32 sentences with numbers exact, Swahili 34/34 exact; 0 missed, 0 extra, 0 wrong value/kind. English 26/26 and Swahili 14/14 number-free sentences returned no number. |
| AC3 | **Met** | Frozen-set tests pass; `git diff 7d076b3 HEAD -- apps/numreader/sentence_set tests/test_numreader_set.py docs/evidence/SPIKE-002-evidence.md` is empty: zero changed bytes in the four frozen paths. |
| AC4 | **Met** | All five AC4 checks pass: frozen en-nf-009 silent; "eleventh day" = 11; "twelfth week" = 12; Swahili ordinal-in-phrase = 14; the five FR-003 multiplier and amount words read as at Base-sha. |
| AC5 | **Met** | `git diff --name-status 7d076b3 HEAD`: existing files modified are only `apps/numreader/reader.py` and `tests/test_numreader_score.py`; the score-test diff touches only `test_nothing_outside_the_package_imports_the_reader`; `requirements.txt` unchanged; reader/package import only the standard library; GitHub CI run 47722422611 on `0da8ed2` succeeded (481 tests = 462 Base-sha ids + 19 new forms tests, zero failures). |
| AC6 | **Met** | komy's reading records (44 Swahili sentences on 2026-12-06; the 4 added Swahili sentences on 2026-12-07) are recorded before the scored runs of the changed reader, and no expected value or sentence changed after any scored run (insertions-only set history; no change after `b6ebbc2`). Corrections: none. |

## 1. Commits and order (AC1)

`git -C /home/user/nakuru-poultry-platform log --format='%h %s' -- apps/numreader/forms_set tests/test_numreader_forms.py apps/numreader/reader.py`:

```
0da8ed2 T-015: number reader reads the five missed forms; import test narrowed to apps/planner (review pass 2: PASS)
b6ebbc2 T-015: added form sentences for review findings 1, 2 and 5 (before any reader change)
16bde7d T-015: TASK-004 new form sentences and tests (before any reader change)
2e95fd0 T-014: SPIKE-002 number reader and scored test (review pass 1: PASS)
```

Chronology (author dates, ISO): `16bde7d` 2026-12-06T23:23:16Z, `b6ebbc2`
2026-12-07T00:14:11Z, `0da8ed2` 2026-12-07T00:26:34Z. Both sentence commits
precede the only reader commit on the branch. `git diff b6ebbc2 HEAD --
apps/numreader/forms_set` produced no output: the scored sentence files are
byte-identical to the ones komy read.

## 2. New sentences and AC1 minimums

Counts read from `apps/numreader/forms_set/en.json` and `sw.json` at HEAD
(`test_form_minimums`, `test_one_counts`, `test_trap_counts`,
`test_required_examples` and `test_every_sentence_shape` all pass).

| Language | Form | Sentences | AC1 minimum | Result |
| --- | --- | ---: | ---: | --- |
| en | ordinal_above_tenth | 7 | 5 | met |
| en | decimal_under_scale | 7 | 5 | met |
| en | english_bare_words | 18 | 5 | met |
| en | **with numbers, total** | **32** | — | — |
| sw | swahili_scale_remainder | 11 | 5 | met |
| sw | ordinal_above_tenth | 8 | 5 | met |
| sw | decimal_under_scale | 7 | 5 | met |
| sw | swahili_bare_below_100 | 8 | 5 | met |
| sw | **with numbers, total** | **34** | — | — |

- "one" number rows: `en-f-021`…`en-f-029` = **9** (minimum 3). "one" pronoun
  rows: `en-f-nf-001`…`004` and `en-f-nf-022`…`026` = **9** (minimum 3).
- Number-free trap rows: English **17** (`en-f-nf-005`…`021`), Swahili **14**
  (`sw-f-nf-001`…`014`); both at or above the minimum of 10. (The substantive
  count of genuinely *newly read* word-internal number words is 10 English and
  11 Swahili per review pass 1 finding 6; the minimum is still met. See Known
  limits.)
- Number-free rows overall: English 26 (17 traps + 9 "one" pronoun), Swahili 14.
- Every AC1 named example is present with its hand-written value
  (`test_required_examples[en]` and `[sw]` pass): `laki moja na tano` = 105000,
  `hatua ya kumi na moja` = 11, `ya ishirini` = 20, `elfu 1.5` = 1500,
  `laki 2.5` = 250000, `kumi na mbili` = 12, `ishirini na tano` = 25,
  `kuku thelathini na sita` = 36; `eight feeders` = 8, `twelve weeks` = 12,
  `eighteen` = 18, `twenty-five` = 25, `twenty five` = 25,
  `twenty-five thousand` = 25000, `1.5 million` = 1500000, `eleventh` = 11,
  `twelfth` = 12, `twentieth` = 20, `twenty-first` = 21.

## 3. Scored run (AC2)

Command (run once, at HEAD `0da8ed2`, clean working tree):

```
/home/user/.venvs/nakuru/bin/python -m pytest \
  /home/user/nakuru-poultry-platform/tests/test_numreader_set.py \
  /home/user/nakuru-poultry-platform/tests/test_numreader_score.py \
  /home/user/nakuru-poultry-platform/tests/test_numreader_forms.py -v -rA
```

Result: **40 passed, 0 failed in 0.15s** (Python 3.13.18, pytest 9.2.0,
Django 5.2.19, `config.settings.test`).

| Language | Scored (with numbers) | Missed | Extra | Wrong value/kind | Number-free checked | Numbers found in them |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 32 | 0 | 0 | 0 | 26 | 0 |
| Swahili | 34 | 0 | 0 | 0 | 14 | 0 |
| **Total** | **66** | **0** | **0** | **0** | **40** | **0** |

How "read" below is known: `_mismatches` in `tests/test_numreader_forms.py`
(and the frozen-set twin) compares value **and** kind at every position and
fails on a missed, extra or wrong entry. With 0 mismatches, the reader
returned exactly each expected list. All expected kinds here are `number`.

### English sentences with numbers (32/32)

| id | expected | read | match |
| --- | --- | --- | --- |
| en-f-001 | 11 | 11 | yes |
| en-f-002 | 12 | 12 | yes |
| en-f-003 | 20 | 20 | yes |
| en-f-004 | 21 | 21 | yes |
| en-f-005 | 13 | 13 | yes |
| en-f-006 | 30 | 30 | yes |
| en-f-007 | 22 | 22 | yes |
| en-f-008 | 1500000 | 1500000 | yes |
| en-f-009 | 2500 | 2500 | yes |
| en-f-010 | 1500 | 1500 | yes |
| en-f-011 | 1250 | 1250 | yes |
| en-f-012 | 3500 | 3500 | yes |
| en-f-013 | 750000 | 750000 | yes |
| en-f-014 | 4500 | 4500 | yes |
| en-f-015 | 8 | 8 | yes |
| en-f-016 | 12 | 12 | yes |
| en-f-017 | 18 | 18 | yes |
| en-f-018 | 25 | 25 | yes |
| en-f-019 | 25 | 25 | yes |
| en-f-020 | 25000 | 25000 | yes |
| en-f-021 | 1 | 1 | yes |
| en-f-022 | 1 | 1 | yes |
| en-f-023 | 1 | 1 | yes |
| en-f-024 | 1 | 1 | yes |
| en-f-025 | 1 | 1 | yes |
| en-f-026 | 1 | 1 | yes |
| en-f-027 | 1 | 1 | yes |
| en-f-028 | 1 | 1 | yes |
| en-f-029 | 1 | 1 | yes |
| en-f-030 | 1200 | 1200 | yes |
| en-f-031 | 1500 | 1500 | yes |
| en-f-032 | 1800 | 1800 | yes |

### Swahili sentences with numbers (34/34)

| id | expected | read | match |
| --- | --- | --- | --- |
| sw-f-001 | 105000 | 105000 | yes |
| sw-f-002 | 205000 | 205000 | yes |
| sw-f-003 | 305000 | 305000 | yes |
| sw-f-004 | 2005 | 2005 | yes |
| sw-f-005 | 7009 | 7009 | yes |
| sw-f-006 | 1005 | 1005 | yes |
| sw-f-007 | 1500000 | 1500000 | yes |
| sw-f-008 | 11 | 11 | yes |
| sw-f-009 | 12 | 12 | yes |
| sw-f-010 | 13 | 13 | yes |
| sw-f-011 | 15 | 15 | yes |
| sw-f-012 | 20 | 20 | yes |
| sw-f-013 | 21 | 21 | yes |
| sw-f-014 | 30 | 30 | yes |
| sw-f-015 | 14 | 14 | yes |
| sw-f-016 | 1500 | 1500 | yes |
| sw-f-017 | 250000 | 250000 | yes |
| sw-f-018 | 2500 | 2500 | yes |
| sw-f-019 | 3500 | 3500 | yes |
| sw-f-020 | 1500000 | 1500000 | yes |
| sw-f-021 | 1250 | 1250 | yes |
| sw-f-022 | 150000 | 150000 | yes |
| sw-f-023 | 36 | 36 | yes |
| sw-f-024 | 12 | 12 | yes |
| sw-f-025 | 25 | 25 | yes |
| sw-f-026 | 19 | 19 | yes |
| sw-f-027 | 41 | 41 | yes |
| sw-f-028 | 54 | 54 | yes |
| sw-f-029 | 67 | 67 | yes |
| sw-f-030 | 99 | 99 | yes |
| sw-f-031 | 15000 | 15000 | yes |
| sw-f-032 | 1500000 | 1500000 | yes |
| sw-f-033 | 25000 | 25000 | yes |
| sw-f-034 | 1200000 | 1200000 | yes |

### Number-free sentences (40/40 return none)

English (26): `en-f-nf-001`, `002`, `003`, `004`, `005`, `006`, `007`, `008`,
`009`, `010`, `011`, `012`, `013`, `014`, `015`, `016`, `017`, `018`, `019`,
`020`, `021`, `022`, `023`, `024`, `025`, `026` — expected none, read none,
match yes for every one (`test_number_free_reads_none[en]`).

Swahili (14): `sw-f-nf-001`, `002`, `003`, `004`, `005`, `006`, `007`, `008`,
`009`, `010`, `011`, `012`, `013`, `014` — expected none, read none, match yes
for every one (`test_number_free_reads_none[sw]`).

## 4. AC4 checks

All from `tests/test_numreader_forms.py`; every case passed.

| Check | Sentence | Expected and read |
| --- | --- | --- |
| Q-106 idiom (frozen en-nf-009) | "The eleventh-hour repair saved the roof." | `[]` — no number |
| Real ordinal, day | "Move the birds on the eleventh day." | one number, `11` (kind number) |
| Real ordinal, week | "The twelfth week starts laying." | one number, `12` (kind number) |
| Swahili ordinal in a phrase | "Katika siku ya kumi na nne tunabadilisha matandazo." | one number, `14` (kind number) |
| FR-003 amount word | "Use half a bag of feed." | `1/2`, kind number |
| FR-003 multiplier | "Double the litter in the pen." | `2`, kind multiplier |
| FR-003 amount word | "Take a dozen trays to the store." | `12`, kind number |
| FR-003 amount word | "Tumia nusu ya gunia la chakula." | `1/2`, kind number |
| FR-003 multiplier | "Ongeza mara mbili chakula." | `2`, kind multiplier |

The idiom is told from a real ordinal by a general rule (an ordinal directly
joined to "hour" with a hyphen or a space), not by a sentence list. The forms
set carries exactly one eleventh-hour trap of its own
(`en-f-nf-019`, different text from en-nf-009).

## 5. Frozen set (AC3)

- Frozen scored run passed unchanged: `tests/test_numreader_set.py` 15 passed,
  `tests/test_numreader_score.py` 6 passed (all within the 40-passed run).
  English 113 and Swahili 113 sentences with numbers scored, 0 missed, 0 extra,
  0 wrong; 56 + 56 number-free, 0 numbers found.
- Byte identity: `git diff 7d076b3 HEAD -- apps/numreader/sentence_set
  tests/test_numreader_set.py docs/evidence/SPIKE-002-evidence.md` — **no
  output** (zero changed bytes in those four paths).

## 6. Public diff, imports and CI (AC5)

`git diff --name-status 7d076b3 HEAD`:

```
A	apps/numreader/forms_set/en.json
A	apps/numreader/forms_set/sw.json
M	apps/numreader/reader.py
A	tests/test_numreader_forms.py
M	tests/test_numreader_score.py
```

Among files existing at Base-sha, only `apps/numreader/reader.py` and
`tests/test_numreader_score.py` are modified. `apps/numreader/__init__.py` is
untouched (allowed but not needed); the other three paths are new files, which
AC5's "among files existing at Base-sha" wording excludes and the packet's
Prohibited-paths permits.

`git diff 7d076b3 HEAD -- tests/test_numreader_score.py` has exactly two hunks,
both inside `test_nothing_outside_the_package_imports_the_reader`: the
docstring (lines 131-137) and the skip condition (lines 139-145). No other test
in the file is touched. The narrowing allows exactly `apps/numreader/` (the
package itself, unchanged) and `apps/planner/`, and nothing else outside
`apps/numreader`.

- `requirements.txt`: `git diff 7d076b3 HEAD -- requirements.txt` — **no
  output**.
- Standard library only: `apps/numreader/reader.py` imports only `re`;
  `test_reader_imports_standard_library_only` scans every `*.py` in the
  package and passes.
- One public function: `read_numbers`; the module's other names are
  underscore-prefixed or upper-case data tables.

### GitHub CI

| Run | Commit | Conclusion | Evidence |
| --- | --- | --- | --- |
| 47682449343 | `7d076b3` (Base-sha) | success | 462 Base-sha test ids passed |
| 47715915180 | `16bde7d` (sentences only) | failure, by design | only step "Run python -m pytest --create-db" failed. `git diff --name-status 7d076b3 16bde7d` is exactly the three new files (forms_set en/sw, tests/test_numreader_forms.py); Base-sha CI was green, so only `tests/test_numreader_forms.py` can have failed. (The `gh run view --log-failed` preview ends in the Postgres teardown tail and did not expose the FAILED list.) |
| 47721041262 | `b6ebbc2` (sentences only) | failure, by design | only step "Run python -m pytest --create-db" failed; log summary `4 failed, 477 passed in 137.83s`; all four FAILED ids are in `tests/test_numreader_forms.py`: `test_english_with_numbers` (32 of 32 mismatch), `test_swahili_with_numbers` (25 of 34 mismatch), `test_ordinal_day_and_week`, `test_swahili_ordinal_in_phrase`. |
| **47722422611** | **`0da8ed2` (task head)** | **success** | job `test` succeeded in 2m47s (id 146312898475). Suite size: 462 Base-sha ids + 19 new forms tests = **481**; the two by-design runs each report 477 passed + 4 failed over the same 481, so the green run is 481 passed, 0 failed. The CLI log preview stops in the container-teardown tail, so the literal pytest summary line was not in the preview; the job conclusion and the 481-test arithmetic above are the direct evidence. |

The two by-design failures are expected under AC1's order: the sentences and
their scored test were committed before the reader change, so at `16bde7d` and
`b6ebbc2` the new scored tests ran against the old reader.

## 7. komy's reading and the set's history (AC6)

### Record 1 — 2026-12-06, 44 Swahili sentences (verbatim from the task Decisions log, lead row)

> AC6 reading recorded before any reader change and before the scored run: reader komy; all 44 new Swahili sentences (apps/numreader/forms_set/sw.json at commit 16bde7d: sw-f-001 to sw-f-030 with their expected values, sw-f-nf-001 to sw-f-nf-014 as number-free) were shown to him as a numbered list with each expected value, with the lead pointing out that the set writer read the remainder after laki as scaled ("laki moja na tano" = 105000, "laki mbili na tano" = 205000) but after elfu as unscaled ("elfu mbili na tano" = 2005, "elfu moja na tano" = 1005). His reply verbatim: "all natural and correct" (user turn 2026-12-06). Nothing changed; the sentence commit stays 16bde7d. The tester copies this record into docs/evidence/TASK-004-evidence.md.

### Record 2 — 2026-12-07, the 4 added Swahili sentences (verbatim from the task Decisions log, lead row)

> AC6 reading of the 4 new Swahili sentences (sw-f-031 elfu kumi na tano = 15000, sw-f-032 laki kumi na tano = 1500000, sw-f-033 elfu ishirini na tano = 25000, sw-f-034 laki kumi na mbili = 1200000), shown with their values: komy "All natural and correct" (user turn 2026-12-07). English judgement: "One of the feeders is broken." and its four siblings expected no number — komy "No number (Recommended)" (user turn 2026-12-07). Recorded before any scored run of the changed reader.

Supporting reading of the two tens-led shapes, recorded before the sentences
were added (same Decisions log, 2026-12-07 lead row, verbatim): "His reading
for finding 1: "15,000 and 1,500,000" for "elfu kumi na tano" and "laki kumi
na tano" (user turn 2026-12-07)".

### Order and corrections

- The 44 sentences were committed at `16bde7d` (2026-12-06T23:23:16Z) after the
  2026-12-06 reading and before any reader change; the reader commit is
  `0da8ed2` (2026-12-07T00:26:34Z).
- The 4 new sentences were committed at `b6ebbc2` (2026-12-07T00:14:11Z) after
  the 2026-12-07 reading; the lead's row records that the reading was before
  any scored run of the changed reader, and builder-2's reader change was
  stashed until after the reading (Decisions log, 2026-12-07).
- No expected value and no sentence changed after any scored run:
  `git diff --numstat 16bde7d b6ebbc2 -- apps/numreader/forms_set` is
  `182 0 en.json` and `74 0 sw.json` (**insertions only, 0 deletions**), and
  `git diff b6ebbc2 HEAD -- apps/numreader/forms_set` is empty. The reader
  commit does not touch the sentence files.
- **Corrections: none.** The reader's builder confirmed no expected value:
  the branch history shows the builder wrote only `reader.py` and
  `tests/test_numreader_score.py` (review pass 2 finding 9, re-verified), and
  the sentence files were changed only by the sentence commits.

## 8. Known limits (carried to TASK-007 / NFR-006)

- **Review pass 2 finding 14 (medium, accepted):** the phrase-local "one" rule
  reads the idiom "one by one" as the number **1** (e.g. "Clean the drinkers
  one by one." returns 1). This is an extra-number direction failure
  (TASK-007 AC3 / S2). No fixture contains it; TASK-007's NFR-006 set must
  carry it. Related benign shapes: "at one end of the pen" reads 1; "one or
  two bags" reads 1 and 2 (range convention).
- **Review pass 2 finding 15 (medium, accepted):** `_ONE_OF` suppresses every
  "one of", so "Use one of the feeders." returns **no number** where builder-2
  returned 1. komy's 2026-12-07 answer covers only the pronoun reading ("One of
  the feeders is broken." = no number); the numeric "use one of" reading is
  still an open question for komy/TASK-007. This is the missed-number
  direction (RISK-003 / RISK-012); the NFR-006 set must carry both shapes.
- **Review pass 2 finding 17 (info):** the widened hour idiom (ordinal directly
  joined to "hour", hyphen or space) also silences a real ordinal in "the
  second hour"/"the third hour", which is a count. No fixture or frozen
  sentence contains that shape.
- **Review pass 1 finding 6 / pass 2 accepted-risk (RISK-003):** the Swahili
  number-free traps exercise number words that were already read at Base-sha
  (the substantive word-internal count is 11 Swahili and 10 English), and the
  new Swahili "tens + na + unit" form has no trap sentence of its own; the
  eight scored `swahili_bare_below_100` rows and the frozen set cover the form.
  This is within RISK-003 as komy accepted it. Add a trap for the new compound
  in the next set revision.
- **Other recorded reader behaviour (review pass 2 findings 16 and 18):** a
  determiner in the same phrase still silences a numeric "one" ("The plan
  needs one more feeder." returns none; residual, not a regression), and a
  decimal **without** a scale word keeps its trailing zeros ("1.20" stays
  "1.20") while a scaled decimal is canonicalised ("1.2345 thousand" ->
  "1234.5"). Both are stated behaviour of the delegated choices; carry to
  TASK-007.
- **Swahili scale rule (review pass 2, findings for docs):** a tens-led
  compound is the whole count times the scale word ("elfu kumi na tano" =
  15000, "laki kumi na tano" = 1500000, both komy-confirmed and covered by
  sw-f-031…034), while a unit-led compound multiplies the head and adds the
  remainder at that word's own sub-unit ("laki moja na tano" = 105000, "elfu
  moja na tano" = 1005). The sub-scale per scale word remains a four-entry
  table (`_SW_SUBSCALE`); record the two readings side by side.

## 9. Reproduction

```
git -C /home/user/nakuru-poultry-platform rev-parse HEAD           # 0da8ed2
git -C /home/user/nakuru-poultry-platform status --porcelain       # clean
git -C /home/user/nakuru-poultry-platform diff --name-status 7d076b3 HEAD
git -C /home/user/nakuru-poultry-platform diff 7d076b3 HEAD -- \
  apps/numreader/sentence_set tests/test_numreader_set.py \
  docs/evidence/SPIKE-002-evidence.md
/home/user/.venvs/nakuru/bin/python -m pytest \
  /home/user/nakuru-poultry-platform/tests/test_numreader_set.py \
  /home/user/nakuru-poultry-platform/tests/test_numreader_score.py \
  /home/user/nakuru-poultry-platform/tests/test_numreader_forms.py -v -rA
gh run view 47722422611 --repo solaeg-art/kenya-poultry
```

Tester note: this session wrote only this evidence file and the run record
`.agent-pipeline/logs/T-015/tester-4-run.md`; it did not edit the task record,
any sentence, any expected value, the reader or any test.
