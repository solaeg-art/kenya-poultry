# TASK-052 evidence (I-002 SLICE-012): the farmer sees his pictures on step 2

Base 01ad49d. Made-up data only, the picture and AI stand-ins only: no key, no outbound request.
These are the implementer's own runs, not independent test evidence. CI has not run.

## Full suite

`python -m pytest --create-db` locally, one process, on the pass 2 code and tests: 6616 passed, 6 skipped,
0 failed, 0 errors in 2985 s (49:45). Pass 3 (review follow-up) was not run on the full suite locally; see below.
The local run has one skip fewer than CI because the existing 360 px browser test runs locally and skips in CI
(base 01ad49d: CI 6561 passed, 7 skipped; local 6562 passed, 6 skipped). CI at the task head must show 7 skips.
The local 6 skips are opt-in timed or gunicorn runs and the missing `logrotate` program. The one warning is the
`SystemExit` that `tests/test_planner_task051_loop.py` raises on purpose in a thread. Run time before: about 50
minutes (TASK-051's run at the base content); after: 49:45.

Pass 1 was blocked (S1): `tests/test_log_limits_deploy.py` line 73 pins the sha256 of `apps/planner/logs.py`,
which the picture-key redaction changes. komy allowed changing that line only (2026-12-24, see the table below).

Pass 3 local runs (`--create-db`): `test_planner_task052_wait.py` 8 passed (4:32); the other two
`test_planner_task052_*` files with `test_planner_task051_money.py`, `task029`, `task030`, `task034_band` and
`test_log_limits_deploy.py`: 266 passed, 1 skipped, 0 failed (5:11). The browser and gunicorn runs below are from
the pass 2 code; pass 3 changed neither the template nor the log filter.

## Confirm wait timings (real loop, timed stand-ins)

| Claude stand-in | Picture stand-in | Confirm page after | Pictures on it |
| --- | --- | --- | --- |
| 45 s | 35 s | 45.2 s | 3 |
| 0 s | 35 s | 38.2 s | 3 |
| 45 s | 150 s | 104.0 s | none; "being made" and "Show pictures"; counted as a miss |

Tests: `tests/test_planner_task052_wait.py` (measured in pass 3, with the 104 second end of the wait).

## Screenshots, placement, outside requests

`docs/evidence/TASK-052/run_browser.py` (Chromium; output in `browser_result.txt`; 0 failed checks, 162
requests, 0 outside the platform). Fixtures: 0 to 3 pictures made, plus picture 1 missing with another
made, in English and Swahili, and step 1. Screenshots in `TASK-052/screenshots/`: `<made>-<lang>-360.jpg`,
`-wide.jpg`, and `print-<lang>-07.jpg`, `-08.jpg` (A4, background graphics off; the band still prints dark).

| Width | Content width | Picture 1 | Pictures 2 and 3 |
| --- | --- | --- | --- |
| 360 px | 328 px | 328 x 219 | 279 px wide, one under the other |
| wide (1280 px) | 544 px | 544 x 363 | 264 px wide, side by side |

## Weights

- Step 2 page without its pictures: 38,713 bytes (en), 40,160 bytes (sw).
- Each picture served: 1,337 bytes (the stand-in's made-up picture). Real pictures are not measured here:
  a picture over 300 KB is stored, shown and counted "oversize" up to 2 MB (TASK-051).
- Every `<img` carries width 1536 and height 1024 (the requested size).

## Logs (AC6)

- In process (CI): `tests/test_planner_task052_address.py`, switch on and off, forced error.
- gunicorn: `TASK-052/gunicorn_log_run.py`; result `gunicorn_log_result.txt`, everything captured in
  `gunicorn_log_captured.txt` (log level debug): 12 keys, markers and tokens searched, 0 found. The redaction
  filter is now also on `gunicorn.error`, which at debug level writes each request's path.
- AC4's 100,000 made-up keys are looked up by hash in batches (0 found); 500 of them are also fetched through
  the address (placeholder each time).

## Changed existing test lines

| File, line at base | Change | Property | Now covered by | Allowance |
| --- | --- | --- | --- | --- |
| `tests/test_planner_task029.py` 286 (one line becomes two) | "no `<img`" becomes: every `<img` loads only from `/planner/pic/`; no `<script`, `<link`, `<iframe`, `@import`, `@font-face` or outside address | the page loads nothing from outside | the two lines; AC5 browser run | packet "Planner tests at the base", TASK-052 |
| `tests/test_planner_task030.py` 244 (one line changed, one added after line 245) | `<img` leaves the step 2 ban (step 1 unchanged); the added line requires every step 2 `<img` to load from `/planner/pic/` | same | same | same |
| `tests/test_log_limits_deploy.py` 73 (one line changed) | the pinned sha256 of `apps/planner/logs.py` goes from `9ae9148ef1f2fd02facc1f495256d78e3de39eecc5dde6ff635c7d4746ac75c3` to `608e8323b960a360a5ec14bbdef4b3c8704f4762fa5517fd2a16bce25929a553` | that file is byte for byte the reviewed one | the same test | komy, 2026-12-24, asked as S1: line 73 only, recomputed if `logs.py` changes in review |
| `tests/test_planner_task034_band.py` 35 to 58 | two tests become one: the band line is on a step 2 page only when picture 1 is made, in the page's language; on no step 1 page | the band shows exactly where ADR-020 (5) places it | that test; `test_planner_task052_page.py` | same |

Lines 1 to 33 of the band test are byte-identical (its `ROOT` and `Path` are now unused). At 01ad49d the
`for` statement that is task030's marker assertion starts at line 244 and its `assert` is line 245, unchanged.

## Choices and limits

- **Limit, NFR-002 count (accepted by the lead, 2026-12-24):** the count is taken only on a copy on which the
  picture loop has been started at least once; a copy whose loop never started counts nothing. Without this, kept
  tests that compare all picture counts after a Confirm (`tests/test_planner_task051_money.py`, the `counted() ==`
  lines 265, 386, 408, 503, 544) fail on the new count. A deployed copy starts the loop from its worker, and a
  later stopped worker still counts misses.
- A Confirm waits only while the loop has beaten within its 2-minute replacement limit; it stops at 104 seconds
  after the press, leaving 6 seconds to lay out the page (limit 110).
- On the wait path the text's money is settled before the wait, with the attempt's cost and "shown", the same pair
  the end of the request passes when there is no wait; `test_planner_task052_wait.py` compares what both record.
- gunicorn-side redaction is by pattern only (32-hex picture key, 64-hex token, `/planner/pic/...`,
  `/planner/<lang>/p/...`): a gunicorn record carries no request, so no whole planner-path message is blanked. Any
  other secret in a gunicorn-side traceback would not be redacted.
- A counted visit that arrives while another transaction holds the plan's row lock skips wanting the missing
  pictures again (`skip_locked`), with no log line; a later counted visit tries again.
- A plan with no picture rows ("no pictures", late confirmer, a lost "wanted" write) shows the fixed line once;
  each failed picture row shows its own line.
- A picture wanted again at a visit shows "being made" until it is made or fails, also when the loop will
  refuse it seconds later (gate closed, over budget); the next view shows the fixed line (lead's ruling 2).
- A Confirm after an earlier failed step 2 attempt wants that attempt's failed pictures again, once.
- The platform sets "no-store" on every response (`apps/core/middleware.py`, unchanged). The picture response
  alone keeps its own `private, max-age=604800`. The placeholder is `private, no-store`, so a passing error
  never hides a picture for days.
- Print: picture 1 starts a page and the drawing's heading and notes follow on it; the first figure does not
  fit under them and starts the next page, so the foot of picture 1's page is blank (lead's ruling 3).
- Carry-forward to TASK-054: when picture 1 is made, the added print rule overrides the drawing's own page break
  (`.drawing{break-before:page}`), so the drawing no longer starts its own page. TASK-054's "the drawing stays on
  its own page" needs the lead's decision.
- Not run: Caddy (not installed here), so its own error output is not checked; the hosted front-door search is
  TASK-054 AC2.
- Carry-forwards, no change: a late Confirm under a closed gate appears in no late count on komy's page; a late
  billed answer after the 150-second limit; the restore reconcile re-creates set-asides with no room check.
