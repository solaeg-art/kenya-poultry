# SLICE-001 execution plan

Contract: execution packet I-013 handoff v004 (sha256:6e9571aa…fdc4), with
requirements v007, design v010 and delivery v002 as its read paths. All four
bundles passed `pex.sh verify-bundle` on 2026-11-15, and `pex.sh check-drift`
reports this repository's HEAD at Base-sha 515b328. This plan maps work to
the packet. It changes no outcome, constraint or interface.

## Stack and build shape

- Python 3.12, Django 5.2 (the current long-term-support release), PostgreSQL
  16 through psycopg 3 (ADR-002).
- Server-rendered templates with no script framework. Plain CSS, measured
  against the 100 KB first-load budget, which is report-only.
- One container image (Dockerfile) with two commands: `web` (gunicorn) and
  `worker` (`manage.py worker`). The worker runs the SMS outbox and every
  scheduled job from database run rows with heartbeats. There is no Celery
  and no Redis, so PostgreSQL is the only service.
- Second factor: django-otp with TOTP (delegated choice).
- Tests: pytest with pytest-django, run against real PostgreSQL (row locks,
  database roles and insert-only logs need it). `make check` runs the tests
  and the build checks (policy coverage, admin allow-list, role line,
  catalogue completeness, fee search, money-path search). A failing build
  check fails the build.
- Settings per environment: `local`, `staging`, `test`, `production`.
  Secrets come only from environment variables. None is committed.

## Stand-ins (packet, "Spikes and staging stand-ins")

- **SMS stand-in**: an adapter class behind the same interface the real
  aggregator adapter will use. It returns unique message ids, produces
  delivery reports (including failures on demand), posts inbound replies to
  the real webhook with a signed token and an allow-listed source, can
  redeliver the same id, can report an opt-out, and counts GSM-7 and UCS-2
  segments. No vendor is named or integrated.
- **Ledger stand-in**: a separate PostgreSQL database, outside the
  application database. The app connects with a role that may only INSERT
  and SELECT. Triggers refuse UPDATE and DELETE. A single-row counter taken
  under lock assigns gap-free sequence numbers. An append returns after
  commit. Entries can be read from any sequence number. A second database is
  filled by the hourly copy job, and a sequence check finds missing numbers.
  A test switch makes the store unreachable. The platform talks to it
  through a ledger adapter, so the production stores chosen through
  SPIKE-008 can be connected later without changing ledger semantics.

## Commit sequence and criteria

Each commit carries the tests for the criteria it covers. The drift check
runs before each task. Commits go to `main` locally. Nothing is pushed
until you ask.

| # | Commit | Criteria covered |
| --- | --- | --- |
| 0 | Scaffold: project, settings, Dockerfile, `make check`, README | none (build base) |
| 1 | Access-policy module, event and access logs (insert-only DB role), feature switches, admin allow-list, coverage build test | T1 AC4 |
| 2 | Groups, parties with checks, suspension and end date, terms versions with duties and acceptance gate | T1 AC1, AC6 |
| 3 | Phone-code sign-in, one role per session, 12 h idle / 14 d absolute, revocation, komy TOTP and 12 h sessions, refusal list and burst alert, no-store caching | T1 AC2, AC3, AC5 |
| 4 | SMS adapter and stand-in, outbox with 3 retries, verified webhook with dedupe, reply grammar parser, text catalogue (EN/SW), segment check | T2 AC6, AC7 (base); T4 AC5 check; T8 AC5 check |
| 5 | Farmer registration: eligibility, phone rules, code and notice, ACCEPT, number change, 14-day purge | T2 AC1 to AC5 |
| 6 | Catalogue and classes, posted prices, order draft and open, frozen reference, held, relock, auto-cancel at day 7, lock withdrawal, problem tally and suspension, no-fee check | T3 AC1 to AC6 |
| 7 | Join and leave, order SMS, CANCEL ref, close job with snapshot, did-not-go-ahead, Q-072 flag and supplier decision, role statement | T4 AC1 to AC5 |
| 8 | Delivery date rule, cost shares, 2-day notice, collection marks, problems and komy contact, deposits and refunds with the day-7 job, weekly digest, money-path check | T5 AC1 to AC6 |
| 9 | Ledger stand-in and adapter, membership periods, QUIT / QUIT YES, komy-recorded leave, inactivity check, rejoin, STOP and opt-out with call tasks, fail-closed while the ledger is down, write probe | T6 AC1, AC3, AC4 |
| 10 | Retain-until on every record, nightly purge, 30-day body reduction, party data per Q-067, hourly copy and sequence check, restore-and-replay tooling plus a scripted drill | T6 AC2, AC5 |
| 11 | Rights request log with code check, access summary, correction in place and by note, deletion with daily totals and whole-model de-identification, log de-identification, VER-105 join tests | T7 AC1 to AC4 |
| 12 | Pilot report for any date and export, support requests, working-hour clock with komy's holiday list | T7 AC5, AC6 |
| 13 | Health page, outage log, uptime and SMS-failure outage entries, breach register and drill, inventory generator, catalogue completeness report, runbooks, evidence report | T8 AC3, AC4, AC5; build side of AC1, AC2 |

## What this session will not claim

- **Criteria whose method is a person's inspection or sign-off** (T1 AC1
  screenshots, T2 AC5 data-owner inspection, T5 AC4 screenshots, T5 AC5
  architect inspection, T6 AC5 timed drill, T8 AC4 drill). I build the
  automated or scripted part and write the evidence record. The evidence
  owner's sign-off stays yours.
- **Gated criteria** (T1 AC2, T4 AC1 and AC2 under Q-036; T2 AC1 under Q-021;
  T7 AC5 under A-002). Interim evidence counts per the gating table, and is
  re-run if an answer changes the behaviour.
- **TASK-008 AC1 and AC2** need production holding no farmer data. I build the
  inventory generator, the health page and the outage logic and test them on
  staging. The production run waits for LP-1.
- **LP-1 to LP-11** are your steps. Each test-SMS-number criterion is
  re-run against the real aggregator under LP-2.
- **Swahili texts and keywords** are my drafts until you approve the
  catalogue (LP-7). Draft keywords: KUBALI (ACCEPT), GHAIRI (CANCEL), ONDOKA
  (QUIT), ONDOKA NDIYO (QUIT YES), MSAADA (HELP).

## Decisions needed from komy before code

Each item gives the recommended wording to record. Reply "accept all" or
change any item.

1. **Tooling on this PC.** This PC has no Python, PostgreSQL or Docker.
   Record: "Install Python 3.12 and PostgreSQL 16 on komy's PC with winget,
   for local and staging use with synthetic data only."
2. **Where staging runs.** The packet allows staging on any host with
   synthetic data only until SPIKE-008 reports. Record: "Until a hosted
   staging exists, a staging configuration on komy's PC (its own database,
   synthetic data only, the SMS and ledger stand-ins) is the staging
   environment for SLICE-001 evidence. If komy sets up hosted staging
   before acceptance, the criteria are re-run there."
3. **Branching.** Record: "Build SLICE-001 in small commits directly on main.
   Push only when komy asks."
