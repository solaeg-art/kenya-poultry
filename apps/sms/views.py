"""Inbound webhook (TB4): verified by secret path token plus source
allow-list; can only create inbound-message and delivery-report records."""
from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.sms import inbound, outbox
from apps.sms.adapter import get_adapter


@csrf_exempt
@require_POST
def webhook(request, token):
    adapter = get_adapter()
    if not adapter.verify_webhook(request, token):
        return HttpResponseForbidden("forbidden")
    for event in adapter.parse_webhook(request):
        if event.kind == "inbound":
            inbound.handle(event.message_id, event.from_number, event.text)
        elif event.kind == "delivery":
            outbox.record_delivery_report(event.message_id, event.status)
        elif event.kind == "optout":
            inbound.handle_opt_out(event.from_number)
    return HttpResponse("ok")
