"""What production needs before the planner may open (ADR-014, TASK-070).

Each check is a presence check of one setting, read by the same function the
code that uses it reads. While one fails the planner's switch stays off; the
process still starts, and the sweeps and the rest of the platform run as
usual. komy's page and one log line at process start name the refusal and the
setting, never a value. Test and staging copies need none of them.

A further check is one more entry in CHECKS.
"""
from django.conf import settings

from apps.planner import address_limit, client

# (refusal name, the setting's name, the reading: empty means missing)
CHECKS = (
    ("Claude key missing", "PLANNER_AI_CREDENTIAL", client.ai_key),
    ("Claude model missing", "PLANNER_MODEL", client.ai_model),
    ("front-door setting missing", "NAKURU_PLANNER_FRONT_DOOR", address_limit.front_door_name),
)


def refusals():
    """[(refusal name, setting's name)] of the checks that fail; empty off
    production."""
    if getattr(settings, "ENVIRONMENT", "") != "production":
        return []
    return [(refusal, setting) for refusal, setting, read in CHECKS if not read()]
