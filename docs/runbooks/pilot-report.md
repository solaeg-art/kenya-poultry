# Pilot report

`/komy/report/?date=YYYY-MM-DD` shows the FR-014 figures for any date;
"Export" downloads them as CSV without contact data. The definition is the
versioned report definition v1.0 (in the configuration admin).

## Definition v1.0
- A farmer has a group order when one of their order lines was live at the
  close of an order that went ahead (and was not cancelled afterwards).
- Farmers with at least one group order on date D: identified farmers whose
  first such order closed on or before D, plus the first-order daily totals
  up to D.
- Reorder share: of farmers whose first group order closed on or before
  31 May 2027, the share with a next group order of the same input closed on
  or before D and on or before 30 Sep 2027 (Q-051; broilers read the same
  way, A-002). Identified records plus the cohort daily totals.
- Total input value: locked price times quantity over those lines, plus the
  input-value daily totals.
- Guardrail flags: every order held for a lock above its reference, with how
  it ended (relocked or cancelled).
- Orders that went ahead above the reference: should always be 0.

Daily totals are written when a farmer is de-identified, in the same
transaction, so figures for any date do not change after a deletion
(Q-065). The hand count for NFR-003 counts identified records plus the
totals; `tests/test_task007_rights.py::test_ac5_report_reconciles_with_a_hand_count`
does it on a fixture.

## Open points to confirm
- A-002 (broiler next cycle) is read as the next order of the same input.
  If komy records a different definition, TASK-007 AC5 is re-run.
- "Same input" is the product's input type (for example "layers mash").
