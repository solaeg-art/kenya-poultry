# Restore drill record (VER-101, TASK-006 AC5)

Run at (real time): 2026-11-15T20:46:41+03:00
Environment: staging configuration on localhost, throwaway databases nakuru_drill, nakuru_drill_ledger, nakuru_drill_ledger_copy
Data: synthetic only. Ledger stores: the staging stand-in (SPIKE-008 not run).
Restore point (drill clock): 2027-09-04 08:00:00+03:00
Database lost at (drill clock): 2027-09-04 08:50:00+03:00
Restore point age at loss: 50 minutes (RPO 1 hour)
Restore and replay duration: 3.6 seconds (RTO 12 hours)
Ledger entries applied by action: {'left_date_set': 5, 'delete': 1, 'purge': 1, 'deidentify': 1, 'rejoined': 2}

| Check | Result | Detail |
| --- | --- | --- |
| contact deletion runs | pass |  |
| unaccepted registration purged | pass |  |
| deletion procedure runs | pass |  |
| leaver leaves | pass |  |
| leave then rejoin | pass |  |
| leave, rejoin, leave | pass |  |
| ledger copied to the second store | pass | 10 entries |
| no deleted contact data returns | pass |  |
| purged registration stays purged | pass |  |
| deleted farmer stays deleted | pass |  |
| left time not moved earlier (leaver) | pass | 2027-09-04 05:10:00+00:00 vs 2027-09-04 05:10:00+00:00 |
| left time not moved earlier (leave-rejoin-leave) | pass | 2027-09-04 05:20:00+00:00 vs 2027-09-04 05:20:00+00:00 |
| rejoin with lost acceptance opens pending | pass |  |
| de-identified rows have fresh ids absent from the ledger | pass | 1 rows |
| daily totals hold the de-identified farmer once | pass | {datetime.date(2027, 2, 8): (1, Decimal('10350.00'), 1, 0)} |
| audit gap recorded | pass |  |
| leave-rejoin-leave ends left on its latest period, needing no acceptance | pass |  |
| pending rejoin lapses at 14 days and the earlier left time applies again | pass | lapsed 1 |
| left time of leave-rejoin-leave still not moved earlier after the lapse run | pass | 2027-09-04 05:20:00+00:00 |
| injected gap detected | pass | [{'store': 'copy', 'missing': [6]}] |
| gap blocks older restore points | pass |  |
| restore point within RPO 1 hour | pass | 50 min |
| restore within RTO 12 hours | pass | 3.6 s |

Overall: pass

Not covered here: point-in-time recovery from a real write-ahead log archive and the production ledger stores, which depend on SPIKE-008 (LP-1). The production drill is LP-11.
