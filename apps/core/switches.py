"""Feature switches per pillar and product class (ADR-008).

Release 1 (SLICE-001) ships with group buying on for feed and
non-prescription items and every other pillar and class off, SMS tips
included (DEC-006). Only komy changes a switch, and every change is logged.
"""
from django.db import transaction

from apps.core import audit, clock
from apps.core.models import FinancingPreconditions, Switch

PILLARS = ["group_buying", "sms_tips", "market_access", "consultants", "community", "financing"]
CLASSES = ["feed", "non_prescription", "chicks", "vaccines"]

RELEASE_1 = {f"pillar:{p}": p == "group_buying" for p in PILLARS}
RELEASE_1.update({f"class:{c}": c in ("feed", "non_prescription") for c in CLASSES})

# Locked off by recorded decisions until a reviewed code change lifts them:
# vaccines until the Q-066 rules are placed at Gate 4 (Q-073); financing
# until the Q-056 rule is placed at Gate 4 (Q-073) and the FR-023 dates exist.
LOCKED_OFF = {
    "class:vaccines": "Q-073 (vaccine rules not yet placed at Gate 4)",
    "pillar:financing": "Q-073 (financing rule not yet placed at Gate 4)",
}


class SwitchRefused(Exception):
    pass


def is_on(key):
    row = Switch.objects.filter(key=key).first()
    return bool(row and row.on)


def pillar_on(name):
    return is_on(f"pillar:{name}")


def class_on(name):
    return is_on(f"class:{name}")


def ensure_release_1_defaults():
    for key, on in RELEASE_1.items():
        Switch.objects.get_or_create(key=key, defaults={"on": on})
    FinancingPreconditions.objects.get_or_create(id=1)


@transaction.atomic
def set_switch(actor, key, on):
    if actor is None or actor.role != "komy":
        raise SwitchRefused("only komy changes switches")
    if key not in RELEASE_1:
        raise SwitchRefused(f"unknown switch {key}")
    if on and key in LOCKED_OFF:
        raise SwitchRefused(f"{key} is locked off: {LOCKED_OFF[key]}")
    if on and key == "pillar:financing":
        pre = FinancingPreconditions.objects.get(id=1)
        if not (pre.company_registered_on and pre.odpc_registered_on and pre.dpia_completed_on):
            raise SwitchRefused("financing needs company, ODPC and DPIA dates (FR-023)")
    row, _ = Switch.objects.select_for_update().get_or_create(key=key)
    before = row.on
    row.on = on
    row.changed_at = clock.now()
    row.save()
    audit.event(actor, "switch.changed", record_type="core.switch", record_id=key, before=before, after=on)
    if key == "pillar:sms_tips" and before and not on:
        from apps.academy import run as tip_run

        tip_run.withdraw_queued("switched_off")  # nothing not yet handed over is sent (SLICE-003)
    return row
