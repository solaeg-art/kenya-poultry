from django.db import connection
from django.http import JsonResponse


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
