# SMS failure

## Signals
- `sms_failed`: one message failed after 3 retries over 30 minutes.
- `sms_outage`: more than 20% of outbound messages failed in 30 minutes; an
  outage entry is open (it counts toward the one-day limit, Q-044).
- `sms_no_delivery_report`: sent messages without a delivery report for over
  an hour.
- A 5xx on `/sms/webhook/...`: inbound replies are not being accepted.

## Steps
1. Check the aggregator's status page and account balance (billing alerts
   should catch an empty balance). The aggregator is chosen and contracted by
   komy after SPIKE-002; until then staging uses the stand-in.
2. Check the credential in the host secret store has not expired. Never copy
   it anywhere else.
3. If the aggregator is down for long: tell helpers to call farmers with open
   orders; queued messages stay in the outbox and are sent when it returns.
   Messages marked failed are not resent automatically: look at
   `/komy/outages/`, then requeue through a reviewed script if needed.
4. Webhook errors: check the webhook token and the source allow-list
   (`NAKURU_SMS_WEBHOOK_ALLOWED_IPS`) match the aggregator's documented
   addresses.
5. Farmers are told in every notice to reply again or call komy if no
   confirmation arrives within a day. That is the safety net for lost
   inbound messages.

## Reply forms (sent by HELP)
| English | Kiswahili (draft) | Effect |
| --- | --- | --- |
| code ACCEPT | namba KUBALI | complete registration and accept the notice |
| CANCEL ref | GHAIRI kumbukumbu | leave one open order before close |
| QUIT | ONDOKA | ask to leave the pilot (a confirmation SMS follows) |
| QUIT YES ref | ONDOKA NDIYO kumbukumbu | confirm leaving the pilot |
| TIPS OFF | VIDOKEZO ZIMA | stop SMS learning tips (tips preference only) |
| TIPS ON | VIDOKEZO WASHA | restart SMS learning tips; never clears a STOP opt-out |
| HELP | MSAADA | list of replies and komy's number |

STOP is not a platform keyword: it marks the number opted out and creates a
call task for komy within one working day. Nothing is withdrawn. TIPS ON
does not undo a STOP: only komy clears an opt-out mark, after the farmer asks
on komy's call or in person. The Swahili TIPS forms are drafts until komy
approves them (SLICE-003 LP-3).
