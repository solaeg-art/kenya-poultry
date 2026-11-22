"""Test-phones page for hosted staging (config.settings.hosted_staging).

The SMS stand-in never sends a real SMS, so on a hosted test copy this
page stands in for the testers' phones: it shows each SMS the platform
sent, sign-in codes included, and lets a tester reply from a test phone
through the real SMS webhook. Made-up numbers and people only (ADR-003).

It is locked by its own password (NAKURU_TEST_PHONES_PASSWORD), separate
from any platform account; after 20 wrong passwords in an hour it stops
accepting any for the rest of that hour. It never shows komy's
authenticator code: komy's second factor stays on komy's own phone.
Outside hosted staging the page does not exist.
"""
import datetime as dt
import hmac
import json
import logging
from collections import OrderedDict

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.test import RequestFactory

from apps.core import clock
from apps.farmers import phones as phone_numbers
from apps.sms import views as sms_views
from apps.testphones import inbox

log = logging.getLogger(__name__)

UNLOCK_HOURS = 8
MAX_FAILURES_PER_HOUR = 20
SESSION_KEY = "test_phones_until"


def _enabled():
    return settings.ENVIRONMENT == "staging" and bool(getattr(settings, "TEST_PHONES_PASSWORD", ""))


def _unlocked(request):
    return request.session.get(SESSION_KEY, 0) > clock.now().timestamp()


def _unlock(request):
    if inbox.failed_unlocks_last_hour() >= MAX_FAILURES_PER_HOUR:
        return "Too many wrong passwords in the last hour. Try again later."
    given = request.POST.get("password", "").encode()
    if hmac.compare_digest(given, settings.TEST_PHONES_PASSWORD.encode()):
        request.session.cycle_key()
        request.session[SESSION_KEY] = (clock.now() + dt.timedelta(hours=UNLOCK_HOURS)).timestamp()
        return None
    inbox.note_failed_unlock()
    log.warning("test-phones page: wrong password")
    return "That password is not right."


def _reply(request):
    try:
        number = phone_numbers.normalise(request.POST.get("number", ""))
    except phone_numbers.InvalidNumber:
        return None, "Enter a Kenyan mobile number, for example +254700000001."
    text = request.POST.get("text", "").strip()
    if not text:
        return number, "Type the reply first."
    fake = RequestFactory().post(
        f"/sms/webhook/{settings.SMS_WEBHOOK_TOKEN}/",
        data=json.dumps({"type": "inbound", "from": number, "text": text,
                         "message_id": f"TEST-IN-{clock.now().timestamp()}"}),
        content_type="application/json", REMOTE_ADDR="127.0.0.1",
    )
    sms_views.webhook(fake, settings.SMS_WEBHOOK_TOKEN)
    inbox.add(number, text, "out")
    return number, None


def phones_page(request):
    if not _enabled():
        raise Http404
    if not _unlocked(request):
        error = _unlock(request) if request.method == "POST" else None
        if request.method == "POST" and error is None:
            return redirect("test-phones")
        return render(request, "testphones/unlock.html", {"error": error}, status=403 if error else 200)

    error, number = None, request.GET.get("n", "")
    if request.method == "POST":
        number, error = _reply(request)
        if error is None:
            return redirect(f"/test-phones/?n={number}#p{number[1:]}")

    by_number = OrderedDict()
    for item in reversed(inbox.messages()):  # newest first, phones by latest message
        by_number.setdefault(item["to"], []).append(item)
    return render(request, "testphones/phones.html", {
        "phones": [{"number": n, "messages": m} for n, m in by_number.items()],
        "open": number or "", "error": error,
    })

