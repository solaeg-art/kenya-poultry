# TASK-065 evidence: komy's resume after a harm pause

I-002 SLICE-014. Made-up data only; both AI stand-ins on; no AI key and no
request to an AI company. Tests: `tests/test_planner_task065.py`. The made-up
table versions L1 and L2, their approval records and the checker's re-check are
files the tests write into a temporary directory that the planner's loaded table
files include for that test; no shipped table or record changes.

## Main's run at the base

Push run 53048993881 on `main` at `63dba8c`, attempt 1 (job 164266477101):
completed, success, 6833 passed, 7 skipped, 0 failed (read before any code
change).

## The full suite at the task head

The building team's local run (PostgreSQL 16, `--create-db`), after the fixes
of review pass 1: 6894 passed, 6 skipped, 0 failed, 0 errors (2284 s; counts
from the JUnit file). 6900 tests collected: main's 6840 and 60 new. Main skipped 7 and the local run 6: as in
TASK-064, the 360 px browser check of `tests/test_planner_house_view.py` runs
here and skips on main. No existing test line changed and no test was re-run.

## Refusal (VER-029, VER-208 (1))

| Loaded after the finding named L1 | Approval record of the newer version | Table marked checked | Resume |
| --- | --- | --- | --- |
| L1 only | - | no | refused |
| L1 and L2 | names another fingerprint | no | refused |
| L1 and L2 | names L2's fingerprint | no | allowed |
| L2 in L1's place (L1 no longer loaded) | names L2's fingerprint | no | allowed |
| L2 in L1's place (L1 no longer loaded) | names another fingerprint (not approved) | no | allowed (see "Named limits") |
| L1 and L2 | approval, no re-check | yes (L1, L2 or a plan's record) | refused |
| L1 and L2 | approval and re-check | yes | allowed |
| any | - | - | refused while the latest finding's step has not finished |

A refused resume changes no plan row, ledger entry, mark or the pause. The
refusal is checked again in the same transaction that sets the pause to
"resuming", so a reason that appears between the two checks also leaves the
pause "open". A reason that appears later is caught by step 3, and the pause
stays "resuming".

## The kept reply

For the check at the resume, a held or unsettled result keeps the AI's unfilled
reply and its language on its plan row. A result that settles and is not held
keeps none, and one the resume judges and keeps loses it, with the row's "held"
copy, once the pause has ended.

## For komy: money

A Confirm kept during a harm pause is honoured after the resume with no room
check. If step 2's most-cost has gone up since that Confirm was kept, the
month's Claude spending can go over your cap by that rise, for each such plan.
Nothing stops it at that point.

How the made-up records say it: a table is checked when the file of the named or
the newer version, or a plan's record of the named version, says so; the
checker's re-check is a further row of the newer version's approval record,
naming its fingerprint, whose status starts with "re-check".

## Faults (VER-208 (3), (4))

| Fault | After it | Finished by |
| --- | --- | --- |
| planner database lost in step 2 | "resuming", new plans get the pause message, held plans the held message, no date set | "Finish resume" or the hourly job |
| process killed in the middle of step 2 | the same | "Finish resume" or the hourly job |
| a loaded version added between step 2 and step 3 | not ended; no date set | the retry records and compares the new set |
| a result held between step 2 and step 3 | not ended while it cannot be judged | a later run |
| a harm report during the resume | the pause reads "open" again; the hourly job leaves it | komy presses "Resume" again |
| a finding during the resume | not ended | "Finish resume" or the hourly job |
| finding step or resume fails in the hourly job | the other money steps still run | the next run |

## The held-result fixture (VER-024)

Claude cap KES 100, picture budget KES 300, per-plan limit KES 30, step 1 KES 3,
step 2 KES 5, a picture KES 8. The test asserts every row.

| Step | Claude recorded | set aside | room | Pictures recorded | set aside | room |
| --- | --- | --- | --- | --- | --- | --- |
| 17 Sep, L presses: late checks pass | 79 | 18 | 3 | 180 | 90 | 30 |
| 20 Sep 09:00, resumed; K and L made at their visits | 89 | 6 | 5 | 228 | 30 | 42 |
| 21 Sep, M presses: late, not kept | 89 | 6 | 5 | 228 | 30 | 42 |
| 25 Sep, H confirms | 94 | 0 | 6 | 252 | 0 | 48 |
| 28 Sep, M presses: made | 99 | 0 | 1 | 276 | 0 | 24 |
| variant: 27 Sep 08:59, H not confirmed | 89 | 6 | 5 | 228 | 30 | 42 |
| variant: 27 Sep 10:00, H released | 89 | 0 | 11 | 228 | 0 | 72 |

The rows from 1 to 17 September are asserted by
`tests/test_planner_task063.py`.

## Named limits

- A first step 1 whose "pending" mark the hourly job dropped before the pause
  was recorded is not held (T-093 review pass 2, finding 1). By then the same
  job has recorded the hold, so the late settle returns before the hold check.
- A request admitted before the report and still running when the resume ends
  is not held.
- Until TASK-066 no visit remakes a removed result. A removed step 1 shows the
  busy message and the private link, and that page has no "Delete my plan now"
  button (the held page has none either); the plan still goes 30 days after its
  last visit. A Confirm on a plan whose step 2 was removed shows the same page.
- A held result with no kept reply cannot be checked again and is removed.
- If the platform database is restored to a point inside a pause after that
  pause was resumed, a result the resume had kept is held again but has no kept
  reply, so the next resume removes it.
- If the process stops right after the pause has ended and before the kept
  copies are cleared, the reply stays on those rows until the plan expires.
  Nothing reads it.
- A named version no longer loaded blocks nothing, a checked one included, and
  whatever the approval record of the file that took its place says (the lead's
  ruling on open question 1).
- If the step 2 of a kept Confirm is not made at a visit (no answer, withheld,
  no call slot), the visit shows the busy message and the next visit tries
  again; "Open for help" still shows step 1.
- A Confirm let through before the harm pause (step 2 never made) and pressed
  again during it is not made automatically: only a Confirm first kept during a
  pause is.

## Lines for komy's reading (K1)

Read by komy on 2027-01-01. New lines and the farmer line in its new case: "Reads well (Recommended)" (receipt user-turn:2027-01-01/Reads well). Existing lines whose meaning changes: "Clear enough (Recommended)" (receipt user-turn:2027-01-01/Clear enough). The money effect below: "Accept it (Recommended)" (receipt user-turn:2027-01-01/Accept it).

No new farmer-facing wording. One existing farmer line is shown in a new case:
where the resume removed a result (and on a Confirm on a plan whose step 2 was
removed), with the private link under it.

| English | Swahili |
| --- | --- |
| The planner is busy, please try again later | Mpangaji ana shughuli, tafadhali jaribu tena baadaye |
| Your private link to come back to this plan. Keep it safe and do not share it. | Kiungo chako cha siri cha kurudi kwenye mpango huu. Kihifadhi vizuri na usimpe mtu. |

New English lines on komy's page:

| Line | When shown |
| --- | --- |
| "Resume (end the harm pause)" (heading and button) | while the pause is open |
| "Finish resume" (heading and button) | while the pause is resuming |
| "A resume is refused now:" | above the reasons, while a pause is in force and a reason holds |
| "Found wrong and still loaded with no newer approved version: table T, version V, fingerprint F." | reason |
| "Checked by a checker, and the newer version has no re-check yet: table T, version V, fingerprint F." | reason |
| "The finding step has not finished for the latest finding." | reason |
| "The harm pause has ended. New plans can start." | after a press that ends it |
| "Resume refused." (then the reasons) "Nothing is changed." | after a refused press |
| "The resume is not finished, so the harm pause stays on. Press "Finish resume"; it is also tried every hour." | after a press that could not finish |
| "No harm pause is open. Nothing is changed." | "Resume" pressed on an old page |
| "No resume is under way. Nothing is changed." | "Finish resume" pressed on an old page |
| "Unknown action. Nothing is changed." | a malformed press |

Existing lines whose meaning changes:

| Line | Change |
| --- | --- |
| "Harm pause: resuming since ... No new plan, step 2 or picture starts; every link still opens." | "resuming" can now be seen; a harm report turns it back to "open" |
| "Not yet confirmed (released at their release time): ..." and "Picture set-asides awaiting a Confirm: ..." | after a resume they also count the set-asides of held results and of withdrawn Confirms, now dated pause end plus 7 days |
| "Kept (a Confirm was let through): ..." and "Picture set-asides confirmed, step 2 not yet shown: ..." | after a resume they also count a removed step 2, whose set-asides stay kept |
