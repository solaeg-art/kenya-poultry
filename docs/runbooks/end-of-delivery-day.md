# End-of-delivery-day escalation (day-old chicks)

This runbook is for komy on the delivery date of every chick order (Q-058, Q-063, SLICE-002 TASK-002). All times are East Africa Time. Before agreeing a chick order's delivery date with a supplier, check that you can be reached from 18:00 to 21:00 that day. If you cannot, ask the supplier for another date before the order opens (Q-083). No stand-in makes the calls.

## Signals
The `chick_evening` job runs every minute and handles three cut-offs.

Each cut-off minute is inclusive. An action at any second of 18:00, 19:00 or 21:00 is on time. Each check runs after its minute has ended. It judges the order as it stood at the end of that minute, even when the worker was stopped and the check runs later. A check never runs twice for the same order.

Every alert below reaches you by SMS and by email.

| Alert | When | Meaning |
| --- | --- | --- |
| SMS "Chick order X: <agrovet> reports N line(s) ... not collected" | when the agrovet submits a report by 18:00 with uncollected lines | The supplier gets the same SMS. One call task per uncollected line is due at 19:00 under `/komy/call-tasks/`. |
| `chick_report_missing` | after 18:00 | No complete end-of-day report was submitted by 18:00. |
| `chick_calls_overdue` | after 19:00 | Call tasks for the listed lines had no outcome by 19:00. |
| `chick_take_back_unconfirmed` | after 21:00 | The supplier had not confirmed take-back of the listed lines by 21:00. |
| `job_heartbeat_missed` naming `chick_evening` | when the job has not run for its interval plus 2 hours | The worker is down. See [outage.md](outage.md). |

Alerts name the order reference (the first 8 characters of the order id, shown at the top of the order page) and the line references. They never contain farmer names or phone numbers. Open the order in the back office to see who to call.

## Steps
1. **Report with uncollected lines (by 18:00).**
   - Open `/komy/call-tasks/`. Call each farmer listed for that order.
   - Record the outcome on each task: reached, not reached, or collected later. Do this by 19:00.
   - An outcome recorded after 19:00 is still recorded, and is marked late.
2. **`chick_report_missing`.**
   - Call the pickup agrovet. Ask them to submit the report on the order page now.
   - A report made after 18:00 is recorded and marked late.
3. **`chick_calls_overdue`.**
   - Make the remaining calls now, and record each outcome. It is marked late.
4. **`chick_take_back_unconfirmed`.**
   - Call the supplier. The supplier must take back care of those chicks.
   - The supplier confirms each line in the app. A confirmation after 21:00 is recorded and marked late.
   - The platform records only that take-back happened and when. Any cost is between the farmer and the supplier (Q-082).
5. **Worker down over a cut-off.**
   - Restart the worker (see [outage.md](outage.md)).
   - The job then runs every missed check from the last 3 delivery dates, each judged as at its own cut-off.

## What to record
- Each call's outcome, on its call task.
- Anything unusual about the evening, as an entry in your pilot notes. Monthly reviews of uncollected and dead or sick chicks (PC-2) read these records.

## No report by 18:00
When the 18:00 check finds no complete report:
- you get `chick_report_missing`;
- the supplier gets one SMS naming the order and the agrovet;
- you get a call task due 19:00 for every line not marked collected at the end of 18:00, whether it is unmarked or already marked not collected (Q-088 (2), Q-090).

Marks the agrovet saved before 18:00 count, so a line it marked collected gets no task.

1. Call the agrovet. Get the facts, and either ask them to submit the report or mark the lines yourself on their word (next section).
2. Call each farmer whose task is still open. A task closes by itself, with the outcome "collected, no call needed", when its line is marked collected.
3. At 21:00, a line still unmarked counts as not collected. The supplier takes it back, and your 21:00 alert covers it. The supplier can confirm an unmarked line only after 21:00, and that confirmation is marked late.

## Late report
- **Report after 18:00, up to 21:00.** It is recorded, marked late, and still counts as complete. It sets only lines that are still unmarked. A line already marked, by you or by the agrovet, keeps its mark, and the report's different entry is written to the event log with no effect. It sends no further SMS and creates no further call task. No call task is ever created after 18:00.
- **Report after 21:00.** It is recorded as late and changes no mark.

## Marking on the agrovet's word
Use `/komy/orders/<order>/evening/`; the order reference on `/komy/orders/` links there for chick orders. Until 21:00 on the delivery date, you may:
- set an unmarked line to collected or not collected, before or after any report;
- change not collected to collected.

Every mark records you, your role, the time and "on the agrovet's word".

These rules hold for everyone:
- A collected line is never changed back.
- A line whose take-back the supplier has confirmed can no longer be marked collected. It ends "taken back".
- No mark changes after 21:00. A change at any second of the 21:00 minute is still on time.

After an on-time report, the agrovet can also change its own not-collected lines to collected until 21:00.

**After 18:00 with no report made by 18:00 (Q-091):** the agrovet cannot change or set marks directly. It acts in one of two ways:
- it submits a late report, which sets still-unmarked lines only and never changes a line already marked;
- it tells you, and you record the change on its word.

Each change is event-logged.

## How each line ends
- **Collected.**
- **Taken back**, once the supplier confirms.
- **Not collected, take-back unconfirmed**, after 21:00 until the supplier confirms.

A line that was not collected stays in the order and its totals, and the farmer settles with the supplier. No deposit refund is tracked for it (Q-086 (d)).
