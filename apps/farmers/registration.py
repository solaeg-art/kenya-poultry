"""Farmer registration through a helper (TASK-002, flow 1).

- Eligibility (FR-001, interim Q-077 (2)): refused only outside Kenya's 47
  counties or for broiler farmers above 500 birds per cycle; no farmer
  record is created for a refusal.
- Phone rules (Q-053 c, Q-071): a party's number is refused for another
  farmer, but a lead farmer may register their own number for themselves;
  a number already serving another farmer is refused with the shared-phone
  message, and nothing about the refused person is stored (Q-077 (3)).
- Completion only on code ACCEPT from the registered number within 15
  minutes (FR-027, Q-047); consent only from the farmer's own reply, never
  the helper (Q-040). The helper screen never shows the code.
- A left farmer re-entered by a helper rejoins: a fresh notice and code,
  and acceptance opens a new membership period (ledger action "rejoined").
"""
import re
from dataclasses import dataclass

from django.db import transaction

from apps.core import audit, clock, codes, policy
from apps.core.models import OneTimeCode
from apps.core.retention import three_years_from
from apps.farmers import phones
from apps.farmers.models import (
    SEGMENT_BROILER,
    SEGMENTS,
    Farmer,
    HelperChoice,
    IdentityCallRecord,
    MembershipPeriod,
    NoticeAcceptance,
    NoticeVersion,
    PendingNumberChange,
    Phone,
)
from apps.ledger import writeahead
from apps.sms import outbox

BROILER_LIMIT = 500
# The pilot is open to farmers in any of Kenya's 47 counties.
KENYA_COUNTIES = (
    "Baringo", "Bomet", "Bungoma", "Busia", "Elgeyo-Marakwet", "Embu", "Garissa", "Homa Bay", "Isiolo",
    "Kajiado", "Kakamega", "Kericho", "Kiambu", "Kilifi", "Kirinyaga", "Kisii", "Kisumu", "Kitui", "Kwale",
    "Laikipia", "Lamu", "Machakos", "Makueni", "Mandera", "Marsabit", "Meru", "Migori", "Mombasa",
    "Murang'a", "Nairobi", "Nakuru", "Nandi", "Narok", "Nyamira", "Nyandarua", "Nyeri", "Samburu", "Siaya",
    "Taita-Taveta", "Tana River", "Tharaka-Nithi", "Trans-Nzoia", "Turkana", "Uasin Gishu", "Vihiga",
    "Wajir", "West Pokot",
)


def _county_key(name):
    name = (name or "").strip().lower()
    for suffix in (" county", " city"):
        name = name.removesuffix(suffix)
    return re.sub(r"[^a-z]", "", name)


_COUNTIES_BY_KEY = {_county_key(c): c for c in KENYA_COUNTIES}


def kenyan_county(name):
    """The county's standard name, or None when it is not a Kenyan county."""
    return _COUNTIES_BY_KEY.get(_county_key(name))


class Ineligible(Exception):
    """The farmer is outside the pilot; the reason is shown to the helper."""


class PhoneRefused(Exception):
    pass


@dataclass
class Outcome:
    farmer_id: str
    rejoin: bool = False


def check_eligibility(county, segment, flock_size):
    if kenyan_county(county) is None:
        raise Ineligible("Outside the pilot: the pilot is for farmers in Kenya only. Choose the farmer's county.")
    if segment not in dict(SEGMENTS):
        raise Ineligible("Choose broiler, layer or kienyeji.")
    if flock_size is None or flock_size < 1:
        raise Ineligible("Enter the number of birds per cycle.")
    if segment == SEGMENT_BROILER and flock_size > BROILER_LIMIT:
        raise Ineligible(f"Outside the pilot: broiler farms in the pilot keep at most {BROILER_LIMIT} birds per cycle.")


def _current_notice():
    return NoticeVersion.objects.get(current=True)


def _send_notice_and_code(farmer, number, purpose=OneTimeCode.PURPOSE_REGISTRATION):
    notice = _current_notice()
    outbox.queue_template(number, "reg.notice", farmer.language, {"version": notice.version}, farmer=farmer)
    if notice.mentions_tips:  # the notice split into two messages, never shortened (SLICE-003 TASK-004)
        outbox.queue_template(number, "reg.notice_tips", farmer.language, {}, farmer=farmer)
    outbox.queue_template(number, "reg.code", farmer.language, {}, farmer=farmer, code=(purpose, farmer.id))


def register(actor, *, name, county, segment, flock_size, language, phone, location="", group=None,
             lead_farmer_party=None):
    """Called from the helper screen (or komy's back office)."""
    if not actor.is_komy:
        policy.require_active_party(actor, "farmer.register")
        if actor.role != policy.ROLE_HELPER:
            policy.refuse(actor, "farmer.register", reason="only a helper session registers farmers")
    check_eligibility(county, segment, flock_size)
    number = phones.normalise(phone)
    language = language if language in ("en", "sw") else "en"

    for party_phone in phones.party_numbers_matching(number):
        party = party_phone.party
        is_self = lead_farmer_party is not None and party.id == lead_farmer_party.id and party.is_lead_farmer
        if not is_self:
            raise PhoneRefused("This number belongs to a helper, agrovet or supplier and cannot be a farmer's number.")

    with policy.system_scope("registration.phone_check"):
        existing = Phone.objects.filter(lookup_key=phones.lookup_key(number), kind=Phone.KIND_FARMER).select_related("farmer").first()
        if existing is not None:
            farmer = existing.farmer
            current = farmer.periods.order_by("-joined_at").first()
            if farmer.is_registered and current is not None and current.left_at is not None:
                with transaction.atomic():
                    return _start_rejoin(actor, farmer, number)
            # Another farmer is on this phone: the shared-phone message
            # (Q-071) goes to the number and the helper sees it; nothing
            # about the refused person is kept (Q-077 (3)).
            outbox.queue_raw(number, _shared_phone_text(language), "reg.shared_phone")
            raise PhoneRefused(_shared_phone_text("en"))

    with policy.system_scope("registration.create"), transaction.atomic():
        now = clock.now()
        farmer = Farmer.objects.create(
            name=name.strip(),
            county=kenyan_county(county),
            location=location,
            segment=segment,
            flock_size=flock_size,
            language=language,
            group=group,
            lead_farmer_party=lead_farmer_party,
            created_at=now,
            registered_by_helper_id=actor.party_id if not actor.is_komy else None,
            retain_until=three_years_from(now),
        )
        Phone.objects.create(number=number, lookup_key=phones.lookup_key(number), kind=Phone.KIND_FARMER,
                             farmer=farmer, retain_until=three_years_from(now))
        if not actor.is_komy:
            HelperChoice.objects.create(farmer=farmer, helper_id=actor.party_id, chosen_at=now,
                                        retain_until=three_years_from(now))
        _send_notice_and_code(farmer, number)
    audit.event(actor, "farmer.registration_started", subject=farmer.id, record=farmer)
    return Outcome(str(farmer.id))


def _shared_phone_text(language):
    from apps.sms import catalogue

    return catalogue.render("reg.shared_phone", language, {})


def _start_rejoin(actor, farmer, number):
    if not actor.is_komy:
        HelperChoice.objects.get_or_create(
            farmer=farmer, helper_id=actor.party_id, ended_at=None,
            defaults={"chosen_at": clock.now(), "retain_until": three_years_from()},
        )
    _send_notice_and_code(farmer, number)
    audit.event(actor, "farmer.rejoin_started", subject=farmer.id, record=farmer)
    return Outcome(str(farmer.id), rejoin=True)


def accept_by_sms(farmer, phone, code, message_id):
    """code ACCEPT from the registered number (called by the inbound
    handler inside its transaction and policy scope)."""
    from apps.farmers import membership

    change = PendingNumberChange.objects.filter(farmer=farmer).first()
    pending_period = farmer.periods.filter(status=MembershipPeriod.STATUS_PENDING).first()
    current = farmer.periods.order_by("-joined_at").first()
    rejoining = farmer.is_registered and (pending_period is not None or (current is not None and current.left_at is not None))

    if not farmer.is_registered or rejoining:
        result = codes.check(OneTimeCode.PURPOSE_REGISTRATION, farmer.id, code)
        if result == codes.CodeResult.EXPIRED:
            outbox.queue_to_farmer(farmer, "reply.code_expired", {})
            _send_notice_and_code(farmer, phone.number)
            return "code_expired"
        if result != codes.CodeResult.OK:
            outbox.queue_to_farmer(farmer, "reply.clarify", {})
            return "code_wrong"
        if rejoining:
            return membership.complete_rejoin(farmer, message_id, pending_period)
        return _complete_registration(farmer, phone, message_id)
    if change is not None:
        return "number_change_from_old_number"
    outbox.queue_to_farmer(farmer, "reply.clarify", {})
    return "nothing_pending"


def record_acceptance(farmer, message_id, now):
    notice = _current_notice()
    return NoticeAcceptance.objects.create(
        farmer=farmer, notice_version=notice, language=farmer.language, accepted_at=now,
        inbound_message_id=message_id, retain_until=three_years_from(now),
    )


def _complete_registration(farmer, phone, message_id):
    now = clock.now()
    farmer.status = Farmer.STATUS_REGISTERED
    farmer.registered_at = now
    farmer.save(update_fields=["status", "registered_at"])
    phone.verified_at = now
    phone.save(update_fields=["verified_at"])
    record_acceptance(farmer, message_id, now)
    MembershipPeriod.objects.create(farmer=farmer, joined_at=now, retain_until=three_years_from(now))
    outbox.queue_to_farmer(farmer, "reg.confirmed", {})
    audit.event(None, "farmer.registered", subject=farmer.id, record=farmer, via="sms_accept")
    return "registered"


# ------------------------------------------------------------ number change


@transaction.atomic
def record_identity_call(actor, farmer_id, purpose, result, note=""):
    policy.require_komy(actor, "identity_call.record")
    with policy.system_scope("identity_call"):
        farmer = Farmer.objects.get(id=farmer_id)
        record = IdentityCallRecord.objects.create(
            farmer=farmer, purpose=purpose, result=result, note=note, at=clock.now(),
            retain_until=three_years_from(),
        )
    audit.event(actor, "identity_call.recorded", subject=farmer.id, record=record, purpose=purpose, result=result)
    return record


@transaction.atomic
def request_number_change(actor, farmer_id, new_number):
    """Needs a recorded komy identity call confirming the farmer (Q-047)
    before the new number gets its code."""
    import datetime as dt

    if not actor.is_komy:
        policy.require_act_for(actor, farmer_id, "farmer.number_change")
    number = phones.normalise(new_number)
    with policy.system_scope("number_change"):
        farmer = Farmer.objects.get(id=farmer_id)
        call = (
            IdentityCallRecord.objects.filter(
                farmer=farmer, purpose=IdentityCallRecord.PURPOSE_NUMBER_CHANGE, result="confirmed",
                at__gte=clock.now() - dt.timedelta(days=1),
            ).order_by("-at").first()
        )
        if call is None:
            raise PhoneRefused("A number change needs komy's recorded identity call first.")
        if phones.find(number) is not None:
            raise PhoneRefused("That number is already registered.")
        PendingNumberChange.objects.filter(farmer=farmer).delete()
        PendingNumberChange.objects.create(farmer=farmer, new_number=number, lookup_key=phones.lookup_key(number),
                                           identity_call=call)
        outbox.queue_template(number, "reg.number_change_code", farmer.language, {}, farmer=farmer,
                              code=(OneTimeCode.PURPOSE_NUMBER_CHANGE, farmer.id))
    audit.event(actor, "farmer.number_change_requested", subject=farmer.id, record=farmer)


def accept_number_change(from_number, text, message_id):
    """code ACCEPT from a number awaiting a change (no Phone row exists for
    it yet). Returns an outcome, or None when no change is pending."""
    from apps.sms import grammar

    number = phones.normalise(from_number)
    with policy.system_scope("number_change.accept"):
        change = PendingNumberChange.objects.filter(lookup_key=phones.lookup_key(number)).select_related("farmer").first()
        if change is None:
            return None
        parsed = grammar.parse(text)
        if parsed.action != grammar.ACCEPT:
            return "number_change_clarify"
        result = codes.check(OneTimeCode.PURPOSE_NUMBER_CHANGE, change.farmer_id, parsed.args["code"])
        if result != codes.CodeResult.OK:
            return "number_change_code_" + result
        phone = Phone.objects.get(farmer=change.farmer)
        phone.number = number
        phone.lookup_key = phones.lookup_key(number)
        phone.verified_at = clock.now()
        phone.save()
        change.delete()
        outbox.queue_to_farmer(change.farmer, "reg.confirmed", {})
    audit.event(None, "farmer.number_changed", subject=change.farmer_id, record_type="farmers.farmer",
                record_id=change.farmer_id, via=message_id and "sms")
    return "number_changed"


# ------------------------------------------------------------- 14-day purge


def purge_unaccepted(now=None):
    """Delete registrations not accepted within 14 days (FR-027), each with
    a deletion-ledger entry written first; counts-only logging."""
    import datetime as dt

    now = now or clock.now()
    cutoff = now - dt.timedelta(days=14)
    purged = 0
    with policy.system_scope("job.purge_unaccepted"):
        due = list(Farmer.objects.filter(status=Farmer.STATUS_PENDING, created_at__lte=cutoff).values_list("id", flat=True))
        for farmer_id in due:
            with transaction.atomic():
                farmer = Farmer.objects.select_for_update().filter(id=farmer_id, status=Farmer.STATUS_PENDING).first()
                if farmer is None:
                    continue
                ids = [farmer.id] + list(Phone.objects.filter(farmer=farmer).values_list("id", flat=True))
                writeahead.entry("purge", ids, {"reason": "unaccepted_registration"})
                OneTimeCode.objects.filter(owner_id=farmer.id).delete()
                from apps.sms.models import OutboxMessage, SmsMessage

                OutboxMessage.objects.filter(farmer=farmer).delete()
                SmsMessage.objects.filter(farmer=farmer).delete()
                farmer.delete()
                purged += 1
    if purged:
        audit.event(None, "job.purge_unaccepted", count=purged)
    return purged


@transaction.atomic
def publish_notice_version(actor, *, version, mentions_tips):
    """komy publishes a new notice version as current (FR-027). It keeps the
    lawful basis, recipients and request route of the current version.
    Farmers who accepted an earlier version are never asked again (Q-095)."""
    policy.require_komy(actor, "notice.publish")
    current = NoticeVersion.objects.get(current=True)
    NoticeVersion.objects.filter(current=True).update(current=False)
    notice = NoticeVersion.objects.create(version=version, lawful_basis=current.lawful_basis,
                                          recipients=list(current.recipients), request_route=current.request_route,
                                          mentions_tips=mentions_tips, current=True)
    audit.event(actor, "notice.published", record=notice, mentions_tips=mentions_tips)
    return notice
