# SLICE-003 build evidence

**Contract:** the I-013 execution packet, handoff v013 (sha256:8f5363a6…), with 6 tasks and 30 criteria, plus Q-099.

**Baselines:** requirements v007, design v010 and delivery v004. All were verified with `pex.sh verify-bundle` on 2026-11-20.

**Repository:** `nakuru-poultry-platform`, branch `main`, from the base commit aa82a96. One commit per task:

| Task | Commit |
| --- | --- |
| TASK-001 | 34e94ba |
| TASK-002 | 5c5969c |
| TASK-003 | fb4326f |
| TASK-004 | bdf3679 |
| TASK-005 | 57611b7 |
| TASK-006 | (this commit) |

`pex.sh check-drift` ran before each task. The only paths it listed were this slice's own earlier commits, which descend from the base commit.

**Environment:**
- the staging configuration on komy's PC;
- PostgreSQL 16.15;
- made-up data only;
- the staging SMS and ledger stand-ins (Q-078);
- clock control for every time-dependent criterion.

No SMS provider, ledger vendor, payment, credit-bureau or messaging-app integration was added.

**Run:** `python -m pytest` runs 234 tests, and all pass on 2026-11-20.

**One intermittent base-test failure seen during the build.** `tests/test_task006_retention.py::test_ac1_rejoin_opens_a_new_period_and_ends_the_old_clock` failed once in a full run. It passed alone, in its own file, and in the next full run.
- Its helper reads the farmer's last SMS from the stand-in.
- Two SMS queued at the same frozen clock instant can be sent in either order, because the outbox orders by creation time only.
- This predates SLICE-003. Under AC6 the test is left unchanged.
- **Fixed** in the code, at komy's request: the outbox now gives every queued SMS a running number from a database sequence and sends in creation-time-then-queue order. tests/test_outbox_queue_order.py covers it. The full suite passed twice in a row after the fix, and the test itself is still unchanged.

## Status by criterion
"Built and passing" means the automated check exists and passes on staging fixtures. It is not acceptance: each criterion's evidence owner (komy in every capacity) accepts it through the lead (Q-076). Where a method includes a person's inspection, that part is listed as komy's.

| Task | AC | Verification | Tests | Status | Still komy's |
| --- | --- | --- | --- | --- | --- |
| TASK-001 | AC1 | VER-030 | test_s3_task001_tips::test_ac1_* | built and passing | |
| TASK-001 | AC2 | VER-012 | test_s3_task001_tips::test_ac2_* | built and passing | |
| TASK-001 | AC3 | VER-012 | test_s3_task001_tips::test_ac3_* | built and passing | |
| TASK-001 | AC4 | VER-040 | test_s3_task001_tips::test_ac4_* | built and passing | data-owner acceptance |
| TASK-001 | AC5 | VER-012 | test_s3_task001_tips::test_ac5_* | built and passing | screen inspection |
| TASK-001 | AC6 | VER-030 | the full suite, plus the base-test changes listed below | built and passing | diff inspection of the two named tests; GitHub Actions after the push |
| TASK-002 | AC1 | VER-012 | test_s3_task002_tips_replies::test_ac1_* | built and passing against the SMS stand-in | LP-5 re-run |
| TASK-002 | AC2 | VER-012 | test_s3_task002_tips_replies::test_ac2_* | built and passing against the SMS stand-in | LP-5 re-run |
| TASK-002 | AC3 | VER-012 | test_s3_task002_tips_replies::test_ac3_*, test_s3_task003_tip_run::test_task002_ac3_* | built and passing | LP-5 re-run |
| TASK-002 | AC4 | VER-012 | test_s3_task002_tips_replies::test_ac4_* | built and passing | |
| TASK-002 | AC5 | VER-030 | test_s3_task002_tips_replies::test_ac5_* (probe keyword without Swahili) | built and passing | |
| TASK-003 | AC1 | VER-012 | test_s3_task003_tip_run::test_ac1_* | built and passing | LP-5 re-run |
| TASK-003 | AC2 | VER-012 | test_s3_task003_tip_run::test_ac2_* (the 8 farmers) | built and passing | LP-5 re-run |
| TASK-003 | AC3 | VER-012 | test_s3_task003_tip_run::test_ac3_* | built and passing, read with Q-099 (reading 1) | LP-5 re-run |
| TASK-003 | AC4 | VER-012 | test_s3_task003_tip_run::test_ac4_* (March 2027 has 5 Tuesdays) | built and passing | LP-5 re-run |
| TASK-003 | AC5 | VER-012 | test_s3_task003_tip_run::test_ac5_*, test_s3_task004_notice_info::test_task003_ac5_* | built and passing | LP-5 re-run |
| TASK-003 | AC6 | VER-028 | test_s3_task003_tip_run::test_ac6_* | built and passing | LP-5 re-run |
| TASK-003 | AC7 | VER-030 | test_s3_task003_tip_run::test_ac7_* | built and passing | sample inspection; LP-4, LP-5 |
| TASK-004 | AC1 | VER-030 | test_s3_task004_notice_info::test_ac1_* | built and passing | LP-5 re-run |
| TASK-004 | AC2 | VER-012 | test_s3_task004_notice_info::test_ac2_* | built and passing | |
| TASK-004 | AC3 | VER-012 | test_s3_task004_notice_info::test_ac3_* | built and passing | LP-5 re-run |
| TASK-004 | AC4 | VER-030 | test_s3_task004_notice_info::test_ac4_* (probe without Swahili) | built and passing | text inspection (LP-3) |
| TASK-004 | AC5 | VER-012 | test_s3_task004_notice_info::test_ac5_* (two cases) | built and passing, read with Q-099 (reading 1) | LP-5 re-run |
| TASK-005 | AC1 | VER-012 | test_s3_task005_clear_opt_out::test_ac1_* | built and passing | LP-5 re-run |
| TASK-005 | AC2 | VER-040 | test_s3_task005_clear_opt_out::test_ac2_* | built and passing | data-owner acceptance |
| TASK-005 | AC3 | VER-012 | test_s3_task005_clear_opt_out::test_ac3_* | built and passing | |
| TASK-006 | AC1 | VER-045 | test_s3_task006_data_rules::test_ac1_* | built and passing | data-owner acceptance |
| TASK-006 | AC2 | VER-045 | test_s3_task006_data_rules::test_ac2_* (a scan of every text value, plus report figures before and after) | built and passing | data-owner acceptance |
| TASK-006 | AC3 | VER-010 | test_s3_task006_data_rules::test_ac3_* | built and passing | |
| TASK-006 | AC4 | VER-044 | test_s3_task006_data_rules::test_ac4_* | built and passing | LP-5 re-run |

**Q-099:**
- test_s3_task003_tip_run::test_ac3_* covers a tip that runs out of retries, which is not queued again that day.
- test_s3_task004_notice_info::test_ac5_* and test_q099_* cover the information SMS:
  - out of retries: not queued again that day;
  - reported failed: does not count as sent, the tips wait, and it is sent again before the next tip.

## Base-test assertions changed (TASK-001 AC6)
Only these changed, under AC6 (b):
- In `tests/test_task003_guardrail.py::test_ac4_switched_off_pillars_unreachable`, "TIPS OFF" and "TIPS ON" were removed from the parse-to-CLARIFY loop. Superseded by TASK-002 AC1.
- In `tests/test_task002_registration.py::test_ac6_ambiguous_forms_record_nothing_and_get_one_clarifying_sms`, the "TIPS OFF" out-of-scope case was removed. Superseded by TASK-002 AC1 and AC2.

AC6 also allowed changing these, and they were kept unchanged:
- the "/tips/" 404 assertion (the tips pages are at `/komy/tips/`);
- the banned "tips." template-prefix assertion (the new template ids are `learning.*` and `reply.tips_*`).

Every other assertion of those two tests is unchanged and passes. No test whose expected text is a changed catalogue template had to change. The changed templates are the HELP reply, the clarifying reply, and the access summary, which now states the tips preference.

## Base-test assertions changed (intermittent failure, awaiting komy's approval)
Only these changed, on 2026-12-06. All three await komy's approval through the lead:
- `tests/test_task001_access.py::test_ac2_helper_scope`: the flock-size check on `/farmers/<id>/`.
- `tests/test_task001_access.py::test_ac2_supplier_scope`: the flock-size check on `/orders/<id>/`.
- `tests/test_task008_ops.py::test_ac1_alert_payloads_and_health_page_carry_no_personal_data`: the flock-size check on alert messages and alert emails.

**The failure.** Each test checked `str(flock_size) not in page` against the full page HTML. The fixture farmer's flock size is 200. The random UUIDs in the page's links and form actions sometimes contain "200", for example `orders/d4e200d8-.../s/withdraw/`. The test then failed although no flock size was shown. It was seen on GitHub Actions on 2026-12-06, in run 47644853070, on a docs-only PR. The push run of the same commit passed.

The TASK-008 test had the same fault. It checked `str(flock_size) not in payload` on alert texts, and the failed-SMS alert names the SMS by its UUID. It failed on the pull-request run of this change, 47646662731, on `Outbound SMS 014a359a-d2d5-462e-b1a7-4f6c20099d1d failed after retries.` The push run of the same commit passed.

**The change.** All three tests now use the helper `_shows_number(text, flock_size)` in `tests/test_task001_access.py`. The TASK-008 test imports it from there, as it already imports `signed_in_client`. It finds the value only as a number of its own, not inside a longer run of letters and digits. A UUID or CSRF token can no longer match, because their runs are always longer than "200". The value still counts anywhere else on the page: in text, an attribute or a form value, for example `>200<`, `200 birds`, `value="200"` or `1,200`.

**What did not change:**
- the meaning of the three tests: no flock size on the pages or in the alerts;
- every other assertion of the three tests, including `"flock_size" not in body` and the name and phone checks on alerts;
- the fixtures (`scope_world`, `tests/factories.py`);
- the application code.

**Checked against PostgreSQL 16.15:**
- A temporary probe built 300 fresh fixture worlds and read both pages each time. The old check would have failed 7 times on the farmer page and 8 times on the order page. The new check failed on neither page. The probe was then deleted.
- The new helper still finds 200 when the page shows it.
- `python -m pytest tests/test_task001_access.py` passed 21 times in a row: 16 passed each time.
- With the exact alert text from run 47646662731, the old TASK-008 check fails and the new one passes.
- `python -m pytest tests/test_task008_ops.py tests/test_task001_access.py` passed 11 times in a row: 24 passed each time.
- The full suite passed: 441 passed.

`tests/test_task007_rights.py` also checks a flock size, in the "Your data:" SMS. That SMS has no random identifiers, so it cannot fail this way, and it is unchanged.

## Readings (confirmed as Q-100)
komy confirmed all four readings below as Q-100, receipt user-turn:2026-11-20/Confirm all four, recorded through the lead. No code change was needed.

1. **TASK-003 AC3 and TASK-004 AC5, with Q-099.** In the "provider failing from 10:00 to 18:05" fixtures, each tip or information SMS runs out of its 3 retries by about 10:30. Under Q-099 it ends as "failed" and is not queued again that day, rather than staying queued until it is "withdrawn after the 18:00 minute". The outcome the criteria ask for holds:
   - nothing is handed over that day;
   - next week each farmer gets what they missed, the information SMS first.

   A message still in retry when the 18:00 minute ends is withdrawn, and a separate test covers that.
2. **The new notice version.** The joining-notice text lives in the SMS catalogue. A version that "mentions tips" sends the notice and then the tips sentence as a second message: split, never shortened. komy publishes the version, by `registration.publish_notice_version` or the configuration admin, as part of LP-3.
3. **Information SMS before the tip.** While the information SMS is still being tried, the tip waits: it is deferred by a minute, inside the window. If the information SMS failed or was withdrawn, the tip is withdrawn too, and both wait for the next weekly slot.
4. **Clearing.** A clearing covers every uncleared mark on the farmer's number. The phone's "last opted out at" field is left as history; eligibility reads the marks.

## First load (report-only)
See [first-load-slice-003.md](first-load-slice-003.md). The largest new or changed view is the back-office home, at 20.6 KB.

## Not part of acceptance
- **AP-1:** SLICE-003 counts as accepted only after komy's Q-097 review of SLICE-002 at aa82a96 is recorded through the lead. That review includes the SLICE-002 TASK-003 AC1 screenshots.
- **LP-1 to LP-6** gate real tips only:
  - the first 4 tips approved and inspected (LP-2);
  - the Swahili drafts approved: VIDOKEZO ZIMA, VIDOKEZO WASHA and the new texts (LP-3);
  - VER-030 (LP-4);
  - the provider re-run (LP-5);
  - the switch (LP-6).
