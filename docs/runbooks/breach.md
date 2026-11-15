# Personal data breach

Times (NFR-008, Q-050): parties report within 24 hours; komy notifies the
ODPC within 72 hours of becoming aware; farmers likely harmed are told by
SMS.

## Discovery routes
- A party reports (in the app or by phone).
- The refused-access burst alert (more than 5 refusals by one user in an
  hour) or the daily refused-attempt list.
- Anything else komy notices.

## Steps
1. `/komy/breaches/`: record the report with route and summary. The entry
   shows the 72-hour ODPC deadline.
2. Contain: revoke the sessions of the party involved; switch a pillar off if
   a rule is leaking data; end a party if needed.
3. Produce the list of farmers likely harmed.
4. Prepare the ODPC notification from the entry (it names no farmer: counts,
   categories, times and measures). Check it, send it through the ODPC's
   channel, then record "ODPC notified".
5. Send the SMS to farmers likely harmed.
6. Keep the entry: it is kept 3 years. A farmer deleted later stays only as a
   count on it.

## Drill
The staging drill is `tests/test_task008_ops.py::test_ac4_breach_drill_lost_helper_phone`.
The production drill with the real party list is LP-6b, before the first
real farmer.
