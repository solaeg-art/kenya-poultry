# Data-subject requests

Every request is answered within 14 days of receipt (NFR-009). A verified
deletion still open at day 12 alerts the data-owner.

## Log at receipt
- By SMS or call: on the farmer's page in `/komy/farmers/<id>/`, "Log data
  request" with the type and channel. A helper can log one for a farmer who
  chose them.
- A helper's, supplier's or agrovet's own request (Q-067): same log
  (`rights.log_party_request`).
- Logging sends a check code to the farmer's registered phone.

## Verify
The farmer reads the code back to komy (call) or through the helper. Enter
it on the request page. A wrong or expired code verifies nothing; send a new
code. In this slice every farmer is on a phone only they use (Q-071), so
the code verifies any request, deletion included.

## Answer
- Access: "Send access summary by SMS". Never includes flock size.
- Correction: profile fields (name, location, segment, flock size, language)
  are corrected in place; the event log names the fields, not the values; the
  farmer gets an SMS. A wrong order-line quantity keeps its original and gets
  a dated correction note. A phone number change goes through komy's identity
  call plus a code to the new number.
- Deletion: "Approve deletion". The farmer gets the last SMS, then the worker
  runs the deletion procedure (daily totals first, then every concept as the
  05 Retention table states, with the deletion-ledger entry written first).
  If the ledger store is down, the deletion waits and the day-12 alert still
  fires.

## Record
The request page shows received, verified, done and result. After a
deletion only an accountability record remains: type, quarter received,
days to answer, result.
