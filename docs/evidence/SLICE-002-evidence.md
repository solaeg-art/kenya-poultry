# SLICE-002 build evidence

**Contract:** the I-013 execution packet, handoff v010 (sha256:0977aec8…). It covers 5 tasks and 27 criteria.

**Baselines:** requirements v007, design v010, delivery v003. All of them, and handoff v004, were verified with `pex.sh verify-bundle` on 2026-11-16.

**Repository:** `nakuru-poultry-platform`, branch `main`, built from the base commit cb5541c. Each task was committed separately: TASK-001 e365750, TASK-002 01e4f21, TASK-005 60b5e1e, TASK-003 7f0fe66, then TASK-004.

**`pex.sh check-drift`:** run before each task. Every path it listed came from this slice's own earlier commits, which descend from the base commit.

**Environment:**
- The staging configuration on komy's PC, with PostgreSQL 16.15.
- Synthetic data only.
- The staging SMS and ledger stand-ins (Q-078).
- Clock control for every time-dependent criterion.
- No aggregator, ledger vendor, payment, credit-bureau or messaging-app integration was added.

**Run:** `python -m pytest` runs 191 tests: the 134 SLICE-001 tests and 57 new ones. All pass on 2026-11-16. That includes every SLICE-001 test, none of them changed (TASK-001 AC5). There is no Q-085 fix task in this packet, so no base test changed.

## Status by criterion

"Built and passing" means the automated check exists and passes on staging fixtures. It is not acceptance. Each criterion's evidence owner (komy in every capacity) accepts it through the lead (Q-076). Where a method includes a person's inspection or screenshots, that part is listed under "Still komy's".

| Task | AC | Verification | Tests | Status | Still komy's |
| --- | --- | --- | --- | --- | --- |
| TASK-001 | AC1 | VER-042 | test_s2_task001_chicks::test_ac1_* | built and passing | |
| TASK-001 | AC2 | VER-042 | test_s2_task001_chicks::test_ac2_* (4 pairings, plus unaccepted current terms, plus feed) | built and passing | |
| TASK-001 | AC3 | VER-034 | test_s2_task001_chicks::test_ac3_* (9/24, 9/25, 10/24, 10/25) | built and passing against the SMS stand-in | LP-4 re-run |
| TASK-001 | AC4 | VER-042 | test_s2_task001_chicks::test_ac4_*, test_s2_task004_data_rules::test_ac4_* | built and passing against the SMS stand-in | template inspection; LP-4 re-run; LP-6 text approval |
| TASK-001 | AC5 | VER-034 | the full suite | built and passing; no base test changed | build-pipeline run on GitHub not yet checked |
| TASK-002 | AC1 | VER-106 | test_s2_task002_evening::test_ac1_* | built and passing against the SMS stand-in | LP-4 re-run |
| TASK-002 | AC2 | VER-106 | test_s2_task002_evening::test_ac2_* | built and passing (alert at 18:01:00, captured email) | LP-4 re-run |
| TASK-002 | AC3 | VER-106 | test_s2_task002_evening::test_ac3_* | built and passing | LP-4 re-run |
| TASK-002 | AC4 | VER-106 | test_s2_task002_evening::test_ac4_* (including a schema check: zero cost fields) | built and passing | LP-4 re-run; schema inspection |
| TASK-002 | AC5 | VER-028 | test_s2_task002_evening::test_ac5_* | built and passing | LP-4 re-run |
| TASK-002 | AC6 | VER-040 | test_s2_task002_evening::test_ac6_* | built and passing | data-owner acceptance |
| TASK-005 | AC1 | VER-106 | test_s2_task005_exceptions::test_ac1_* | built and passing | LP-4 re-run |
| TASK-005 | AC2 | VER-106 | test_s2_task005_exceptions::test_ac2_* | built and passing | LP-4 re-run |
| TASK-005 | AC3 | VER-106 | test_s2_task005_exceptions::test_ac3_* | built and passing (3 lines left after 7 accepted dropouts) | LP-4 re-run |
| TASK-005 | AC4 | VER-040 | test_s2_task005_exceptions::test_ac4_* | built and passing | data-owner acceptance |
| TASK-005 | AC5 | VER-106 | test_s2_task005_exceptions::test_ac5_* (boundaries and the delayed-check gap) | built and passing | |
| TASK-005 | AC6 | VER-106 | test_s2_task005_exceptions::test_ac6_* | built and passing | |
| TASK-005 | AC7 | VER-106 | test_s2_task005_exceptions::test_ac7_* | built and passing | LP-4 re-run |
| TASK-003 | AC1 | VER-005 | test_s2_task003_chick_problems::test_ac1_* | built and passing | manual check with screenshots |
| TASK-003 | AC2 | VER-038 | test_s2_task003_chick_problems::test_ac2_* | built and passing | |
| TASK-003 | AC3 | VER-038 | test_s2_task003_chick_problems::test_ac3_* | built and passing | |
| TASK-003 | AC4 | VER-026 | test_s2_task003_chick_problems::test_ac4_* | built and passing | product-owner review of a digest |
| TASK-004 | AC1 | VER-045 | test_s2_task004_data_rules::test_ac1_* | built and passing | data-owner acceptance |
| TASK-004 | AC2 | VER-045 | test_s2_task004_data_rules::test_ac2_* (a scan of every text value, plus pilot report figures before and after) | built and passing | data-owner acceptance |
| TASK-004 | AC3 | VER-010 | test_s2_task004_data_rules::test_ac3_* | built and passing | |
| TASK-004 | AC4 | VER-030 | test_s2_task004_data_rules::test_ac4_* (probe without Swahili) | built and passing | |
| TASK-004 | AC5 | VER-016 | test_s2_task004_data_rules::test_ac5_*, test_s2_task001_chicks::test_ac4_* | built and passing | screen inspection |

## Readings and open points to confirm
1. **TASK-001 AC1, "no chick order can be created".** A base test that must stay unchanged lets a supplier save a chick draft while the class is off and refuses it at opening. So opening is where the switch is enforced.
2. **Readiness-009 F-033.**
   - Agrovet marks saved before 18:00 without submitting are real marks, and the 18:00 check reads them. This is tested in test_s2_task002_evening and test_s2_task005_exceptions::test_f033_*.
   - In an order with no report by 18:00, may the agrovet itself change or set a mark after 18:00? This is answered as Q-091, Option B (komy, receipt user-turn:2026-11-16/Option B): no.
     - The agrovet acts only by a late report, which sets unmarked lines only, or through komy on its word. Each change is event-logged.
     - Tests in test_s2_task005_exceptions::test_q091_* cover four cases: the direct change is refused; a late report sets only unmarked lines; a late report cannot flip an existing not-collected mark; komy's change on the agrovet's word is event-logged.
3. **The supplier of a chick order sees each of its lines' collection state and final state,** so it knows which lines to take back (Q-058, Q-089 (5)). Q-052 says only that the supplier "sees its own orders".
4. **Alerts to komy name the order reference and line references,** never farmer names or phones. A deletion replaces the deleted farmer's line references in chick alerts, the alert SMS and weekly digests. Emails already sent cannot be recalled.
5. **Orders are purged on their own retain-until date,** as in SLICE-001. The purge cascades to child records, including the new evening records. The retention tests keep the parents alive, so that each new record is shown being purged on its own date.

## First load (report-only)
See [first-load-slice-002.md](first-load-slice-002.md). The largest new or changed view is the agrovet's chick order page with the report form, at 25.1 KB.

## Launch preconditions (not part of acceptance)
LP-1 to LP-7 in the packet are human actions recorded through the lead. Real chick orders wait for all of them. They include:
- the product-owner's approval of the chick texts in English and Swahili (LP-6);
- the re-run of the SMS and alert criteria against the contracted aggregator (LP-4).
