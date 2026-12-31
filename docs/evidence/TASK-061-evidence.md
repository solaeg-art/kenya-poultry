# TASK-061 (I-002 SLICE-014) evidence: SLICE-013's small leftovers

Made-up data only; no key, no network, no container. This file holds no
address, host name, login, key, setting value, plan id, token or farmer text.
The runs below are the implementer's own checks, not independent test evidence.

## Form pairs tried and alerts raised (AC1)

| Pair (same status, lasting) | Path | Alerts at first refusal | Alerts on repeats | Marker in message, key, mail or planner log |
| --- | --- | --- | --- | --- |
| two types that are not plain identifiers | stand-in and real | 1 each | 0 | 0 |
| two codes that are not plain identifiers | stand-in and real | 1 each | 0 | 0 |
| short forms holding such values | stand-in and real | 0 | 0 | 0 |
| type: absent, the texts "none" and "unreadable", empty, numbers, booleans, list, object | real | 1 each of 14 | 0 | 0 |
| code: the same 14 values | real | 1 each of 14 | 0 | 0 |

The message reads as built, with "unreadable" for a value that is not a plain
identifier. A code that is not text now also reads "unreadable" (it read "none"
before, because the library drops such a code and the form is now read from the
answer's body). The repeat key is the status, a SHA-256 of the raw type and
code, and `retry-after` presence. `tests/test_planner_task058.py` is unchanged
and passes.

## Sample error line (AC2)

    ERROR apps.planner.claude_alerts the planner_claude_refusal alert could not be raised: MadeUpSendFailure

With the made-up send failing and its text holding the marker: 0 markers and no
traceback text in the captured log, no alert record left, and the next refusal
of the form raised the alert.

## Changed existing test lines (K2)

Receipt: `user-turn:2026-12-30/Allow them (Recommended)`. Line numbers are those
at Base-sha.

| File and lines | Change | Property | Test that now covers it |
| --- | --- | --- | --- |
| `tests/test_planner_task056.py` 126, 129 | the cap is set through the self-restoring patch; the reset to `None` is gone | the money pause at the locked step leaves the count unchanged; the rest of the test runs with the cap it started with | `test_ac1_sixty_starts_then_the_61st_gets_the_message_and_the_count_starts_again` |
| `tests/test_planner_task057.py` 508, 509, two added lines | the real web process's clock shows a fixed made-up day after `DAY` (closed-copy settings); line 522 and the assertions are unchanged | two addresses turned away on one day share that day's one number; the real web process's turn-away is counted on its own day | `test_ac5_no_address_is_kept_anywhere_and_komys_page_shows_the_count_only` |
| `tests/test_planner_task059.py` 434 | only the web processes' log is read for a traceback or worker timeout (finding 3) | the closed-copy day proves SLICE-013 whatever the worker logs | `test_the_scripted_day_on_the_closed_copy`; `tests/test_planner_task061.py` AC4 log tests |
| `tests/test_planner_task059.py` `__enter__`, `__exit__`, added helpers | a timeout or hang-up signal unwinds like Ctrl-C; teardown resumes a paused web process and kills what does not end (finding 4) | the same, released after an interrupt | `tests/test_planner_task061.py` `test_ac4_an_interrupted_run_leaves_no_process_and_frees_the_port` |
| `tests/test_planner_task059.py` environment lines | an inherited front-door setting is dropped or overridden (note 6c) | the same, whatever the caller's environment | `tests/test_planner_task061.py` `test_ac4_the_callers_front_door_setting_does_not_reach_the_copy` |
| `tests/planner_closed_copy_settings.py`, two added lines | no settings value for the front door | as above | the same test |

The closed-copy settings are now also used by the one web process of the
`task057` test above, although their opening note names only the `task059` run
(K2 allows added lines only, for note 6c).

## AC3 cap probe (temporary, not committed)

A copy of the tree with a read of the cap before and after the `with` block:
the value after equals the value before (the test settings hold none, and none
is left behind). The test passed.

## 2027-01-12 proof run (temporary, not committed)

A start-up shim moved the platform clock's real reading to 2027-01-12 09:00 EAT
in the test process and the processes it starts; the clock was printed and read
that moment.

| Tree | `test_ac5_no_address_is_kept_anywhere_...` |
| --- | --- |
| Base-sha | failed at line 523 (one day's number 3, expected 1) |
| task head | passed |

## Interrupt proof (temporary probe, not committed)

The `task059` test run as its own process and signalled during the scripted day;
each run started 4 processes (web command, its two web processes, worker).

| Tree | Signal | Processes left | Port still listened on |
| --- | --- | --- | --- |
| Base-sha | termination (timeout) | 4 | yes |
| Base-sha | hang-up | 4 | yes |
| Base-sha | keyboard interrupt | 0 | no |
| task head | termination (timeout) | 0 | no |
| task head | hang-up | 0 | no |
| task head | keyboard interrupt | 0 | no |

Not covered: a test process killed outright (`SIGKILL`) runs no teardown.

## Scripted day with made-up log lines (temporary probe, not committed)

Run with both front-door names set to other made-up values in the caller's
environment: a made-up traceback in the worker's log, the day passed; in the web
processes' log, it failed.

## Full suite

Main's green run at Base-sha `c95909a`: run 52532532401, attempt 1, 6744
passed, 7 skipped, 1 warning.

Task head (implementer, local, `--create-db`, 0:56:21): 6762 passed, 0 failed,
6 skipped, 1 warning (a test thread of `tests/test_planner_task051_loop.py`
ending with `SystemExit`). 6768 tests: the base's 6751 and 17 new ones. The
skips are the 5 opt-in long runs and the logrotate test that needs the program
on the path; no new test is skipped.

An earlier local run with a reused test database was stopped after errors at
setup: the interrupt probe on the Base-sha tree had killed test runs outright
and left rows behind. Neither the flake rule nor the 2027-01-12 rule was used.
