"""Alerts to komy by SMS and email (04 Observability).

Payloads carry no personal data (ADR-003, TASK-008 AC1): a kind and a short
message with counts or internal ids, nothing else.
"""
import datetime as dt

from django.conf import settings
from django.core.mail import send_mail

from apps.core import clock
from apps.core.models import Alert, OutageEntry


def send(kind, message, *, dedupe_key="", dedupe_hours=None):
    """Record an alert, email komy and queue an SMS to komy.

    With dedupe_key and dedupe_hours, an identical alert inside that window
    is not sent again.
    """
    if dedupe_key and dedupe_hours:
        since = clock.now() - dt.timedelta(hours=dedupe_hours)
        if Alert.objects.filter(kind=kind, dedupe_key=dedupe_key, at__gte=since).exists():
            return None
    alert = Alert.objects.create(kind=kind, message=message[:300], dedupe_key=dedupe_key, at=clock.now())
    send_mail(f"[platform alert] {kind}", message, settings.DEFAULT_FROM_EMAIL, [settings.KOMY_ALERT_EMAIL])
    from apps.sms import outbox

    msg = outbox.queue_raw(settings.KOMY_ALERT_PHONE, f"Alert {kind}: {message}"[:300], template_id="ops.alert")
    alert.emailed = True
    alert.sms_outbox_id = msg.id
    alert.save(update_fields=["emailed", "sms_outbox_id"])
    return alert


def open_outage(kind, reason):
    entry = OutageEntry.objects.filter(kind=kind, closed_at__isnull=True).first()
    if entry:
        return entry, False
    return OutageEntry.objects.create(kind=kind, reason=reason, opened_at=clock.now()), True


def close_outage(kind):
    return OutageEntry.objects.filter(kind=kind, closed_at__isnull=True).update(closed_at=clock.now())
