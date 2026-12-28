# TASK-056 evidence: the daily limit of 60 new plans

Base-sha 973f7843eff082a80e30431ab41e93c6dcf072bf. Run on 2026-12-28 on the implementer's cloud machine:
made-up data only, the AI stand-in, no key, nothing on the hosted copy. These are the implementer's own
runs; the tester's are recorded in the task record.

## main's green run at Base-sha

CI run 51760626831, attempt 1 (job 160014755416): success, 6621 passed, 7 skipped.

## What holds the count

A new platform-database table, `DailyLimitCount`, one row per Kenya day: `starts` (new step 1 starts the
locked money step let through to Claude) and `turned_away` (submits refused by the limit). The migration
`0020_daily_limit_count` only creates that table, in the platform database (`apps/planner/routers.py` names it
among the platform models). `starts` is read early as a fast turn-away and checked
again and raised inside the locked step, under the same month-row lock as both pots. "Asked for" on komy's
page is unchanged: it still counts Confirm attempts too, so it can be higher than 60.

## Count at each step (`tests/test_planner_task056.py`, printed with `-s`)

One process, moved clock (AC1). The day of the limit is 2027-01-12; one earlier plan was made on 01-11.

| Step | starts | turned away |
| --- | --- | --- |
| start of the day | 0 | 0 |
| an invalid answer | 0 | 0 |
| the four-call busy message | 0 | 0 |
| the money pause at the locked step | 0 | 0 |
| starts 1 to 40, shown (the count equals the start's number) | 1 to 40 | 0 |
| a second tap with the same token, after start 1 | 1 | 0 |
| starts 41 to 48, the stand-in errs (busy message) | 41 to 48 | 0 |
| starts 49 to 54, the stand-in stays silent (busy message) | 49 to 54 | 0 |
| starts 55 to 60, reply withheld by the check (busy message) | 55 to 60 | 0 |
| the 61st submit at 15:00 EAT: daily-limit message, no request, no plan row, no ledger entry | 60 | 1 |
| after the earlier plan's Confirm, step 2, "Open my plan" and "Show pictures" | 60 | 1 |
| first submit after 00:00 EAT on 01-13: step 1 shown | 1 (new day) | 0 |

Refused starts (AC3), each at the fast turn-away and at the locked step, with both pots open, the Claude pot
full and the picture pot full: starts 60 before and after, turned away 0 to 1, no entry and no amount of
either pot changed. At 59 with a full Claude pot or a full picture pot: money pause, starts stay 59, turned
away 0. The locked step called directly at 59 lets one through (60) and then refuses (60).

The message in both languages (AC4): fast turn-away at 60, then a locked-step refusal where the count went
from 59 to 60 between the two checks: starts 60, turned away 2, the two pages identical in each language.

komy's page (AC5): 2 turn-aways on 2026-12-30, 3 on 2027-01-12: month lines 2026-12: 2 and 2027-01: 3.

## Two web processes and the worker (AC2)

Two separate single-worker web servers (the compose web command with `--workers 1`) and `manage.py worker`
against one platform database.

| Step | starts | turned away |
| --- | --- | --- |
| set before the run | 59 | 0 |
| one submit to each process while the test holds the month row: both pass the fast check | 59 | 0 |
| row released: exactly one plan shown, one daily-limit message, one hold | 60 | 1 |
| one more submit to each process (fast turn-away; same page as the locked refusal) | 60 | 3 |
| both web processes stopped and started again, one submit to each | 60 | 5 |

## The message entry (`apps/planner/wording.json`, key `message_day_limit`, made up, unapproved)

- English: "No new plan can start today, because the planner has reached its limit of new plans for the day. Please try again tomorrow."
- Swahili: "Hakuna mpango mpya unaoweza kuanzishwa leo, kwa sababu mpangaji amefikia kikomo cha mipango mipya kwa siku. Tafadhali jaribu tena kesho."

`git diff 973f784 -- apps/planner/wording.json` shows 4 added lines and no other change. komy's reading of
the Swahili line (K1) is not yet recorded; it is needed before the merge.

## Full suite

Last run, with `--create-db`, on 2026-12-28, 16:05 to 16:43 UTC: **6639 passed, 0 failed, 6 skipped** (6645
tests: the 6628 of the base run plus 17 new ones; one fewer skip locally than on CI is normal). The flake test
did not fail, so nothing was rerun. CI at the task head is still to run.

An earlier run the same day, before the three changes below, gave 6636 passed, 3 failed, 6 skipped. The three
failures were those three tests: two sent 74 new plans on one day, and one migrated forward only to
`0019_pictures`, so the new table was missing.

No prohibited path changed: the diff holds only `apps/planner/` (one new migration), three kept tests, the new
test file and this file. `check.py`, the lists, the instruction texts and the picture modules are unchanged.

## Changed existing test lines

komy's permission: "Allow them (Recommended)" (user-turn:2026-12-28), recorded under SLICE-013 in the standing
approval record. It is separate from K2 and covers exactly these lines.

| File | Change | Property it keeps |
| --- | --- | --- |
| `tests/test_planner_client.py`, `test_ac4_every_recorded_request_holds_only_the_allowed_fields` | 2 lines added at the top of the language loop: the second language's 37 made-up plans are sent on the next day (moved clock) | every recorded request holds only the allowed fields; all 74 requests still checked |
| `tests/test_planner_task021.py`, `test_ac4_every_recorded_request_holds_only_the_allowed_fields_the_table_numbers_and_the_slot_list` | the same 2 lines | the same, with the table numbers and the slot list |
| `tests/test_planner_task023.py` | `FINAL = "0019_pictures"` becomes `FINAL = "0020_daily_limit_count"` | a copy upgraded from the old release holds no old-shape plan |

The added lines, in both AC4 tests:

```
        from apps.core import clock
        clock.set(clock.eat(2027, 1, 11 if lang == LANGS[0] else 12, 9, 0))
```
