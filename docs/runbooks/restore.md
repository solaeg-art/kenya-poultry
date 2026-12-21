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
   - Planner step (1), before step 5: turn the planner switch off, or confirm it is off, and leave it off until planner step (7). komy turns it off at once, without a release, whatever state the reader hold is in; on the tablet, open the host's console, set `NAKURU_PLANNER_PUBLIC` to off and check the planner address shows the switch-off page.
   - Planner steps (2) to (7) are done once step 5 has started the worker and the web process. The switch off closes the planner's pages but not the hourly background jobs, so they run against the restored database first; step (2) repairs whatever they leave.
   - Planner step (2), put the Claude pot right (komy, guided; the planner database must be up, since the plans are read from it). In the shell run `python manage.py reconcile_claude_pot`. It clears every running text attempt and rebuilds the pot's set-asides from what each plan row holds, and prints only counts: set-asides re-created, kept again and released, and attempts cleared. Run it again and read the counts: all four must be 0. If it says no rate is set, record the rate on komy's planner page first (see planner step (5)) and run it again. If it warns the pot is over the cap, say so to the building-team session before going on: no confirmed plan was dropped and new plans stay paused. Holds still open and their draw links are left alone; the hourly tidy-up records each at its most-cost after its budget plus 10 minutes. The picture pot is put right the same way by its own command, built with the picture work; until that exists, skip this part and tell the lead. If the planner database was lost too, skip this step's plan-dependent part, tell the lead and record the lead's instruction: the hourly tidy-up then releases set-asides that no plan names after 2 hours.
   - Planner step (3), enter the restore correction (komy, guided). Open Anthropic's usage page and read the whole figure in US dollars for each UTC day from the restore point's day to today, and for the picture pot read OpenAI's usage page the same way. For each UTC day run `python manage.py record_restore_correction YEAR-MONTH-DAY DOLLARS`, for example `python manage.py record_restore_correction 2027-06-14 0.35`. Enter each day in full, even the part the restore did not lose: counting more is the safe side. It prints the amount and the month's new recorded total. Type each day once; running it again for the same day adds again. The picture pot's entries are made the same way once its command exists; until then tell the lead.
   - Planner step (4), when the restore point is today: set the day's overall count to 60 (a later task builds the way to do it; until it exists, ask the lead for the exact line and run only that).
   - Planner step (5), record again what was made after the restore point (komy, guided): on komy's planner page record the rate again (type the rate and press the button; with no rate no plan starts) and record again any harm report or finding made since the restore point.
   - Planner step (6), check on komy's planner page that the launch time and the first real sending time shown equal the ones in komy's launch record. The platform copies them back from the planner database's launch record or the status record and never writes a new, later time. If both databases and the status record have lost the launch time, leave the switch off and tell the lead before anything else.
   - Planner step (7), komy turns the planner switch on (set `NAKURU_PLANNER_PUBLIC` to on in the host's console, then open the planner address and check the farmer page shows). This is a separate act of komy's from releasing the reader hold.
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
