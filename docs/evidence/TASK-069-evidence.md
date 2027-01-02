# TASK-069 evidence: SLICE-014's small leftovers

Base commit `ec2f71a34e60d6b53f329cad3441b1d515cdcd55` (PR 81). Made-up data only, both AI stand-ins,
no network and no key. Implementer's runs on a cloud machine with a local PostgreSQL; they are
informational, not the tester's evidence.

## Start run

Main's push run 53206839494 (attempt 1, job 164766398025) at `ec2f71a`: 6959 passed, 7 skipped,
0 failed (1 warning). It is the base for "skips as at Base-sha".

## Existing test lines changed

Receipts: K2 is komy's answer to Q-232 (a), `user-turn:2027-01-02/Fix them first (Recommended)`.
K3 is `user-turn:2027-01-02/Allow it (Recommended)`. Line numbers are those at the base commit.

| Line(s) at base | Change | Property kept | Covering test | Receipt |
| --- | --- | --- | --- | --- |
| `tests/test_planner_task061.py` 208 to 210, plus the added helper `port_is_free` | The single port probe becomes a wait, at most 10 seconds, until the port can be bound | An interrupted run leaves no process and frees its port; a port still listened on fails | the same test; `test_planner_task069.py::test_ac1_...` | K2 item 1 |
| `tests/test_planner_task059.py` 79, plus added imports and two functions | The copy's port is taken from below the system's outgoing-connection range and skipped if anything listens on it | The copy's port is free | `test_planner_task069.py::test_ac1_...` | K2 item 1 |
| `tests/test_planner_client.py` 249 | The short budget is kept for `silent` only; the other modes get a long one. Lines 250 to 266 unchanged | No outbound connection in any mode or language | the same test; `test_planner_task069.py::test_ac2_...` | K2 item 2 |
| `tests/test_planner_task067.py`, 4 lines added in `reconciled` | The pot's over-limit warning line, exactly as built, is removed before the exact comparison | The reconcile output is the line built | `test_planner_task069.py::test_ac3_the_helper_...` | K2 item 3 |
| `tests/planner_closed_copy_settings.py` 1 to 4 | Docstring wording: names every test run that uses the module | The note is true; no behaviour change | inspection | K2 item 4 |
| `tests/test_planner_task068.py`, 3 lines added after 693 | The search also looks for the full and the 32-character HMAC-SHA256 of each made-up address under the test process's secret key, read at run time; it is the key the copy runs with | No address kept in any form | `test_planner_task069.py::test_ac3_the_address_search_...`, which plants a form made by a process with the copy's own settings and environment, so it fails if the keys differ | K2 item 5 |
| `tests/test_planner_task056.py` 140 | The silent starts' budget raised from 0.2 to 2 seconds | Every assertion unchanged | the same test | K3 |

The added helper and functions serve only these fixes. The old probe line
`probe.bind(...)` moved into `port_is_free`; no assertion was removed.

Left as they are because a change needs a line outside K2: the two imports added in
`tests/test_planner_task068.py` sit inside the three allowed lines, not at the top of the module;
`_free_port` is still imported, now unused, at line 48 of `tests/test_planner_task059.py`.

The `reconciled` helper does not require the over-limit warning, because it also serves cases that
must print none. The over-limit case asserts the warning itself
(`test_planner_task069.py::test_ac3_the_helper_...`).

## Task056 AC1 weakness (open question 1)

At the base commit the silent starts had a 0.2-second budget; under load the work before the
stand-in call could use it up, so a start was counted and never sent and the request count read one
short (first recorded 2026-12-31). komy allowed changing that one line (K3 above). No other line of
that file changed.

## Why the interrupt test failed on the slow machine

Recorded failures were "address already in use" at the final port probe. The cause was not
reproduced. Two possible causes are closed: a killed process can read as ended while its other
threads still hold its sockets (hence the wait), and the port came from the range the system also
uses for outgoing connections (hence the new choice). Where that range leaves too few ports
below it, or cannot be read, the choice is made below 32768.

One window remains: the port is probed, released, and bound a little later by the copy, so another
program could take it in between (it could before this task too). Holding it would need changes to
the copy's start command, outside K2.

## komy's page (no harm-pause, finding or resume rule changed)

- Older platform migration (`0023_result_mark`): finding history and remake counts read as empty.
  Only "table does not exist" is read so; any other database error is raised and leaves the caller's
  transaction usable. Recording a finding on a database with no finding table is not made to work.
- Unreadable table file, during a harm pause only: one line per file (komy's approved wording), the
  other versions stay in the finding form, and "Resume" and "Finish resume" are refused with komy's
  approved wording (`user-turn:2027-01-02/Reads well (Recommended)`).
- The resume steps still read every file or fail: `apps/planner/resume.py` line 82 (`refusal()`
  with no files, called at lines 124 and 235) and line 164 (`_loaded()`, used by the admit and end
  steps) call `findings.loaded_files()`. So a file that breaks during a run leaves the pause
  resuming. A file that breaks between a press's two reads is refused with the same wording.
- The reader that skips an unreadable file, `readable_files()`, serves the page's lines
  (`backoffice.py` line 224), the press's unreadable check (`resume.py` lines 121 and 126) and,
  through `known_versions()`, the finding form (`backoffice.py` line 184) and the check of what a
  finding names (`findings.py` line 132). No resume step calls `known_versions()`. A version known
  only from an unreadable file cannot be named until the file is mended; the pause stays on meanwhile.
- While a file is unreadable the hourly job logs its usual "the resume is refused" warning for a
  resuming pause, where before it logged the read error with its traceback.
- Startup, case-order and farmer-page checks are unchanged. No wording-list file changed.

## Runs

| Run | Result |
| --- | --- |
| `test_planner_task061.py::test_ac4_an_interrupted_run_...`, all five cases, 20 consecutive runs | 100 of 100 case runs passed |
| Held-port run (`test_planner_task069.py::test_ac1_...`, five cases) | passed; the copy took another port and the port check failed while the listener held the first |
| No-outbound test with a made-up 1-second stand-in delay (`test_ac2_...`, 12 cases) | 12 passed, 0 outbound attempts; `silent` ended within its short budget |
| New file and the touched and harm-pause test files (TASK-056, 057, 059, 061 to 069 and the client tests), after the review fixes | 328 passed, 0 failed, 0 skipped |
| Full suite on the first build, before the review fixes, once | 6990 passed, 6 skipped, 0 failed (6996 tests; no re-run) |

That full run had 30 tests more than at the base, all in the new file; the review fixes add 6 there. This machine skips 6 where
main's run skips 7: the browser check of `tests/test_planner_house_view.py` runs here, where
Playwright is installed. CI at the task head is still to be run.
