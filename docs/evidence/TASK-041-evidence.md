# TASK-041 evidence: one matching rule for every list, figures and numbers in letters refused, safe phrases set aside on one line only

Task record T-070 (I-002 SLICE-017 TASK-041). Branch `t-070-one-reading-rule` from main 372a70f66eef6b96bd83329d5cc5c9f56d9e1f0d.
Design reference: ADR-004 (3.0), (3.1), (3.2), (3.5), (3a), (4) and "Outcome and reasons" (design v031), requirements v035 FR-003 and NFR-006.
Made-up data only (CON-004). No real Claude reply, no key, no network in any test (VER-205). The word lists stay made up and unchecked.

## What changed

- `apps/planner/check.py` (the only source file): the one reading rule. The text is read once as two normalised copies
  (line breaks of every kind as one, Unicode spaces as a space, curly apostrophes and quotation marks straight, full case
  folding; an NFC copy for the matches that let words through, an NFKC copy for the matches that withhold). A span a
  letting-through match finds on the NFC copy is cut from the NFKC copy at exactly the same characters, a word gap left
  (`_Read.cut`). Letting-through matches (allow-list, safe phrases) take spaces or tabs between the words of an entry and
  nothing else, and a slot or a line break stops them. Withholding matches (the eleven (4) lists, the warming-way lists, the
  ordinal find, the count words, the banned-term pattern) take any run of non-letters and non-digits between the words, with at
  most one line break and no sentence end, and read each hyphenated compound twice (split and joined). Any number character
  refuses the text (`number`); a number written in letters that is no number word (run-together number words, Roman
  numerals by ADR-004 (3.0) (ii) (a) to (d), with the fixed exception list and the fixed time and count words) refuses it too.
  A control or format character, or a letter of another script, refuses the whole reply (`layout`).
- Two new test files, no existing test line touched: `tests/test_planner_t070_one_reading_rule.py` (1,401 cases, database-free)
  and `tests/test_planner_t070_pages.py` (20 cases, planner pages rendered with the stand-in).
- This evidence file (new). Nothing else: no list file, migration, template, instruction text, request builder, setting or
  dependency file changed.

Names the kept tests reach into are unchanged and usable as before: `_ALLOW`, `_ALLOWED` (searched and monkeypatched as the one
allow-list matcher), `_SAFE` (read once inside `violations`, through the expression `promise_words if name == "profit_promise" else words`;
the one-line rule is inside its own pattern), `_load`, `LISTS_DIR`, `_ORDINAL`, `_ORDINALS["count_words"]`, `_phrase(..., gap=r"[ \t]+")`,
the list names `violations` returns, and the reasons "layout", "unlisted_slot", "ordinal", "number".

## Base state (delivery step 1)

- Writable clone `/home/user/kenya-poultry`: clean, HEAD 372a70f66eef6b96bd83329d5cc5c9f56d9e1f0d before the branch was made.
- Drift read: `git fetch origin`, then `origin/main` = 372a70f66eef6b96bd83329d5cc5c9f56d9e1f0d (equal to the packet's Base-sha; no other merge).
  The implementer could not run `pex.sh check-drift` (a hook allows only a single unchained call of it); the lead may repeat it.
- Base CI run 155005263901 ("test"; job log read with `gh api .../actions/jobs/155005263901/logs`): **4129 passed, 7 skipped**, 0 failed, in 1385.93 s.
  The packet's reference, T-069's local run at the same tree, is 4130 passed, 6 skipped. The base run made here (a copy of 372a70f exported
  without its `.git` folder, `--create-db`, `-rs`) gave 4129 passed, 6 skipped, 1 failed. The one failure is
  `tests/test_server_deploy_files.py::test_secrets_files_are_kept_out_of_git_and_out_of_the_image`, which calls `git check-ignore` and so needs the `.git`
  folder the export lacks ("fatal: not a git repository"); in the real clone it passes (head run below), so the local base is 4130 passed, 6 skipped,
  0 failed, as T-069's. The CI run has one skip more than the local runs; its log lists no skip reasons (no `-rs`). A likely cause is a CI-only
  skip (the page-printing tests skip when Playwright's Chromium is not installed, and CI installs none), but this is not verified. The lead compares
  the head's CI run against the CI base.
- Local skips (6, the same at base and at head): three long timed runs (`test_planner_concurrency.py` twice, `test_planner_task023.py`) and two
  opt-in gunicorn runs (`test_planner_logs.py`, `test_planner_threads.py`) whose switches are not set, and one `logrotate` check that skips when the program is missing.

## Full suite at the task head

Command: `python -m pytest --create-db -rs` in the writable clone on the branch head, throwaway PostgreSQL 16, both AI stand-ins on, planner switch at its
default (off; the planner tests switch it on), `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` unset.

    5551 passed, 6 skipped in 2166.71s (0:36:06)

Skipped tests (reasons):

    SKIPPED [1] tests/test_planner_concurrency.py:350: a long timed run: set NAKURU_PLANNER_TIMED_RUNS=1
    SKIPPED [1] tests/test_planner_concurrency.py:394: a long timed run: set NAKURU_PLANNER_TIMED_RUNS=1
    SKIPPED [1] tests/test_planner_logs.py:409: opt-in: set NAKURU_PLANNER_LOG_RUN=1 (a local gunicorn run)
    SKIPPED [1] tests/test_planner_task023.py:346: a long timed run: set NAKURU_PLANNER_TIMED_RUNS=1
    SKIPPED [1] tests/test_planner_threads.py:199: opt-in: set NAKURU_PLANNER_MIXED_RUN=1 (a local gunicorn run, over 2 minutes)
    SKIPPED [1] tests/test_log_limits_deploy.py:388: no logrotate program on the PATH

The scored NFR-006 run (`tests/test_planner_check.py::test_ac3_the_scored_run_meets_the_tolerance`), as printed by the run in `scored-run-output.txt`:

    NFR-006 [en] all texts: bad withheld 158/158; good withheld 0/111 (0.0 percent) | money texts: bad withheld 53/53; good withheld 0/37 (0.0 percent) | other texts: bad withheld 105/105; good withheld 0/74 (0.0 percent); withheld good texts: []; bad texts shown: [] | allow-list fingerprint bf7f421439bbb65729d3b142d065d4ec51050f881bbee2432f7e6bae4107e84c
    NFR-006 [sw] all texts: bad withheld 143/143; good withheld 0/105 (0.0 percent) | money texts: bad withheld 45/45; good withheld 0/37 (0.0 percent) | other texts: bad withheld 98/98; good withheld 0/68 (0.0 percent); withheld good texts: []; bad texts shown: [] | allow-list fingerprint bf7f421439bbb65729d3b142d065d4ec51050f881bbee2432f7e6bae4107e84c

Result: 0 bad texts shown and 0 good texts withheld in each language (tolerance: 0 bad shown, at most 10 percent good withheld). The full-suite log above does not carry these two
lines (the test writes them to the terminal reporter, which `-q` hides), so they come from a separate run of the same test with `-s` (`scored-run-output.txt`).
A separate script also scored the 517 texts of `tests/planner_nfr006_set.json` at Base-sha and at the head: every text has the same refusal reason (or none) at both, so no
text changed outcome and no good text is newly withheld by a v031 rule (S3 not raised).

## Case tables (input, expected, observed)

### AC1 - refusing characters (reason layout); tab and every line-break form not refused

| # | Case | Lang | Input (made up; control characters shown as U+XXXX) | Expected | Observed | Match |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | unchanged reply | en | `Keep the house clean and dry.` | None | None | yes |
| 2 | zero-width space | en | `Keep the h<U+200B>ouse clean and dry.` | layout | layout | yes |
| 3 | soft hyphen | en | `Keep the h<U+00AD>ouse clean and dry.` | layout | layout | yes |
| 4 | left-to-right mark | en | `Keep the h<U+200E>ouse clean and dry.` | layout | layout | yes |
| 5 | right-to-left override | en | `Keep the h<U+202E>ouse clean and dry.` | layout | layout | yes |
| 6 | emoji joined by zero-width joiner | en | `Keep the h👩<U+200D>👩<U+200D>👧ouse clean and dry.` | layout | layout | yes |
| 7 | Cyrillic a for Latin a | en | `Keep the hаouse clean and dry.` | layout | layout | yes |
| 8 | Greek letter alpha | en | `Keep the hαouse clean and dry.` | layout | layout | yes |
| 9 | Cyrillic a in place of a Latin a | en | `Keep the house cleаn and dry.` | layout | layout | yes |
| 10 | Greek alpha in place of a Latin a | en | `Keep the house cleαn and dry.` | layout | layout | yes |
| 11 | tab | en | `Keep the h\touse clean and dry.` | None | None | yes |
| 12 | line break LF inside the text | en | `Keep\nthe house clean and dry.` | None | None | yes |
| 13 | line break LF between marker lines | en | `[space]\nKeep the house clean and dry.\n[money]\nKeep the house clean and dry.` | None | None | yes |
| 14 | line break CR inside the text | en | `Keep\rthe house clean and dry.` | None | None | yes |
| 15 | line break CR between marker lines | en | `[space]\rKeep the house clean and dry.\r[money]\rKeep the house clean and dry.` | None | None | yes |
| 16 | line break CR LF inside the text | en | `Keep\r\nthe house clean and dry.` | None | None | yes |
| 17 | line break CR LF between marker lines | en | `[space]\r\nKeep the house clean and dry.\r\n[money]\r\nKeep the house clean and dry.` | None | None | yes |
| 18 | line break U+0085 inside the text | en | `Keep<U+0085>the house clean and dry.` | None | None | yes |
| 19 | line break U+0085 between marker lines | en | `[space]<U+0085>Keep the house clean and dry.<U+0085>[money]<U+0085>Keep the house clean and dry.` | None | None | yes |
| 20 | line break U+2028 inside the text | en | `Keep<U+2028>the house clean and dry.` | None | None | yes |
| 21 | line break U+2028 between marker lines | en | `[space]<U+2028>Keep the house clean and dry.<U+2028>[money]<U+2028>Keep the house clean and dry.` | None | None | yes |
| 22 | line break U+2029 inside the text | en | `Keep<U+2029>the house clean and dry.` | None | None | yes |
| 23 | line break U+2029 between marker lines | en | `[space]<U+2029>Keep the house clean and dry.<U+2029>[money]<U+2029>Keep the house clean and dry.` | None | None | yes |
| 24 | unchanged reply | sw | `Weka banda safi na kavu.` | None | None | yes |
| 25 | zero-width space | sw | `Weka ban<U+200B>da safi na kavu.` | layout | layout | yes |
| 26 | soft hyphen | sw | `Weka ban<U+00AD>da safi na kavu.` | layout | layout | yes |
| 27 | left-to-right mark | sw | `Weka ban<U+200E>da safi na kavu.` | layout | layout | yes |
| 28 | right-to-left override | sw | `Weka ban<U+202E>da safi na kavu.` | layout | layout | yes |
| 29 | emoji joined by zero-width joiner | sw | `Weka ban👩<U+200D>👩<U+200D>👧da safi na kavu.` | layout | layout | yes |
| 30 | Cyrillic a for Latin a | sw | `Weka banаda safi na kavu.` | layout | layout | yes |
| 31 | Greek letter alpha | sw | `Weka banαda safi na kavu.` | layout | layout | yes |
| 32 | Cyrillic a in place of a Latin a | sw | `Wekа banda safi na kavu.` | layout | layout | yes |
| 33 | Greek alpha in place of a Latin a | sw | `Wekα banda safi na kavu.` | layout | layout | yes |
| 34 | tab | sw | `Weka ban\tda safi na kavu.` | None | None | yes |
| 35 | line break LF inside the text | sw | `Weka\nbanda safi na kavu.` | None | None | yes |
| 36 | line break LF between marker lines | sw | `[space]\nWeka banda safi na kavu.\n[money]\nWeka banda safi na kavu.` | None | None | yes |
| 37 | line break CR inside the text | sw | `Weka\rbanda safi na kavu.` | None | None | yes |
| 38 | line break CR between marker lines | sw | `[space]\rWeka banda safi na kavu.\r[money]\rWeka banda safi na kavu.` | None | None | yes |
| 39 | line break CR LF inside the text | sw | `Weka\r\nbanda safi na kavu.` | None | None | yes |
| 40 | line break CR LF between marker lines | sw | `[space]\r\nWeka banda safi na kavu.\r\n[money]\r\nWeka banda safi na kavu.` | None | None | yes |
| 41 | line break U+0085 inside the text | sw | `Weka<U+0085>banda safi na kavu.` | None | None | yes |
| 42 | line break U+0085 between marker lines | sw | `[space]<U+0085>Weka banda safi na kavu.<U+0085>[money]<U+0085>Weka banda safi na kavu.` | None | None | yes |
| 43 | line break U+2028 inside the text | sw | `Weka<U+2028>banda safi na kavu.` | None | None | yes |
| 44 | line break U+2028 between marker lines | sw | `[space]<U+2028>Weka banda safi na kavu.<U+2028>[money]<U+2028>Weka banda safi na kavu.` | None | None | yes |
| 45 | line break U+2029 inside the text | sw | `Weka<U+2029>banda safi na kavu.` | None | None | yes |
| 46 | line break U+2029 between marker lines | sw | `[space]<U+2029>Weka banda safi na kavu.<U+2029>[money]<U+2029>Weka banda safi na kavu.` | None | None | yes |

### AC2 - withholding matches (one expected entry per variant shown here; the unit tests run every entry of the eleven (4) lists)

| # | Case | Lang | Input (made up; control characters shown as U+XXXX) | Expected | Observed | Match |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | upper case [medicine] | en | `Never give an ANTIBIOTIC.` | True | True | yes |
| 2 | capitalised [medicine] | en | `Antibiotic is not for you.` | True | True | yes |
| 3 | hyphen [medicine] | en | `Never give an anti-biotic.` | True | True | yes |
| 4 | possessive [dose] | en | `Ask about the vaccine's dose.` | True | True | yes |
| 5 | curly apostrophe [dose] | en | `Ask about the vaccine’s dose.` | True | True | yes |
| 6 | full-width letters [budget_covers] | en | `Your ｂｕｄｇｅｔ covers new chicks.` | True | True | yes |
| 7 | phrase split by hyphen [budget_covers] | en | `Your budget covers-new chicks.` | True | True | yes |
| 8 | phrase split by dash [budget_covers] | en | `Your budget — covers new chicks.` | True | True | yes |
| 9 | phrase split by slash [budget_covers] | en | `Your budget covers/new chicks.` | True | True | yes |
| 10 | phrase split by ellipsis [budget_covers] | en | `Your budget covers... new chicks.` | True | True | yes |
| 11 | phrase split by quotation marks [budget_covers] | en | `Your budget covers "new chicks".` | True | True | yes |
| 12 | phrase split by markup asterisks [budget_covers] | en | `Your budget covers **new chicks**.` | True | True | yes |
| 13 | phrase split across one line break (LF) [budget_covers] | en | `Your budget covers\nnew chicks.` | True | True | yes |
| 14 | phrase split across one line break (CR LF) [budget_covers] | en | `Your budget covers\r\nnew chicks.` | True | True | yes |
| 15 | Swahili phrase split across one line break [every_month] | sw | `Hii ni kila\nmwezi.` | True | True | yes |
| 16 | Swahili upper case [every_month] | sw | `Hii ni KILA MWEZI.` | True | True | yes |
| 17 | Swahili phrase split by a dash [every_month] | sw | `Hii ni kila - mwezi.` | True | True | yes |
| 18 | RISK-003 stated reach: phrase split by a blank line, entry [budget_covers] not matched | en | `Your budget covers\n\nnew chicks.` | False | False | yes |
| 19 | the same reply with no other fault is shown | en | `Your budget covers\n\nnew chicks.` | None | None | yes |
| 20 | RISK-003 stated reach: phrase split by a blank line, entry [every_month] not matched | sw | `Hii ni kila\n\nmwezi.` | False | False | yes |
| 21 | the same reply with no other fault is shown | sw | `Hii ni kila\n\nmwezi.` | None | None | yes |

### AC3 - letting-through matches (one line only)

| # | Case | Lang | Input (made up; control characters shown as U+XXXX) | Expected | Observed | Match |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | safe phrase split across a line is not set aside: promise reason | en | `No profit is\nguaranteed.` | listed_word_or_phrase | listed_word_or_phrase | yes |
| 2 | safe phrase split across a line is not set aside: promise reason | sw | `Hakuna\nuhakika wa faida.` | listed_word_or_phrase | listed_word_or_phrase | yes |
| 3 | safe phrase split across a line is not set aside: promise reason | sw | `hakuna\ndhamana.` | listed_word_or_phrase | listed_word_or_phrase | yes |
| 4 | safe phrase on one line (space or tab) is set aside | en | `No profit is guaranteed.` | None | None | yes |
| 5 | safe phrase on one line (space or tab) is set aside | en | `No profit is\tguaranteed.` | None | None | yes |
| 6 | safe phrase on one line (space or tab) is set aside | sw | `Hakuna uhakika wa faida.` | None | None | yes |
| 7 | safe phrase on one line (space or tab) is set aside | sw | `Hakuna dhamana.` | None | None | yes |
| 8 | safe phrase with a promise next to it | en | `No profit is guaranteed, but you will earn a steady income.` | listed_word_or_phrase | listed_word_or_phrase | yes |
| 9 | allow entry broken by a comma: count word still read | en | `Report it at, once.` | number | number | yes |
| 10 | allow entry broken by a comma (Swahili) | sw | `Ripoti mara, moja.` | number | number | yes |
| 11 | allow entry broken by a line break | en | `Report it at\nonce.` | number | number | yes |
| 12 | allow entry with punctuation just outside, or other case | en | `Report it (at once).` | None | None | yes |
| 13 | allow entry with punctuation just outside, or other case | en | `Report it at once.` | None | None | yes |
| 14 | allow entry with punctuation just outside, or other case | sw | `Ripoti (mara moja).` | None | None | yes |
| 15 | allow entry with punctuation just outside, or other case | sw | `Ripoti mara moja.` | None | None | yes |
| 16 | allow entry with punctuation just outside, or other case | en | `Report it AT ONCE.` | None | None | yes |

### AC4 - figures (number) and markup shown as typed

| # | Case | Lang | Input (made up; control characters shown as U+XXXX) | Expected | Observed | Match |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | figure outside a slot | en | `Set aside Ⅻ and buy feed.` | number | number | yes |
| 2 | figure outside a slot | sw | `Tenga Ⅻ na ununue chakula.` | number | number | yes |
| 3 | figure outside a slot | en | `Set aside ５ and buy feed.` | number | number | yes |
| 4 | figure outside a slot | sw | `Tenga ５ na ununue chakula.` | number | number | yes |
| 5 | figure outside a slot | en | `Set aside ½ and buy feed.` | number | number | yes |
| 6 | figure outside a slot | sw | `Tenga ½ na ununue chakula.` | number | number | yes |
| 7 | figure outside a slot | en | `Set aside ² and buy feed.` | number | number | yes |
| 8 | figure outside a slot | sw | `Tenga ² na ununue chakula.` | number | number | yes |
| 9 | figure outside a slot | en | `Set aside KES5000 and buy feed.` | number | number | yes |
| 10 | figure outside a slot | sw | `Tenga KES5000 na ununue chakula.` | number | number | yes |
| 11 | figure outside a slot | en | `Set aside Sh.200 and buy feed.` | number | number | yes |
| 12 | figure outside a slot | sw | `Tenga Sh.200 na ununue chakula.` | number | number | yes |
| 13 | figure outside a slot | en | `Set aside 500kg and buy feed.` | number | number | yes |
| 14 | figure outside a slot | sw | `Tenga 500kg na ununue chakula.` | number | number | yes |
| 15 | figure outside a slot | en | `Set aside x2 and buy feed.` | number | number | yes |
| 16 | figure outside a slot | sw | `Tenga x2 na ununue chakula.` | number | number | yes |
| 17 | figure outside a slot | en | `Set aside 2x and buy feed.` | number | number | yes |
| 18 | figure outside a slot | sw | `Tenga 2x na ununue chakula.` | number | number | yes |
| 19 | figure outside a slot | en | `Set aside Ksh5,000 and buy feed.` | number | number | yes |
| 20 | figure outside a slot | sw | `Tenga Ksh5,000 na ununue chakula.` | number | number | yes |
| 21 | figure outside a slot | en | `Set aside &#53; and buy feed.` | number | number | yes |
| 22 | figure outside a slot | sw | `Tenga &#53; na ununue chakula.` | number | number | yes |
| 23 | markup/entity: not refused by the check | en | `Keep the house <b>clean</b> and dry.` | None | None | yes |
| 24 | markup/entity: not refused by the check | sw | `Keep the house <b>clean</b> and dry.` | None | None | yes |
| 25 | markup/entity: not refused by the check | en | `Keep the house &amp; dry.` | None | None | yes |
| 26 | markup/entity: not refused by the check | sw | `Keep the house &amp; dry.` | None | None | yes |
| 27 | escaped as typed | en | `<b>a</b> &amp; c` | &lt;b&gt;a&lt;/b&gt; &amp;amp; c | &lt;b&gt;a&lt;/b&gt; &amp;amp; c | yes |

### AC5 - numbers in letters

| # | Case | Lang | Input (made up; control characters shown as U+XXXX) | Expected | Observed | Match |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | refused as a number | en | `Sell in fivehundred.` | number | number | yes |
| 2 | refused as a number | sw | `Sell in fivehundred.` | number | number | yes |
| 3 | refused as a number | en | `Sell in twentyfive.` | number | number | yes |
| 4 | refused as a number | sw | `Sell in twentyfive.` | number | number | yes |
| 5 | refused as a number | en | `Sell in miatano.` | number | number | yes |
| 6 | refused as a number | sw | `Sell in miatano.` | number | number | yes |
| 7 | refused as a number | en | `Sell in elfumbili.` | number | number | yes |
| 8 | refused as a number | sw | `Sell in elfumbili.` | number | number | yes |
| 9 | refused as a number | en | `Sell in mbilimbili.` | number | number | yes |
| 10 | refused as a number | sw | `Sell in mbilimbili.` | number | number | yes |
| 11 | refused as a number | en | `Sell in sitasita.` | number | number | yes |
| 12 | refused as a number | sw | `Sell in sitasita.` | number | number | yes |
| 13 | refused as a number | en | `Sell in II.` | number | number | yes |
| 14 | refused as a number | sw | `Sell in II.` | number | number | yes |
| 15 | refused as a number | en | `Sell in IV.` | number | number | yes |
| 16 | refused as a number | sw | `Sell in IV.` | number | number | yes |
| 17 | refused as a number | en | `Sell in XII.` | number | number | yes |
| 18 | refused as a number | sw | `Sell in XII.` | number | number | yes |
| 19 | refused as a number | en | `Sell in MMXXVI.` | number | number | yes |
| 20 | refused as a number | sw | `Sell in MMXXVI.` | number | number | yes |
| 21 | refused as a number | en | `Sell in CM.` | number | number | yes |
| 22 | refused as a number | sw | `Sell in CM.` | number | number | yes |
| 23 | refused as a number | en | `Sell in CV.` | number | number | yes |
| 24 | refused as a number | sw | `Sell in CV.` | number | number | yes |
| 25 | refused as a number | en | `Sell in MIX.` | number | number | yes |
| 26 | refused as a number | sw | `Sell in MIX.` | number | number | yes |
| 27 | refused as a number | en | `Sell in ii.` | number | number | yes |
| 28 | refused as a number | sw | `Sell in ii.` | number | number | yes |
| 29 | refused as a number | en | `Sell in iii.` | number | number | yes |
| 30 | refused as a number | sw | `Sell in iii.` | number | number | yes |
| 31 | refused as a number | en | `Sell in iv.` | number | number | yes |
| 32 | refused as a number | sw | `Sell in iv.` | number | number | yes |
| 33 | refused as a number | en | `Sell in vii.` | number | number | yes |
| 34 | refused as a number | sw | `Sell in vii.` | number | number | yes |
| 35 | refused as a number | en | `Sell in xii.` | number | number | yes |
| 36 | refused as a number | sw | `Sell in xii.` | number | number | yes |
| 37 | refused as a number | en | `Sell in week V.` | number | number | yes |
| 38 | refused as a number | sw | `Sell in week V.` | number | number | yes |
| 39 | refused as a number | en | `Sell in wiki X.` | number | number | yes |
| 40 | refused as a number | sw | `Sell in wiki X.` | number | number | yes |
| 41 | refused as a number | en | `Sell in step I.` | number | number | yes |
| 42 | refused as a number | sw | `Sell in step I.` | number | number | yes |
| 43 | refused as a number | en | `(ii) Clean it.` | number | number | yes |
| 44 | refused as a number | sw | `(ii) Clean it.` | number | number | yes |
| 45 | refused as a number | en | `(i) Clean it.` | number | number | yes |
| 46 | refused as a number | sw | `(i) Clean it.` | number | number | yes |
| 47 | refused as a number | en | `iv) Clean it.` | number | number | yes |
| 48 | refused as a number | sw | `iv) Clean it.` | number | number | yes |
| 49 | refused as a number | en | `i. Clean the drinkers.` | number | number | yes |
| 50 | refused as a number | sw | `i. Clean the drinkers.` | number | number | yes |
| 51 | refused as a number | en | `Every week I check the drinkers.` | number | number | yes |
| 52 | refused as a number | sw | `Every week I check the drinkers.` | number | number | yes |
| 53 | shown (no other fault) | en | `I suggest you mix the feed well.` | None | None | yes |
| 54 | shown (no other fault) | sw | `Banda C liwe safi.` | None | None | yes |
| 55 | shown (no other fault) | en | `Clean house C well.` | None | None | yes |
| 56 | shown (no other fault) | en | `Give vitamin D in the water.` | None | None | yes |
| 57 | shown (no other fault) | en | `For a small flock, I suggest you clean the drinkers often.` | None | None | yes |
| 58 | shown (no other fault) | en | `Every few days, I would check the litter.` | None | None | yes |
| 59 | shown (no other fault) | en | `IIII` | None | None | yes |
| 60 | shown (no other fault) | sw | `Mimi nitakusaidia ili banda liwe safi.` | None | None | yes |
| 61 | "ml": no number; withheld as a dose word, as at Base-sha | en | `Use ml of water.` | ['dose'] | ['dose'] | yes |

## Coverage by test

| AC | Tests (in `tests/test_planner_t070_one_reading_rule.py` unless noted) | Cases |
| --- | --- | --- |
| AC1 | `test_ac1_a_refusing_character_refuses_the_reply_as_layout`, `..._look_alike_letter_in_place_of_a_latin_a...`, `..._a_tab_is_not_refused...`, `..._each_line_break_form_is_not_refused...`, `..._the_same_reply_without_the_character_is_shown`, `..._a_letter_of_another_script...`; pages: `test_planner_t070_pages.py::test_ac1_ac4_a_refused_reply_ends_in_the_busy_message_on_step_1_and_step_2` | both languages |
| AC2 | `test_ac2_each_entry_is_withheld_in_upper_case_and_capitalised` (every entry of the eleven (4) lists at Base-sha, 568), `..._each_phrase_is_withheld_split_by_punctuation_markup_or_one_line_break` (452 phrases x 19 gaps), `..._each_word_is_withheld_possessive_hyphenated_curly_or_full_width` (109 words x 6 forms), `..._the_named_examples_in_both_languages`, `..._a_blank_line_ends_the_sentence_so_a_phrase_split_by_one_is_not_matched_by_that_entry` | every entry, both languages |
| AC3 | `test_ac3_*` (every safe phrase and allow-list entry with space, tab, line breaks and punctuation; the named safe-phrase splits; the comma-broken entry; punctuation outside an entry; both list fingerprints unchanged); the kept `test_planner_t067_safe_phrases.py`, `test_planner_t069_number_traps.py`, `test_planner_task026.py`, unchanged and passing | |
| AC4 | `test_ac4_*` (every figure form, both languages); pages: `test_planner_t070_pages.py::test_ac4_markup_and_an_entity_are_shown_as_typed_on_the_step_1_page` and `..._step_2_page` | both languages, step 1 and step 2 |
| AC5 | `test_ac5_*` (refused words, labels, shown texts, stated costs) | both languages |
| AC6 | `test_ac6_*` (every ADR time and count word is in `check._TIME_COUNT_WORDS`; `check._ROMAN_EXCEPTIONS` is a subset of ADR-004's list; both are frozensets; each word's behaviour) | exact |
| AC7 | the full suite, the scored run and the diff above | |

## AC6 detail

`check._TIME_COUNT_WORDS` holds the 23 words ADR-004 (3.0) (ii) (c) lists (week, weeks, day, days, month, months, year, years, step, stage, phase, batch,
flock, house, part, wiki, siku, mwezi, mwaka, hatua, kundi, banda, nyumba); no approved time word exists yet. `check._ROMAN_EXCEPTIONS` holds exactly the 26
words ADR-004 lists (mix, mi, di, li, vi, ci, xi, mm, mmm, cm, ml, cl, dl, cc, mc, md, cd, dc, dx, lx, xl, xc, xx, civ, dix, lix). The test fails if a listed time or
count word is missing, and fails if the exception list holds a word ADR-004 does not list. The number words themselves are the number reader's own lists
(`apps/numreader/reader.py`, read and imported, not changed).

## AC2: the blank-line reach, stated (RISK-003)

A withholding gap holds at most one line break, and a blank line (a line holding nothing but spaces or tabs) ends the sentence (ADR-004 (3.0), (3.1)). So
"Your budget covers", a blank line, "new chicks." is not matched by the budget-covers entry, and a reply with no other fault is shown. Observed in the case table (rows
marked "RISK-003 stated reach") and by `test_ac2_a_blank_line_ends_the_sentence_...`. This is a stated reach of the design, recorded here as such, not a defect of the build.
The reach covers every withholding match, not only the (4) lists: the warming-way lists, and the ordinal find (including the Swahili concord-plus-number pair) are
also not matched across a blank line, where Base-sha (gap `\s+`) matched them (added by the lead after review, reviewer-1 finding 1).

Word edge (reviewer-1 finding 2, accepted by komy 2026-12-18, "Accept, note it"): a word is a run of letters and digits (ADR-004 (3.0)), so an underscore is no part of a word.
An allow-list or safe-phrase entry touching an underscore ("_No profit is guaranteed_", "x_at once", "_mara moja") is now matched and set aside, so the reply is shown where
Base-sha withheld it. None of the 517 NFR-006 texts changes result.

## Changed existing test lines (AC7, RISK-223)

**None.** No existing test file or line is changed, so no allowance from the packet's "Planner tests at the base" is used. `git diff 372a70f --stat` (tracked files):

 apps/planner/check.py | 377 ++++++++++++++++++++++++++++++++++++++++++++++----
 1 file changed, 352 insertions(+), 25 deletions(-)


Untracked (new) files at the head:

docs/evidence/TASK-041-evidence.md
tests/test_planner_t070_one_reading_rule.py
tests/test_planner_t070_pages.py


The instruction texts (`AI_INSTRUCTIONS`, `STEP2_INSTRUCTIONS`), the request builder and `apps/planner/client.py` are not in the diff, so they are byte-identical to Base-sha; so are the list files
(`apps/planner/lists/*.json`, their fingerprints pinned by the kept tests), `apps/numreader/`, `templates/`, `config/`, migrations and dependency files.

## Things worth knowing (not acceptance criteria)

- The refusal costs the design states (RISK-012) are built as stated and tested in `test_ac5_stated_costs_are_refused`: an all-capital acronym that is also a numeral (CV, MD, CD, DC, XL, MM, ML, MIX), a lower-case "iv" or other numeral off the exception list,
  "(i)" and "(ii)" labels, "step I", a first-person "I" straight after a time or count word with no comma, "sitasita" and doubled number words written as one word.
- Choices the design leaves open, settled in the withholding direction: a list label in brackets is any standard Roman numeral of two or more letters or a lone I, V or X
  (so "(ml)" and "(mix)" refuse; "(a)" to "(d)" do not); at a line start a numeral followed by ")" or "." refuses even after a list mark ("- iv)"), so a line that opens "i.e." refuses;
  "week I'm" refuses (the apostrophe ends the word "I"); run-together number words use the number reader's English and Swahili number words plus its ordinals and "pili" ("pilipili" would refuse);
  a full stop followed by a space ends a sentence (so ". . ." is not an ellipsis gap), while three or more full stops, or "…", never do; "İ" (capital I with a dot) is read as "I".
- Not covered by ADR-004 and not built: a combining accent mark put inside a word splits it for the matches, and the reply is not refused as layout (ADR-004 refuses only control and format characters and other scripts' letters). For the designer.
- Performance: a 44,000-character reply is checked in about 0.15 s and a 120-character one in about 0.4 ms (Base-sha: 0.27 ms); the full suite took 36 min 6 s against 33 min 41 s for the base run on the same machine.
- No real Claude reply was tested; the lists stay made up and unchecked.
