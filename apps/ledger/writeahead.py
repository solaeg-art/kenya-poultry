"""Write-ahead helper: append the ledger entry before the database change
commits (ADR-007, TASK-006 AC4).

Use inside the transaction, before the writes it describes:

    with transaction.atomic():
        writeahead.entry("left_date_set", [period.id], {"left_at": ...})
        ...database writes...

If the store is unreachable, LedgerUnavailable propagates, the transaction
rolls back and nothing commits.
"""
from apps.ledger import adapter

LedgerUnavailable = adapter.LedgerUnavailable


def entry(action, ids, payload=None):
    return adapter.append(action, ids, payload)
