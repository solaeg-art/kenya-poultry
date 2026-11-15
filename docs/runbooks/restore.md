# Restore and ledger replay

Targets: RPO 1 hour, RTO 12 hours (05 Backup, restore and recovery). The
deletion ledger lives outside the database and is never restored with it.
Replay re-applies every deletion, purge, de-identification, left date and
rejoin made after the restore point.

## Before you restore
1. Run the ledger sequence check (`ledger_sequence_check` job, or in a shell:
   `get_ledger().sequence_check()`). If entries are known lost, no restore may
   go to a point older than the earliest entry after the last gap;
   `apps.ledger.replay.check_restore_point(point)` refuses such a point.
2. Pick the restore point inside the 30-day backup window that the rule above
   allows, as recent as possible.

## Restore
1. Keep the application offline (scale web and worker to zero).
2. Restore the database to a new instance at the chosen point (host's
   point-in-time recovery).
3. Point the application at it, run, as the schema owner, in a shell:
   `from apps.ledger import replay; replay.check_restore_point(point); replay.replay(store="copy", restore_point=point)`.
   Replay reads all retained entries (60 days) from the second store in
   sequence order and applies them by id only. It sends nothing until all are
   applied; then it re-sends the notice to any farmer whose rejoin
   acceptance the restore lost (their period opens pending and lapses after
   14 days without acceptance).
4. An `restore.audit_gap` event-log entry records that event-log entries
   between the restore point and now were lost; audits covering that window
   must report the gap.
5. Run the open-order reconciliation (open-order totals recomputed from
   lines), start the worker, then the web process.
6. Inbound recovery for the outage window (see [outage.md](outage.md)), and
   resend expired codes as farmers ask.

## Primary ledger store lost
Entries written since the last hourly copy exist nowhere else: the whole
window from the last copied entry to the loss is a known gap. If the live
database is intact, rebuild that window's entries from the database's own
records (left dates, rejoins, deletion requests), write them to the
replacement store, and take an immediate full backup; from then on no
restore may use an older point. If the database is lost too, restore the
latest recoverable point and re-run every deletion request in the request
log (RISK-102).

## Drill
`manage.py restore_drill` (see `apps/ledger/drill.py`) runs the drill on
throwaway `*_drill` databases with synthetic data and writes a record. The
staging record is `docs/evidence/restore-drill-2026-11-15.md`. The
production drill with the real stores is part of LP-11, and the drill is
repeated every quarter.
