"""Deletion ledger adapter (ADR-007, 05 Backup, restore and recovery).

The platform writes ledger entries through this interface only, so the
production stores chosen through SPIKE-008 can be connected later without
changing ledger semantics. Choosing those stores is not delegated to
execution (LP-1).

Write-ahead rule: an entry is appended and confirmed before the matching
database change commits. If the store is unreachable, every action that
needs an entry fails closed (LedgerUnavailable); nothing is queued in the
database. In this slice no exception applies: withdrawals and pauses
(the two exceptions in 05) belong to SLICE-008.

Actions used in SLICE-001: delete, purge, deidentify, left_date_set,
rejoined, and probe (the availability write probe).
"""
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string

ACTIONS = {"delete", "purge", "deidentify", "left_date_set", "rejoined", "probe"}


class LedgerUnavailable(Exception):
    pass


@dataclass
class Entry:
    seq: int
    entry_id: str
    action: str
    ids: list
    at: object
    payload: dict


class Ledger:
    def append(self, action, ids, payload=None):
        """Append an entry and return it once durably stored."""
        raise NotImplementedError

    def read_from(self, seq=1, store="primary"):
        raise NotImplementedError

    def copy_new_entries(self):
        """Copy entries not yet in the second store (hourly job)."""
        raise NotImplementedError

    def sequence_check(self):
        """Return a list of problems: gaps or mismatches between stores."""
        raise NotImplementedError


_instance = None


def get_ledger():
    global _instance
    if _instance is None:
        _instance = import_string(settings.LEDGER_ADAPTER)()
    return _instance


def new_entry_id():
    return str(uuid.uuid4())


def append(action, ids, payload=None):
    if action not in ACTIONS:
        raise ValueError(f"unknown ledger action {action}")
    return get_ledger().append(action, [str(i) for i in ids], payload or {})
