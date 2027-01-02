# TASK-071 evidence: mail gives up after 10 silent seconds (ADR-025)

Base `0f63a72`. Made-up data only; made-up mail servers on loopback; both AI
stand-ins; no key and no outbound connection. The figures below are the
builder's own runs, not independent test evidence.

## Sponsor receipts

- K4, the one added settings line: komy allowed it, told that I-001's own
  mails also give up after 10 silent seconds. Receipt
  user-turn:2027-01-02/Allow it (Recommended).
- K3, one added line in each of two kept tests (3 cases), moving the made-up
  clock 16 minutes on before the retry: komy allowed it. Receipt
  user-turn:2027-01-02/Allow it (Recommended).

## Settings diff (`git diff 0f63a72 -- config/settings/base.py`)

```
+# Every SMTP send gives up after 10 silent seconds (ADR-025, TASK-071).
+EMAIL_TIMEOUT = 10
```

Both lines are at the file's end.

## Silent server and job (AC2)

| Run | Ended after | Result |
| --- | --- | --- |
| a direct alert send | 10.0 s | raised; no text message queued |
| a job whose alert error is not caught | 10.0 s | recorded as a failed job |
| a job whose alert error is caught | 10.1 s | completed |
| the next job | 0.0 s | ran at its slot |

## Each request-path alert against the silent server (AC3)

The farmer's page came after 10.0 to 10.2 s for each of the five kinds (the
Claude refusal, front-door address missing, front-door not found, table
error, money settings changed). No alert record or text message was left.
After the clock moved 16 minutes on, with an answering server, the same page
came and the alert went once.

## Repeated fault on the server (AC5)

Command (opt-in variable `NAKURU_PLANNER_ALERT_RUNS`):

```
NAKURU_PLANNER_ALERT_RUNS=1 python -m pytest tests/test_planner_task071.py -k server_run -s -rs --create-db -p no:cacheprovider
```

Read back from each running server: 2 workers, worker type gthread,
`--threads 8 --timeout 120`. 20 submits over 118 s, 8 of them at once,
served by both workers.

| Trigger | Connections (most open at once) | Submits that waited on mail | Slowest other submit | Sign-in and group-buying requests, slowest |
| --- | --- | --- | --- | --- |
| front-door address missing | 2 (2) | 2, 10.2 s | 0.34 s | 678, 0.09 s |
| front-door not found | 2 (2) | 2, 10.2 s | 0.55 s | 669, 0.13 s |
| lasting Claude refusal | 2 (1) | 2, 10.1 and 10.3 s | 0.44 s | 675, 0.13 s |

No alert record, address or farmer text was left.

## With 4 requests held (AC6)

Same server setup and read-back; the AI stand-in delayed 60 s. The 20 further
submits were all sent while the 4 were still held: 8 at once, then 12 spread
over 24 s (not over 2 minutes, which is longer than the hold of the 4). Every
further submit got the busy message.

| Trigger | 4 held requests ended after | Connections (most open at once) | Further submits that waited on mail | Slowest other | Sign-in and group-buying requests, slowest |
| --- | --- | --- | --- | --- | --- |
| front-door address missing | 60.3 to 60.5 s | 2 (2) | 2 | 0.23 s | 354, 0.17 s |
| front-door not found | 60.2, 60.2, 70.2, 70.4 s | 2 (2) | 0 | 0.30 s | 409, 0.12 s |
| lasting Claude refusal | 60.2, 60.3, 60.3, 70.2 s | 1 (1) | none sent | none sent | 403, 0.15 s |

For "address missing" the 4 held requests carried a forwarded address, so
that the further submits were the ones to meet the alert. For "not found"
the held requests met it first.

## Full suite at the task tree (AC7)

Local run: 7043 passed, 12 skipped, 0 failed, 1 warning (51 min 37 s). Six of
the skips are the new opt-in server cases (three AC5, three AC6); the other
six are the suite's own opt-in runs and one deploy test that needs a program
this machine does not have. The CI run at the task head has not been run yet.

## Not covered here

Production's own environment, mail server, front door and worker, thread and
timeout values were not run or read. That launch inspection is SLICE-016's.
