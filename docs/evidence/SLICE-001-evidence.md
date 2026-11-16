# SLICE-001 build evidence

Contract: I-013 execution packet, handoff v004. Baselines: requirements
v007, design v010, delivery v002 (all verified with `pex.sh verify-bundle`
on 2026-11-15). Repository: `nakuru-poultry-platform`, branch `main`, from
Base-sha 515b328.

Environment for every result below: the staging configuration on komy's PC
(komy's decision of 2026-11-15), PostgreSQL 16.15, synthetic data only, the
staging SMS stand-in and the staging ledger stand-in. No aggregator vendor
and no production ledger store were chosen.

Run: `python -m pytest`. 130 tests, all passing on 2026-11-15. A failing
build check fails the build (`.github/workflows/check.yml` runs the same
suite against PostgreSQL 16).

## Status by criterion

"Built and passing" means the automated or scripted check exists and passes
on staging fixtures. It is not acceptance: each criterion's evidence owner
(komy in every capacity) accepts it through the lead (Q-076). Where the
method includes a person's inspection, screenshots or a timed drill, that
part is listed as komy's.

| Task | AC | Verification | Tests | Status | Still komy's |
| --- | --- | --- | --- | --- | --- |
| TASK-001 | AC1 | VER-035 | test_task001_access::test_ac1_* | built and passing | manual check with screenshots |
| TASK-001 | AC2 | VER-040 | test_task001_access::test_ac2_* | built and passing; gated by Q-036 (interim evidence counts, Q-077 (1)) | data-owner acceptance |
| TASK-001 | AC3 | VER-040 | test_task001_access::test_ac3_* | built and passing (alert at the 6th refusal, immediately) | captured alert review |
| TASK-001 | AC4 | VER-102 | test_build_checks (unscoped reads, probe view, probe job, probe admin, log columns, admin changes logged, insert-only logs) | built and passing | |
| TASK-001 | AC5 | VER-102 | test_task001_access::test_ac5_* | built and passing | |
| TASK-001 | AC6 | VER-041 | test_task001_access::test_ac6_* | built and passing | inspection of acceptance records |
| TASK-002 | AC1 | VER-001 | test_task002_registration::test_ac1_* | built and passing; gated by Q-021 (interim evidence counts, Q-077 (2)) | |
| TASK-002 | AC2 | VER-043 | test_task002_registration::test_ac2_* | built and passing against the SMS stand-in | re-run on the aggregator's test number (LP-2) |
| TASK-002 | AC3 | VER-043 | test_task002_registration::test_ac3_* | built and passing against the SMS stand-in | LP-2 re-run |
| TASK-002 | AC4 | VER-043 | test_task002_registration::test_ac4_* | built and passing | |
| TASK-002 | AC5 | VER-039 | test_task002_registration::test_ac5_* | built and passing (record sample) | data-owner inspection of the notice texts |
| TASK-002 | AC6 | VER-103 | test_task002_registration::test_ac6_*, test_build_checks (segments) | built and passing against the SMS stand-in | LP-2 re-run |
| TASK-002 | AC7 | VER-030 | test_task002_registration::test_ac7_* | built and passing | catalogue inspection (with LP-7) |
| TASK-003 | AC1 to AC6 | VER-033, 004, 003, 021, 038, 015 | test_task003_guardrail | built and passing (AC3 against the SMS stand-in) | AC3 LP-2 re-run; AC6 sponsor inspection |
| TASK-004 | AC1 | VER-002 | test_task004_orders::test_ac1_* | built and passing; gated by Q-036 (interim counts) | |
| TASK-004 | AC2 | VER-031 | test_task004_orders::test_ac2_* | built and passing against the SMS stand-in; gated by Q-036 | LP-2 re-run |
| TASK-004 | AC3 | VER-034 | test_task004_orders::test_ac3_* | built and passing | |
| TASK-004 | AC4 | VER-034 | test_task004_orders::test_ac4_* | built and passing against the SMS stand-in | LP-2 re-run |
| TASK-004 | AC5 | VER-016 | test_task004_orders::test_ac5_*, test_build_checks (role line) | built and passing | product-owner inspection |
| TASK-005 | AC1 | VER-042 | test_task005_delivery::test_ac1_* | built and passing against the SMS stand-in | LP-2 re-run |
| TASK-005 | AC2, AC3 | VER-042 | test_task005_delivery::test_ac2_*, test_ac3_* | built and passing | |
| TASK-005 | AC4 | VER-005 | test_task005_delivery::test_ac4_* | automated check passing | manual check with screenshots |
| TASK-005 | AC5 | VER-020 | test_task005_delivery::test_ac5_*, test_build_checks (money paths) | automated part passing | architect inspection |
| TASK-005 | AC6 | VER-026 | test_task005_delivery::test_ac6_* | built and passing | product-owner review |
| TASK-006 | AC1 | VER-032 | test_task006_retention::test_ac1_* | built and passing against the SMS stand-in | LP-2 re-run |
| TASK-006 | AC2 | VER-010 | test_task006_retention::test_ac2_* | built and passing | data-owner inspection |
| TASK-006 | AC3 | VER-103 | test_task006_retention::test_ac3_* | built and passing against the SMS stand-in | LP-2 re-run |
| TASK-006 | AC4 | VER-101 | test_task006_retention::test_ac4_*, test_ledger_standin_contract | built and passing against the ledger stand-in | production stores (LP-1) |
| TASK-006 | AC5 | VER-101 | test_task006_restore_drill (runs `manage.py restore_drill`) | drill passing: record [restore-drill-2026-11-15.md](restore-drill-2026-11-15.md), restore 3.6 s from a point 50 min old | production drill (LP-11) |
| TASK-007 | AC1 | VER-044 | test_task007_rights::test_ac1_* | built and passing against the SMS stand-in | fixture request audit; LP-2 re-run |
| TASK-007 | AC2 to AC4 | VER-045, VER-105 | test_task007_rights::test_ac2_* to test_ac4_* | built and passing | |
| TASK-007 | AC5 | VER-014 | test_task007_rights::test_ac5_* | built and passing; gated by A-002 (interim counts) | sponsor reconciliation |
| TASK-007 | AC6 | VER-029 | test_task007_rights::test_ac6_* | built and passing | timestamp audit |
| TASK-008 | AC1 | VER-018 | test_task008_ops::test_ac1_* (example configuration) | build side passing | run on production holding no farmer data, after LP-1 |
| TASK-008 | AC2 | VER-028 | test_task008_ops::test_ac2_* (staging, induced failure) | build side passing | induced failure on production, after LP-1 |
| TASK-008 | AC3 | VER-028 | test_task008_ops::test_ac3_* | built and passing on staging with the SMS stand-in | |
| TASK-008 | AC4 | VER-041 | test_task008_ops::test_ac4_* | staging drill passing, each step timed | written drill record and data-owner review |
| TASK-008 | AC5 | VER-030 | test_build_checks (catalogue), test_task008_ops::test_ac5_*; report [text-catalogue-report.md](text-catalogue-report.md) | built and passing | catalogue approval (LP-7) |

Report-only: first-load sizes per role, largest view 20.3 KB (komy home, after the UI redesign) against the
budget of about 100 KB ([first-load.md](first-load.md)).

## Gated criteria (Q-076 gating table)
Interim evidence counts for all three; re-run if the answer changes the
behaviour:
- Q-021: TASK-002 AC1 (layer and kienyeji not refused on flock size).
- Q-036, unanswered part: TASK-001 AC2, TASK-004 AC1 and AC2 (no OK ref; an
  agrovet acts for farmers only in a helper session).
- A-002: TASK-007 AC5 (next order of the same input type).

## komy's remaining steps
Phase A, before any real helper, agrovet or supplier record enters
production:
- LP-1: SPIKE-008 (Kenyan host with point-in-time recovery, two ledger
  locations in Kenya), production accounts in komy's name. Then run
  `manage.py inventory` on the production configuration and the induced
  uptime failure (TASK-008 AC1, AC2).
- LP-2: SPIKE-002 and the aggregator contract; write the production SMS
  adapter; re-run every test-SMS-number criterion against its test number.
- LP-3: SPIKE-003 picks the first input and at least 2 suppliers.
- LP-4: processor terms for host, both ledger stores and the aggregator.
- LP-5: notice, lawful basis and retention as built inspected against
  CON-001.
- LP-7: approve the text catalogue and Swahili keywords
  ([text-catalogue-report.md](text-catalogue-report.md)).
- LP-8: premises record or Nakuru county permit check.
- LP-9: answers to Q-014, Q-015, Q-016, Q-021, Q-033, the open part of
  Q-036, A-001 and A-002, with gated criteria re-run if behaviour changes.
- LP-10: DEC-006 is decided; confirm the tips switch is off at launch.
- LP-11: production restore drill and runbooks done; schedule the monthly
  maintenance sessions (Q-075).

Phase B, before the first real farmer:
- LP-6a: every live party accepts the current terms in production.
- LP-6b: production breach drill with the real party list.

Also outside this build: company registration, ODPC registration and the
DPIA (they gate financing, which stays off).

## Choices made within delegated scope
- Ledger stand-in: separate PostgreSQL databases with an insert-only app
  role, a store-assigned gap-free counter, and triggers refusing changes.
- SMS stand-in: in-process adapter; replies go through the real webhook
  with token and source allow-list.
- One-time codes are created by the worker at send time, so no code is
  stored anywhere (checked by a scan of every text column).
- Refused attempts are written on a separate database connection, so they
  stay recorded when the request's transaction rolls back.
- Weekly digest "active farmers": farmers with a line in an order open or
  closed during the week.
- Report definition v1.0 (see docs/runbooks/pilot-report.md): a group
  order is a line live at the close of an order that went ahead; "same
  input" is the product's input type.
