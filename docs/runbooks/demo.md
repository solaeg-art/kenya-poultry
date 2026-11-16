# Local demo

A clickable copy of the platform on komy's PC with synthetic people and
numbers only (ADR-003). It uses its own databases (`nakuru_demo`,
`nakuru_demo_ledger`, `nakuru_demo_ledger_copy`), so the staging databases
and their evidence are never touched. Never run it on a shared or hosted
machine.

## Start
Easiest, in PowerShell: the script starts PostgreSQL if it is not running
(it does not start by itself after a restart or sleep), then the server.
Add `-Reset` to rebuild the demo data first (about a minute).

```
powershell -ExecutionPolicy Bypass -File C:\Users\melko\Desktop\Claude\nakuru-poultry-platform\scripts\demo.ps1
powershell -ExecutionPolicy Bypass -File C:\Users\melko\Desktop\Claude\nakuru-poultry-platform\scripts\demo.ps1 -Reset
```

By hand: PostgreSQL must be running (see [staging-setup.md](staging-setup.md)). Then,
in PowerShell:

```
cd C:\Users\melko\Desktop\Claude\nakuru-poultry-platform
$env:NAKURU_PROCESS = "owner"; .venv\Scripts\python manage.py seed_demo --reset --settings=config.settings.demo
$env:NAKURU_PROCESS = "web"; .venv\Scripts\python manage.py runserver 127.0.0.1:8000 --settings=config.settings.demo
```

In Command Prompt (cmd.exe), put `set NAKURU_PROCESS=owner` (or `web`) on
its own line instead of the `$env:` part. The server keeps running in that
terminal; press Ctrl+C to stop it.

`--reset` drops and rebuilds the three demo databases. Run it again at any
time for a fresh demo.

## Use
- Open http://127.0.0.1:8000/demo/phones/. It stands in for everyone's
  phones: each SMS the platform sent, newest first, and a box to reply from
  that phone through the real SMS webhook. Opening it also runs the worker's
  SMS send step.
- Sign in at http://127.0.0.1:8000/signin/ with one of the numbers below, then
  read the sign-in code on the demo phones page.
- komy also needs the authenticator code, which the demo phones page shows
  (demo only).

| Number | Who | Sign in as |
| --- | --- | --- |
| +254799100000 | komy | back office |
| +254799100005 | Demo Helper Njeri | helper |
| +254799100001 | Demo Agrovet Bahati | pickup |
| +254799100003 | Demo Feeds Ltd | supplier (feed) |
| +254799100004 | Demo Vet Supplies, licensed agrovet | supplier (non-prescription) |
| +254799100006 | Demo Hatchery Ltd | supplier (day-old chicks) |
| +254700000000 | komy alerts | where komy's alert SMS land (read only) |
| +254799100010 to +254799100021 | 12 registered farmers (SMS only) | |
| +254799100022 | Demo Farmer Mwangi, waiting to reply | reply "code ACCEPT" from the demo phones page |

## What is in it
- Demo Group Bahati, with pickup at Demo Agrovet Bahati. There is also a second group with no farmers.
- A feed order from two weeks ago that went ahead and was delivered:
  - 11 farmers took part.
  - 9 lines were collected and 1 was not.
  - 1 short delivery was recorded.
- An open order for vitamin powder, a non-prescription item, with 4 farmers so far.
- Day-old chicks (SLICE-002). komy has switched chicks on, and the supplier and agrovet terms v1.1 carry the chick duties. Two chick orders from Demo Hatchery Ltd, each with 10 farmers and 50 chicks each:
  - **Yesterday's order**, with its evening played out:
    - the agrovet's 17:00 report left 2 farmers' chicks uncollected;
    - komy called one by 18:30, and the other stayed open, so the 19:00 alert fired;
    - the supplier confirmed take-back of one line, so the 21:00 alert covers the other;
    - a farmer reported 6 dead chicks.
    - Open it on komy's back office (`/komy/orders/`, then the order reference) to see each line's final state.
  - **Today's order**, delivered this morning:
    - 6 farmers have collected and 4 are unmarked;
    - sign in as the Bahati agrovet to mark lines and submit the end-of-day report;
    - then, as Demo Hatchery Ltd, confirm take-back;
    - and, as komy, record call outcomes under Call tasks.

  What happens depends on the real time of day. Before 18:00 the report is on time. After 18:00 the missing-report path runs: the supplier gets an SMS, and komy gets call tasks.

## Not in the demo
The worker is not running, so scheduled jobs such as order close, retention and the digest do not run by themselves. Only the SMS send step and the chick evening checks (18:00, 19:00, 21:00) run, and only when the demo phones page is opened. Open it after a cut-off to see the alerts.
