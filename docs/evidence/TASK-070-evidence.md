# TASK-070 evidence: production keeps the planner closed when a setting is missing

I-002 SLICE-015, ADR-014. Base `bd7d908`. Made-up data only; both AI stand-ins
on; no AI key, no request to any AI company, no other outbound connection.

## What changed

- `apps/planner/launch_checks.py` holds the three production-only presence
  checks; a later check is one more entry in its list.
- The planner switch stays off while a check fails. Nothing stops a process
  from starting.
- komy's page shows one line for each failed check, and each process logs one
  line for it at start. Both hold the refusal name and the setting's name only.
- The Claude key, the Claude model and the front-door setting are each read by
  one function, shared by the check and the code that uses the value.

## Case table (AC1, AC2)

"Missing" is unset, empty or spaces only. In every row komy's page answered 200
and named this setting and neither of the other two; every planner and picture
address answered one "not available" page with 200; the front page had no
planner link and komy's menu no planner tab; the sign-in page answered as
usual; and the sweep deleted the aged made-up plan. The log search covers
komy's page, the planner page and the captured log.

| Setting | State | Switch | Page text | Log and page search |
| --- | --- | --- | --- | --- |
| PLANNER_AI_CREDENTIAL | unset | on | Planner closed: Claude key missing. Setting: PLANNER_AI_CREDENTIAL. | no part of any set value found |
| PLANNER_AI_CREDENTIAL | unset | off | Planner closed: Claude key missing. Setting: PLANNER_AI_CREDENTIAL. | no part of any set value found |
| PLANNER_AI_CREDENTIAL | empty | on | Planner closed: Claude key missing. Setting: PLANNER_AI_CREDENTIAL. | no part of any set value found |
| PLANNER_AI_CREDENTIAL | empty | off | Planner closed: Claude key missing. Setting: PLANNER_AI_CREDENTIAL. | no part of any set value found |
| PLANNER_AI_CREDENTIAL | spaces only | on | Planner closed: Claude key missing. Setting: PLANNER_AI_CREDENTIAL. | no part of any set value found |
| PLANNER_AI_CREDENTIAL | spaces only | off | Planner closed: Claude key missing. Setting: PLANNER_AI_CREDENTIAL. | no part of any set value found |
| PLANNER_MODEL | unset | on | Planner closed: Claude model missing. Setting: PLANNER_MODEL. | no part of any set value found |
| PLANNER_MODEL | unset | off | Planner closed: Claude model missing. Setting: PLANNER_MODEL. | no part of any set value found |
| PLANNER_MODEL | empty | on | Planner closed: Claude model missing. Setting: PLANNER_MODEL. | no part of any set value found |
| PLANNER_MODEL | empty | off | Planner closed: Claude model missing. Setting: PLANNER_MODEL. | no part of any set value found |
| PLANNER_MODEL | spaces only | on | Planner closed: Claude model missing. Setting: PLANNER_MODEL. | no part of any set value found |
| PLANNER_MODEL | spaces only | off | Planner closed: Claude model missing. Setting: PLANNER_MODEL. | no part of any set value found |
| NAKURU_PLANNER_FRONT_DOOR | unset | on | Planner closed: front-door setting missing. Setting: NAKURU_PLANNER_FRONT_DOOR. | no part of any set value found |
| NAKURU_PLANNER_FRONT_DOOR | unset | off | Planner closed: front-door setting missing. Setting: NAKURU_PLANNER_FRONT_DOOR. | no part of any set value found |
| NAKURU_PLANNER_FRONT_DOOR | empty | on | Planner closed: front-door setting missing. Setting: NAKURU_PLANNER_FRONT_DOOR. | no part of any set value found |
| NAKURU_PLANNER_FRONT_DOOR | empty | off | Planner closed: front-door setting missing. Setting: NAKURU_PLANNER_FRONT_DOOR. | no part of any set value found |
| NAKURU_PLANNER_FRONT_DOOR | spaces only | on | Planner closed: front-door setting missing. Setting: NAKURU_PLANNER_FRONT_DOOR. | no part of any set value found |
| NAKURU_PLANNER_FRONT_DOOR | spaces only | off | Planner closed: front-door setting missing. Setting: NAKURU_PLANNER_FRONT_DOOR. | no part of any set value found |

A new process under the production settings, for each setting in each of the
three states: it started, the switch read off, it logged one line
`planner: closed: <refusal name>; setting <setting name>`, and its output held
no part of any set value.

## All set, and other copies (AC3)

- Production with all three set and the switch on: the form is served and
  komy's page shows no refusal.
- The real Claude request, with the client object replaced and connections
  blocked, was built with the key and model the check read.
- Test, staging and local environment settings with none of the three set: no
  refusal.
- A new process with the front-door setting supplied after a refusal: no
  refusal.

## Limit: the key and the model in production today

No settings file sets `PLANNER_AI_CREDENTIAL` or `PLANNER_MODEL`, and this task
adds none (lead ruling). So production as it stands stays closed, and no
environment value clears those two refusals; how production supplies them
belongs with the live Claude path. The tests supply them as settings values
through a made-up module that exists only for the test run. Only the front-door
setting can be set on production today without a release.

## Run record (AC4)

Implementer's own run, not independent test evidence.

- New test file `tests/test_planner_task070.py`, run alone with a new test
  database: 34 passed, 0 failed.
- Full suite, once, with a new test database: 7030 passed, 6 skipped, 0 failed,
  exit status 0. The skips are the opt-in timed and local web-server runs and
  one test that needs a log-rotation program not installed on this machine.
  Comparison with main's run at the base commit is left to the lead.
- No existing test line changed, nothing under `config/` changed and no name was
  added to a settings file.
