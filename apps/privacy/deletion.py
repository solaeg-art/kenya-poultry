"""The deletion procedure on a farmer's request (05 Retention, steps 1, 3,
4 and 5; step 2 has nothing to act on while financing is off), run by the
worker under the separate retention database role (ADR-004, ADR-007).

One transaction: the ledger entry is written and confirmed first, then the
daily totals contribution, then every farmer-linked concept handled as the
05 Retention table states, with one fresh random pseudonym (no mapping
kept). Kept de-identified records are new rows with new ids; old rows are
deleted, so the old ids in the ledger and backups point to nothing kept.
"""
import uuid

from django.db import connection, transaction

from apps.core import audit, clock, policy, workhours
from apps.core.models import DELETED_SUBJECT, AccessLog, EventLog, OneTimeCode
from apps.core.retention import three_years_from
from apps.farmers.models import (
    CallTask,
    Farmer,
    HelperChoice,
    IdentityCallRecord,
    MembershipPeriod,
    NoticeAcceptance,
    PendingNumberChange,
    PendingReply,
    Phone,
)
from apps.ledger import writeahead
from apps.ops.models import BreachRecord
from apps.orders.models import CollectionMark, DeliveryNoticeSent, DeliveryProblem, Deposit, OrderLine
from apps.privacy import pilot
from apps.privacy.models import (
    DataSubjectRequest,
    DeidentifiedLine,
    DeidentifiedRecord,
    DeletionCheck,
    SupportRequest,
)
from apps.sms.models import OutboxMessage, SmsMessage


def flock_band(size):
    if size <= 100:
        return "up to 100"
    if size <= 250:
        return "101 to 250"
    if size <= 500:
        return "251 to 500"
    return "over 500"


def _q(value):
    return clock.quarter_start(value)


def _qdt(value):
    """Quarter start as an aware datetime, for datetime columns."""
    return clock.start_of_day_eat(_q(value))


def run_scheduled(now=None):
    """Job: run every scheduled deletion whose confirmation SMS has left the
    outbox. Waits (and retries next run) while the ledger store is down."""
    from apps.privacy import rights

    done = 0
    with policy.system_scope("job.deletions"):
        pending = list(DataSubjectRequest.objects.filter(
            request_type=DataSubjectRequest.TYPE_DELETION, done_at__isnull=True, deidentified=False,
            result__startswith="scheduled:"))
    for request in pending:
        if not rights.deletion_ready(request):
            continue
        try:
            delete_farmer(request.id)
            done += 1
        except writeahead.LedgerUnavailable:
            break
    return done


def delete_farmer(request_id):
    """Run the procedure for a verified deletion request."""
    with policy.system_scope("deletion"), transaction.atomic():
        request = DataSubjectRequest.objects.select_for_update().get(id=request_id)
        farmer = Farmer.objects.select_for_update().get(id=request.farmer_id)
        # Step 1: pre-deletion consent check. Financing is off, so there are
        # no lender reads; the result is recorded without identity.
        check = {"lender_reads": 0, "passed": True}
        # Write-ahead: the ledger entry is confirmed before anything commits.
        writeahead.entry("deidentify", [farmer.id, request.id], {"consent_check": check})
        pseudonym = deidentify(farmer, request.id, check)
    audit.event(None, "job.deletion_done", count=1)
    return pseudonym


def deidentify(farmer, request_id, check):
    """Steps 1, 3, 4 and 5 for one farmer, inside the caller's transaction.
    Also used by ledger replay after a restore, with the consent-check
    result taken from the entry's payload, never recomputed (05 Replay)."""
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE nakuru_retention")
    request = DataSubjectRequest.objects.filter(id=request_id).first()
    DeletionCheck.objects.create(deletion_request_id=request_id, lender_reads=check.get("lender_reads", 0),
                                 passed=check.get("passed", True), retain_until=three_years_from())
    # Step 3: the farmer's contribution to the daily totals, in this same
    # transaction (Q-065).
    lines = list(OrderLine.objects.filter(farmer=farmer).select_related("order", "order__product"))
    pilot.add_to_totals(pilot.measures_for_lines(lines))

    # Step 4: every farmer-linked concept per the 05 Retention table.
    pseudonym = uuid.uuid4()
    record_ids = _deidentify_concepts(farmer, request_id, lines, pseudonym)

    # Event and access logs: shared marker, no actor id, quarter times.
    _deidentify_logs(farmer.id, record_ids)

    # The request itself becomes an accountability record without identity
    # (new row, new id).
    if request is not None:
        received = request.received_at
        DataSubjectRequest.objects.create(
            request_type=request.request_type, channel=request.channel, received_at=_qdt(received),
            done_at=_qdt(clock.now()), result="deleted", deidentified=True, quarter_received=_q(received),
            days_to_answer=(clock.now() - received).days, retain_until=three_years_from(_q(received)),
        )
    DataSubjectRequest.objects.filter(farmer=farmer).delete()
    farmer.delete()
    return pseudonym


def _deidentify_concepts(farmer, request_id, lines, pseudonym):
    """Returns the ids of the farmer's records, so log entries naming them
    can be marked too."""
    ids = {str(farmer.id)}

    def kept(kind, when, **fields):
        DeidentifiedRecord.objects.create(pseudonym=pseudonym, kind=kind, quarter=_q(when), fields=fields,
                                          retain_until=three_years_from(_q(when)))

    # Farmer contact, phone, lookup key, codes: deleted (with the farmer row).
    phones_ = list(Phone.objects.filter(farmer=farmer))
    ids.update(str(p.id) for p in phones_)
    # SLICE-003 TASK-006 (Q-094, 05 Opt-out mark): the tips preference and the
    # information-SMS marker go with the farmer row and are kept in no
    # de-identified record; opt-out marks, cleared or not, go with the phone;
    # tip and information send records go with the farmer. Their SMS messages
    # are kept de-identified below like every other SMS.
    from apps.academy.models import TipSend
    from apps.farmers.models import OptOut

    ids.update(str(m) for m in OptOut.objects.filter(phone__in=phones_).values_list("id", flat=True))
    ids.update(str(t) for t in TipSend.objects.filter(farmer=farmer).values_list("id", flat=True))
    TipSend.objects.filter(farmer=farmer).delete()
    OneTimeCode.objects.filter(owner_id=farmer.id).delete()
    OneTimeCode.objects.filter(owner_id=request_id).delete()

    # Flock size history: band only.
    kept(DeidentifiedRecord.KIND_FLOCK, farmer.created_at, segment=farmer.segment, band=flock_band(farmer.flock_size))

    # Notice acceptances: pseudonym, version, quarter.
    for acc in NoticeAcceptance.objects.filter(farmer=farmer).select_related("notice_version"):
        ids.add(str(acc.id))
        kept(DeidentifiedRecord.KIND_NOTICE, acc.accepted_at, notice_version=acc.notice_version.version)
        acc.delete()

    # Helper choices and membership periods: deleted.
    ids.update(str(x) for x in HelperChoice.objects.filter(farmer=farmer).values_list("id", flat=True))
    ids.update(str(x) for x in MembershipPeriod.objects.filter(farmer=farmer).values_list("id", flat=True))

    # Order lines: replaced by de-identified lines; deposits and problems
    # kept de-identified; collection marks and correction notes deleted.
    ahead_ids = {line.id for line in pilot.went_ahead_lines(lines)}
    for seq, line in enumerate(sorted(lines, key=lambda x: (x.joined_at, str(x.id))), 1):
        ids.add(str(line.id))
        DeidentifiedLine.objects.create(
            pseudonym=pseudonym, sequence=seq, input_class=line.order.product.product_class,
            went_ahead=line.id in ahead_ids, quarter=_q(line.joined_at),
            retain_until=three_years_from(_q(line.joined_at)),
        )
        for deposit in Deposit.objects.filter(line=line):
            ids.add(str(deposit.id))
            kept(DeidentifiedRecord.KIND_DEPOSIT, deposit.stated_at, refund_confirmed=bool(deposit.refund_confirmed_at))
        ids.update(str(c) for c in line.corrections.values_list("id", flat=True))
    # Chick lines (SLICE-002 TASK-004): the collection marks and their
    # history go with the line; order-level alerts, reports and checks hold
    # no farmer and stay; the line references named in komy's alerts, alert
    # SMS and weekly digests are replaced by the deleted marker.
    for line in lines:
        ids.update(str(m) for m in CollectionMark.objects.filter(line=line).values_list("id", flat=True))
    _scrub_line_refs([line.ref for line in lines if line.ref])
    for problem in DeliveryProblem.objects.filter(farmer=farmer):
        ids.add(str(problem.id))
        kept(DeidentifiedRecord.KIND_PROBLEM, problem.recorded_at, problem_type=problem.problem_type)
        problem.delete()  # the supplier tally is separate and unaffected
    OrderLine.objects.filter(farmer=farmer).delete()
    DeliveryNoticeSent.objects.filter(farmer_id=farmer.id).delete()

    # SMS messages: direction, template, status, quarter; new rows.
    for msg in SmsMessage.objects.filter(farmer=farmer):
        ids.add(str(msg.id))
        SmsMessage.objects.create(direction=msg.direction, template_id=msg.template_id, status=msg.status,
                                  at=_qdt(msg.at), deidentified=True, retain_until=three_years_from(_q(msg.at)))
        msg.delete()

    # Call tasks, identity-call records, support requests: kept without the
    # farmer link or free text, quarter dates, new rows.
    for task in CallTask.objects.filter(farmer=farmer):
        ids.add(str(task.id))
        CallTask.objects.create(reason=task.reason, outcome=task.outcome, created_at=_qdt(task.created_at),
                                due_at=_qdt(task.due_at), deidentified=True,
                                retain_until=three_years_from(_q(task.created_at)))
        task.delete()
    for call in IdentityCallRecord.objects.filter(farmer=farmer):
        ids.add(str(call.id))
        PendingNumberChange.objects.filter(identity_call=call).delete()
        IdentityCallRecord.objects.create(purpose=call.purpose, result=call.result, at=_qdt(call.at),
                                          deidentified=True, retain_until=three_years_from(_q(call.at)))
        call.delete()
    for support in SupportRequest.objects.filter(farmer=farmer):
        ids.add(str(support.id))
        hours = support.working_hours_to_answer
        if hours is None and support.answered_at:
            hours = workhours.working_seconds_between(support.received_at, support.answered_at) / 3600
        SupportRequest.objects.create(
            channel=support.channel, category=support.category, received_at=_qdt(support.received_at),
            deidentified=True, quarter_received=_q(support.received_at), working_hours_to_answer=hours,
            retain_until=three_years_from(_q(support.received_at)),
        )
        support.delete()

    # Breach records: the farmer leaves the "farmers told" list as a count.
    for breach in BreachRecord.objects.all():
        told = [str(x) for x in breach.farmers_told]
        if str(farmer.id) in told:
            told.remove(str(farmer.id))
            breach.farmers_told = told
            breach.farmers_told_deleted_count += 1
            breach.save(update_fields=["farmers_told", "farmers_told_deleted_count"])

    # Step 5: outbox rows and pending replies purged now.
    OutboxMessage.objects.filter(farmer=farmer).delete()
    PendingReply.objects.filter(farmer=farmer).delete()
    PendingNumberChange.objects.filter(farmer=farmer).delete()
    return ids


def _deidentify_logs(farmer_id, record_ids):
    """Q-069: subject and record ids replaced by the shared marker, actor id
    removed, time coarsened to the quarter. Runs under the retention role,
    the only path allowed to change log entries."""
    from django.db import connections

    for model, alias in ((EventLog, "default"), (AccessLog, "audit")):
        with transaction.atomic(using=alias):
            if alias != "default":
                with connections[alias].cursor() as cursor:
                    cursor.execute("SET LOCAL ROLE nakuru_retention")
            manager = model.objects.using(alias)
            entries = manager.filter(subject=str(farmer_id)) | manager.filter(record_id__in=list(record_ids))
            for entry in entries:
                entry.subject = DELETED_SUBJECT
                if entry.record_id in record_ids:
                    entry.record_id = DELETED_SUBJECT
                entry.actor_id = ""
                entry.at = _qdt(entry.at)
                if hasattr(entry, "detail"):
                    entry.detail = {}
                entry.save(using=alias)



def _scrub_line_refs(refs):
    """Replace the deleted farmer's line references in komy-facing alert
    text: alert records, the alert SMS to komy and weekly digests."""
    import json
    import re

    from apps.core.models import Alert, WeeklyDigest

    if not refs:
        return
    pattern = re.compile(r"\b(" + "|".join(re.escape(r) for r in refs) + r")\b")

    def clean(text):
        return pattern.sub(DELETED_SUBJECT, text)

    for alert in Alert.objects.filter(kind__startswith="chick_"):
        if pattern.search(alert.message):
            alert.message = clean(alert.message)
            alert.save(update_fields=["message"])
    for model in (OutboxMessage, SmsMessage):
        for msg in model.objects.filter(template_id="ops.alert", farmer__isnull=True):
            if pattern.search(msg.body):
                msg.body = clean(msg.body)
                msg.save(update_fields=["body"])
    for digest in WeeklyDigest.objects.all():
        text = json.dumps(digest.content)
        if pattern.search(text):
            digest.content = json.loads(clean(text))
            digest.save(update_fields=["content"])
