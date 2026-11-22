# Nakuru poultry platform

Execution repository for initiative I-013 (claude1 pre-execution): group
buying of feed and non-prescription items for small poultry farmers in
Nakuru County, through helpers and two-way SMS. This is the SLICE-001 MVP,
built from execution packet handoff v004.

Synthetic data only outside production. No real farmer, party or personal
data may enter any environment until the packet's launch phases are met
(Phase A before real parties, Phase B before the first real farmer).

## Stack
Django 5.2 LTS on PostgreSQL 16, server-rendered pages, one image run as a
web process and a worker process (`manage.py worker`). Two-way SMS sits
behind an adapter (staging stand-in until SPIKE-002); the deletion ledger
sits behind an adapter (staging stand-in until SPIKE-008). Only group buying
for feed and non-prescription items is switched on.

## Layout
| Path | What |
| --- | --- |
| `apps/core` | clock, the access-policy module (`policy.py`), runtime guard, event and access logs, switches, alerts, jobs, build checks |
| `apps/parties` | accounts, parties, role assignments, groups, terms, sign-in and session limits |
| `apps/farmers` | registration, phones, membership, leaving and rejoining |
| `apps/sms` | adapter, stand-in, outbox, webhook, reply grammar, text catalogue |
| `apps/orders` | catalogue, prices, guardrail, orders, delivery, refunds, digest |
| `apps/ledger` | ledger adapter and stand-in, write-ahead, replay, restore drill |
| `apps/privacy` | rights requests, deletion and de-identification, retention, pilot report, support |
| `apps/ops` | health, uptime, breach register, inventory, catalogue report |
| `apps/web` | party pages and komy's back office |
| `docs/execution-plan.md` | the plan agreed with komy |
| `docs/evidence/` | criteria status, drill record, catalogue report, measurements |
| `docs/runbooks/`, `docs/guides/` | handover material (Q-075) and party guides in English and Swahili |

## Run
See [docs/runbooks/staging-setup.md](docs/runbooks/staging-setup.md). Tests
and build checks: `python -m pytest`. A clickable local demo with synthetic
data: [docs/runbooks/demo.md](docs/runbooks/demo.md). A test copy on a rented host
under your own web address, made-up data only:
[docs/runbooks/hosted-staging.md](docs/runbooks/hosted-staging.md).
