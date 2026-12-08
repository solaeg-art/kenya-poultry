# Runbooks

Handover material for the maintainer (Q-075: komy maintains the platform
after the MVP, at least one maintenance session a month through the 3-year
retention period). Each runbook says what to look at, what to do, and what
to record. None of them involves real personal data outside production, and
no credential is ever written into this repository.

| Runbook | When |
| --- | --- |
| [outage.md](outage.md) | uptime alert, outage entry opened |
| [sms-failure.md](sms-failure.md) | SMS failure alert, SMS outage entry, a farmer says no SMS came |
| [lost-helper-phone.md](lost-helper-phone.md) | a helper reports a lost or stolen phone |
| [back-office-recovery.md](back-office-recovery.md) | komy loses the phone, the authenticator, or access |
| [breach.md](breach.md) | any suspected personal data breach |
| [restore.md](restore.md) | database loss or corruption; ledger store loss |
| [data-subject-requests.md](data-subject-requests.md) | a farmer or party asks to see, correct or delete data |
| [pilot-report.md](pilot-report.md) | producing the pilot figures for a date |
| [end-of-delivery-day.md](end-of-delivery-day.md) | the delivery date of a chick order, 18:00 to 21:00 |
| [tips.md](tips.md) | switching SMS tips on, pausing them, a failed tip run |
| [staging-setup.md](staging-setup.md) | running the platform on komy's PC or a new staging host |
| [hosted-staging.md](hosted-staging.md) | a test copy on a rented server (DigitalOcean Droplet, Hostinger VPS) or platform host under komy's own web address, made-up data only; also the log limits (apply, check, undo) |
| [droplet-deploy.md](droplet-deploy.md) | deploying or updating the test copy on the DigitalOcean test Droplet (139.59.189.18), from the browser console or from your PC |

The platform's own logs are kept at most 6 days on server copies we set up:
the journal keeps 5 days, and every night copies of the text logs holding a
line over 5 days old are deleted, so the oldest entry is never more than 6
days old. The hosting company keeps its own logs, which we do not control.

Guides for parties, in English and Swahili, are in [../guides](../guides).
The Swahili texts are drafts until komy approves them as product-owner
(LP-7).
