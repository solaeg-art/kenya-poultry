"""Restore and replay (ADR-007, 05 Backup, restore and recovery: Replay
rules, limited to the ledger actions of SLICE-001).

After a database restore, every retained ledger entry is replayed in
sequence order, all of them rather than only those after the restore point,
so clock differences cannot cause a skip. Every rule matches records only
by the internal ids in its entry. Nothing is sent until all entries are
applied. The restore source is the second store (the copy).
"""
import datetime as dt
from dataclasses import dataclass, field

from django.db import transaction

from apps.core import audit, clock, policy
from apps.core.retention import three_years_from
from apps.ledger.adapter import get_ledger


class RestoreBlocked(Exception):
    """A known gap in the ledger copy forbids this restore point."""


@dataclass
class ReplayResult:
    applied: dict = field(default_factory=dict)
    pending_rejoins: list = field(default_factory=list)
    deidentified: list = field(default_factory=list)


def earliest_allowed_restore_point(store="copy"):
    """If entries are known lost (a gap in the sequence), no restore may go
    to a point older than the earliest entry after the last gap."""
    ledger = get_ledger()
    entries = ledger.read_from(1, store)
    if not entries:
        return None
    missing = []
    for problem in ledger.sequence_check():
        if problem.get("store") == store and "missing" in problem:
            missing.extend(problem["missing"])
    if not missing:
        return None
    last_gap = max(missing)
    after = [e for e in entries if e.seq > last_gap]
    return after[0].at if after else clock.now()


def check_restore_point(point, store="copy"):
    limit = earliest_allowed_restore_point(store)
    if limit is not None and point < limit:
        raise RestoreBlocked(
            f"Ledger entries are missing before {limit.isoformat()}; restore to that point or later only.")
    return limit


def replay(store="copy", restore_point=None):
    """Apply every retained entry to the restored database."""
    from apps.farmers.models import MembershipPeriod

    result = ReplayResult()
    entries = get_ledger().read_from(1, store)
    with policy.system_scope("ledger.replay"):
        for entry in entries:
            handler = _HANDLERS.get(entry.action)
            if handler is None:
                continue
            with transaction.atomic():
                handler(entry, result)
            result.applied[entry.action] = result.applied.get(entry.action, 0) + 1
        # Only now, after every entry is applied, send what replay needs to.
        from apps.farmers import registration

        for period_id in result.pending_rejoins:
            period = MembershipPeriod.objects.filter(id=period_id, status=MembershipPeriod.STATUS_PENDING).select_related("farmer").first()
            if period and hasattr(period.farmer, "phone"):
                registration._send_notice_and_code(period.farmer, period.farmer.phone.number)
    gap_start = restore_point.isoformat() if restore_point else "unknown"
    audit.event(None, "restore.audit_gap", gap_start=gap_start, gap_end=clock.now().isoformat(),
                note="event-log entries between these times were lost with the restore")
    return result


# ------------------------------------------------------------------ rules


def _delete(entry, result):
    from django.apps import apps as django_apps

    from apps.farmers.models import Farmer, MembershipPeriod, Phone

    reason = entry.payload.get("reason", "")
    ids = entry.ids
    if reason == "contact_retention":
        Phone.objects.filter(id__in=ids).delete()
        for farmer in Farmer.objects.filter(id__in=ids, contact_deleted_at__isnull=True):
            farmer.name = ""
            farmer.location = ""
            farmer.contact_deleted_at = entry.at
            farmer.save(update_fields=["name", "location", "contact_deleted_at"])
    elif reason == "pending_rejoin_lapsed":
        MembershipPeriod.objects.filter(id__in=ids).delete()
    elif reason == "party_retention":
        from apps.parties.models import Party

        Phone.objects.filter(id__in=ids).delete()
        Party.objects.filter(id__in=ids, tombstoned_at__isnull=True).update(contact_name="", phone="", tombstoned_at=entry.at)
    elif "model" in entry.payload:
        django_apps.get_model(entry.payload["model"])._base_manager.filter(pk__in=ids).delete()


def _purge(entry, result):
    from django.apps import apps as django_apps

    from apps.farmers.models import Farmer

    if entry.payload.get("reason") == "unaccepted_registration":
        Farmer.objects.filter(id__in=entry.ids, status=Farmer.STATUS_PENDING).delete()
    elif "model" in entry.payload:
        django_apps.get_model(entry.payload["model"])._base_manager.filter(pk__in=entry.ids).delete()


def _deidentify(entry, result):
    from apps.farmers.models import Farmer
    from apps.privacy import deletion

    farmer_id, request_id = entry.ids[0], entry.ids[1]
    farmer = Farmer.objects.select_for_update().filter(id=farmer_id).first()
    if farmer is None:
        return
    deletion.deidentify(farmer, request_id, entry.payload.get("consent_check", {}))
    result.deidentified.append(farmer_id)


def _left_date_set(entry, result):
    from apps.farmers.models import MembershipPeriod

    period = MembershipPeriod.objects.select_for_update().filter(id=entry.ids[0]).first()
    if period is None:
        return
    left_at = dt.datetime.fromisoformat(entry.payload["left_at"])
    if period.left_at is None or period.left_at < left_at:
        # never move a clock earlier; keep a later left time if one exists
        period.left_at = left_at
        period.left_route = period.left_route or "replay"
    if period.status == MembershipPeriod.STATUS_PENDING:
        # The farmer left again after a rejoin whose acceptance the restore
        # lost: the period has ended, so it needs no acceptance and must not
        # lapse, or the earlier period's left time would apply again and move
        # the contact clock earlier (05 Replay rules).
        period.status = MembershipPeriod.STATUS_ACTIVE
        period.pending_since = None
        if str(period.id) in {str(p) for p in result.pending_rejoins}:
            result.pending_rejoins = [p for p in result.pending_rejoins if str(p) != str(period.id)]
    period.save(update_fields=["left_at", "left_route", "status", "pending_since"])


def _rejoined(entry, result):
    from apps.farmers.models import Farmer, MembershipPeriod, NoticeAcceptance

    farmer_id, period_id = entry.ids[0], entry.ids[1]
    farmer = Farmer.objects.filter(id=farmer_id).first()
    if farmer is None or MembershipPeriod.objects.filter(id=period_id).exists():
        return
    accepted = NoticeAcceptance.objects.filter(farmer=farmer, accepted_at__gte=entry.at - dt.timedelta(minutes=5)).exists()
    status = MembershipPeriod.STATUS_ACTIVE if accepted else MembershipPeriod.STATUS_PENDING
    MembershipPeriod.objects.create(
        id=period_id, farmer=farmer, joined_at=entry.at, status=status,
        pending_since=None if accepted else clock.now(), retain_until=three_years_from(entry.at),
    )
    if not accepted:
        result.pending_rejoins.append(period_id)


_HANDLERS = {
    "delete": _delete,
    "purge": _purge,
    "deidentify": _deidentify,
    "left_date_set": _left_date_set,
    "rejoined": _rejoined,
}
