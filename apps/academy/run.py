"""The weekly tip run (SLICE-003 TASK-003; Q-092, Q-098, Q-099; 04 flow 7).

- komy sets one weekday. From 10:00 East Africa Time on that day, each
  eligible farmer gets the next approved tip in komy's order that they have
  not received, in their language: at most one a week (Monday to Sunday)
  and at most 4 a calendar month.
- Eligible: registered and a current member (not left, not pending, contact
  data not deleted), tips preference on, no opt-out mark without a cleared
  time, under both limits.
- Eligibility, opt-out and preference are checked when a tip is queued and
  again just before the outbox hands it to the SMS provider. Nothing is
  handed over before 10:00 or after the end of the 18:00 minute on the slot
  day; anything still queued then is withdrawn and waits for next week.
- Q-099: a tip that runs out of retries is not queued again that day; it
  waits for the next weekly slot, and komy gets the existing failure alert.
- Nothing is queued or handed over while the tips pillar is off; switching
  it off withdraws everything not yet handed over.
- Received (Q-098): handed over and not reported failed. A tip komy edits
  and re-approves stays received; a tip reported failed is tried again at
  the next weekly slot.

Run counts hold no phone numbers or message bodies.
"""
import datetime as dt
import logging

from django.db import IntegrityError, transaction

from apps.academy import services
from apps.academy.models import AcademyContent, TipSend, TipSettings
from apps.core import audit, clock, policy, switches
from apps.core.retention import three_years_from

log = logging.getLogger(__name__)

TIP_TEMPLATE = "learning.tip"
INFO_TEMPLATE = "learning.info"
TEMPLATES = (TIP_TEMPLATE, INFO_TEMPLATE)
WINDOW_START = dt.timedelta(hours=10)
WINDOW_END = dt.timedelta(hours=18, minutes=1)  # the 18:00 minute is inside
MONTHLY_LIMIT = 4

DEFER = "defer"  # hand-over waits a minute; not a withdrawal
SKIP_TIPS_OFF = "tips_off"
SKIP_OPT_OUT = "opt_out"
SKIP_NOT_MEMBER = "not_current_member"
SKIP_LIMIT = "limit_reached"
SKIP_NO_TIP = "no_tip_left"
SKIP_REASONS = (SKIP_TIPS_OFF, SKIP_OPT_OUT, SKIP_NOT_MEMBER, SKIP_LIMIT, SKIP_NO_TIP)


class RunRefused(Exception):
    pass


# ------------------------------------------------------------- settings


@transaction.atomic
def set_weekday(actor, weekday):
    """komy sets the tip weekday (0 Monday ... 6 Sunday), event-logged."""
    policy.require_komy(actor, "tip.weekday")
    weekday = int(weekday)
    if not 0 <= weekday <= 6:
        raise RunRefused("Choose a weekday.")
    settings = TipSettings.current()
    before = settings.weekday
    settings.weekday = weekday
    settings.changed_at = clock.now()
    settings.save()
    audit.event(actor, "tip.weekday_set", record_type="academy.tipsettings", record_id="1", before=before,
                after=weekday)
    return settings


# --------------------------------------------------------------- timing


def window(slot_date):
    start = clock.start_of_day_eat(slot_date)
    return start + WINDOW_START, start + WINDOW_END


def in_window(slot_date, now):
    start, end = window(slot_date)
    return start <= now < end


def week_bounds(day):
    monday = day - dt.timedelta(days=day.weekday())
    return clock.start_of_day_eat(monday), clock.start_of_day_eat(monday + dt.timedelta(days=7))


def month_bounds(day):
    first = day.replace(day=1)
    nxt = (first + dt.timedelta(days=32)).replace(day=1)
    return clock.start_of_day_eat(first), clock.start_of_day_eat(nxt)


# ---------------------------------------------------------- eligibility


def _phone(farmer):
    from apps.farmers.models import Phone

    return Phone.objects.filter(farmer=farmer).first()


def _opted_out(phone):
    from apps.farmers.models import OptOut

    return OptOut.objects.filter(phone=phone, cleared_at__isnull=True).exists()


def ineligible_reason(farmer, phone=None):
    """Why this farmer gets no tip or information SMS now, or None.
    Called inside a policy system scope."""
    from apps.farmers.membership import has_left

    phone = phone if phone is not None else _phone(farmer)
    if (not farmer.is_registered or farmer.contact_deleted_at is not None or phone is None or has_left(farmer)
            or farmer.periods.filter(status="pending_acceptance").exists()):
        return SKIP_NOT_MEMBER
    if not farmer.tips_on:
        return SKIP_TIPS_OFF
    if _opted_out(phone):
        return SKIP_OPT_OUT
    return None


def _handed_tips(farmer, start, end):
    return TipSend.objects.filter(farmer=farmer, kind=TipSend.KIND_TIP,
                                  status__in=[TipSend.HANDED, TipSend.REPORT_FAILED],
                                  handed_at__gte=start, handed_at__lt=end).count()


def limit_reached(farmer, day):
    return (_handed_tips(farmer, *week_bounds(day)) >= 1
            or _handed_tips(farmer, *month_bounds(day)) >= MONTHLY_LIMIT)


def received_tip_ids(farmer):
    return set(TipSend.objects.filter(farmer=farmer, kind=TipSend.KIND_TIP, status=TipSend.HANDED)
               .values_list("tip_id", flat=True))


def next_tip(farmer):
    """The first sendable tip in komy's order this farmer has not received."""
    received = received_tip_ids(farmer)
    for tip, sendable in services.ordered_tips():
        if sendable and tip.id not in received:
            return tip
    return None


def needs_information_sms(farmer):
    """TASK-004 (Q-095): a farmer whose accepted notice has no tips sentence
    gets one information SMS, handed over before their first tip."""
    from apps.farmers.models import NoticeAcceptance

    if farmer.tips_info_sent_at is not None:
        return False
    accepted = (NoticeAcceptance.objects.filter(farmer=farmer).select_related("notice_version")
                .order_by("-accepted_at").first())
    return accepted is None or not accepted.notice_version.mentions_tips


# ------------------------------------------------------------------ run


def run_tips(now=None):
    """Job: sweep anything past its window, then, on the slot day inside the
    window with the tips pillar on, queue the next tip for each eligible
    farmer who has none queued, handed or tried at this slot."""
    from apps.farmers.models import Farmer

    now = now or clock.now()
    today = now.astimezone(clock.EAT).date()
    counts = {"queued": 0, "info_queued": 0, "withdrawn": withdraw_expired(now), "skipped": {}}
    settings = TipSettings.current()
    if not switches.pillar_on("sms_tips") or settings.weekday is None:
        return counts
    if today.weekday() != settings.weekday or not in_window(today, now):
        return counts
    with policy.system_scope("job.tip_run"):
        farmers = list(Farmer.objects.all().order_by("created_at"))
        for farmer in farmers:
            if TipSend.objects.filter(farmer=farmer, slot_date=today).exists():
                continue  # queued, handed or tried at this slot (Q-099)
            phone = _phone(farmer)
            reason = ineligible_reason(farmer, phone)
            if reason is None and limit_reached(farmer, today):
                reason = SKIP_LIMIT
            tip = next_tip(farmer) if reason is None else None
            if reason is None and tip is None:
                reason = SKIP_NO_TIP
            if reason:
                counts["skipped"][reason] = counts["skipped"].get(reason, 0) + 1
                continue
            if needs_information_sms(farmer):  # first tip day: the information SMS first (Q-098)
                if _queue(farmer, phone, today, None, TipSend.KIND_INFO):
                    counts["info_queued"] += 1
            if _queue(farmer, phone, today, tip, TipSend.KIND_TIP):
                counts["queued"] += 1
    log.info("tip run %s: %s", today.isoformat(), counts)
    return counts


def _queue(farmer, phone, slot_date, tip, kind):
    from apps.sms import catalogue, outbox

    language = farmer.language if farmer.language in ("en", "sw") else "en"
    if kind == TipSend.KIND_TIP:
        body, template = tip.text(language), TIP_TEMPLATE
    else:
        body, template = catalogue.render(INFO_TEMPLATE, language, {}), INFO_TEMPLATE
    try:
        with transaction.atomic():
            send = TipSend.objects.create(farmer=farmer, tip=tip, kind=kind, language=language, slot_date=slot_date,
                                          retain_until=three_years_from())
            msg = outbox._queue(phone.number, body, template, language, farmer=farmer)
            TipSend.objects.filter(id=send.id).update(outbox_id=msg.id)
    except IntegrityError:
        return False
    return True


# ------------------------------------------------- hand-over and outcomes


def send_for(outbox_row):
    return TipSend.objects.filter(outbox_id=outbox_row.id).first()


def hand_over_refusal(outbox_row, now=None):
    """Checked by the outbox just before it hands a tip or information SMS to
    the provider. A reason means: withdraw it, do not send."""
    now = now or clock.now()
    send = send_for(outbox_row)
    if send is None:
        return None
    if not switches.pillar_on("sms_tips"):
        return "switched_off"
    if not in_window(send.slot_date, now):
        return "outside_window"
    reason = ineligible_reason(send.farmer)
    if reason:
        return reason
    if send.kind == TipSend.KIND_TIP and needs_information_sms(send.farmer):
        info = TipSend.objects.filter(farmer=send.farmer, slot_date=send.slot_date, kind=TipSend.KIND_INFO).first()
        if info is not None and info.status == TipSend.QUEUED:
            return DEFER  # wait for the information SMS, inside the window
        return "information_sms_not_sent"  # it failed or was withdrawn: both wait for next week
    return None


def on_withdrawn(outbox_row, reason):
    TipSend.objects.filter(outbox_id=outbox_row.id, status=TipSend.QUEUED).update(status=TipSend.WITHDRAWN,
                                                                                   reason=reason)


def on_handed(outbox_row):
    from apps.farmers.models import Farmer

    send = send_for(outbox_row)
    TipSend.objects.filter(outbox_id=outbox_row.id).update(status=TipSend.HANDED, handed_at=outbox_row.sent_at)
    if send is not None and send.kind == TipSend.KIND_INFO:
        Farmer.objects.filter(id=send.farmer_id).update(tips_info_sent_at=outbox_row.sent_at)


def on_retries_exhausted(outbox_row):
    """Q-099: not queued again that day; the next weekly slot tries again."""
    TipSend.objects.filter(outbox_id=outbox_row.id).update(status=TipSend.FAILED, reason="retries_exhausted")


def on_delivery_failed(outbox_row):
    """Q-098: handed over but reported failed: not received, tried again at
    the next weekly slot."""
    from apps.farmers.models import Farmer

    send = send_for(outbox_row)
    TipSend.objects.filter(outbox_id=outbox_row.id, status=TipSend.HANDED).update(status=TipSend.REPORT_FAILED)
    if send is not None and send.kind == TipSend.KIND_INFO:
        # Q-099: it does not count as sent; tips wait, and it is tried again at
        # the next weekly slot, before the next tip.
        Farmer.objects.filter(id=send.farmer_id).update(tips_info_sent_at=None)


def withdraw_queued(reason, only=None):
    """Withdraw every tip and information SMS not yet handed over."""
    from apps.sms.models import OutboxMessage, SmsMessage

    with policy.system_scope("tips.withdraw"):
        sends = TipSend.objects.filter(status=TipSend.QUEUED)
        if only is not None:
            sends = sends.filter(**only)
        ids = [s.outbox_id for s in sends if s.outbox_id]
        OutboxMessage.objects.filter(id__in=ids, status=OutboxMessage.QUEUED).update(status=OutboxMessage.WITHDRAWN)
        SmsMessage.objects.filter(outbox_id__in=ids).update(status="withdrawn")
        return sends.update(status=TipSend.WITHDRAWN, reason=reason)


def withdraw_expired(now):
    """Anything still queued once its slot's 18:00 minute has ended."""
    today = now.astimezone(clock.EAT).date()
    n = withdraw_queued("outside_window", only={"slot_date__lt": today})
    if now >= window(today)[1]:
        n += withdraw_queued("outside_window", only={"slot_date": today})
    return n


def tips_in_order_for_komy(actor):
    policy.require_komy(actor, "tip.list")
    return AcademyContent.objects.filter(position__isnull=False).order_by("position")
