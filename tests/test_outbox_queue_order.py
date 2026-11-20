"""The outbox sends messages queued at the same instant in the order they
were queued (fix for an intermittent ordering seen in the SLICE-003 build).
Made-up numbers only."""
import pytest

from apps.sms import outbox
from apps.sms import standin as sms

pytestmark = pytest.mark.django_db(databases=["default", "audit"])


def test_messages_queued_at_the_same_instant_are_sent_in_queue_order():
    number = "+254799088001"
    bodies = [f"Synthetic message {i}" for i in range(12)]
    for body in bodies:  # the test clock is frozen: every row has the same created_at
        outbox.queue_raw(number, body, "ops.alert")
    outbox.send_due()
    assert [m.body for m in sms.messages_to(number)] == bodies
    assert sms.last_to(number).body == bodies[-1]
