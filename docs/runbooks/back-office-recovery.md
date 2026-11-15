# Back-office account recovery

The back office needs komy's phone code and an authenticator code; sessions
last 12 hours (ADR-004, RISK-110).

## Prepare now (once)
- Keep the authenticator's recovery codes, or a second enrolled device,
  offline, with the host, database, ledger-store, aggregator and domain
  account recovery codes (05 Account recovery).
- The komy account is created once with
  `python manage.py create_komy --phone <your number>`, which prints the
  authenticator setup link once. It is never stored in the repository.

## Lost authenticator, phone still works
1. From the host console (protected by its own second factor), open a
   Django shell as the schema owner and delete komy's TOTP device, then
   create a new one and scan its `config_url` with the new authenticator.
2. Every back-office session of komy ends when you set
   `sessions_revoked_at` on the komy account to now.
3. Record the change in your maintenance notes.

## Lost phone
1. Get a replacement SIM for the same number from the operator, or change
   the komy account's phone through the host console.
2. Revoke all komy sessions as above.
3. Treat the old phone as a possible breach if it was unlocked and signed in:
   [breach.md](breach.md).

## Suspected takeover
Revoke sessions, rotate the authenticator, check the event log for admin
changes, switch changes and exports since the last known good sign-in, and
follow [breach.md](breach.md).
