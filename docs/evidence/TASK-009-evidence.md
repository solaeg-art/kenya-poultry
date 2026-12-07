# TASK-009 (T-020) evidence

Tester pass 1 (opencode-go/deepseek-v4.1-flash). This file records what I ran
and read in this pass. I did not build TASK-009, did not edit source, tests or
expected values, and did not edit the task record. Made-up data only; no real
name, phone, plan text or secret appears here.

## Commits and environment

| Item | Value |
| --- | --- |
| Original base ("before this slice") | `7d076b3f88de15704e8e3352cf4dde0948ad658b` |
| Base-sha (main) | `6e967f86f0458f6dadc75de0732b950e04ae7555` |
| Branch under test | `t-020-task009` |
| Final head tested | `17c5a6eedcb92f5fb9042dae1169affcf203ecc7` |
| Earlier branch commits | `a2d938d` (pass 1 WIP), `1b63e92` (pass 2 WIP) |
| Working tree | clean: `git status --short --branch` -> `## t-020-task009` |
| PostgreSQL | 16, CI roles, as the build's CI uses |
| Python / pytest / Django | 3.13.18 / 9.2.0 / 5.2.19 (test settings) |
| Test command | `NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -rA -p no:cacheprovider` |

The source contract is handoff v014 TASK-009 (aggregate
sha256:21f63d0b46b2c9b92b6806ad1c208c056ba7ee24d4d4728af0a089fc80674233,
export 5bc8397; design v006, delivery v005). The task record is
`.agent-pipeline/tasks/T-020.md`.

## Result summary

| AC | Result in this pass | Covering test or evidence |
| --- | --- | --- |
| AC1 | Met | `tests/test_planner_switch.py` AC1 tests; `git diff 7d076b3 17c5a6e -- templates/web`; full suite |
| AC2 | Met on the browser recordings | `docs/evidence/TASK-009/check-output.txt` and the lead's independent rerun; no Python test (the packet makes this a stand-alone browser script) |
| AC3 | Met | `tests/test_planner_switch.py` AC3 tests (test and production settings); full suite |
| AC4 | Met | `tests/test_planner_counts.py` (5 tests); full suite |
| AC5 | Met on the available evidence; see the run-1 note | full suite at `17c5a6e`: 927 passed, 4 skipped; `git diff --name-status`; CI run 47944289718 |
| AC6 | Met | `tests/test_planner_threads.py`, including the opt-in 127-second mixed run |
| AC7 | Met | `tests/test_planner_styles.py` (8 tests) and the switch-off browser recording |

**Unverified / not re-executed in this pass:** AC5's run 1 in a clean scratch
checkout of `7d076b3` and a literal id-by-id list comparison were not rerun
here (see AC5). AC2's and AC7's browser portions are not CI tests; they are a
stand-alone recording, rerun independently by the lead (see AC2/AC7).

## Full suite at the final head (AC5 run 2; also the whole-suite proof)

Command (foreground):

```
NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -rA -p no:cacheprovider
```

Result: **927 passed, 4 skipped in 303.71s (0:05:03)** on `17c5a6e`.

The four skips are all opt-in tests added by this slice, not original-base ids:

- `tests/test_planner_concurrency.py` (two timed AC6/AC7 runs; `NAKURU_PLANNER_TIMED_RUNS=1`)
- `tests/test_planner_logs.py` (server log run; `NAKURU_PLANNER_LOG_RUN=1`)
- `tests/test_planner_threads.py` (mixed run; `NAKURU_PLANNER_MIXED_RUN=1`)

The opt-in runs below were then executed separately and passed.

## AC1 — link and tab only with the switch on

Covering tests in `tests/test_planner_switch.py` (all passed in the full suite):

- `test_ac1_front_page_bar_lists_the_existing_entries_then_farm_planner`
  (`SECTION_LINKS + [("/planner/sw/", "Farm planner")]`; exactly one
  `class="lp-learn"`; the planner link carries `lp-planner`)
- `test_ac1_following_the_front_page_link_with_no_session_answers_200`
- `test_ac1_every_role_menu_lists_its_entries_then_learn_then_the_planner_tab`
  (all four roles, both placements, using `EXPECTED_MENUS` from
  `tests/test_content_learn_links.py`; komy's tab opens `/komy/planner/`, the
  others `/planner/sw/`)
- `test_ac1_following_each_tab_reaches_its_page_with_status_200` (komy after the
  second factor; a sessionless `/komy/planner/` redirects to sign-in)
- `test_ac1_the_tab_is_marked_current_on_its_own_page`
- `test_ac1_line_136_is_base_sha_line_136_with_one_insertion_before_the_closing_nav`
- `test_ac1_the_front_link_has_its_own_display_rule_and_i001_rules_stay`
- `test_ac1_the_planner_wording_has_both_languages_for_the_new_entries`

Source-diff evidence (`git -C /home/user/nakuru-poultry-platform diff 7d076b3 17c5a6e -- templates/web`):

- `templates/web/_nav.html`: 5 added lines, 0 removed/changed. The marker
  load/emit is a new first line; `{% planner_tab ... %}` is added after each
  role's Learn line. The marker is the first line.
- `templates/web/landing.html`: added lines plus exactly one changed line,
  original-base line 136. The diff is `@@ -136 +141 @@`; the new line is the
  original line with only `{% planner_front_link %}` inserted immediately
  before `</nav>`, no line break. Deleting that one insertion gives original
  base's line 136 byte for byte. The test carries both strings as literals
  (`BASE_LINE_136`, `INSERTION`) and asserts
  `line.replace(INSERTION, "") == BASE_LINE_136`.

## AC2 — width check with the switch on (real browser)

This is a stand-alone browser recording, not a CI test (packet method; S5
forbids adding a browser library). Two independent runs of the same script and
made-up data were compared:

| Run | Who ran it | Engines | Output |
| --- | --- | --- | --- |
| Implementer's committed evidence | senior-dev (implementer), pass 3 | Chromium 158.0.8127.88; Firefox 155.0 | `docs/evidence/TASK-009/check-output.txt` |
| Lead's independent rerun | lead, at the final head | Chromium 158.0.8127.88; Firefox 155.0 | `.agent-pipeline/logs/T-020/lead-width-run/check-output.txt` |

Both outputs are **byte-identical**: `git diff --no-index` between them
produced no output. Both end `RESULT: all checks pass` with **186 PASS lines,
0 FAIL lines, 0 failure notes**.

Breakdown: 90 AC2 PASS lines (front page at 13 passing widths in each engine,
plus the five signed-in pages at 16 widths each in Chromium) and 96 AC7 PASS
lines (five pages at 16 widths in Chromium plus the front page at 16 widths in
Firefox). Six lines are printed `RECORDED` rather than `PASS`: front 320 px in
each engine (Q-110 accepts the two-line wrap there; `scrollWidth=320`) and
front 1151/1152 px in each engine (not AC2 widths; both print `fits`,
`scrollWidth` equal to the window). Review finding 2 is right: `check.js` does
not count these in the failure counter, and this run they carry no failure
notes, so they are read as passing, not as waived failures.

AC2 content: at 320, 360, 420, 421, 428, 430, 440, 460, 472, 479, 480, 600,
800 and 1280 px, the front page's `scrollWidth` equals the window and "Learn",
"Farm planner" and "Sign in" are inside it; the four original section links
keep their original show/hide behaviour; brand and section-link font-size are
12.8 px (>= .8rem) from 320 to 479 and 16 px (equal to original base) at 480.
Each role page fits at 360, 600, 800, 1151, 1152 and 1280; tab padding 8 px,
gap 4.8 px, font 13.6 px from 1152 (at or above the .4rem/.25rem/.8rem
floors), and equal to original base at 1151 and below. Markers have computed
`display:none` and no box; removing the marker elements changes no box where
no fit block applies.

The lead's independent measurement (`screenshots/T-020/front-fit-measurement.md`)
agrees with the recording: with the `max-width:479.98px` block, page width
equals the window at every measured width in Chromium and Firefox, e.g. 320 ->
320 (Sign in right edge 314), 421 -> 421 (409), 479 -> 479 (459), 480 -> 480
(472). Before the bound change the page was 472 px wide at 421-471 px windows,
which is the defect the v014 rework fixed.

## AC3 — switch off

Covering tests in `tests/test_planner_switch.py` (all passed):

- `test_ac3_with_the_switch_off_the_front_page_and_every_menu_show_no_planner`
  (removing the link/marker from the switched-on page gives the switched-off
  page, modulo the per-render CSRF value)
- `test_ac3_every_planner_address_answers_the_same_page_and_nothing_is_read_counted_or_requested`
  (13 addresses x GET/POST x two visitors = 52 requests, all status 200, one
  identical page; counters, plan rows and the stand-in's recorded requests
  unchanged; `read_spy` for user/session reads empty)
- `test_ac3_slash_planner_without_a_trailing_slash_is_recorded_for_the_evidence`
  (`/planner` -> 301, whose target is the not-available page; recorded for
  evidence only, as the packet carries this to TASK-010)
- `test_ac3_komys_planner_page_stays_available_with_the_switch_off`
- `test_ac3_the_hourly_job_runs_and_writes_its_run_row_with_the_switch_off`
- `test_ac3_the_default_is_off_with_no_setting_and_no_environment_value`
- `test_ac3_under_production_settings_the_switch_is_off_and_a_planner_address_is_not_available`
  (subprocess with production settings; prints `production False 200 True`)

AC7's switch-off browser recording is the second half of the same evidence:
96 PASS lines, `elements equal=true markers=0` on every page and width, on all
five pages in Chromium and the front page in Firefox (see AC7).

## AC4 — identity-free plans and komy's counts page

Covering tests in `tests/test_planner_counts.py` (all passed):

- `test_plans_made_from_signed_in_sessions_of_each_role_hold_no_identity`
  (all four roles; no account, party, phone, role or session id in the stored
  row, columns or result; no Set-Cookie returned)
- `test_no_back_office_or_admin_page_lists_searches_or_opens_a_plan`
- `test_komys_page_is_refused_to_everyone_else`
- `test_komys_page_shows_daily_and_monthly_counts_equal_to_the_scripted_run`
  (the scripted run's five numbers per day and month; no token, id, plan text,
  answer or histogram; only the layout's back link)
- `test_komys_page_with_no_counts_says_none`

The view reads only `OutcomeCount` and `InvalidInputCount`
(`apps/planner/backoffice.py`). The planner app is not registered in the
configuration admin.

## AC5 — existing tests and allowed paths

- Run 2 (final head `17c5a6e`): 927 passed, 4 skipped in 303.71s; the four
  skips are the new opt-in tests listed above, so no original-base test id is
  skipped or deselected.
- `git diff --name-status 6e967f8 17c5a6e` modifies only these existing files:
  `apps/planner/wording.json`, `config/urls.py`, `templates/web/_nav.html`,
  `templates/web/_styles.html`, `templates/web/landing.html`. Everything else
  in that range is an added file (planner app files, planner partials, the four
  new test files, and `docs/evidence/TASK-009/*`). No test existing at Base-sha
  is edited.
- `git diff --name-status 7d076b3 17c5a6e` modifies, among files existing at
  the original base, exactly: `apps/core/jobs.py`, `apps/numreader/reader.py`,
  `config/settings/base.py`, `config/urls.py`, `requirements.txt`,
  `templates/web/_nav.html`, `templates/web/_styles.html`,
  `templates/web/landing.html`, `tests/test_numreader_score.py`. That is the
  packet's allowed list; `apps/numreader/__init__.py` is untouched. Every other
  path in the range is added.
- Run 1 at the original base was **not rerun in this pass**. The record cites
  main CI run 47682449343 on `7d076b3` (462 passed) and run 47878427579 on
  `6e967f8` (895 passed, 3 skipped). With no original-base test file changed
  except the one allowed narrowing in `tests/test_numreader_score.py` (from
  TASK-004), and all 927 tests passing at the head, every original-base id is
  present and passing by construction; however a literal id-by-id comparison
  of two local runs was not produced here. This is a gap in this pass, not a
  failure: the lead may prefer the clean scratch-checkout run before closing
  AC5.

CI: GitHub run **47944289718** on branch `t-020-task009`, head
`17c5a6eedcb92f5fb9042dae1169affcf203ecc7`, workflow `check`, event push,
conclusion **success**, 4m49s (2026-12-07T23:25:53Z to 23:30:42Z). The
`Run python -m pytest --create-db` step succeeded.

## AC6 — thread values and the long mixed run

Covering tests in `tests/test_planner_threads.py` (5 tests, all passed):

- `test_the_compose_command_is_unchanged_and_carries_neither_thread_nor_timeout_value`
- `test_the_two_harnesses_give_the_values_only_through_the_environment`
- `test_the_process_reads_workers_threads_and_timeout_as_chosen_within_adr_006`
- `test_the_floors_of_the_mixed_run_are_the_criterions`
- `test_mixed_run_old_pages_and_planner_together_without_errors` (opt-in)

Opt-in command (foreground):

```
NAKURU_PLANNER_MIXED_RUN=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_threads.py --create-db -v -rA -s -p no:cacheprovider
```

Result: **5 passed in 132.65s (0:02:12)**, including the mixed run. The test's
printed evidence:

- running process: `worker_type='gthread'`, `workers_running=2`, `booted=2`;
  command `['.../gunicorn', 'config.wsgi', '--bind', '0.0.0.0:49559',
  '--workers', '2']` with `GUNICORN_CMD_ARGS='--threads 8 --timeout 120'`
  (compose command unchanged; values only in the environment, within ADR-006)
- load: **11,523 requests, 16 clients, 127s**
- statuses under load, all equal to their one-at-a-time baselines: front 200
  (1,847), learn_root 200 (1,790), learn_privacy 200 (1,790), order_list 200
  (1,173), order_page 200 (1,173), planner 200 (1,860), signin_form 200 (630),
  signin_phone 302 (630), signin_code 302 (630)
- **status differences from one-at-a-time: 0**; **client errors: 0**
- planner answers: 238 plan pages, 1,622 busy messages (slow stand-in; no more
  than four held)
- log search: `Traceback` 0, `\bERROR\b` 0, `\bCRITICAL\b` 0,
  `WORKER TIMEOUT` 0, `SIGKILL` 0, `Server error` 0; `Booting worker` lines 2
  (the two workers, no restart); slots in use after: 0

The sign-in phone/code steps and the order page/list are made-up data on the
local copy; the code is read from the shared test database's outbox, and no
existing file was edited for it. The run used the normal delayed stand-in, not
the silent mode.

## AC7 — style limits and the switch-off look

Covering tests in `tests/test_planner_styles.py` (8 tests, all passed):

- `test_the_shared_styles_gain_exactly_one_marked_1152_block_just_before_the_closing_style_tag`
- `test_the_tab_block_selects_through_the_marker_and_sets_only_the_listed_properties_at_or_above_floors`
- `test_landing_gains_exactly_one_marked_479_98_block_after_i001s_rules`
- `test_no_marked_selector_uses_a_functional_pseudo_class_or_another_relational_form`
- `test_the_bounds_are_exact_and_each_marked_block_is_the_only_one_of_its_bound_carrying_the_marker`
- `test_the_marker_class_is_spelled_only_in_the_planners_partial_the_two_blocks_and_this_test`
- `test_the_menu_marker_is_the_new_first_line_and_the_planner_class_is_spelled_only_where_allowed`
- `test_the_marker_renders_hidden_and_empty_with_the_switch_on_and_only_a_line_break_with_it_off`

Source diff (same `git diff 7d076b3 17c5a6e -- templates/web` as AC1):

- `_styles.html`: 2 added lines, 0 removed/changed, immediately before
  `</style>`: one comment and exactly one
  `@media (min-width:1152px){.tabs .pl-marker ~ a{padding-left:.5rem;padding-right:.5rem;gap:.3rem;font-size:.85rem}}`
  block.
- `landing.html` added style lines: the link's own
  `@media (max-width:859.98px){.lp-top nav a.lp-planner{display:inline}}` rule
  and exactly one `@media (max-width:479.98px)` block (brand font-size .8rem,
  nav gap .5rem, nav-link font-size .8rem). I-001's own `max-width:420px` rule
  is still present once and byte-identical to the original base.
- `_nav.html`: added lines only, marker line first.

Switch-off browser recording (part of the 186 PASS lines above): at 320, 360,
420, 421, 428, 430, 440, 460, 472, 479, 480, 600, 800, 1151, 1152 and 1280 px,
on the front page and each role's page, every top-bar and menu element's box,
`display`, `font-size`, `padding` and `gap` equals the clean-scratch original
base recording (`elements equal=true`), and `markers=0`. Chromium covers all
five pages; Firefox covers the front page. Both runs (implementer's and lead's)
agree.

## Finished tasks at the final head

The full suite at `17c5a6e` is the automated proof for TASK-004 to TASK-008
(their tests are unchanged; all pass). Reruns required by v014:

### TASK-007 AC6 (timed run)

```
NAKURU_PLANNER_TIMED_RUNS=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_concurrency.py -k ac6 --create-db -v -rA -s -p no:cacheprovider
```

Result: **1 passed, 17 deselected in 155.36s (0:02:35)**. Printed evidence:
four held at once; 8 fifth submits all got the busy message in at most 0.05s;
the silent stand-in ended in the busy message after **90.1s** (limit 95s);
`not_made=1`, no plan rows; `in_use()` back to 0; no `Traceback` or
`WORKER TIMEOUT`. The four held plans were shown.

### TASK-008 AC5 (scripted log and error-email run)

```
NAKURU_PLANNER_LOG_RUN=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_logs.py --create-db -v -rA -s -p no:cacheprovider
```

Result: **16 passed in 6.64s**. Printed evidence: 2 email files, 2 error
reports, captured lines `{'gunicorn-on': 7, 'gunicorn-error': 52,
'gunicorn-off': 7}`, eight token prefixes searched; the test asserts no token,
answer, form_token or planner address appears in any log line or email file.
The `ERROR` lines printed during the run are deliberate injected errors, and
each says "details withheld"; they are not failures.

### Other inspection-based criteria (v014 "Finished tasks at the final head")

The files those criteria rely on did not change in this slice
(`git diff 6e967f8 17c5a6e` shows no change under `apps/planner/rules/`,
`apps/planner/lists/`, `engine.py`, `plans.py`, `views.py`, `client.py`,
`check.py`, `logs.py`, `standin.py`, or the form/plan/link templates;
`apps/planner/wording.json` only gains 3 new entries, 12 added lines, no
existing entry changed):

- TASK-004 AC6: `apps/numreader/forms_set/sw.json` and the sentences in
  `tests/test_numreader_forms.py` unchanged -> holds; no new komy reading
  needed.
- TASK-006 AC2/AC3/AC7: rule tables, plan code and plan/form/link templates
  unchanged; only new wording entries added -> holds; no re-inspection
  triggered.
- TASK-007 AC4/AC5 and AC7: count/plan-time code, AI client, time budget and
  stand-in unchanged -> holds; no re-inspection or distribution rerun needed.
- TASK-008 AC4: log filter/redaction and deploy files unchanged -> holds.

## Owner answers reflected here

- Task class: sensitive (owner chose it); tab label "Planner"; front-page link
  "Farm planner" (owner, 2026-12-07).
- Counts page: by address only when the switch is off (owner, 2026-12-07).
- Q-104: insert the link on line 136 before `</nav>`, keep I-001's Learn link
  byte-identical (owner, as architect).
- E-3 / Q-107 (a): one small shared-style change; "Slightly smaller text,
  nothing hidden" (owner).
- Q-110: two-line wrap of "Farm planner" and "Sign in" at 320 px is
  acceptable (owner).
- Q-108: counters kept 3 years (owner).
- v014 spec update: "Yes, update and build (Recommended)" and the narrow-phone
  bound moved to `max-width:479.98px`; earlier "Fix it first" after the 421-471
  px overflow (owner, 2026-12-07).

## Known limits (carried; none fixed in this task)

Review pass 1 info findings 1-6:

1. **Cookie-read spy effectiveness (answered).** In Django 5.2.19 the spy in
   `tests/test_planner_switch.py::_spy_request_reads` is effective.
   `WSGIRequest.COOKIES` is a `cached_property` (`django/core/handlers/wsgi.py`
   lines 99-102); the test takes its `.func` and replaces the class attribute
   with a `property`, so every attribute read goes through the spy getter.
   `WSGIRequest.__init__` (lines 56-80) sets no `self.COOKIES` (and no
   `self.body`) instance attribute, so nothing shadows the class descriptor.
   `body` is likewise a property with an `fget`, and `_load_post_and_files` is
   replaced. The getter appends only when a frame from `apps/planner` is on the
   stack, and the test asserts `reads == []`; it passed. The structural argument
   (the `if not public_on(): return _not_available(request)` guard precedes
   request access) also holds independently.
2. **`RECORDED` lines (explained).** `check-output.txt` lines 2, 15, 16, 83, 96,
   97 are `RECORDED` (front 320, and front 1151/1152 in both engines), so
   `check.js` does not increment its failure counter for them. They carry no
   failure notes and this run are read as passing; 320 is accepted by Q-110 and
   1151/1152 are not AC2 widths.
3. **Browser evidence is not in CI.** The AC2/AC7 recording is a stand-alone
   script (`docs/evidence/TASK-009/run_recording.py`, `record.js`, `check.js`)
   outside the Python suite, per S5 and the packet. It cannot be reproduced by
   the ordinary build; the lead reran it independently and the two outputs are
   byte-identical. The tester did not run a browser in this pass.
4. **Mixed run is opt-in.** The AC6 load figures exist only from local
   `NAKURU_PLANNER_MIXED_RUN=1` runs; this pass reran it and the figures are
   above.
5. **Counts expectation couples to counting order.** The scripted run in
   `tests/test_planner_counts.py` expects the stand-in's error and "no layout"
   modes each to count one `requested` as well as their own outcome, matching
   `apps/planner/views.py` counting the request before checking the reply.
   Correct today; a future change to counting order would need the expectation
   revisited.
6. **Switch read per render.** `apps/planner/templatetags/planner_nav.py` calls
   `views.public_on()` for each tag, so a signed-in page may call it four times
   (tabs, bottom bar, marker). It is the one permitted switch reader, reads no
   request data beyond `request.path`, and is only a small redundancy.

Carried from T-019 (not fixed; `apps/planner/logs.py`/`plans.py` are TASK-008's
and TASK-007's files and no criterion here needs them):

- T-019 review pass 1 findings 5-10: `delete_expired` loop-termination comment;
  AC2's restore check runs the drill replay step, not a database restore; the
  100,000-link test is an ordinary build test (about 2 minutes, so it inflates
  run 2's wall time); a HEAD/non-GET on a valid link address answers the
  expired page (deliberate, ADR-005); one token-holding href also appears on
  the help page; `find()` scope-label finding withdrawn as a defect.
- T-019 review pass 2 findings 1-3: the filter's `except` branch does not
  refresh `record.message`; the IPv6 pattern over-matches colon-separated text
  (over-redaction, never a leak, may add noise to the AC6 log search, which I
  read by hand); the rule for `django.server` lines. All carried.
- T-019 renewed review findings 1-3 (info, `tests/test_planner_logs.py`):
  carried, not fixed; this pass imports `LoggedServer` unchanged.
- Planner question 8 (a reverse proxy in front of the hosted copy may log a
  link's address) is carried to TASK-010/SPIKE-005; Caddy was not run here.
- Planner question 10: `/planner` without a trailing slash answers 301 to
  `/planner/`, recorded for evidence only (the target then answers the
  not-available page with the switch off).

Carried from T-018 (all info unless stated):

- Review pass 2 findings 1-10: a wrong equipment count equal to a rule output
  can be shown (carried to komy as risk-owner, already decided); `_make_plan`'s
  `finally` block can skip slot release if row cleanup raises (the AC6 run
  showed `slots in use after: 0`, so nothing to report under S10 here);
  abandoned stand-in thread in silent mode (AC6 uses the normal delayed
  stand-in); percentile one rank high; "kideri" in two made-up lists (carried
  to SLICE-007); migration 0004 not pinned by a build test (no migration here);
  unlock result unchecked and `CONN_MAX_AGE = 0`; timed runs had been evidenced
  only by the implementer (closed earlier); the stand-in choice is a module
  constant (AC6 and AC3 assume it: no key, no outbound); evidence file missing
  at review time (closed; this file is the tester's deliverable).
- T-018 renewed review findings 1-3 (harness-only,
  `tests/test_planner_concurrency.py`): carried; the file was not edited; AC6
  avoids them by using `LoggedServer` and `_free_port()` from the existing
  harnesses.
- T-017 final review findings 1-7: house table vs density table; far/upslope
  placement not drawn; smallest plannable land stricter than the ranges table;
  empty band under the drawing; "1 metres"; scale-bar number outside the digit
  audit; `water_storage` excluded in a table-set assertion. Rule tables,
  sketch, plan layout, wording and T-017's test are not touched here.
- TASK-004 reader gap: "one hundred and thirty-three" is read as 100, 30 and 3,
  so two English good texts are withheld (7.4 percent); carried, not fixed. It
  does not touch AC4's scripted counts or AC6.

Other known limit: the lead saw Firefox's first load stall twice when Firefox
was run straight after Chromium, and pass alone and on retry. This is
Firefox's blocked update check in the test environment, not a page failure; the
lead's final recording run is green in both engines.

## Environment notes

- All three opt-in invocations printed
  `Got an error creating the test database: database "test_nakuru" already
  exists` (and the same for `test_nakuru_planner`) at setup, then proceeded and
  passed. The tests, statuses and assertions above are unaffected. I did not
  investigate the message's cause; it did not fail any test.
- PostgreSQL was running for every run; no service restart was needed.
- The browser and Playwright command live outside the repository (S5); no
  browser library was added to `requirements.txt` or `pyproject.toml`.
- No outbound connection and no Anthropic key were used; the stand-in answered
  every planner request.

## Reproduction commands (this pass, foreground, in order)

```
NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests --create-db -rA -p no:cacheprovider
NAKURU_PLANNER_MIXED_RUN=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_threads.py --create-db -v -rA -s -p no:cacheprovider
NAKURU_PLANNER_TIMED_RUNS=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_concurrency.py -k ac6 --create-db -v -rA -s -p no:cacheprovider
NAKURU_PLANNER_LOG_RUN=1 NAKURU_ENV_FILE=/home/user/nakuru-ci.env /home/user/.venvs/nakuru/bin/python -m pytest /home/user/nakuru-poultry-platform/tests/test_planner_logs.py --create-db -v -rA -s -p no:cacheprovider
git -C /home/user/nakuru-poultry-platform diff --name-status 6e967f8 17c5a6e
git -C /home/user/nakuru-poultry-platform diff 7d076b3 17c5a6e -- templates/web config
gh run list --repo solaeg-art/kenya-poultry --branch t-020-task009
```

Tester pass 1 result: **all executed checks pass**; the only evidence gap is
AC5's original-base run 1 / literal id-list comparison, noted above.
