"""Data-subject requests: access, correction and deletion within 14 days
(TASK-007, NFR-009, 04 flow 11, Q-048, Q-054, Q-055).

On a phone only the farmer uses (the only kind in this slice, Q-071), a
code sent to the registered phone verifies any request, deletion included.
"""
import datetime as dt

from django.db import transaction

from apps.core import alerts, audit, clock, codes, policy
from apps.core.models import OneTimeCode
from apps.core.retention import three_years_from
from apps.farmers.models import Farmer
from apps.orders.models import CorrectionNote, OrderLine
from apps.privacy.models import DataSubjectRequest
from apps.sms import outbox
from apps.sms.models import OutboxMessage

ANSWER_DAYS = 14
DELETION_ALERT_DAY = 12
PROFILE_FIELDS = ("name", "location", "segment", "flock_size", "language")


class RequestRefused(Exception):
    pass


def _get(actor, request_id):
    return policy.komy_scoped(actor, DataSubjectRequest.objects.all(), "rights.view").get(id=request_id)


@transaction.atomic
def log_request(actor, *, farmer_id, request_type, channel, received_at=None):
    """Logged at receipt (by komy for SMS and calls, by a helper for the
    farmers who chose them), with a code sent to the registered phone."""
    if actor.is_komy:
        pass
    else:
        policy.require_act_for(actor, farmer_id, "rights.log")
        channel = "helper"
    received_at = received_at or clock.now()
    with policy.system_scope("rights.log"):
        farmer = Farmer.objects.get(id=farmer_id)
        request = DataSubjectRequest.objects.create(
            farmer=farmer, request_type=request_type, channel=channel, received_at=received_at,
            retain_until=three_years_from(received_at),
        )
        outbox.queue_to_farmer(farmer, "rights.code", {}, code=(OneTimeCode.PURPOSE_RIGHTS, request.id))
    audit.event(actor, "rights.logged", subject=farmer.id, record=request, type=request_type, channel=channel)
    return request


@transaction.atomic
def log_party_request(actor, *, party_id, request_type, channel, received_at=None):
    """A helper, supplier or agrovet contact person's own rights request,
    through the same log and 14-day clock as farmers (Q-067). komy checks
    identity through the party's signed-in account or a call."""
    policy.require_komy(actor, "rights.log_party")
    received_at = received_at or clock.now()
    with policy.system_scope("rights.log_party"):
        request = DataSubjectRequest.objects.create(
            party_id=party_id, request_type=request_type, channel=channel, received_at=received_at,
            retain_until=three_years_from(received_at),
        )
    audit.event(actor, "rights.party_logged", record=request, type=request_type)
    return request


@transaction.atomic
def verify(actor, request_id, code):
    """komy enters the code the farmer read back (by call, or through the
    helper). A wrong or expired code verifies nothing."""
    request = _get(actor, request_id)
    result = codes.check(OneTimeCode.PURPOSE_RIGHTS, request.id, code)
    if result != codes.CodeResult.OK:
        raise RequestRefused("The code is wrong or has expired; send a new code.")
    with policy.system_scope("rights.verify"):
        DataSubjectRequest.objects.filter(id=request.id).update(verified_at=clock.now())
    audit.event(actor, "rights.verified", subject=request.farmer_id, record=request)


def resend_code(actor, request_id):
    request = _get(actor, request_id)
    with policy.system_scope("rights.resend"):
        outbox.queue_to_farmer(request.farmer, "rights.code", {}, code=(OneTimeCode.PURPOSE_RIGHTS, request.id))


def _require_verified(request):
    if request.verified_at is None:
        raise RequestRefused("Verify the farmer's identity with the code first.")
    if request.done_at is not None:
        raise RequestRefused("This request is already closed.")


def _close(request, result):
    now = clock.now()
    with policy.system_scope("rights.close"):
        DataSubjectRequest.objects.filter(id=request.id).update(done_at=now, result=result)


@transaction.atomic
def answer_access(actor, request_id):
    """An SMS summary on a single-farmer phone (04 flow 11)."""
    request = _get(actor, request_id)
    _require_verified(request)
    with policy.system_scope("rights.access"):
        farmer = Farmer.objects.select_related("group").get(id=request.farmer_id)
        orders = OrderLine.objects.filter(farmer=farmer).count()
        from apps.sms.catalogue import TIPS_STATE

        outbox.queue_to_farmer(farmer, "rights.access_summary", {
            "name": farmer.name, "group": farmer.group.name if farmer.group else "-",
            "language": "Kiswahili" if farmer.language == "sw" else "English", "orders": orders,
            "tips": TIPS_STATE["sw" if farmer.language == "sw" else "en"][farmer.tips_on]})
    _close(request, "summary sent by SMS")
    audit.event(actor, "rights.access_answered", subject=farmer.id, record=request)


@transaction.atomic
def correct_profile(actor, request_id, changes):
    """Profile errors corrected in place, with an event-log entry naming the
    fields (never the values) and an SMS to the farmer (Q-054). A phone
    number change goes through the number-change route (code plus komy's
    identity call)."""
    request = _get(actor, request_id)
    _require_verified(request)
    unknown = set(changes) - set(PROFILE_FIELDS)
    if unknown:
        raise RequestRefused(f"Not a profile field: {', '.join(sorted(unknown))}")
    with policy.system_scope("rights.correct"):
        farmer = Farmer.objects.select_for_update().get(id=request.farmer_id)
        for field, value in changes.items():
            setattr(farmer, field, int(value) if field == "flock_size" else value)
        farmer.save(update_fields=list(changes))
        outbox.queue_to_farmer(farmer, "rights.corrected", {})
    _close(request, "corrected in place: " + ", ".join(sorted(changes)))
    audit.event(actor, "farmer.corrected", subject=farmer.id, record=farmer, fields=sorted(changes))


@transaction.atomic
def correct_transaction(actor, request_id, line_id, note, corrected_quantity=None):
    """A transaction record keeps its original and gets a dated note."""
    request = _get(actor, request_id)
    _require_verified(request)
    with policy.system_scope("rights.correct_transaction"):
        line = OrderLine.objects.get(id=line_id, farmer_id=request.farmer_id)
        correction = CorrectionNote.objects.create(line=line, note=note, corrected_quantity=corrected_quantity,
                                                   at=clock.now(), retain_until=three_years_from())
        outbox.queue_to_farmer(line.farmer, "rights.corrected", {})
    _close(request, "transaction correction note added")
    audit.event(actor, "line.correction_noted", subject=request.farmer_id, record=correction)
    return correction


@transaction.atomic
def schedule_deletion(actor, request_id):
    """Approve a verified deletion: the farmer is told by SMS, then the
    worker runs the deletion procedure under the retention role once that
    message has left the outbox (apps.privacy.deletion)."""
    request = _get(actor, request_id)
    _require_verified(request)
    if request.request_type != DataSubjectRequest.TYPE_DELETION:
        raise RequestRefused("Not a deletion request.")
    with policy.system_scope("rights.schedule_deletion"):
        msg = outbox.queue_to_farmer(request.farmer, "rights.deleted", {})
        DataSubjectRequest.objects.filter(id=request.id).update(result=f"scheduled:{msg.id if msg else ''}")
    audit.event(actor, "rights.deletion_scheduled", subject=request.farmer_id, record=request)


def deletion_ready(request):
    """A scheduled deletion runs once its confirmation SMS is no longer
    waiting in the outbox."""
    if not request.result.startswith("scheduled:"):
        return False
    msg_id = request.result.split(":", 1)[1]
    if not msg_id:
        return True
    with policy.system_scope("rights.deletion_ready"):
        return not OutboxMessage.objects.filter(id=msg_id, status=OutboxMessage.QUEUED).exists()


def check_deadlines(now=None):
    """Job: a verified deletion still open at day 12 alerts the data-owner."""
    now = now or clock.now()
    sent = 0
    with policy.system_scope("job.rights_deadlines"):
        for request in DataSubjectRequest.objects.filter(
            request_type=DataSubjectRequest.TYPE_DELETION, done_at__isnull=True, verified_at__isnull=False,
            day12_alerted_at__isnull=True, deidentified=False,
        ):
            if now >= request.received_at + dt.timedelta(days=DELETION_ALERT_DAY):
                alerts.send("deletion_overdue", f"Verified deletion request {request.id} not done at day 12.")
                DataSubjectRequest.objects.filter(id=request.id).update(day12_alerted_at=now)
                sent += 1
    return sent
