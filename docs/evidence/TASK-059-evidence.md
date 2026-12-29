# TASK-059 evidence: the whole slice on a closed copy laid out like the hosted one

Base of this task's diff: a396163. Base-sha of the slice: 973f784. Run on 2026-12-29 on the implementer's cloud
machine: made-up data, the AI and picture stand-ins, no network, no key, no container, nothing on the hosted
copy. These are the implementer's own runs; the tester's are recorded in the task record.

## The closed copy

- The web command of `deploy/server/compose.yaml`, read and not edited (only its port is replaced): one gunicorn
  with its two web processes, with `GUNICORN_CMD_ARGS="--threads 8 --timeout 120"` as the kept tests use.
- The worker (`manage.py worker`) as its own process. All three use the run's platform and planner test databases.
- Test-only means, all in new files under `tests/`: `planner_closed_copy_settings.py` (the test settings, the
  made-up budgets of KES 600 for Claude and KES 2000 for pictures, the clock read from a control file) and
  `planner_closed_copy.py` (the stand-in's next answer read from the same file; each web response names the
  process that served it). No production file changed.
- A submit is steered to one web process by pausing the other for that moment; the response's process number
  proves which one served it. P1 and P2 are the two web processes. P1 is the one restarted mid-day (stopped with
  SIGTERM; gunicorn started a new one, "P1 restarted").
- Client addresses are made-up documentation-range addresses, sent in `X-Forwarded-For` with the front door set
  to loopback. Below they are labels only: A, B, C, E (made the earlier plan); "other" is a different address
  each time.
- Every moment is set by the test, so the result does not depend on the real date (by construction; the run was
  made on one real date).

## The day

- 2027-01-11, 4 starts: 2 shown, 1 withheld, 1 not made: exactly 1 in 4 of each, so no alert.
- 2027-01-12: A takes 10 starts across P1 and P2 and is turned away on both. B takes 5 on P1, one withheld start
  among them that is not one of the 5, and is turned away. One "four already running" and one answer that does
  not fit. The 7 lasting forms, one of them again on the other process, the 4 short forms twice, 15 withheld.
  P1 is restarted at count 48. Starts to 59, two submits at once (one on each process), then turn-aways at 60,
  two Confirms (E from the day before, A's first plan), step 2 opened.
- 2027-01-13 00:00: both limits start again; the hourly job judges the 12th.

## Results by criterion

- AC1: A turned away after 10 shown and B after 5 (both inside 5 to 10, no restart in between); the overall count
  reached 60 and held 48 across the restart; the 61st and later submits from a new address on either process,
  from A and from B got the daily-limit message; both Confirms, step 2 and "show pictures" were let through;
  at 00:00 EAT A (on both processes) and B started again; komy's page equals the run (asked for 62, withheld 16,
  not made 16, four already running 1, not fitting 1, step 2 2; turned away overall 7, one address 3).
- AC2: each of the 7 lasting forms raised alert (c) at once, once; the short forms raised none; after the day
  ended alerts (a) and (b) were raised once each, "16 of 62", and not again by later runs. With the daily-limit
  turn-aways in the total (62 + 9 or more) neither 16 would pass 1 in 4, so they are in neither share.
- AC3: after every step both pots held exactly the amounts of the starts let through (the log below); at every
  daily-limit turn-away no row or amount of either pot changed; two submits at 59, both held at the locked money
  step, one in each web process, started exactly one.
- AC4: see "Slice-wide diff" and "Full suite".

Amounts: a shown start records KES 1 and sets aside KES 7 (Claude) and KES 20 (pictures); a withheld start
records KES 1; a start with no reply records its most-cost, KES 4; a Confirm records KES 1, releases the KES 7,
and its 3 pictures cost KES 10.62 and release the KES 20.

## What the run does not show

- The front door (caddy) and containers are not part of this copy (TASK-057 AC6 locally, TASK-060 hosted).
- komy's page is read through the test's own web client on the same database, not through P1 or P2.
- Because the test moves the clock by hours, the worker also raised alerts that are not Claude alerts
  (`picture_loop_stalled`, `log_age`, in some runs `job_heartbeat_missed`); their number varies by run.
- No defect in `apps/planner/` was found, so nothing there changed.

## The run, step by step

Printed by `python -m pytest tests/test_planner_task059.py -s` (the day of the month and the copy's clock first;
"count" is the day's overall count; amounts in KES, both pots, month 2027-01).

```
11 09:00 | E on P1: shown | count 1 | - | turned away: address 0, overall 0 | Claude recorded 1, set aside 7 | pictures set aside 20, recorded 0
11 09:00 | other on P2: shown | count 2 | - | turned away: address 0, overall 0 | Claude recorded 2, set aside 14 | pictures set aside 40, recorded 0
11 09:00 | other on P1: withheld | count 3 | - | turned away: address 0, overall 0 | Claude recorded 3, set aside 14 | pictures set aside 40, recorded 0
11 09:00 | other on P2: no answer | count 4 | - | turned away: address 0, overall 0 | Claude recorded 7, set aside 14 | pictures set aside 40, recorded 0
12 08:00 | A on P1: shown | count 1 | A=1 | turned away: address 0, overall 0 | Claude recorded 8, set aside 21 | pictures set aside 60, recorded 0
12 08:00 | A on P2: shown | count 2 | A=2 | turned away: address 0, overall 0 | Claude recorded 9, set aside 28 | pictures set aside 80, recorded 0
12 08:00 | A on P1: shown | count 3 | A=3 | turned away: address 0, overall 0 | Claude recorded 10, set aside 35 | pictures set aside 100, recorded 0
12 08:00 | A on P2: shown | count 4 | A=4 | turned away: address 0, overall 0 | Claude recorded 11, set aside 42 | pictures set aside 120, recorded 0
12 08:00 | A on P1: shown | count 5 | A=5 | turned away: address 0, overall 0 | Claude recorded 12, set aside 49 | pictures set aside 140, recorded 0
12 08:00 | A on P2: shown | count 6 | A=6 | turned away: address 0, overall 0 | Claude recorded 13, set aside 56 | pictures set aside 160, recorded 0
12 08:00 | A on P1: shown | count 7 | A=7 | turned away: address 0, overall 0 | Claude recorded 14, set aside 63 | pictures set aside 180, recorded 0
12 08:00 | A on P2: shown | count 8 | A=8 | turned away: address 0, overall 0 | Claude recorded 15, set aside 70 | pictures set aside 200, recorded 0
12 08:00 | A on P1: shown | count 9 | A=9 | turned away: address 0, overall 0 | Claude recorded 16, set aside 77 | pictures set aside 220, recorded 0
12 08:00 | A on P2: shown | count 10 | A=10 | turned away: address 0, overall 0 | Claude recorded 17, set aside 84 | pictures set aside 240, recorded 0
12 08:00 | A on P1: turned away (address limit) | count 10 | A=10 | turned away: address 1, overall 0 | Claude recorded 17, set aside 84 | pictures set aside 240, recorded 0
12 08:00 | A on P2: turned away (address limit) | count 10 | A=10 | turned away: address 2, overall 0 | Claude recorded 17, set aside 84 | pictures set aside 240, recorded 0
12 08:00 | B on P1: shown | count 11 | A=10 B=1 | turned away: address 2, overall 0 | Claude recorded 18, set aside 91 | pictures set aside 260, recorded 0
12 08:00 | B on P1: shown | count 12 | A=10 B=2 | turned away: address 2, overall 0 | Claude recorded 19, set aside 98 | pictures set aside 280, recorded 0
12 08:00 | B on P1: shown | count 13 | A=10 B=3 | turned away: address 2, overall 0 | Claude recorded 20, set aside 105 | pictures set aside 300, recorded 0
12 08:00 | B on P1: withheld | count 14 | A=10 B=3 | turned away: address 2, overall 0 | Claude recorded 21, set aside 105 | pictures set aside 300, recorded 0
12 08:00 | B on P1: shown | count 15 | A=10 B=4 | turned away: address 2, overall 0 | Claude recorded 22, set aside 112 | pictures set aside 320, recorded 0
12 08:00 | B on P1: shown | count 16 | A=10 B=5 | turned away: address 2, overall 0 | Claude recorded 23, set aside 119 | pictures set aside 340, recorded 0
12 08:00 | B on P1: turned away (address limit) | count 16 | A=10 B=5 | turned away: address 3, overall 0 | Claude recorded 23, set aside 119 | pictures set aside 340, recorded 0
12 08:00 | C on P2: shown | count 17 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 24, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | four already running, and an answer that does not fit | count 17 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 24, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: HTTP 400 invalid_request_error | count 18 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 28, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 1: Claude gave a lasting refusal: HTTP 400, type invalid_request_error, code none, retry-after absent.
12 08:00 | other on P1: HTTP 429 rate_limit_error | count 19 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 32, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 2: Claude gave a lasting refusal: HTTP 429, type rate_limit_error, code enforced_spend_limit_reached, retry-after absent.
12 08:00 | other on P2: HTTP 402 billing_error | count 20 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 36, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 3: Claude gave a lasting refusal: HTTP 402, type billing_error, code none, retry-after absent.
12 08:00 | other on P1: HTTP 401 authentication_error | count 21 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 40, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 4: Claude gave a lasting refusal: HTTP 401, type authentication_error, code none, retry-after absent.
12 08:00 | other on P2: HTTP 403 permission_error | count 22 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 44, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 5: Claude gave a lasting refusal: HTTP 403, type permission_error, code none, retry-after absent.
12 08:00 | other on P1: HTTP 400 invalid_request_error | count 23 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 48, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 6: Claude gave a lasting refusal: HTTP 400, type invalid_request_error, code organization_on_hold, retry-after absent.
12 08:00 | other on P2: HTTP 404 not_found_error | count 24 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 52, set aside 126 | pictures set aside 360, recorded 0
alert (c) number 7: Claude gave a lasting refusal: HTTP 404, type not_found_error, code none, retry-after absent.
12 08:00 | other on P2: HTTP 400 invalid_request_error | count 25 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 56, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: no answer | count 26 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 60, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: HTTP 529 overloaded_error | count 27 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 64, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: HTTP 500 api_error | count 28 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 68, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: HTTP 429 rate_limit_error | count 29 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 72, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: no answer | count 30 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 76, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: HTTP 529 overloaded_error | count 31 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 80, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: HTTP 500 api_error | count 32 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 84, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: HTTP 429 rate_limit_error | count 33 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 88, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 34 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 89, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 35 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 90, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 36 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 91, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 37 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 92, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 38 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 93, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 39 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 94, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 40 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 95, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 41 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 96, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 42 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 97, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 43 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 98, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 44 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 99, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 45 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 100, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 46 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 101, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P2: withheld | count 47 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 102, set aside 126 | pictures set aside 360, recorded 0
12 08:00 | other on P1: withheld | count 48 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 103, set aside 126 | pictures set aside 360, recorded 0
web process P1 restarted at count 48; count after the restart 48
12 13:00 | after the restart | count 48 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 103, set aside 126 | pictures set aside 360, recorded 0
12 13:00 | other on P1 restarted: shown | count 49 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 104, set aside 133 | pictures set aside 380, recorded 0
12 13:00 | other on P2: shown | count 50 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 105, set aside 140 | pictures set aside 400, recorded 0
12 13:00 | other on P1 restarted: shown | count 51 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 106, set aside 147 | pictures set aside 420, recorded 0
12 13:00 | other on P2: shown | count 52 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 107, set aside 154 | pictures set aside 440, recorded 0
12 13:00 | other on P1 restarted: shown | count 53 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 108, set aside 161 | pictures set aside 460, recorded 0
12 13:00 | other on P2: shown | count 54 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 109, set aside 168 | pictures set aside 480, recorded 0
12 13:00 | other on P1 restarted: shown | count 55 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 110, set aside 175 | pictures set aside 500, recorded 0
12 13:00 | other on P2: shown | count 56 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 111, set aside 182 | pictures set aside 520, recorded 0
12 13:00 | other on P1 restarted: shown | count 57 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 112, set aside 189 | pictures set aside 540, recorded 0
12 13:00 | other on P2: shown | count 58 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 113, set aside 196 | pictures set aside 560, recorded 0
12 13:00 | other on P1 restarted: shown | count 59 | A=10 B=5 C=1 | turned away: address 3, overall 0 | Claude recorded 114, set aside 203 | pictures set aside 580, recorded 0
12 13:00 | two at once at 59, one on each web process: 1 shown, 1 turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 1 | Claude recorded 115, set aside 210 | pictures set aside 600, recorded 0
12 13:00 | other on P1 restarted: turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 2 | Claude recorded 115, set aside 210 | pictures set aside 600, recorded 0
12 13:00 | other on P2: turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 3 | Claude recorded 115, set aside 210 | pictures set aside 600, recorded 0
12 13:00 | A on P2: turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 4 | Claude recorded 115, set aside 210 | pictures set aside 600, recorded 0
12 13:00 | B on P1 restarted: turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 5 | Claude recorded 115, set aside 210 | pictures set aside 600, recorded 0
12 13:00 | E on P1 restarted: Confirm let through, step 2 and 3 pictures | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 5 | Claude recorded 116, set aside 203 | pictures set aside 580, recorded 10.62
12 13:00 | E: step 2 opened and pictures shown | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 5 | Claude recorded 116, set aside 203 | pictures set aside 580, recorded 10.62
12 13:00 | A on P2: Confirm let through, step 2 and 3 pictures | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 5 | Claude recorded 117, set aside 196 | pictures set aside 560, recorded 21.24
12 13:00 | A: step 2 opened and pictures shown | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 5 | Claude recorded 117, set aside 196 | pictures set aside 560, recorded 21.24
12 13:00 | A on P2: turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 6 | Claude recorded 117, set aside 196 | pictures set aside 560, recorded 21.24
submits served on the scripted day: {'P1': 30, 'P2': 35, 'P1 restarted': 9}
12 23:59 | other on P1 restarted: turned away (overall limit) | count 60 | A=10 B=5 C=1 | turned away: address 3, overall 7 | Claude recorded 117, set aside 196 | pictures set aside 560, recorded 21.24
share alert: On 2027-01-12, 16 of 62 requested plans were not made: more than 1 in 4.
share alert: On 2027-01-12, 16 of 62 requested plans were withheld: more than 1 in 4.
13 00:00 | A on P1 restarted: shown | count 1 | A=10 B=5 C=1 | turned away: address 3, overall 7 | Claude recorded 118, set aside 203 | pictures set aside 580, recorded 21.24
13 00:00 | A on P2: shown | count 2 | A=10 B=5 C=1 | turned away: address 3, overall 7 | Claude recorded 119, set aside 210 | pictures set aside 600, recorded 21.24
13 00:00 | B on P1 restarted: shown | count 3 | A=10 B=5 C=1 | turned away: address 3, overall 7 | Claude recorded 120, set aside 217 | pictures set aside 620, recorded 21.24
alerts of the whole run, by kind: [('log_age', 3), ('picture_loop_stalled', 5), ('planner_claude_refusal', 7), ('planner_not_made_share', 1), ('planner_withheld_share', 1)]
komy's page equals the run: 2027-01-12 asked for 62, withheld 16, not made 16, four already running 1, not fitting 1, step 2 2; turned away overall 7, one address 3
closed copy run took 29 s
```

## Slice-wide diff (AC4), `git diff 973f784` with this task's files

- `apps/planner/` (TASK-056 to TASK-058; two additive migrations, 0020 and 0021). Nothing from this task.
- New files under `docs/evidence/` (TASK-056 to TASK-059) and `tests/` (the test files of TASK-056 to TASK-059
  and this task's two test-only files).
- Existing test files changed: only those in the list below.
- Empty diff for: `config/`, `apps/core/`, `apps/ops/`, `apps/web/`, `deploy/`, `Dockerfile`, `docs/runbooks/`,
  `requirements.txt`, `pyproject.toml`, `.github/`, `templates/`, `apps/planner/logs.py`, `check.py`, `lists/`,
  `money_count.py`, the picture modules and `picture_record.json`. So no shared file, deploy, runbook,
  dependency or CI change; `logs.py` is byte-identical.
- Kept privacy tests (VER-219: deletion, log redaction, link, cookies, identity, router and grants, four-call
  limit): none of the changed lines below belongs to one (as TASK-057's review and test records also found for
  its lines). The two "allowed fields" tests are not VER-219 privacy tests by the lead's ruling (T-087).

## Every existing test line changed since 973f784, with its receipt

All receipts are recorded in the planning repository's `docs/standing-approval-2026-12-21-to-launch.md`,
"SLICE-013". The lead ruled (T-089, question 1) that AC4's "K2 class" covers all of them and nothing else.

- R1: K2, komy 2026-12-28 "Allow them (Recommended)": (1) added lines in `tests/conftest.py`, (2) only the
  internet address a kept test's client sends.
- R2: komy 2026-12-28 "Allow them (Recommended)", second question (TASK-056, outside K2): two next-day clock
  lines in each of two AC4 tests, and `FINAL` in `test_planner_task023.py`.
- R3: komy 2026-12-29 "Yes, covered (Recommended)" (TASK-057): a shared test helper may change only to pass the
  pretend address through.

Line numbers are those at a396163.

| File | Lines | What changed | Receipt |
| --- | --- | --- | --- |
| `tests/conftest.py` | 99-108 (added only) | fixture `planner_address_counts_emptied` | R1 (1) |
| `tests/test_planner_client.py` | 64, 66 | `_post` passes the address through | R1 (2), R3 |
| `tests/test_planner_client.py` | 101-102 (added) | second language sent on the next made-up day | R2 |
| `tests/test_planner_client.py` | 104 | one address for each plan | R1 (2) |
| `tests/test_planner_task021.py` | 421-422 (added) | second language sent on the next made-up day | R2 |
| `tests/test_planner_task021.py` | 426 | one address for each plan | R1 (2) |
| `tests/test_planner_task023.py` | 208 | `FINAL` names `0020_daily_limit_count` | R2 |
| `tests/test_planner_task028.py` | 92, 94, 139, 140 | two helpers pass the address through | R1 (2), R3 |
| `tests/test_planner_task028.py` | 525, 593, 609, 931 | addresses sent | R1 (2) |
| `tests/test_planner_task029.py` | 83, 85 | helper passes the address through | R1 (2), R3 |
| `tests/test_planner_task029.py` | 264 | addresses sent | R1 (2) |
| `tests/test_planner_task031.py` | 131 | address sent | R1 (2) |
| `tests/test_planner_task049_confirm.py` | 12 (added), 48, 49 | import and helper that pass the address through | R1 (2), R3 |
| `tests/test_planner_task049_confirm.py` | 187 | addresses sent | R1 (2) |

TASK-057 also changed one address line in `tests/test_planner_task056.py` (R1 (2)); that file is new since
973f784, so the slice-wide diff shows it as added. This task changed no existing test line.

## Full suite

`python -m pytest --create-db` on 2026-12-29: **6745 passed, 0 failed, 6 skipped** (6751 tests: the 6750 of
main's green run at a396163, run 52498806314, 6743 passed and 7 skipped, plus 1 new test; one fewer skip locally
than on CI is normal). The flake test did not fail. One run. After it, one print statement of the new test was
rewritten (no check changed) and the new test file was run again alone: passed (the log above). It also passed
3 times in a row before the full run. CI at the task head is still to run.
