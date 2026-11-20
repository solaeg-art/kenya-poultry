"""SMS stand-in for hosted staging: the staging stand-in, plus a copy of
each sent message in the test-phone inbox. It never contacts a real
network."""
from apps.sms.standin import StandInAdapter
from apps.testphones import inbox


class TestPhoneAdapter(StandInAdapter):
    def send(self, to, body, idempotency_key):
        message_id = super().send(to, body, idempotency_key)
        inbox.add(to, body, "in")
        return message_id
