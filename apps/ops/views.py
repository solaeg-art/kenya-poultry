import hmac
import json

from django.conf import settings
from django.db import connection
from django.http import HttpResponseForbidden, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST


def health(request):
    """Health page for the external uptime check: checks the database
    (04 Observability, TASK-008 AC2). Carries no personal data."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001 - any database failure is unhealthy
        return JsonResponse({"status": "unhealthy"}, status=503)
    return JsonResponse({"status": "ok"})


@csrf_exempt
@require_POST
def uptime_result(request, token):
    """The external uptime monitor reports each check result here (TASK-008
    AC2): 2 failed checks alert komy by SMS and email and open an outage
    entry, closed automatically on recovery. The payload is {"ok": bool}."""
    expected = settings.UPTIME_TOKEN or ""
    if not expected or not hmac.compare_digest(str(token), expected):
        return HttpResponseForbidden("forbidden")
    from apps.ops import monitoring

    ok = bool(json.loads(request.body or b"{}").get("ok"))
    monitoring.record_uptime_result(ok)
    return JsonResponse({"recorded": True})
