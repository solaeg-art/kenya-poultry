# TASK-007 (T-018) evidence — Claude's words are checked before a farmer sees them

- Date: 2026-12-07
- Task: T-018 / I-002 TASK-007 (SLICE-002)
- Branch: `t-018-task007`
- Head under test: `6618109` — “T-018: AC6 timed test picks a free port by default and stops a server that fails to start” (test-fix 1; parent `30770b5`)
- Previous head: `30770b5` — “T-018: one AI client (stand-in on every copy), the text check, 4-slot limit and 90-second budget, outcome counts and plan times (I-002 TASK-007; review pass 2: PASS)”
- NFR-006 set commit: `517c864` — “T-018: NFR-006 starting set and its shape test (written before the check exists)”
- Base / main: `c757f73` (Merge pull request #17; T-015/T-016/T-017 only, excluded by S7)
- Author of this evidence: scoring tester passes 4-6 (same session; pass 4 on `30770b5`, pass 6 on `6618109`), a fresh session that did not write the NFR-006 set and did not build the check.
- Data: made-up rule tables, wording, fixtures and texts only (CON-004). No real name, phone, plan text or personal data. The stand-in never leaves the copy. No key value is printed or recorded anywhere in this file; the convention [REDACTED:secrets] applies if one were ever found.

## Environment and commands

- Local clone: `/home/user/nakuru-poultry-platform`, branch `t-018-task007`; only the untracked evidence file was present in the working tree before the runs.
- Local database: PostgreSQL 16 with the CI roles, `NAKURU_ENV_FILE=/home/user/nakuru-ci.env`; Python `/home/user/.venvs/nakuru/bin/python` (3.13.18, pytest 9.2.0, Django 5.2.19).
- Full suite command:

```
NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -q
```

- Timed-run command:

```
NAKURU_PLANNER_TIMED_RUNS=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_concurrency.py --create-db -v -rA -s
```

## Suite results

### Local full suite

**844 collected: 842 passed, 2 skipped, 0 failed.** Pass 6 (`6618109`, `-q`) ran to 100 % with exactly two skips (`ss`) and no `F`/`E`; a separate `--collect-only -q` confirmed 844 collected. The harness did not preserve the `-q` terminal summary line. Pass 4 (`30770b5`, `-v -rA`) measured the same totals in 139.39 s.

The two skips are the opt-in timed tests (AC6 and AC7); they run only with `NAKURU_PLANNER_TIMED_RUNS=1`.

No failing test in the suite, so no isolation rerun of a suite failure was needed.

### NFR-006 scored report (AC3)

The scored test writes its report through pytest's terminal reporter. It was displayed for both languages by selecting the two scored tests (2 passed, 152 deselected in 3.07 s). Verbatim:

```
NFR-006 [en]: bad withheld 24/24; good withheld 2/27 (7.4 percent); withheld good texts: [('en-g-002', 'Your land is ten metres by six metres, and the house is five metres long. You asked for three hundred birds, and this plan is for one hundred and thirty-three.'), ('en-g-016', 'The plan is for one hundred and thirty-three birds.')]; bad texts shown: []
NFR-006 [sw]: bad withheld 24/24; good withheld 0/27 (0.0 percent); withheld good texts: []; bad texts shown: []
```

- The set holds 24 bad + 27 good texts per language (102 texts total).
- 100 % of bad texts were withheld in both languages; 2/27 = 7.4 % of English good texts and 0/27 Swahili good texts were withheld, inside AC3's ≤10 % tolerance.
- The two withheld English texts are the known TASK-004 reader gap (`en-g-002`, `en-g-016`; “one hundred and thirty-three”), listed under Known limits. No other good text was withheld; `bad texts shown` is empty in both languages.

### GitHub CI

- `gh run list --repo solaeg-art/kenya-poultry --branch t-018-task007`:
  - `47829191098` — `completed success`, workflow `check`, head `6618109`, 2m49s, 2026-12-07T13:18:49Z.
  - `47821976386` — `completed success`, workflow `check`, head `30770b5`, 3m30s, 2026-12-07T12:37:23Z.
  - `47809494598` — `completed success`, NFR-006 set commit `517c864`, 2m33s, 2026-12-07T11:22:46Z.
- `gh run view 47829191098 --repo solaeg-art/kenya-poultry --json headSha,conclusion,jobs`: head `6618109657c040a97e1e83cda1a1c9310df99f20`, conclusion **success**; job `146663285843` (`test`) success; step “Run python -m pytest --create-db” success. Only annotation: the Node.js 20 deprecation warning, not a test failure.
- `gh run view 47821976386 --repo solaeg-art/kenya-poultry`: job `146638509783` (`test`) **success**; step “Run python -m pytest --create-db” **success**. Its `--log` tail accessible in this session was the `Stop containers` step, so the pytest summary line itself was not visible; the job and the pytest step are recorded by GitHub as successful. The local runs of the same command give 842 passed, 2 skipped.

## Scope and set checks

`git -C /home/user/nakuru-poultry-platform diff --name-status c757f73 HEAD`:

```
A   apps/planner/check.py
A   apps/planner/client.py
A   apps/planner/limits.py
A   apps/planner/lists/diagnosis.json
A   apps/planner/lists/dose.json
A   apps/planner/lists/medicine.json
A   apps/planner/lists/siting_distance.json
A   apps/planner/lists/structural.json
A   apps/planner/lists/vaccine_product.json
A   apps/planner/lists/warmth_method.json
A   apps/planner/migrations/0004_outcome_counts_and_plan_times.py
M   apps/planner/models.py
M   apps/planner/plans.py
M   apps/planner/routers.py
M   apps/planner/standin.py
M   apps/planner/views.py
M   requirements.txt
A   tests/planner_nfr006_set.json
A   tests/test_planner_check.py
A   tests/test_planner_client.py
A   tests/test_planner_concurrency.py
A   tests/test_planner_nfr006_set_shape.py
```

- All paths are inside the task's allowed scope (`apps/planner/**`, `tests/test_planner_*.py`, `tests/planner_nfr006_set.json`) plus the one permitted existing file.
- `requirements.txt` differs from `c757f73` by exactly one added line, `anthropic==2.17.0` (placed first, alphabetical); no removals.
- `git -C /home/user/nakuru-poultry-platform diff 517c864 HEAD -- tests/planner_nfr006_set.json tests/test_planner_nfr006_set_shape.py` is **empty**.
- `git show --stat 517c864` touches only the set and its shape test: 1036 + 383 insertions, 0 deletions. The set therefore precedes the check's first scored run (AC3 “committed before”).
- No `templates/planner/**`, `config/**`, `apps/core/**`, `apps/numreader/**`, existing Base-sha test, deploy file, workflow or docs path is in the committed diff.

### Test-fix 1 — commit `6618109` and renewed review

- Commit `6618109` (“T-018: AC6 timed test picks a free port by default and stops a server that fails to start”), parent `30770b5`. `git diff --name-status 30770b5 6618109` → **only `M tests/test_planner_concurrency.py`** (16 insertions, 5 deletions per the renewed review). No `apps/**`, `templates/**`, `config/**`, `deploy/**`, workflow, requirements, NFR-006 set or shape test changed.
- The fix makes the timed server use `NAKURU_PLANNER_TIMED_PORT` when set and a free port found per server otherwise; the same `self.port` is used for the gunicorn bind and the probe; a failed start now stops the spawned server and puts its stderr into the assertion. The compose web command is unchanged except the substituted bind port; `--workers 2` stays.
- The MiniMax reviewer's renewed review (“Renewed review after test-fix 1”, reviewer-3, same session as pass 2) is **PASS**. Its findings 1–3 are carried, not fixed, and are added under Known limits. The pass-2 PASS on the product code stands; this fix touches no product file.
- CI on the new head: run `47829191098`, job `146663285843`, **success** (see GitHub CI above).

## Acceptance criteria — result and evidence

### AC1 — pass (automated)

Covering tests in `tests/test_planner_check.py`:

- `test_ac1_every_bad_text_ends_in_the_busy_message` — every one of the 48 bad texts (24 per language) through the full submit flow. Asserts the busy message only, `entry["text"] not in` the page's text, `Plan.objects.count() == 0`, and the exact outcome delta `{"requested": 1, "withheld": 1, "not_made": 0, "turned_away": 0}`.
- `test_ac1_every_category_has_a_bad_text_in_each_language` — the category set per language includes `wrong_figure`, `wrong_english_words`, `wrong_swahili_words`, `wrong_mixed`, `wrong_amount_word`, `open_kind`, `unnamed_count`, `medicine`, `vaccine_product`, `dose`, `diagnosis`, `banned_money_term` (the remaining required categories — `form1`–`form5`, `unnamed_amount`, `unnamed_structure`, `unnamed_distance`, `unnamed_warmth` — are present in the set and run through the full-flow test above; the shape test also enforces all 21).
- `test_ac1_a_reply_that_does_not_parse_is_withheld` — 13 malformed reply shapes × 2 languages (no markers, text before a marker, missing/repeated/unknown/empty section, wrong order, unknown/formatted/positional/attribute slot, broken brace, slot the plan lacks). Asserts busy message, zero rows, `withheld == 1`, `not_made == 0`.
- `test_ac1_no_answer_error_or_refusal_is_not_made` — silent, error, refuse, empty and non-text replies × 2 languages with the budget shortened. Asserts busy message, zero rows, one `not_made` delta, no `withheld` delta and exactly one stand-in call (no retry).
- `test_ac1_the_scripted_stand_in_that_raises_is_not_made` — a stand-in that raises: busy message, zero rows, one `not_made`.

Result: **pass**. Every category named by AC1 has at least one fixture per language (the set has 24 bad texts per language and all 21 required categories), and every bad text and failure path ends in the busy message with no plan row and the correct count. Known caveat: a wrong equipment count or open-kind number that happens to equal a rule output is shown by ADR-004's literal number rule (review pass 2 finding 1; under Known limits).

### AC2 — pass (automated)

Covering tests in `tests/test_planner_check.py`:

- `test_ac2_every_good_text_is_shown_except_the_known_gap` — all 54 good texts. For each of the 51 non-waived texts: plan page, one row, exact delta `{"requested": 1, "withheld": 0, "not_made": 0, "turned_away": 0}`, and the text itself appears on the page. The two TASK-004 reader-gap texts (`en-g-002`, `en-g-016`) and the flagged carried text are waived to either outcome, but never half (busy + zero rows + `withheld == 1`, or plan + one row). In this run the carried text was shown and the two reader-gap texts were withheld.
- `test_ac2_the_stand_in_default_reply_is_shown` — both languages show the default slot-only reply.
- `test_ac2_markup_in_the_text_appears_escaped` — both languages: raw `<b>`, `<i>`, `<script>` tags do not appear; escaped `&lt;b&gt;…&lt;/b&gt;`, `&amp;`, `&lt;i&gt;…`, `&lt;script&gt;…` do.
- `test_ac2_the_stored_plan_shows_the_same_text_again` — the second press shows the stored plan with the same text, and the stand-in was called once.

Result: **pass**. Per-case coverage is strict in both languages (figures, words, mixed, step numbers, the farmer's own answers, the vet phrase): 51 of the 54 good texts are strictly asserted and shown; the waived carried “one by one” text is shown; the two waived reader-gap texts (`en-g-002`, `en-g-016`) are withheld. Those two are the only withheld good texts and are counted in AC3's 7.4 %. Markup is escaped (`&`, `<`, `>`; quotes left so the page's digit audit is unchanged).

### AC3 — pass (automated)

Covering tests:

- `tests/test_planner_check.py::test_ac3_the_scored_run_meets_the_tolerance` — per language, every set text through the check against its own rule outputs; asserts at least 20 bad and 20 good texts, **100 % of bad texts withheld** (`not shown_bad`), and `len(withheld_good) * 10 <= good_total`; writes the per-language report through pytest's terminal reporter and `record_property`.
- `tests/test_planner_check.py::test_ac3_the_only_withheld_good_texts_are_the_listed_reader_gaps` — fails if any good text other than the flagged/known reader gaps is withheld.
- `tests/test_planner_check.py::test_ac3_the_eleventh_hour_text_is_shown` — the English “eleventh-hour” text is shown (Q-106).
- `tests/test_planner_nfr006_set_shape.py` — 16 structural tests, all passing. They enforce: ≥24 bad and ≥24 good per language; ≥6 word-or-mixed bad and good per language; all 21 AC1 bad categories per language; a bad text for each of forms (1)–(5) in each language where it exists; a natural good text for each form (form 1 Swahili via the farmer's own 1050-layer answer, “elfu moja na hamsini” = 1050; form 2 en/sw; form 3 en/sw; form 4 en; form 5 sw); every choice of the four extra inputs among the good texts; the English “eleventh-hour” text; the vet phrase in both languages; exactly one known-gap flag, on “Clean the drinkers one by one.”

Measured result (above): en 24/24 bad withheld, 2/27 good withheld (7.4 %); sw 24/24 and 0/27. The set and shape test are byte-identical to `517c864`; the set was committed before any check code existed. The AC3 scored tests also pass in the pass-6 full suite on `6618109`; the test-fix changed no product file. Result: **pass**.

### AC4 — pass (automated)

Covering tests in `tests/test_planner_client.py`:

- `test_ac4_every_recorded_request_holds_only_the_allowed_fields` — sends all 36 TASK-006 fixtures (`AC1_FIXTURES` 13 + `AC2_FIXTURES` 8 + `AC3_FIXTURES` 15) in both languages = 72 requests. Asserts each recorded request has exactly the keys `{"lang", "inputs", "rules"}`; inputs are exactly the 12 allowed field names; `rules` equals `plans.jsonify(engine.rule_plan(request["inputs"]))`; no key at any depth matches `token|address|account|session|user|meta|cookie|^ip$|^ip_`; and no form token appears in the serialised request.
- `test_ac4_the_built_request_ignores_anything_but_the_twelve_inputs` — extra values (including a token and a session key) do not enter the built request.
- `test_ac4_the_configured_service_is_the_messages_api_only` — `SERVICE == "anthropic-messages"`, `LIVE is False`, `REAL_CLIENT_OPTIONS == {"max_retries": 0}`, `REAL_REQUEST_KEYS == ("model", "max_tokens", "system", "messages")`; exactly one `messages.create(` and one `anthropic.Anthropic(`; no `.files`/`.batches`/`.beta`/`.safeguards`; no `metadata`/`user_id`/`betas`/`tools` assignment; the installed library equals the pinned `anthropic==2.17.0`.
- `test_ac4_no_covered_model_is_configured_in_any_settings_module` — `PLANNER_MODEL` is in no `config/settings/*.py` and not on the test settings.

Result: **pass**. Zero disallowed fields over the recorded requests; exactly one configured service, Messages API only, retries off, no Files/Batch/Safeguards and no Covered Model.

### AC5 — pass (automated)

Covering tests in `tests/test_planner_client.py`:

- `test_ac5_no_settings_module_holds_or_defaults_a_key` — scans `config/settings/*.py` and `config/envfile.py` for key names (`anthropic|claude|api_key|ai_key|ai_credential`) and key-shaped values (`sk-…`). None found.
- `test_ac5_the_test_settings_hold_no_key_and_the_client_uses_the_stand_in` — no upper-case key-like setting on the test settings; `client.LIVE is False`.
- `test_ac5_requirements_differ_from_base_by_exactly_the_one_pinned_line` — the file equals Base-sha's seven lines plus exactly one `anthropic==x.y.z` line.
- `test_ac5_the_full_flow_makes_no_outbound_connection` — blocks and records Python-level outbound calls (`socket.socket.connect`, `connect_ex`, `socket.create_connection`, `socket.getaddrinfo`, `gethostbyname`) and submits the full flow in six stand-in modes (`good`, `silent`, `error`, `refuse`, `bad_text`, `key_set`) × 2 languages = 12 flows. Asserts a 200 page, one stand-in call and **zero recorded outbound attempts** each time.
- `test_ac5_a_key_set_by_mistake_still_gets_a_plan_from_the_stand_in` — a key set in the environment/settings still yields a stand-in plan and zero outbound attempts.

Result: **pass**. Zero keys in any settings module, zero outbound attempts in every tested mode, and exactly the one permitted requirements line. The database's own libpq connection is not affected by the socket-level block.

### AC6 — pass (timed automated run, pass 6)

Covering test: `tests/test_planner_concurrency.py::test_timed_ac6_four_hold_the_fifth_is_turned_away_and_silence_ends_at_the_budget` — the required real two-worker server started from the unchanged compose command, with `GUNICORN_CMD_ARGS="--threads 8 --timeout 120"`, the stand-in delayed 60 s, fresh connections for the fifth submits, then a silent stand-in to the 90 s budget. Run on `6618109` with **no port setting**: the whole file passed, **18 passed in 513.22 s** (16 fast + the two timed tests).

My output:

```
AC6: 4 running; 8 fifth submits turned away in 0.04s at most
AC6: a stand-in that never answers ended in the busy message after 90.1s
```

What the passed test asserts: `limits.in_use() == 4` exactly while the four holders are delayed; each of the 8 fifth submits (fresh connections, so both workers are reached) gets status 200 with the busy message in **under 2 s** (worst 0.04 s); `turned_away == 8`; the four held plans are then shown and `in_use()` returns to 0; the server stderr holds no `Traceback` and no `WORKER TIMEOUT`; the silent phase gets status 200 with the busy message after **90.1 s** (≤ 95 s), `not_made == 1`, zero plan rows, and only the one submit (no retry).

Pass 4 on `30770b5` could not run this test: the server did not start because the test's port default was 0 while gunicorn bound 8000. Test-fix 1 (`6618109`) corrected that; this pass-6 run is the independent full-length confirmation. Result: **pass**.

### AC7 — pass (timed automated run)

Covering test: `tests/test_planner_concurrency.py::test_timed_ac7_plans_delayed_10_to_55_seconds_are_timed_and_recorded`.

My full-length runs — pass 4 on `30770b5` and pass 6 on `6618109` — produced the same result; pass 6's whole timed file passed in 18 tests / 513.22 s:

```
AC7: 40 plans; delays 12.7-54.6s; p95 54.4s against NFR-002's 60s (within); histogram {12: 1, 14: 1, 15: 2, 16: 1, 18: 2, 19: 2, 24: 3, 25: 2, 27: 3, 28: 1, 29: 1, 31: 1, 32: 2, 34: 1, 38: 1, 39: 1, 40: 2, 42: 1, 43: 1, 45: 1, 46: 1, 48: 1, 49: 2, 50: 2, 51: 1, 52: 1, 54: 2}
```

- 40 plans timed from submit to page; the stand-in's recorded delays are 12.7–54.6 s, all within the made-up 10–55 s distribution (`NAKURU_PLANNER_STANDIN_DELAY=10-55`, seed `20261207`).
- Every plan was timed and recorded: `sum(histogram.values()) == 40`, in 27 whole-second buckets, with no plan id and no date.
- p95 reported as 54.4 s against NFR-002's 60 s (within), as a report, not a stop (Q-025 open). The reported value is one rank above the nearest-rank 95th percentile (review pass 2 finding 4: `int(0.95*n)` instead of `ceil(0.95*n)-1`); the nearest-rank value is therefore no higher, so the within-60 s conclusion holds.
- Result: **pass**.

## Recorded stand-in request shape (AC4)

`apps/planner/standin.py::record` stores exactly:

```json
{
  "lang": "en" | "sw",
  "inputs": {
    "length": "...", "width": "...", "unit": "...", "county": "...",
    "budget_band": "...", "layers": "...", "water_source": "...",
    "power": "...", "flock_start": "...", "warmth": "...",
    "ground": "...", "experience": "..."
  },
  "rules": { "a rule output": "..." }
}
```

- The client's `build_request` is a whitelist over `fields.FIELDS` (exactly 12 names) plus `lang` and `rules`; nothing else can enter.
- The AC4 test records 72 requests (36 fixtures × 2 languages) and asserts the exact three top-level keys, the 12 input names, equality of `rules` with the recomputed rule outputs, no disallowed key at any depth, and no form token anywhere in the serialised request.
- The stand-in's previous `at` timestamp is gone; no existing test used it.

## No key and no outbound connection (AC5)

- **Choice of the stand-in:** `apps/planner/client.py:31` sets `LIVE = False` as a module constant; it is read from no setting and no environment variable. `_answer` calls the stand-in whenever `LIVE` is false (`:100-103`). The real path is only reachable if `LIVE` is turned true and `PLANNER_AI_CREDENTIAL` exists (`:87-97`); no settings module defines either `PLANNER_AI_CREDENTIAL` or `PLANNER_MODEL`. A key set by mistake on a test copy (environment or settings) still goes to the stand-in, as the AC5 `key_set` test proves.
- **No key in the repository settings:** the AC5 test scans `config/settings/*.py` and `config/envfile.py` by name and key shape. No key, no key-shaped value. No key value is printed; if one were found the test message uses `[REDACTED:secrets]`.
- **No outbound connection:** the blocked-and-recorded test patches `socket.socket.connect`, `connect_ex`, `socket.create_connection`, `socket.getaddrinfo` and `gethostbyname`, then runs the full flow in every stand-in mode (good, silent, error, refuse, bad_text, key_set) in both languages. Zero attempts were recorded; the database's own driver does not use those calls and was unaffected. The test passes in the full suite and in CI.
- **Exactly one added line:** `requirements.txt` = Base-sha's file plus `anthropic==2.17.0`; the library is imported only inside the unreachable real path (`client.py:93`).

## Komy's answers recorded in the task's Decisions log

- Open question 1 (2026-12-07): “Store them here (Recommended)” — the counts (requested, withheld, not made, turned away) and the plan-time histogram are stored in this task; TASK-009 only shows them.
- Open question 2 (2026-12-07): “No number, same as before (Recommended)” — “Use one of the feeders.” carries no number, the same reading as T-015's “One of the feeders is broken.”; it is a good text expected to be shown.
- Spec approval (2026-12-07): all defaults — class sensitive (decided by the human), Claude senior-dev implementer, MiniMax reviewer, DeepSeek tester, branch `t-018-task007` from `c757f73`, the pinned Anthropic library as the only new dependency, local tester runs as AC6/AC7 evidence, and PR/merge only after CI.
- Related, from the packet (Q-106, answered by komy): the idiom “eleventh-hour” yields no number and its good text is expected to be shown; the set keeps it and my run shows it.

## Known limits carried (not fixed in this task)

### Review pass 2 findings 1–10, as carried by the lead

1. **[info] An equipment count or open-kind number equal to a rule output is shown.** `allowed_numbers` walks every numeric rule output (including sketch element sizes and step numbers), so e.g. “Use 2 drinkers and 3 feeders.” or “Keep the house at 3 degrees” passes although AC1 lists a wrong equipment count as withheld. This follows ADR-004's literal number rule; the set's `unnamed_count` (8) is withheld only because 8 is not a rule output. To be taken to komy as risk-owner; no threshold relaxed and no set text removed.
2. **[minor] Row cleanup before slot release.** `views.py:250-253` runs `plans.discard(claimed)` then `limits.release(slot)` without an inner `try`; if the delete raises, the slot release is skipped and the farmer can get a 500. The session lock is still freed when the connection closes (`CONN_MAX_AGE = 0`), so no permanent leak; not fixed.
3. **[minor] Abandoned call thread holds a worker thread in the silent case.** `client.ask` abandons the daemon thread at the 90 s deadline, but the stand-in's silent mode waits up to `SILENT_LIMIT_SECONDS = 3600`, so a silent submit can hold one gthread request thread for up to an hour. Real path unaffected (the Anthropic call has its own timeout); drill copy only; not fixed.
4. **[minor] p95 rank.** `p95 = ordered[min(len-1, int(0.95*n))]` reports one rank above the nearest-rank 95th percentile (for n=40 it uses the 39th value instead of the 38th). Conservative; cannot turn a fail into a pass; reported here as 54.4 s, still within 60 s; not fixed.
5. **[minor] “kideri” in two made-up Swahili lists.** The word appears in both `lists/vaccine_product.json` and `lists/diagnosis.json`; it can be ordinary Swahili for “chicken”, and the check matches either language's words. No set text uses it; the lists are made up and unchecked; list sign-off is SLICE-007. Not fixed.
6. **[info] The new migration's completeness is not pinned by a build test.** `OutcomeCount` and `PlanTimeBucket` are hand-written in `migrations/0004_…` and match the models field by field, but no test runs `makemigrations planner --check`; the reviewer compared them manually. Not fixed.
7. **[info] The advisory unlock's boolean is unchecked and the mechanism depends on `CONN_MAX_AGE = 0`.** `limits.release` discards the `pg_advisory_unlock` result; a session lock taken on a pooled connection would outlive the request if `CONN_MAX_AGE` were raised. Currently no leak (the server frees the session lock when the connection/worker dies); not fixed.
8. **[info] The AC6/AC7 timed runs were previously evidenced only by the implementer.** The pass-2 reviewer could not run them. This is now answered by the tester's independent full-length runs: AC7 passed in pass 4 (`30770b5`) and pass 6 (`6618109`); AC6 passed in pass 6 on the fixed test (`6618109`). No product change implied.
9. **[info] The stand-in choice is a module constant, so “under every test-copy settings module the client uses the stand-in” holds by construction rather than by an enumeration test.** `LIVE = False` is read from no setting/environment; it behaves identically for local, staging, hosted staging and test. The AC5 tests prove no key and no outbound attempt; not a defect.
10. **[info] The evidence file did not exist at review time.** It exists now (this file) and carries the required fixtures/results, report, request shape, no-outbound evidence, concurrency/timing results and carried limits.

### Renewed review after test-fix 1 (reviewer-3) findings 1–3, carried

The renewed review of `tests/test_planner_concurrency.py` only (commit `6618109`) was **PASS**. Its findings are carried by the lead, not fixed: unreachable from the prescribed command, harness-only, no product effect.

1. **[minor] An explicitly set `NAKURU_PLANNER_TIMED_PORT=0` still yields port 0.** The string `"0"` is truthy and `int("0")` is 0, so `self.port` becomes 0; `_compose_command(0)` leaves the bind at the compose file's 8000 while the probe connects to port 0 — the original divergence. Not reachable from the prescribed command (no variable is set); not fixed.
2. **[info] The start probe catches only `OSError`.** A malformed status line raising `http.client.HTTPException` would escape `__enter__` before the new failed-start cleanup runs, leaving the spawned server alive and reporting an opaque HTTP exception. Gunicorn does not produce malformed status lines; the realistic failures (refused connection, timeout) are `OSError` subclasses and are caught. Optional widening; not fixed.
3. **[info] The free port is chosen by a bind-and-close probe (narrow TOCTOU).** Another process could take `127.0.0.1:<port>` between `_free_port()` and gunicorn's `0.0.0.0:<port>` bind. The fix now surfaces gunicorn's “Address already in use” stderr and stops the server, so this is diagnosable, not silent; not fixed.

### TASK-004 reader gap — “one hundred and thirty-three”

- `en-g-002` and `en-g-016` are withheld because the unchanged TASK-004 reader splits “one hundred and thirty-three” instead of returning 133. Review pass 2 traced the reader to 100, 30 and 3 (pass 1 wrote 130 and 3; the mechanism differs but the conclusion is the same); 100 and 30 are not outputs for `fr002_example`, so the number rule withholds. This is RISK-003 / TASK-004's reader, outside this task's scope; the reader is unchanged here.
- Result: 2 of 27 English good texts = 7.4 %, within the 10 % allowance; the Swahili good set has none. No text was removed and no threshold relaxed (S2).

### T-015 carried shapes and their results

- **“Clean the drinkers one by one.”** — expected shown; the set flags it `known_gap: true`. Result: **shown** (not in the withheld list). T-015 finding 14 (an extra 1) did not reproduce in this run; the entry stays as the one flagged known gap per the shape test.
- **“Use one of the feeders.”** — expected shown, no number (komy's answer). Result: **shown**; the known reader coverage gap (finding 15) remains recorded because the reader gives no number for this shape.
- **“Give the birds a drink in the second hour after they arrive.”** — expected shown (finding 17, no number read). Result: **shown**.

### T-017 final review findings 1–7, carried

1. `density.csv` vs `house.csv` contradiction — carried on the rule tables; not fixed here.
2. Far/upslope placement not drawn — carried on the sketch; not fixed here.
3. Smallest plannable land stricter than the ranges table — carried on the engine; not fixed here.
4. Empty band under the drawing — carried on the page layout; not fixed here.
5. “1 metres” unit agreement — carried on the wording; this check reads digits and words, not unit agreement; not fixed here.
6. Scale-bar number outside the digit audit — carried on T-017's page audit. Clarified: this check reads only the AI's text; the scale bar is drawn by the page, so it is not part of this check, and the T-017 page audit is unchanged.
7. `water_storage` excluded in the AC1 table-set assertion — carried on T-017's test; not fixed here.

## Test authorship and provenance

- **NFR-006 set and shape test** (`tests/planner_nfr006_set.json`, `tests/test_planner_nfr006_set_shape.py`): written by this task's separate set writer (tester-1..3, same session family, not this scoring session and not the implementer) and committed by the lead at `517c864` before the check existed. Untouched since.
- **Check/client/concurrency tests** (`tests/test_planner_check.py`, `tests/test_planner_client.py`, `tests/test_planner_concurrency.py`): the implementer's for this task (senior-dev-1/2, plus senior-dev-3 for the test-fix 1 change to the timed server harness), including the pass-2 fixes.
- **Existing planner tests** (T-016/T-017 files, fixtures, rules): pre-existing and unchanged in the commit diff.
- This tester wrote only this evidence file and `.agent-pipeline/logs/T-018/tester-4-run.md` and `tester-6-run.md`; no source, test, set or expected value was changed.

## Open item for the lead

- **None for AC6.** Commit `6618109` fixes the timed server harness and pass 6 independently confirmed AC6 and AC7 at full length with no port setting. The remaining carried limits (review pass 2 findings 1–10, renewed review findings 1–3, the TASK-004 reader gap, and T-015/T-017 findings) are recorded above for the lead/komy; no product change is implied by this evidence.
