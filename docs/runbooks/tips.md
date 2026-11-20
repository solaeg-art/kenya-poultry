# Tips: switching on, pausing and a failed tip run

Applies to the SMS learning tips (SLICE-003). All times are East Africa Time.

## How the run works
- The `tip_run` job runs every 5 minutes. On the weekday you set under **SMS learning tips**, from 10:00, it queues the next approved tip for each eligible farmer. An eligible farmer:
  - is registered and a current member;
  - has tips on;
  - has no uncleared opt-out;
  - has had no tip yet this week (Monday to Sunday);
  - has had fewer than 4 tips this calendar month.
- Each farmer works through your send order, one tip at a time.
- Just before each tip is handed to the SMS provider, the outbox checks again: the tips switch, the time window, membership, TIPS OFF and opt-out. If any check fails, the tip is withdrawn and not sent.
- Nothing is handed over before 10:00 or after the 18:00 minute ends. Anything still waiting then is withdrawn, and the farmer gets that tip at a later slot.
- Each run's counts are in the job run record:
  - queued and withdrawn;
  - skipped for TIPS OFF, opt-out, not a current member, limit reached, or no tip left.

## Switching on (production)
Only after the launch preconditions are recorded through the lead: LP-1 to LP-5 in the SLICE-003 packet.
1. Check the first 4 tips are approved and in the send order.
2. Set the tip weekday.
3. Open **Feature switches** and switch `pillar:sms_tips` on. The change is event-logged.

## Pausing
- Switch `pillar:sms_tips` off. Every tip and information SMS not yet handed over is withdrawn at once, and nothing more is queued. All records stay.
- To stop one bad tip only: edit it. That clears its approval, and it is not sent until you approve it again.

## A failed tip run
- **`sms_failed` alert for a tip.**
  - The tip ran out of its 3 retries.
  - It is not queued again that day (Q-099).
  - The farmer gets it at their next weekly slot.
- **`sms_outage` alert.** Tips count in the SMS failure rate. Follow [sms-failure.md](sms-failure.md).
- **A tip the provider reports as failed.** It does not count as received and is sent again at that farmer's next weekly slot (Q-098).
- **`job_heartbeat_missed` naming `tip_run`.**
  - The worker is down: see [outage.md](outage.md).
  - When it restarts, the run catches up within that day's window.
  - It never hands over after 18:00.
