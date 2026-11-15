"""Staging SMS stand-in (packet, "Spikes and staging stand-ins").

Minimum contract it honours, behind the same adapter boundary the real
aggregator will use:
(1) accepts outbound messages and returns a unique message id;
(2) produces delivery reports, including failures on demand;
(3) delivers inbound replies to the platform webhook with the same
    verification the design requires (secret path token and an
    allow-listed source address);
(4) can redeliver a message with the same id;
(5) can report an opt-out;
(6) counts the segments of each body for English and Swahili.

It never contacts a real network. Sent messages are kept in memory for
inspection by tests and staging drills.
"""
import json
import uuid
from dataclasses import dataclass, field

from django.conf import settings

from apps.sms import segments
from apps.sms.adapter import SendFailed, SmsAdapter, WebhookEvent


@dataclass
class SentMessage:
    message_id: str
    to: str
    body: str
    idempotency_key: str
    segments: int
    reported: str = ""


@dataclass
class _State:
    sent: list = field(default_factory=list)
    by_key: dict = field(default_factory=dict)
    fail_next: int = 0
    fail_all: bool = False


STATE = _State()


def reset():
    STATE.sent.clear()
    STATE.by_key.clear()
    STATE.fail_next = 0
    STATE.fail_all = False


class StandInAdapter(SmsAdapter):
    # (1) and (6)
    def send(self, to, body, idempotency_key):
        if STATE.fail_all or STATE.fail_next > 0:
            if STATE.fail_next > 0:
                STATE.fail_next -= 1
            raise SendFailed("stand-in failure on demand")
        if idempotency_key in STATE.by_key:  # duplicate suppression
            return STATE.by_key[idempotency_key].message_id
        msg = SentMessage(f"SI-{uuid.uuid4().hex[:16]}", to, body, idempotency_key, segments.count(body))
        STATE.sent.append(msg)
        STATE.by_key[idempotency_key] = msg
        return msg.message_id

    def parse_webhook(self, request):
        data = json.loads(request.body or b"{}")
        return [
            WebhookEvent(
                kind=data.get("type", ""),
                message_id=str(data.get("message_id", "")),
                from_number=data.get("from", ""),
                text=data.get("text", ""),
                status=data.get("status", ""),
            )
        ]


def fail_next(n=1):
    STATE.fail_next = n


def messages_to(number):
    return [m for m in STATE.sent if m.to == number]


def last_to(number):
    msgs = messages_to(number)
    return msgs[-1] if msgs else None


def _post(client, payload, remote_addr="127.0.0.1", token=None):
    """Deliver a webhook call to the platform. `client` is a Django test
    client in tests; in staging drills it is the same test client against
    the staging settings, so no network is involved."""
    token = token if token is not None else settings.SMS_WEBHOOK_TOKEN
    return client.post(
        f"/sms/webhook/{token}/",
        data=json.dumps(payload),
        content_type="application/json",
        REMOTE_ADDR=remote_addr,
    )


# (3) and (4)
def inbound(client, from_number, text, message_id=None, **kwargs):
    message_id = message_id or f"SI-IN-{uuid.uuid4().hex[:16]}"
    response = _post(client, {"type": "inbound", "message_id": message_id, "from": from_number, "text": text}, **kwargs)
    return message_id, response


# (2)
def delivery_report(client, message_id, status="delivered"):
    for msg in STATE.sent:
        if msg.message_id == message_id:
            msg.reported = status
    return _post(client, {"type": "delivery", "message_id": message_id, "status": status})


# (5)
def opt_out(client, from_number):
    return _post(client, {"type": "optout", "from": from_number})
