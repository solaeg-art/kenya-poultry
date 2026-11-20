"""Inbound SMS handling (TB3, ADR-005).

A reply counts only if it comes from a farmer's registered number and
follows the grammar. Each inbound message is recorded once, by the
aggregator's message id, in the same transaction as the action it causes.
Text carrying a code is never stored; only the parsed action is kept.
Unparseable text is kept 7 days with digits masked. A reply from an unknown
number is logged and ignored, and nothing is returned to it.
"""
import datetime as dt
import logging

from django.db import IntegrityError, transaction

from apps.core import clock, policy
from apps.core.retention import three_years_from
from apps.farmers import phones
from apps.sms import grammar, outbox
from apps.sms.models import SmsMessage

log = logging.getLogger(__name__)


def _record(message_id, farmer, parsed, text):
    now = clock.now()
    row = SmsMessage(
        direction=SmsMessage.IN,
        aggregator_id=message_id,
        farmer=farmer,
        at=now,
        status="received",
        parsed_action=parsed.action,
        retain_until=three_years_from(now),
    )
    if parsed.action == grammar.CLARIFY:
        row.masked_text = grammar.mask_digits(text)
        row.masked_text_expires_at = now + dt.timedelta(days=7)
    row.save()
    return row


def handle(message_id, from_number, text):
    """Process one inbound message. Returns a short outcome string for logs
    and tests; never includes the text or number."""
    with policy.system_scope("sms.inbound"):
        if message_id and SmsMessage.objects.filter(direction=SmsMessage.IN, aggregator_id=message_id).exists():
            return "duplicate"
        try:
            number = phones.normalise(from_number)
        except phones.InvalidNumber:
            return "invalid_number"
        phone = phones.find(number)
        parsed = grammar.parse(text)
        try:
            with transaction.atomic():
                if phone is None:
                    from apps.farmers import registration

                    changed = registration.accept_number_change(number, text, message_id)
                    if changed is not None:
                        _record(message_id, None, grammar.Parsed("number_change"), "")
                        return changed
                if phone is None or phone.kind != phone.KIND_FARMER or phone.farmer is None:
                    _record(message_id, None, grammar.Parsed("unknown_number"), "")
                    log.info("inbound %s from unknown number ignored", message_id)
                    return "unknown_number"
                farmer = phone.farmer
                _record(message_id, farmer, parsed, text)
                type(farmer).objects.filter(id=farmer.id).update(last_reply_at=clock.now())
                outcome = _dispatch(farmer, phone, parsed, message_id)
                log.info("inbound %s handled: %s", message_id, outcome)
                return outcome
        except IntegrityError:
            return "duplicate"


def _dispatch(farmer, phone, parsed, message_id):
    from apps.farmers import membership, registration
    from apps.orders import ordering

    if parsed.action == grammar.ACCEPT:
        return registration.accept_by_sms(farmer, phone, parsed.args["code"], message_id)
    if parsed.action == grammar.CANCEL:
        return ordering.leave_by_sms(farmer, parsed.args["ref"])
    if parsed.action == grammar.QUIT:
        return membership.quit_requested(farmer)
    if parsed.action == grammar.QUIT_YES:
        return membership.quit_confirmed(farmer, parsed.args["ref"])
    if parsed.action == grammar.HELP:
        outbox.queue_to_farmer(farmer, "reply.help", {})
        return "help_sent"
    if parsed.action == grammar.STOP:
        return membership.opt_out(phone, source="stop_reply")
    if parsed.action in (grammar.TIPS_OFF, grammar.TIPS_ON):
        return membership.set_tips_preference(farmer, parsed.action == grammar.TIPS_ON)
    outbox.queue_to_farmer(farmer, "reply.clarify", {})
    return "clarified"


def handle_opt_out(from_number):
    from apps.farmers import membership

    with policy.system_scope("sms.optout"):
        try:
            number = phones.normalise(from_number)
        except phones.InvalidNumber:
            return "invalid_number"
        phone = phones.find(number)
        if phone is None or phone.kind != phone.KIND_FARMER:
            return "unknown_number"
        with transaction.atomic():
            return membership.opt_out(phone, source="aggregator")
