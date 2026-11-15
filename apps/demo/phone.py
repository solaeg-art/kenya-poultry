"""Demo phone network: the staging SMS stand-in, plus a copy of every sent
message in a local file so the demo phone page (a different process from
the one that sent it) can show it. Synthetic numbers only; nothing leaves
the PC."""
import json

from django.conf import settings

from apps.core import clock
from apps.sms.standin import StandInAdapter


def inbox_path():
    return settings.DEMO_DIR / "sms.jsonl"


def labels_path():
    return settings.DEMO_DIR / "phones.json"


def _now():
    return clock.now().astimezone(clock.EAT).strftime("%Y-%m-%d %H:%M EAT")


def _append(record):
    path = inbox_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


class DemoPhoneAdapter(StandInAdapter):
    def send(self, to, body, idempotency_key):
        message_id = super().send(to, body, idempotency_key)
        _append({"id": message_id, "to": to, "body": body, "at": _now(), "direction": "in"})
        return message_id


def record_reply(number, text):
    """Keep the demo phone's own reply, so the page shows the conversation."""
    _append({"id": "", "to": number, "body": text, "at": _now(), "direction": "out"})


def timeline():
    """Messages to and replies from each demo phone, oldest first."""
    path = inbox_path()
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def labels():
    path = labels_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_labels(mapping):
    path = labels_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(mapping, indent=1), encoding="utf-8")
