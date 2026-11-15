"""The single boundary between the platform and an SMS aggregator (ADR-005).

The production adapter is written after SPIKE-002 picks the aggregator and
the sponsor contracts it; nothing here names a vendor. Staging uses
apps.sms.standin.StandInAdapter, which honours the packet's stand-in
contract through this same interface.
"""
import hmac
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string


@dataclass
class WebhookEvent:
    kind: str  # inbound, delivery, optout
    message_id: str = ""
    from_number: str = ""
    text: str = ""
    status: str = ""


class SendFailed(Exception):
    pass


class SmsAdapter:
    def send(self, to, body, idempotency_key):
        """Send one message. Returns the aggregator's message id or raises
        SendFailed."""
        raise NotImplementedError

    def verify_webhook(self, request, token):
        """Secret path token plus source allow-list (TB4)."""
        expected = settings.SMS_WEBHOOK_TOKEN or ""
        if not expected or not hmac.compare_digest(str(token), expected):
            return False
        return request.META.get("REMOTE_ADDR") in settings.SMS_WEBHOOK_ALLOWED_IPS

    def parse_webhook(self, request):
        raise NotImplementedError


_instance = None


def get_adapter():
    global _instance
    if _instance is None or _instance.__class__.__module__ + "." + _instance.__class__.__name__ != settings.SMS_ADAPTER:
        _instance = import_string(settings.SMS_ADAPTER)()
    return _instance
