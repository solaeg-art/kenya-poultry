"""Made-up tip fixtures shared by the SLICE-003 tests."""
import datetime as dt

from apps.academy import run, services
from apps.academy.models import TipSend
from apps.core import clock, policy, switches
from apps.farmers.models import PendingReply
from apps.sms import catalogue, inbound, outbox
from apps.sms.models import OutboxMessage

EN_STOP, SW_STOP = catalogue.TIP_STOP_LINE["en"], catalogue.TIP_STOP_LINE["sw"]
TUESDAY = 1


def make_tips(komy, n, order=True):
    tips = []
    for i in range(1, n + 1):
        tip = services.create_tip(komy, title=f"Tip {i}", text_en=f"Tip {i} in English: keep water clean. {EN_STOP}",
                                  text_sw=f"Kidokezo {i} kwa Kiswahili: weka maji safi. {SW_STOP}")
        tips.append(services.approve_tip(komy, tip.id, rule_confirmed=True))
    if order:
        services.set_order(komy, [t.id for t in tips])
    return tips


def tips_on(komy, weekday=TUESDAY):
    switches.set_switch(komy, "pillar:sms_tips", True)
    run.set_weekday(komy, weekday)


def at(day, hour, minute=0, second=0):
    return clock.start_of_day_eat(day) + dt.timedelta(hours=hour, minutes=minute, seconds=second)


def next_weekday(day, weekday):
    return day + dt.timedelta(days=(weekday - day.weekday()) % 7)


def run_and_send(when):
    clock.set(when)
    counts = run.run_tips()
    outbox.send_due()
    return counts


def sends(farmer, kind=TipSend.KIND_TIP, status=None):
    with policy.system_scope("test"):
        qs = TipSend.objects.filter(farmer=farmer, kind=kind).select_related("tip").order_by("queued_at", "id")
        if status:
            qs = qs.filter(status=status)
        return list(qs)


def received_titles(farmer):
    return [s.tip.title for s in sends(farmer, status=TipSend.HANDED)]


def tip_messages(farmer, template=run.TIP_TEMPLATE):
    with policy.system_scope("test"):
        return list(OutboxMessage.objects.filter(farmer_id=farmer.id, template_id=template).order_by("created_at"))


def leave(farmer):
    inbound.handle(f"Q1-{farmer.id}", farmer.test_phone, "QUIT")
    with policy.system_scope("test"):
        ref = PendingReply.objects.filter(farmer=farmer).latest("expires_at").ref
    assert inbound.handle(f"Q2-{farmer.id}", farmer.test_phone, f"QUIT YES {ref}") == "left"
