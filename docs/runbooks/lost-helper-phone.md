# Lost helper phone

Helpers report a lost phone within 24 hours (terms duty, Q-050). A helper's
session can show the names, phones, groups and order details of the
farmers who chose that helper, never flock size.

## Steps (in this order)
1. Record the report: `/komy/breaches/`, route "party report", the helper as
   reporter, what happened. Discovery and awareness times are recorded.
2. Revoke the helper's sessions: on the breach entry, "Revoke the reporter's
   sessions" (or `/komy/parties/<helper>/`, "Revoke all sessions"). Every
   session of that party ends at once.
3. Produce the list of farmers likely harmed (the farmers who chose that
   helper).
4. Decide with the facts whether the breach is likely to harm the farmers.
   If yes, follow [breach.md](breach.md): ODPC within 72 hours of awareness,
   SMS to the farmers.
5. When the helper has a new phone number: create the change with komy's
   identity call to the helper, then the helper signs in again with a code to
   the new number. Until then the helper cannot sign in.

## Record
Everything above is recorded on the breach entry with its time.
