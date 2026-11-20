"""Leaving, rejoining, inactivity, opt-outs and contact deletion
(TASK-006, Q-036, 04 SMS reply grammar rules).

A farmer has left only when they confirm by SMS (QUIT, then QUIT YES ref),
when komy records their request, or when komy marks them left after 12
months with no order and no reply to a check SMS. CANCEL never sets a left
time. Left times and rejoins are ledger actions written before commit, so a
restore cannot bring back a cleared left date. While the ledger store is
down, QUIT YES and rejoin replies are refused with a reply-again SMS.
"""
import datetime as dt
import secrets
import string

from django.db import transaction

from apps.core import audit, clock, policy, workhours
from apps.core.retention import three_years_from
from apps.farmers.models import CallTask, Farmer, MembershipPeriod, OptOut, PendingReply, Phone
from apps.ledger import writeahead
from apps.sms import outbox

REF_ALPHABET = string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789"
QUIT_REF_LIFETIME = dt.timedelta(days=7)
CONTACT_RETENTION_MONTHS = 6
INACTIVITY_MONTHS = 12
PENDING_REJOIN_DAYS = 14


def new_ref(length=4):
    return "".join(secrets.choice(REF_ALPHABET) for _ in range(length))


def current_period(farmer):
    return farmer.periods.exclude(status=MembershipPeriod.STATUS_PENDING).order_by("-joined_at").first()


def has_left(farmer):
    period = current_period(farmer)
    return period is not None and period.left_at is not None


# ------------------------------------------------------------------- QUIT


def quit_requested(farmer):
    """QUIT alone records nothing but a reference for the confirmation."""
    if not farmer.is_registered or has_left(farmer):
        outbox.queue_to_farmer(farmer, "reply.expired", {})
        return "not_a_member"
    ref = new_ref()
    PendingReply.objects.create(farmer=farmer, kind=PendingReply.KIND_QUIT, ref=ref,
                                created_at=clock.now(), expires_at=clock.now() + QUIT_REF_LIFETIME)
    outbox.queue_to_farmer(farmer, "quit.confirm_request", {"ref": ref})
    return "quit_confirmation_sent"


def quit_confirmed(farmer, ref):
    pending = PendingReply.objects.filter(farmer=farmer, kind=PendingReply.KIND_QUIT, ref=ref.upper(),
                                          consumed_at__isnull=True).first()
    if pending is None:
        outbox.queue_to_farmer(farmer, "reply.clarify", {})
        return "quit_ref_unknown"
    if pending.expires_at <= clock.now():
        outbox.queue_to_farmer(farmer, "reply.expired", {})
        return "quit_ref_expired"
    try:
        with transaction.atomic():
            _set_left(farmer, route="sms")
            pending.consumed_at = clock.now()
            pending.save(update_fields=["consumed_at"])
    except writeahead.LedgerUnavailable:
        outbox.queue_to_farmer(farmer, "reply.try_again", {})
        return "ledger_down_reply_again"
    outbox.queue_to_farmer(farmer, "quit.confirmed", {})
    return "left"


def _set_left(farmer, route):
    period = current_period(farmer)
    if period is None or period.left_at is not None:
        return None
    left_at = clock.now()
    writeahead.entry("left_date_set", [period.id], {"left_at": left_at.isoformat()})
    period.left_at = left_at
    period.left_route = route
    period.save(update_fields=["left_at", "left_route"])
    audit.event(None, "farmer.left", subject=farmer.id, record=period, route=route)
    return period


@transaction.atomic
def komy_record_leave(actor, farmer_id):
    """komy records a leave on the farmer's own request (in person, or by
    phone on a phone only they use)."""
    policy.require_komy(actor, "farmer.leave")
    with policy.system_scope("membership.komy_leave"):
        farmer = Farmer.objects.select_for_update().get(id=farmer_id)
        period = _set_left(farmer, route="komy_request")
    if period is None:
        raise ValueError("the farmer is not a current member")
    outbox.queue_to_farmer(farmer, "quit.confirmed", {})
    return period


# ------------------------------------------------------------ inactivity


def _last_order_at(farmer):
    line = farmer.order_lines.order_by("-joined_at").first()
    return line.joined_at if line else None


def send_inactivity_checks(now=None):
    """Send the check SMS to members with no order and no reply for 12
    months (job). komy then marks those who stay silent."""
    from apps.core.clock import add_months

    now = now or clock.now()
    cutoff = add_months(now, -INACTIVITY_MONTHS)
    sent = 0
    with policy.system_scope("job.inactivity_check"):
        for farmer in Farmer.objects.filter(status=Farmer.STATUS_REGISTERED, inactivity_check_sent_at__isnull=True,
                                            registered_at__lte=cutoff):
            if has_left(farmer):
                continue
            last_order = _last_order_at(farmer)
            if last_order and last_order > cutoff:
                continue
            if farmer.last_reply_at and farmer.last_reply_at > cutoff:
                continue
            farmer.inactivity_check_sent_at = now
            farmer.save(update_fields=["inactivity_check_sent_at"])
            outbox.queue_to_farmer(farmer, "inactivity.check", {})
            sent += 1
    return sent


def inactive_candidates():
    """Members komy may mark left: check sent, no reply since, no order in
    12 months (Q-036)."""
    from apps.core.clock import add_months

    cutoff = add_months(clock.now(), -INACTIVITY_MONTHS)
    out = []
    with policy.system_scope("membership.inactive_list"):
        for farmer in Farmer.objects.filter(inactivity_check_sent_at__isnull=False, status=Farmer.STATUS_REGISTERED):
            if has_left(farmer):
                continue
            if farmer.last_reply_at and farmer.last_reply_at >= farmer.inactivity_check_sent_at:
                continue
            last_order = _last_order_at(farmer)
            if last_order and last_order > cutoff:
                continue
            out.append(farmer.id)
    return out


@transaction.atomic
def komy_mark_inactive(actor, farmer_id):
    policy.require_komy(actor, "farmer.mark_inactive")
    if farmer_id not in inactive_candidates():
        raise ValueError("only a member with no order in 12 months and no reply to the check SMS can be marked left")
    with policy.system_scope("membership.mark_inactive"):
        farmer = Farmer.objects.select_for_update().get(id=farmer_id)
        return _set_left(farmer, route="inactivity")


# ---------------------------------------------------------------- rejoin


def complete_rejoin(farmer, message_id, pending_period=None):
    """Acceptance of the re-sent notice opens a new membership period,
    which ends the old period's 6-month clock (F-018)."""
    from apps.farmers.registration import record_acceptance

    now = clock.now()
    try:
        with transaction.atomic():
            if pending_period is not None:
                pending_period.status = MembershipPeriod.STATUS_ACTIVE
                pending_period.pending_since = None
                pending_period.save(update_fields=["status", "pending_since"])
                record_acceptance(farmer, message_id, now)
                period = pending_period
            else:
                period = MembershipPeriod(farmer=farmer, joined_at=now, retain_until=three_years_from(now))
                writeahead.entry("rejoined", [farmer.id, period.id], {})
                period.save()
                record_acceptance(farmer, message_id, now)
            farmer.inactivity_check_sent_at = None
            farmer.save(update_fields=["inactivity_check_sent_at"])
    except writeahead.LedgerUnavailable:
        outbox.queue_to_farmer(farmer, "reply.try_again", {})
        return "ledger_down_reply_again"
    outbox.queue_to_farmer(farmer, "reg.confirmed", {})
    audit.event(None, "farmer.rejoined", subject=farmer.id, record=period)
    return "rejoined"


def lapse_pending_rejoins(now=None):
    """A period pending acceptance lapses after 14 days: it is deleted and
    the earlier period's left time applies again (F-028)."""
    now = now or clock.now()
    cutoff = now - dt.timedelta(days=PENDING_REJOIN_DAYS)
    lapsed = 0
    with policy.system_scope("job.lapse_pending_rejoins"):
        for period in MembershipPeriod.objects.filter(status=MembershipPeriod.STATUS_PENDING, pending_since__lte=cutoff):
            with transaction.atomic():
                writeahead.entry("delete", [period.id], {"reason": "pending_rejoin_lapsed"})
                period.delete()
                lapsed += 1
    return lapsed


# ---------------------------------------------------------------- opt-out


def opt_out(phone, source):
    """STOP or an aggregator opt-out marks the number opted out and creates
    a komy call task due within one working day; nothing is withdrawn."""
    now = clock.now()
    OptOut.objects.create(phone=phone, source=source, at=now)
    Phone.objects.filter(id=phone.id).update(opted_out_at=now)
    task = CallTask.objects.create(
        farmer=phone.farmer, reason=CallTask.REASON_OPT_OUT, created_at=now,
        due_at=workhours.one_working_day_after(now), retain_until=three_years_from(now),
    )
    audit.event(None, "phone.opted_out", subject=phone.farmer_id or "", record=task, source=source)
    return "opted_out"


def set_tips_preference(farmer, on):
    """TIPS OFF or TIPS ON from the farmer's registered number (SLICE-003
    TASK-002): the tips preference only, recorded whether the tips pillar is
    on or off, confirmed by one SMS. Never clears an opt-out mark (Q-094)."""
    Farmer.objects.filter(id=farmer.id).update(tips_on=on)
    farmer.tips_on = on
    outbox.queue_to_farmer(farmer, "reply.tips_on" if on else "reply.tips_off", {})
    audit.event(None, "farmer.tips_preference", subject=farmer.id, on=on)
    return "tips_on" if on else "tips_off"


ROUTE_KOMY_CALL = "komy_call"
ROUTE_IN_PERSON = "in_person"
CLEAR_ROUTES = [(ROUTE_KOMY_CALL, "The farmer asked on komy's opt-out call"),
                (ROUTE_IN_PERSON, "The farmer asked in person")]


class ClearRefused(Exception):
    """A rule refused clearing an opt-out mark; the message is shown to komy."""


@transaction.atomic
def clear_opt_out(actor, farmer_id, route, call_task_id=None):
    """komy clears a farmer's opt-out mark (SLICE-003 TASK-005, Q-094): the
    cleared time is set on every uncleared mark of the farmer's number, with
    the route, and the clearing is event-logged. Nothing else changes: not
    the tips preference, membership, any sharing pause or any other record.
    No SMS reply ever clears a mark."""
    policy.require_komy(actor, "optout.clear")
    if route not in dict(CLEAR_ROUTES):
        raise ClearRefused("Choose how the farmer asked: on komy's opt-out call or in person.")
    with policy.system_scope("optout.clear"):
        return _clear_marks(actor, farmer_id, route, call_task_id)


def _clear_marks(actor, farmer_id, route, call_task_id):
    phone = Phone.objects.filter(farmer_id=farmer_id).first()
    marks = list(OptOut.objects.filter(phone=phone, cleared_at__isnull=True)) if phone else []
    if not marks:
        raise ClearRefused("This farmer's number has no opt-out mark to clear.")
    task = None
    if route == ROUTE_KOMY_CALL:
        task = CallTask.objects.filter(id=call_task_id, farmer_id=farmer_id, reason=CallTask.REASON_OPT_OUT).first()
        if task is None:
            raise ClearRefused("Choose this farmer's opt-out call task.")
    now = clock.now()
    for mark in marks:
        mark.cleared_at = now
        mark.cleared_route = route
        mark.cleared_call_task = task
        mark.cleared_by_account_id = actor.account_id
        mark.save(update_fields=["cleared_at", "cleared_route", "cleared_call_task", "cleared_by_account_id"])
        audit.event(actor, "optout.cleared", subject=farmer_id, record=mark, route=route,
                    call_task=str(task.id) if task else "")
    return marks


# ------------------------------------------------- contact deletion (FR-018)


def contact_deletion_due(farmer, today=None):
    """True when the current period's left date is more than 6 months ago,
    by East Africa Time calendar days."""
    period = current_period(farmer)
    if period is None or period.left_at is None or farmer.contact_deleted_at is not None:
        return False
    if farmer.periods.filter(status=MembershipPeriod.STATUS_PENDING).exists():
        return False  # a pending rejoin keeps contact data until it lapses
    from apps.core.clock import add_months

    today = today or clock.today_eat()
    left_day = period.left_at.astimezone(clock.EAT).date()
    return add_months(left_day, CONTACT_RETENTION_MONTHS) < today


def delete_contact_data(now=None):
    """Nightly: delete name, phone, lookup key and location of farmers who
    left more than 6 months ago (FR-018, Q-028), ledger entry first."""
    deleted = 0
    with policy.system_scope("job.contact_deletion"):
        for farmer in Farmer.objects.filter(contact_deleted_at__isnull=True, status=Farmer.STATUS_REGISTERED):
            if not contact_deletion_due(farmer):
                continue
            with transaction.atomic():
                phone_ids = list(Phone.objects.filter(farmer=farmer).values_list("id", flat=True))
                writeahead.entry("delete", [farmer.id, *phone_ids], {"reason": "contact_retention"})
                Phone.objects.filter(farmer=farmer).delete()
                farmer.name = ""
                farmer.location = ""
                farmer.contact_deleted_at = clock.now()
                farmer.save(update_fields=["name", "location", "contact_deleted_at"])
                deleted += 1
    if deleted:
        audit.event(None, "job.contact_deletion", count=deleted)
    return deleted
