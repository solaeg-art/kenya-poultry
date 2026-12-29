# TASK-058 evidence: komy's three alerts about Claude

Base of this task's diff: 973a4ee. Run on 2026-12-29 on the implementer's cloud machine: made-up data, the AI
stand-in or the real path with its answers made inside the test process (`httpx2.MockTransport`, pinned
`anthropic==2.17.0`), no network, no key, nothing on the hosted copy. These are the implementer's own runs; the
tester's are recorded in the task record.

## How it works

- `apps/planner/client.py`: a failure that came from an HTTP error answer carries its form (status, type, code,
  whether `retry-after` was present). No message text is read. A type or code that is not a short plain
  identifier (up to 40 letters, digits, `_ . -`) is replaced by `unreadable`.
- `apps/planner/claude_alerts.py`: the class, alert (c), and alerts (a) and (b). All through `alerts.send`.
- Short: no answer or timeout; 429 with `retry-after`; 500 `api_error`; 504 `timeout_error`; 529 or 503
  `overloaded_error`. Every other HTTP error answer is lasting.
- Repeat window of alert (c): **24 hours** for each form.
- Alerts (a) and (b): the hourly sweep judges yesterday's (East Africa Time) counts; the day is the
  de-duplication key, so each fires at most once per kind per day. "More than 1 in 4" is strict.
- An alert is kept whole or not at all: if the email or the text message cannot be queued, no alert record is
  left, so the next refusal or the next hourly run tries again. Two calls for the same alert at the same moment
  send one.
- No migration, no new table, setting, job or dependency.

## Form table (AC1, AC2), each from the stand-in and from the real path

| Fixture | Status | Type | Code | `retry-after` | Class | Alert (c) |
| --- | --- | --- | --- | --- | --- | --- |
| spend limit | 400 | invalid_request_error | none | absent | lasting | yes |
| enforced spend limit | 429 | rate_limit_error | enforced_spend_limit_reached | absent | lasting | yes |
| billing | 402 | billing_error | none | absent | lasting | yes |
| used-up credit (same form as billing) | 402 | billing_error | none | absent | lasting | yes |
| credit balance (same form as spend limit) | 400 | invalid_request_error | none | absent | lasting | yes |
| authentication | 401 | authentication_error | none | absent | lasting | yes |
| permission | 403 | permission_error | none | absent | lasting | yes |
| disabled organization (same form as spend limit) | 400 | invalid_request_error | none | absent | lasting | yes |
| organization on hold | 400 | invalid_request_error | organization_on_hold | absent | lasting | yes |
| unlisted | 404 | not_found_error | none | absent | lasting | yes |
| no answer (connection failure) | none | none | none | none | short | no |
| timeout | none | none | none | none | short | no |
| rate limit | 429 | rate_limit_error | none | present | short | no |
| server error | 500 | api_error | none | absent | short | no |
| gateway timeout | 504 | timeout_error | none | absent | short | no |
| overloaded | 529 | overloaded_error | none | absent | short | no |
| overloaded | 503 | overloaded_error | none | absent | short | no |

Each lasting fixture in its own window: 1 alert, 0 for a repeat 23 hours later, 1 again after 25 hours. All ten
in one window: 7 alerts (7 distinct forms). Each request reached the service once (no retry). The stand-in's
form-less `error` and `refuse` modes raise no alert (c). The Confirm press raises it too.

## Day-share fixtures (AC3, AC4)

Day 2027-01-12; the job runs at 23:00 that day (no alert), then at 00:00, 01:30, 02:30 and 23:30 the next day and
00:30 the day after. s = shown, w = withheld, n = not made.

| Orders | Requested | Withheld | Not made | Alerts |
| --- | --- | --- | --- | --- |
| wwwsssss, ssssswww, wsswssws (3 orders) | 8 | 3 | 0 | one (a) |
| nnnsssss, sssssnnn, nssnssns (3 orders) | 8 | 0 | 3 | one (b) |
| wwssssss, ssssssww, wssswsss | 8 | 2 | 0 | none |
| nnssssss, ssssssnn | 8 | 0 | 2 | none |
| wwnnssss | 8 | 2 | 2 | none |
| wwwnnnss | 8 | 3 | 3 | one (a), one (b) |
| nothing requested, 9 turned away | 0 | 0 | 0 | none |
| 8 requested (2 of them a plan and its Confirm, whose 3 pictures are refused), 3 invalid inputs, 3 four-call busy, 3 daily-limit turn-aways, 2 not made | 8 | 0 | 2 | none |
| the same with 3 not made | 8 | 0 | 3 | one (b), "3 of 8" |

FR-012's 2 June example: the first request of the day gets the spend-limit refusal, the busy message shows, the
plan counts as not made and alert (c) is raised at that moment.

## Sample alert texts

- `planner_claude_refusal`: "Claude gave a lasting refusal: HTTP 429, type rate_limit_error, code
  enforced_spend_limit_reached, retry-after absent."
- `planner_withheld_share`: "On 2027-01-12, 3 of 8 requested plans were withheld: more than 1 in 4."
- `planner_not_made_share`: "On 2027-01-12, 3 of 8 requested plans were not made: more than 1 in 4."

## komy's page and the search for farmer data (AC5)

Three days over two months with lasting and short failures from the stand-in and the real path: the "not made"
numbers on komy's page, per day and per month, equal the failures made. Markers in error messages, the request-id
header, the withheld replies and the made-up key, with the plan tokens, plan ids, set-aside ids and client
addresses, searched in alert records, emails, queued texts, outcome counts, logs and captured output:
**0 matches**.

## Scored NFR-006 run (AC6)

Run at 973a4ee (a copy of the tree) and at the task head: identical output.

| Language | Bad withheld | Good withheld |
| --- | --- | --- |
| en | 185 of 185 | 0 of 137 |
| sw | 172 of 172 | 0 of 123 |

Allow-list fingerprint `d66584cc2e8b6ad8437b4ff590d31d0d38d596f559623bfd60b7bbb9d55c2c7d` at both.

## Byte-identical and prohibited paths (AC6)

- `git diff 973a4ee --stat` over `check.py`, `lists/`, `money_count.py`, the picture modules and record,
  `logs.py`, the three page parts, `wording.json`, migrations, `config/`, `apps/core/`, `apps/ops/`, `apps/web/`,
  `deploy/`, `Dockerfile`, dependency and CI files and the existing evidence: empty.
- Against 973f784 the only differences in those paths are the files TASK-056 and TASK-057 added or changed.
- `AI_INSTRUCTIONS`, `STEP2_INSTRUCTIONS`, `build_request`, `allowed_names`, `_real_messages_kwargs`,
  `REAL_CLIENT_OPTIONS` and `LIVE` in `client.py`: the same source text at 973f784, 973a4ee and the task head.
- No existing test line changed.

## Full suite

`python -m pytest --create-db` on 2026-12-29: **6744 passed, 0 failed, 6 skipped** (6750 tests: the 6682 of
main's green run at 973a4ee, 6675 passed and 7 skipped, plus 68 new ones; one fewer skip locally than on CI is
normal). The flake test did not fail. One run. CI at the task head is still to run.
