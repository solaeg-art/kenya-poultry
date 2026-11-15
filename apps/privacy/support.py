"""Support requests from farmers and helpers (NFR-005, VER-029, Q-079 c).

Answered within 24 working hours; one unanswered at 20 working hours
alerts komy. A working hour is a clock hour, East Africa Time, on Monday to
Friday excluding komy's holiday list (apps.core.workhours).
"""
from django.db import transaction

from apps.core import alerts, audit, clock, policy, workhours
from apps.core.retention import three_years_from
from apps.privacy.models import SupportRequest

ALERT_AT_HOURS = 20
LIMIT_HOURS = 24


@transaction.atomic
def log_request(actor, *, channel, category, summary="", farmer_id=None, received_at=None):
    if actor.is_komy:
        helper_id = None
    else:
        policy.require_active_party(actor, "support.create")
        if farmer_id:
            policy.require_act_for(actor, farmer_id, "support.create")
        helper_id = actor.party_id
    received_at = received_at or clock.now()
    with policy.system_scope("support.create"):
        request = SupportRequest.objects.create(
            farmer_id=farmer_id, helper_id=helper_id, channel=channel, category=category, summary=summary,
            received_at=received_at, retain_until=three_years_from(received_at),
        )
    audit.event(actor, "support.logged", subject=farmer_id or "", record=request)
    return request


@transaction.atomic
def answer(actor, request_id):
    policy.require_komy(actor, "support.answer")
    request = policy.komy_scoped(actor, SupportRequest.objects.all(), "support.answer").select_for_update().get(id=request_id)
    now = clock.now()
    with policy.system_scope("support.answer"):
        SupportRequest.objects.filter(id=request.id).update(
            answered_at=now, working_hours_to_answer=workhours.working_seconds_between(request.received_at, now) / 3600)
    audit.event(actor, "support.answered", record=request)


def alert_due(at):
    """The moment a request received at `at` reaches 20 working hours."""
    return workhours.add_working_hours(at, ALERT_AT_HOURS)


def check_alerts(now=None):
    """Job (every few minutes): alert komy about each request unanswered at
    20 working hours. The holiday list is re-read on every run, so a holiday
    added while a clock runs moves the alert."""
    now = now or clock.now()
    sent = 0
    with policy.system_scope("job.support_alerts"):
        for request in SupportRequest.objects.filter(answered_at__isnull=True, alerted_at__isnull=True, deidentified=False):
            if workhours.working_seconds_between(request.received_at, now) >= ALERT_AT_HOURS * 3600:
                alerts.send("support_unanswered", f"Support request {request.id} unanswered at 20 working hours.")
                SupportRequest.objects.filter(id=request.id).update(alerted_at=now)
                sent += 1
    return sent
