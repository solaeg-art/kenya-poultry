# Outage

Limit: no period without service longer than one day (NFR-004). SMS
failure counts as an outage (Q-044).

## Signals
- Uptime monitor: 2 failed checks of `/health/` alert komy by SMS and email
  and open an outage entry (`/komy/outages/`), closed automatically on the
  first good check.
- SMS failure rate above 20% in 30 minutes: see [sms-failure.md](sms-failure.md).
- Ledger store: 3 failed write probes open a `ledger_store` outage entry;
  after 12 hours an escalation alert follows. See [restore.md](restore.md).
- Job heartbeat alert: a scheduled job has not completed for its interval
  plus 2 hours. The worker process is down or failing.

## Steps
1. Open `/health/` from your phone. `{"status": "ok"}` means the web process
   and database answer; `unhealthy` (503) means the database does not.
2. In the host console: check the web and worker processes and the managed
   database. Restart the failed process. The worker catches up missed jobs
   on restart (orders close using their scheduled close time).
3. If the last deploy caused it: redeploy the previous image (under 15
   minutes; migrations are expand-then-contract, so the previous version runs
   on the current schema).
4. If one rule is wrong: switch the affected pillar or product class off in
   `/komy/switches/` (stops new orders, keeps records), then fix forward.
5. If the database is lost or corrupt: [restore.md](restore.md).
6. After recovery: run inbound recovery if the outage was long (the
   aggregator's listing API if SPIKE-002 found one; otherwise SMS each farmer
   with an open request asking them to reply again).

## Record
The outage entry records itself. Add the cause to your monthly maintenance
notes. Post-launch check PC-2 reads the outage log monthly.
