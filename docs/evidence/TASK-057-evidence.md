# TASK-057 evidence: at most 5 new plans a day from one internet address

Base of this task's diff: c8a6964. Run on 2026-12-29 on the implementer's cloud machine: made-up data, the AI
stand-in, no key, nothing on the hosted copy. These are the implementer's own runs; the tester's are recorded in
the task record. No address, host name, key or setting secret is copied here.

## How it works

- `apps/planner/address_limit.py`: one map and one lock in each web process, holding the day's running and shown
  starts per address; emptied when the East Africa Time day changes. Never written anywhere.
- Trusted front door: `NAKURU_PLANNER_FRONT_DOOR` (or `PLANNER_FRONT_DOOR` in the settings), a private-network
  name or address. An empty setting falls back to the environment value. Unset trusts no connection.
- The lookup waits at most 1 second and its answer (a failure too) is kept for 5 seconds in each web process. A
  configured front door that cannot be looked up writes one fixed log line for each such lookup and raises the
  alert "front-door not found" at most once in 24 hours, neither holding an address or the name; the header is
  then ignored.
- Order: overall 60, then the money check as before, then 5 per address, then four calls (a paused month shows
  the pause message to every address; the kept money test `test_planner_slice012_money.py` expects that). The place is taken only after a
  call slot is held and the token is claimed; a submit that shows no step 1 gives it back.
- New additive table `AddressTurnAwayCount` (a day and a number), migration `0021_address_turn_away_count`,
  platform database. komy's planner page shows it per day and month.
- Missing forwarded address from the front door: one fixed log line per such submit, and the alert
  "front-door address missing" at most once in 24 hours. Two web processes meeting at the same instant could
  each send it (the existing alert function's check is not locked).

## Address rule (AC3, automated)

| Connection | Front door configured | `X-Forwarded-For` | Counted under |
| --- | --- | --- | --- |
| the front door | yes | three made-up values | the rightmost only |
| another connection | yes | any, forged | the connection's own |
| any | no | any | the connection's own (header not read) |
| the front door | yes, by a name | three values | the rightmost |
| the front door | a name that cannot be looked up (error, no result, or over 1 second) | any | the connection's own, with log line and alert |
| the front door | yes | none, empty, not an address, or a last part that is empty | the connection's own, with log line and alert |

## Burst (AC2, automated)

8 submits at once from one address, delayed stand-in, the four-call limit raised to 8 in the test so it turns
none away: 5 requests, 5 step 1 pages, 3 daily-limit messages, 2.1 s. A second test: 1 shown and 4 running, then
3 more submits: all 3 get the message (0.16 s for the three), 5 requests in all. The kept concurrency tests are
unchanged.

## Store and log search (AC5, automated)

After AC1 to AC4 with 4 marker addresses, including a real gunicorn web process: 7 places searched (every table
of the test databases, files written during the run, Django and planner logs, gunicorn output, process output,
alert and message records, komy's page): **0 matches**.

No per-address count in the searched places, checked by the same test: no md5, sha1 or sha2 digest of a marker in
any of them; no planner column named for an address; the turn-away table holds only day and number, with one
number a day for all addresses together; the module's log lines are fixed words; komy's lines are day and month
totals only. A count stored under some other stand-in for an address would not be found by this search; the code
keeps the counts in one in-memory map and writes none of it.

`git diff c8a6964 -- apps/planner/logs.py` is empty.

## Front door, local compose copy (AC6)

- A copy of the task's working tree; the platform's own `setup.sh`, `compose.yaml` and Caddyfile, unchanged,
  with `SKIP_SYSTEM=1 SKIP_BUILD=1 CADDY_GLOBAL=local_certs`, a made-up site name, loopback only, planner on.
  `NAKURU_PLANNER_FRONT_DOOR=caddy` added to `app.env`, then the web service recreated (`up -d`).
- Web image: the local image built at 139123d with the task tree copied over it (`requirements.txt` and
  `Dockerfile` are unchanged since then; a fresh build could not fetch packages from inside the build here).
- Extra steps a new copy needed, with the platform's own commands: `create_planner_database`,
  `migrate --database planner`, and a made-up exchange rate. Before them the first submit failed (1 error line).
- `caddy:2`, `caddy version`: `v2.11.9 h1:bhZtcRKQOq0fuLvEgCdPYvUxXyGn9kzjG4lh2332DTE=`.
- Every submit carried a different forged `X-Forwarded-For` of two documentation-range values. S = step 1
  shown, L = daily-limit message.

| Run | Submits | Shown | Message | Shown before first message | Order |
| --- | --- | --- | --- | --- | --- |
| 1, from the machine | 14 | 10 | 4 | 8 | SSSSSSSSLLSSLL |
| A second connecting address (a container), after run 1 had filled the first address's counts: it has its own count | 14 | 10 | 4 | 8 | SSSSSSSSLSSLLL |
| After the caddy recreation with a new internal address, web not restarted, first address | 4 | 0 | 4 | 0 | LLLL |
| After the recreation, web restarted | 14 | 9 | 5 | 5 | SSSSSLSSSLLLLS |

- "front-door address missing" alerts: 0 after every run; matching log lines in the web output after run 1: 0.
- The second address having its own count shows submits are not counted under the front door's own address. The
  third row shows the recreated front door is still recognised (else the address would have had a fresh count).
- Container output and a full database dump: 0 lines with a forged value.
- AC6 was run on the pass 1 code and not run again. Since then the lookup of the front door is kept for 5 seconds
  and a failed lookup is reported. In steady state the same address is counted, so the counts above do not change.
  For up to 5 seconds after a recreation that changes the front door's internal address, a submit is counted under
  the front door's own address; the recreation in the third row took longer than that.
- Recreation: not needed for this task's trust rule to take effect (the Caddyfile is unchanged); it was done for
  the proof. The **web** service must be recreated to read the new `app.env` value (TASK-060).

## Existing test lines changed (K2)

Receipts: komy 2026-12-28 "Allow them (Recommended)" (K2); komy 2026-12-29 "Yes, covered (Recommended)" (a
shared helper changes only to pass the address through). Both in the planning repository's
`docs/standing-approval-2026-12-21-to-launch.md`. No assertion, made-up value, clock or step changed. Line numbers
are those after the change.

(1) `tests/conftest.py`: added lines only (one fixture, `planner_address_counts_emptied`).

| File | Line | K2 part | Property served |
| --- | --- | --- | --- |
| `tests/test_planner_client.py` | 64 | (2) helper, pass-through only | `_post` passes the address through |
| `tests/test_planner_client.py` | 66 | (2) helper, pass-through only | same |
| `tests/test_planner_client.py` | 104 | (2) address | AC4 allowed fields: 37 plans a day, one address each |
| `tests/test_planner_task021.py` | 426 | (2) address | AC4 allowed fields: 37 plans a day, one address each |
| `tests/test_planner_task028.py` | 92 | (2) helper, pass-through only | `_submit_values` passes the address through |
| `tests/test_planner_task028.py` | 94 | (2) helper, pass-through only | same |
| `tests/test_planner_task028.py` | 139-140 | (2) helper, pass-through only | `_confirmed` passes the address through |
| `tests/test_planner_task028.py` | 525 | (2) address | roadmap per type: 8 plans, 4 per address |
| `tests/test_planner_task028.py` | 593 | (2) address | no medicine or dose on step 2 (first loop): 10 plans, 5 per address |
| `tests/test_planner_task028.py` | 609 | (2) address | no structural or siting detail (second loop): 10 plans, 5 per address |
| `tests/test_planner_task028.py` | 931 | (2) address | stand-in reply reaches the page: 8 plans, 4 per address |
| `tests/test_planner_task029.py` | 83 | (2) helper, pass-through only | `_confirmed` passes the address through |
| `tests/test_planner_task029.py` | 85 | (2) helper, pass-through only | same |
| `tests/test_planner_task029.py` | 264 | (2) address | drawing line: 15 plans, at most 5 per address |
| `tests/test_planner_task031.py` | 131 | (2) address | page weights: the 2 step 1 pages of 7 plans use a second address |
| `tests/test_planner_task049_confirm.py` | 12 | (2) helper, pass-through only | import the helper edit needs |
| `tests/test_planner_task049_confirm.py` | 48-49 | (2) helper, pass-through only | `start` passes the address through |
| `tests/test_planner_task049_confirm.py` | 187 | (2) address | sweep and confirms: 6 plans, 5 then 1 |
| `tests/test_planner_task056.py` | 142 | (2) address | AC1 sixty starts: one address for each of the 60 |

## Opt-in runs not changed

Neither is changed by this task. Both were run on this code on 2026-12-29 (the timed one as a short rehearsal).

- 100-submit timed run (`test_planner_task023.py`, rehearsed with 8 submits and a 1 s delay, the whole file so
  that the upgrade test ran first): **fails**. It sends every submit from one address, so only 5 are shown, the
  rest get the daily-limit message, and its assertion that every submit is shown is false. With 100 submits it
  would also pass TASK-056's 60 a day.
  It does not run at migration 0020: the walk back and forward to `0020_daily_limit_count` is in the separate
  upgrade test, which is rolled back, and the timed run is at the current head (0021). On a copy really left at
  0020, a submit turned away by the address limit would raise a database error (the turn-away table is absent);
  this is read from the code, not run. Every real copy migrates to the head.
- Mixed run (`test_planner_threads.py`, full run, 126 s): **passes** (0 status differences, 0 client errors, no
  error lines). All its planner submits come from one address, so of 1516 planner answers 10 were plan pages, 34
  busy and 1472 the daily-limit message: it now puts little planner load on the service.
- The 40-plan timed run (`test_planner_concurrency.py`) was not run; from its code it sends all plans from one
  address and would meet the limit.

## Full suite

Last run, with `--create-db`, on 2026-12-29, after the review fixes: **6676 passed, 0 failed, 6 skipped** (6682
tests: the 6645 of main's green run plus 37 new ones; one fewer skip locally than on CI is normal). The flake test
did not fail. CI at the task head is still to run.

Earlier runs the same day: 6667 passed, 1 failed, 6 skipped (the failure was
`test_planner_slice012_money.py::test_ac1_the_nfr_007_scenario_across_two_month_changes`, a kept test outside the
K2 files that expects the money-pause message on a 6th submit after 5 shown; the per-address check was moved after
the money check and the test is unchanged), then 6669 passed, 0 failed, 6 skipped. The AC6 run was made before
that move; it had no paused month, the only case the move changes.
