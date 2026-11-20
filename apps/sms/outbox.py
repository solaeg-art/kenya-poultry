"""Transactional outbox (ADR-005, 04 Failure, retry, idempotency).

Every SMS is written to the outbox in the same transaction as the change
that causes it. The worker sends it with the outbox row id as idempotency
key, retries up to 3 times over 30 minutes, then marks it failed and alerts
komy. A crash between commit and send loses nothing.
"""
import datetime as dt

from django.conf import settings
from django.db import transaction

from apps.core import alerts, clock, policy
from apps.core.retention import three_years_from
from apps.sms import catalogue
from apps.sms.adapter import SendFailed, get_adapter
from apps.sms.models import OutboxMessage, SmsMessage

RETRY_DELAYS_MINUTES = [5, 10, 15]  # three retries, 30 minutes in all
FAILURE_RATE_LIMIT = 0.20
FAILURE_WINDOW = dt.timedelta(minutes=30)


CODE_PLACEHOLDER = "[code]"
TIP_TEMPLATES = ("learning.tip", "learning.info")  # checked before hand-over (SLICE-003)


def _queue(number, body, template_id, language, farmer=None, party=None, code=None):
    now = clock.now()
    with policy.system_scope("sms.outbox"):
        msg = OutboxMessage.objects.create(
            to_number=number,
            body=body,
            template_id=template_id,
            language=language,
            farmer=farmer,
            party=party,
            created_at=now,
            next_attempt_at=now,
            code_purpose=code[0] if code else "",
            code_owner_id=code[1] if code else None,
        )
        SmsMessage.objects.create(
            direction=SmsMessage.OUT,
            template_id=template_id,
            farmer=farmer,
            party=party,
            at=now,
            status="queued",
            outbox_id=msg.id,
            body=body,
            retain_until=three_years_from(now),
        )
    return msg


def queue_template(number, template_id, language, context, farmer=None, party=None, code=None):
    """Queue a catalogue template. `code=(purpose, owner_id)` asks the worker
    to create a one-time code at send time and put it in the body."""
    context = {"support": settings.KOMY_SUPPORT_NUMBER, **context}
    if code:
        context["code"] = CODE_PLACEHOLDER
    body = catalogue.render(template_id, language, context)
    return _queue(number, body, template_id, language, farmer=farmer, party=party, code=code)


def queue_to_farmer(farmer, template_id, context, code=None):
    from apps.farmers.models import Phone

    with policy.system_scope("sms.farmer_number"):
        phone = Phone.objects.filter(farmer=farmer).first()
    if phone is None:
        return None
    return queue_template(phone.number, template_id, farmer.language, context, farmer=farmer, code=code)


def queue_raw(number, body, template_id):
    return _queue(number, body, template_id, "en")


def send_due(limit=100):
    """Send queued messages whose next attempt is due. Called by the worker."""
    adapter = get_adapter()
    sent = failed = 0
    with policy.system_scope("sms.send"):
        due = list(
            OutboxMessage.objects.filter(status=OutboxMessage.QUEUED, next_attempt_at__lte=clock.now())
            .order_by("created_at", "seq")[:limit]
        )
        # an information SMS queued with a tip goes first (SLICE-003 TASK-004)
        due.sort(key=lambda m: (m.created_at, m.template_id == "learning.tip"))
        for msg in due:
            with transaction.atomic():
                row = OutboxMessage.objects.select_for_update(skip_locked=True).filter(id=msg.id, status=OutboxMessage.QUEUED).first()
                if row is None:
                    continue
                if row.template_id in TIP_TEMPLATES:
                    from apps.academy import run as tip_run

                    refusal = tip_run.hand_over_refusal(row)
                    if refusal == tip_run.DEFER:
                        row.next_attempt_at = clock.now() + dt.timedelta(minutes=1)
                        row.save(update_fields=["next_attempt_at"])
                        continue
                    if refusal:
                        row.status = OutboxMessage.WITHDRAWN
                        row.save(update_fields=["status"])
                        SmsMessage.objects.filter(outbox_id=row.id).update(status="withdrawn")
                        tip_run.on_withdrawn(row, refusal)
                        continue
                body = row.body
                if row.code_purpose:
                    from apps.core import codes

                    body = body.replace(CODE_PLACEHOLDER, codes.issue(row.code_purpose, row.code_owner_id))
                try:
                    aggregator_id = adapter.send(row.to_number, body, str(row.id))
                except SendFailed:
                    row.attempts += 1
                    if row.attempts > len(RETRY_DELAYS_MINUTES):
                        row.status = OutboxMessage.FAILED
                        row.failed_at = clock.now()
                        failed += 1
                        SmsMessage.objects.filter(outbox_id=row.id).update(status="failed")
                        alerts.send("sms_failed", f"Outbound SMS {row.id} failed after retries.")
                        if row.template_id in TIP_TEMPLATES:
                            from apps.academy import run as tip_run

                            row.save()
                            tip_run.on_retries_exhausted(row)
                            continue
                    else:
                        row.next_attempt_at = clock.now() + dt.timedelta(minutes=RETRY_DELAYS_MINUTES[row.attempts - 1])
                    row.save()
                    continue
                row.status = OutboxMessage.SENT
                row.aggregator_id = aggregator_id
                row.sent_at = clock.now()
                row.save()
                SmsMessage.objects.filter(outbox_id=row.id).update(status="sent", aggregator_id=aggregator_id)
                if row.template_id in TIP_TEMPLATES:
                    from apps.academy import run as tip_run

                    tip_run.on_handed(row)
                sent += 1
    return {"sent": sent, "failed": failed}


def record_delivery_report(aggregator_id, status):
    with policy.system_scope("sms.delivery_report"):
        row = OutboxMessage.objects.filter(aggregator_id=aggregator_id).first()
        if row is None:
            return False
        row.delivery_reported_at = clock.now()
        row.delivery_status = status
        if status == "failed":
            row.status = OutboxMessage.FAILED
            row.failed_at = row.failed_at or clock.now()
        row.save()
        if status == "failed" and row.template_id in TIP_TEMPLATES:
            from apps.academy import run as tip_run

            tip_run.on_delivery_failed(row)
        SmsMessage.objects.filter(outbox_id=row.id).update(status=status)
    return True


def failure_rate(now=None):
    """Share of outbound messages in the last 30 minutes that failed, by
    retry exhaustion or a failed delivery report (NFR-004, Q-044)."""
    now = now or clock.now()
    since = now - FAILURE_WINDOW
    with policy.system_scope("sms.health"):
        attempted = OutboxMessage.objects.filter(created_at__gte=since).exclude(template_id="ops.alert")
        attempted = attempted.exclude(status=OutboxMessage.WITHDRAWN, attempts=0)  # never tried (SLICE-003)
        total = attempted.exclude(status=OutboxMessage.QUEUED, attempts=0).count()
        failed = attempted.filter(status=OutboxMessage.FAILED).count()
        retrying = attempted.filter(status=OutboxMessage.QUEUED, attempts__gt=0).count()
    total = max(total, failed + retrying)
    return (failed + retrying) / total if total else 0.0, total


def check_health():
    """Open an SMS outage entry and alert komy when more than 20% of sends
    in 30 minutes fail; close it on recovery. Alert on no delivery report for
    an hour (04 Observability, TASK-008 AC3)."""
    rate, total = failure_rate()
    result = {"rate": rate, "total": total, "opened": False}
    if total and rate > FAILURE_RATE_LIMIT:
        entry, created = alerts.open_outage("sms_failure", f"outbound failure rate {rate:.0%} over 30 minutes")
        if created:
            alerts.send("sms_outage", f"Outbound SMS failure rate {rate:.0%} over 30 minutes; outage entry {entry.id} opened.")
            result["opened"] = True
    elif total and rate <= FAILURE_RATE_LIMIT:
        alerts.close_outage("sms_failure")
    hour_ago = clock.now() - dt.timedelta(hours=1)
    with policy.system_scope("sms.health"):
        stale = OutboxMessage.objects.filter(
            status=OutboxMessage.SENT, sent_at__lte=hour_ago, delivery_reported_at__isnull=True
        ).exclude(template_id="ops.alert").count()
    if stale:
        alerts.send("sms_no_delivery_report", f"{stale} sent SMS without a delivery report for over an hour.",
                    dedupe_key="no-dr", dedupe_hours=1)
    return result
