"""Event log and access log writers (ADR-004).

Entries carry actor ids only. Never pass a name, phone, message body or farm
value in `detail`.
"""
from apps.core import clock
from apps.core.models import AccessLog, EventLog
from apps.core.retention import three_years_from


def _actor_fields(actor):
    if actor is None:
        return "", "system"
    return str(actor.account_id or ""), actor.role


def event(actor, action, *, subject="", record=None, record_type="", record_id="", **detail):
    actor_id, role = _actor_fields(actor)
    if record is not None:
        record_type = record_type or record._meta.label_lower
        record_id = record_id or str(record.pk)
    at = clock.now()
    return EventLog.objects.create(
        at=at,
        actor_id=actor_id,
        role=role,
        action=action,
        subject=str(subject or ""),
        record_type=record_type,
        record_id=str(record_id or ""),
        detail=detail,
        retain_until=three_years_from(at),
    )


def access(actor, action, outcome, *, subject="", record_type="", record_id=""):
    actor_id, role = _actor_fields(actor)
    at = clock.now()
    return AccessLog.objects.create(
        at=at,
        actor_id=actor_id,
        role=role,
        action=action,
        outcome=outcome,
        subject=str(subject or ""),
        record_type=record_type,
        record_id=str(record_id or ""),
        retain_until=three_years_from(at),
    )
