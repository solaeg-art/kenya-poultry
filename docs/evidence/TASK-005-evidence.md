# TASK-005 evidence — planner form, notice, refusals and one-time token

- Task: I-002 TASK-005 (SLICE-002), built and tested under T-016.
- Evidence owner: tester (building team) — fresh session, pass 1.
- Date: 2026-12-07.
- Repository: solaeg-art/kenya-poultry, clone /home/user/nakuru-poultry-platform.
- Base: `b9dd092` (main; Base-sha 7d076b3 plus TASK-004's PR 15).
- Branch head: **`7972bd0`** (`7972bd05101900740430e2582991ee5a7dc2c797`),
  "T-016: planner form, notice, input checks and one-time form token
  (I-002 TASK-005; review pass 2: PASS)".
- Working tree clean at the head.
- Data: **made-up only**. Wording, ranges, fixtures, tokens, counties and
  the privacy contact are synthetic; the privacy contact is the
  owner-approved `privacy-contact@example.invalid` placeholder marked
  unapproved. No real name, phone number, plan or personal data was used or
  observed.

## Result per acceptance criterion

All six criteria are met. Every criterion has at least one covering test in
new files only (`tests/test_planner_form.py`,
`tests/test_planner_cookieless.py`); no existing test was changed.

### AC1 — the two form pages have exactly FR-001's fields and choices

**Met.** `tests/test_planner_form.py::test_ac1_form_fields_are_exactly_the_twelve[sw]`
and `[en]` GET `/planner/sw/` and `/planner/en/` (status 200), parse the
rendered HTML and assert: exactly the twelve FR-001 field names in order
(`length, width, unit, county, budget_band, layers, water_source, power,
flock_start, warmth, ground, experience`) with no other visible field (the
only hidden field is `form_token`); zero `<textarea>`; each select's option
values equal `fields.FIELDS` (metres/feet; the 3 budget bands; piped,
borehole, rain_tank, none; mains, solar, none; `not_sure` on flock start,
warmth and ground; no `not_sure` on experience); the county options equal
the 47 Kenyan counties; the "layers only" statement is shown; no field label
mentions name, phone or bird type. `test_ac1_each_page_links_to_the_other_language`
asserts the cross-link on both pages. `test_fields_match_fr001_exactly`
checks the shape independently of rendering.

### AC2 — the notice block, word for word, before submit, both arrangements

**Met.** `test_ac2_notice_shows_every_entry_word_for_word_before_submit[sw]`
and `[en]` assert every paragraph of `wording.notice(lang, arrangement)` is
present in the rendered notice block and that the block precedes the submit
button. `test_notice_entries_cover_every_fr011_element` asserts one entry per
FR-011 element in display order plus both Anthropic slots, in both
languages. `test_ac2_standard_arrangement_shows_komys_q066_sentence` asserts
komy's Q-066 sentence byte-for-word under standard keeping;
`test_ac2_zero_retention_arrangement_shows_that_slots_entry_instead` asserts
the zero-retention slot shows and Q-066 does not; with no record the standard
sentence shows. `test_no_anthropic_sentence_says_the_copy_is_gone_within_31_days`
finds no "31" and no "shortest" in any Anthropic/Claude sentence of the
notice, in either language. `test_english_warning_is_komys_q057_text_word_for_word`
pins Q-057. The contact shown is the owner-approved made-up, unapproved
stand-in (komy's Q1 answer, below), not a real contact.

### AC3 — non-fitting inputs get the plain message, no plan, no AI request, one count

**Met.** `test_ac3_inputs_that_do_not_fit_get_the_plain_message` runs the
nine FR-009 refusal directions in both languages (18 ids): length below and
above, width below and above, layers not whole / below / above, land that
cannot fit the smallest house, and a budget band that cannot fit it. Each
asserts status 200, the FR-009 plain message in the page's language, zero
new plan rows, zero stand-in requests, and exactly one invalid-input count
per refused submit. `test_ac3_every_refused_submit_counts_once` submits all
18 in one day and asserts the count equals the number of submits.
`test_ac3_a_submit_without_a_form_token_is_refused_and_counted` covers the
missing-token case. The made-up ranges table is marked unchecked and
fingerprinted (`test_ranges_table_is_made_up_unchecked_and_complete`).

### AC4 — zero cookies for every visitor state and no read of `request.user` or the session

**Met.** `tests/test_planner_cookieless.py` reuses the visitor states of
`tests/test_content_reader_cookies.py` unchanged (no-session, half-finished
sign-in, unknown session cookie, expired, revoked, ended party, and
helper/supplier/pickup-agrovet/komy signed in). On GET of both form pages and
POST of both submit addresses each state gets **zero `Set-Cookie` headers**,
and the non-planner home-page cookie baselines stay unchanged.
`test_ac4_planner_handling_reads_neither_the_user_nor_the_session` installs
the powered no-read spy (it patches `AuthenticationMiddleware.process_request`
and wraps the resolved user in an attribute-access recorder, and spies
`SessionStore` reads) and asserts no read comes from planner code or template
rendering, per the lead's F-023 exclusion for the shared middleware.
`templates/planner/form.html` loads no outside resource and carries
`<meta name="referrer" content="same-origin">`; the same is enforced in the
AC5 test. The unchanged `tests/test_content_reader_cookies.py` passes in the
full suite.

### AC5 — each form page's first load is at most 100 KB, both languages

**Met.** `test_ac5_first_load_is_within_100kb_and_loads_nothing_outside[sw]`
and `[en]` render each page and assert ≤ 102,400 bytes, no `<img`,
`<script`, `<link`, `src=`, `http://` or `https://` marker (the CSS is
inline), and the same-origin referrer meta.

Page weights (template-derived from `form.html`, `wording.json` and
`fields.py`; the page loads no sub-resource, so "the page and every resource
it loads" is the page alone):

| Page | First load | Limit | Headroom |
| --- | --- | --- | --- |
| `/planner/sw/` | ≈ 6.7 KB (order 6,700 bytes) | 100 KB | >93% |
| `/planner/en/` | ≈ 6.4 KB (order 6,400 bytes) | 100 KB | >93% |

### AC6 — one form token makes exactly one plan and one stand-in request

**Met.** `test_ac6_second_submit_of_the_same_token_shows_the_plan` sends the
same token twice sequentially: both responses 200, the plan is shown, and
exactly one plan row and one stand-in request exist.
`test_ac6_simultaneous_submits_of_one_token_make_exactly_one_plan` runs with
`transaction=True`, a 1.0 s slowed stand-in, two threads released by a
barrier and per-thread connections: both responses 200, exactly one plan row
and one stand-in request, and each response shows the plan or the busy
message. The claim is the unique insert of the token hash inside its own
`transaction.atomic(using="planner")`; the loser gets `IntegrityError` and
only then enters the policy scope to read the matching row.

### Uncovered criteria

None. All six have covering tests and all pass.

## Test results

### Local full suite

Command:

    NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -v -rA

Result: **529 passed in 160.10s (0:02:40)**, 0 failed, 0 errors, 0 skipped.
529 ids = 481 existing ids at `b9dd092` (unchanged, green) + 48 new planner
ids (42 instances in `tests/test_planner_form.py`, 6 in
`tests/test_planner_cookieless.py`). Tests authored by: implementer this
task, new files only.

### GitHub CI on the branch head

- Run: **47736014568** on `t-016-task005`, headSha
  `7972bd05101900740430e2582991ee5a7dc2c797`, conclusion **success**
  (2m28s). `gh run view` job `test` success; step
  "Run python -m pytest --create-db" success.
- Pytest summary line: **`529 passed in 105.46s (0:01:45)`**.
- CI created and used the planner test database: the job log shows live
  statements on `"planner_plan"`, including the expected
  `duplicate key value violates unique constraint
  "planner_plan_token_hash_key"` from the simultaneous AC6 test. The 529-id
  green run also shows the third database alias disturbed none of the 481
  existing ids.
- Python on CI stays 3.12 (local run is 3.13); CI is the authoritative run.

### Scope check

`git diff --name-status b9dd092 7972bd0` shows only additions under
`apps/planner/**`, `templates/planner/**` and the two new
`tests/test_planner_*.py` files, plus modifications to exactly
**`config/settings/base.py`** and **`config/urls.py`**. No existing test,
`requirements.txt`, deploy file, workflow, existing migration or
`templates/web/*` file changed.

## Owner's four answers (komy, copied from the T-016 Decisions log)

1. **Q1 — privacy contact:** "Placeholder for now (Recommended)": test copies
   show a made-up, clearly unapproved privacy contact from the wording list;
   the real contact is supplied before launch. Carried as a note for the
   SLICE-007 and SLICE-008 launch checks. AC2's method text says only that the
   contact shown is that stand-in; the criterion is otherwise unchanged.
2. **Q2 — thin pieces:** "Yes, thin versions here (Recommended)": thinnest
   ranges table, plan row and recording stand-in, with an interim page after a
   valid submit; TASK-006 and TASK-007 replace them; criteria unchanged.
3. **Q3 — database command:** "Yes, include it here (Recommended)": the
   planner database command is added to Files in scope (outside any criterion)
   and to the implementer's permitted paths.
4. **Q4 — defaults:** "Approve with defaults (Recommended)": class standard
   (decided by the human); branch `t-016-task005` from `b9dd092`; OpenCode
   workers with different makers; task-only permissions probed live; pushes
   allowed; pull request and merge after CI when review and tests pass.

## Known limits carried forward

From review pass 2 (findings 1–6):

1. **[medium] Private model registry hides the plan model from Django's
   migration machinery.** `Plan` is not in the global `Apps` registry, so a
   later `makemigrations` would propose dropping `planner_plan`, and
   `introspection.django_table_names()`/pytest-django `flush` never truncate
   it (the simultaneous AC6 test cleans up its own rows). Not an AC break
   today; TASK-006/007 must add planner migrations deliberately and/or move
   the model into the registry if the existing trace-test constraint can be
   met another way.
2. **[low] The AC4 `request.user` recorder catches attribute reads but not
   `str(request.user)`, `repr(request.user)` or `==`.** No live planner read
   exists (the planner code contains no `request.user`); a static
   "no `request.user` under `apps/planner/`" assertion was suggested.
3. **[low] `submit` does not check `request.method`.** A GET to a submit
   address is counted as an invalid input; a crawler/prefetch could inflate
   the daily count. TASK-009's counters page inherits this.
4. **[info] The planner-side service-boundary check scans only `views.py`,
   `urls.py` and the management command.** A direct `Plan.objects` read in
   another planner module would not be caught.
5. **[info] `initial = True` on migration `0002_plan` is semantically wrong**
   (only an app's first migration is initial). No effect on a plain
   `migrate`/`pytest --create-db`; drop the flag when the migration is next
   touched.
6. **[info] The `apps/planner/models.py` docstring still carries the
   inaccurate `test_content_backoffice.py` reason** that review pass 1
   corrected in the Decisions log; the accurate reason is
   `tests/test_content_reader_trace.py` alone.

From review pass 1 (carried as notes, no code change):

7. **[info] The thin stand-in's request list is unbounded process memory**
   for tests/staging; TASK-007's full stand-in must bound and expire it.
8. **[info] A plan row can be left in state `"writing"`** if a crash happens
   between the claim and `finish()`; every later submit of that token then
   shows the busy message for ever. TASK-008's five-minute attempt sweep
   (design flow 16) must clear such rows.
