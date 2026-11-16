"""Demo phone page (local demo only, config.settings.demo).

Shows every SMS the platform sent to each synthetic phone, and sends a
reply from any of them through the real webhook (same token and source
check as the aggregator will use). Each visit first runs the worker's SMS
send step, so messages appear without waiting for the worker's minute.
It reads no farmer data: names come from the seed's phone labels file.
"""
import json
from collections import OrderedDict

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.test import RequestFactory
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.core import clock
from apps.demo import phone
from apps.sms import outbox
from apps.sms import views as sms_views


def _demo_only():
    if not getattr(settings, "DEMO", False):
        raise Http404


def _komy_code():
    device = TOTPDevice.objects.filter(user__is_komy=True, confirmed=True).first()
    if device is None:
        return None
    return f"{TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift).token():06d}"


def phones(request):
    _demo_only()
    if request.method == "POST":
        number = request.POST.get("number", "")
        text = request.POST.get("text", "").strip()
        if number and text:
            fake = RequestFactory().post(
                f"/sms/webhook/{settings.SMS_WEBHOOK_TOKEN}/",
                data=json.dumps({"type": "inbound", "from": number, "text": text,
                                       "message_id": f"DEMO-IN-{clock.now().timestamp()}"}),
                content_type="application/json", REMOTE_ADDR="127.0.0.1",
            )
            sms_views.webhook(fake, settings.SMS_WEBHOOK_TOKEN)
            phone.record_reply(number, text)
        return redirect(f"/demo/phones/?n={number}#p{number[1:]}")

    from apps.orders import evening

    evening.run_checks()  # the demo has no worker: run the chick evening checks on each visit
    outbox.send_due()
    labels = phone.labels()
    by_number = OrderedDict((n, {"number": n, "label": label, "messages": []}) for n, label in labels.items())
    for item in phone.timeline():
        entry = by_number.setdefault(item["to"], {"number": item["to"], "label": "", "messages": []})
        entry["messages"].append(item)
    for entry in by_number.values():
        entry["messages"].reverse()  # newest first
    return render(request, "demo/phones.html", {
        "phones": list(by_number.values()), "open": request.GET.get("n", ""), "komy_code": _komy_code(),
    })
