"""Planner data access for the views (design "Containers and boundaries",
TB-1, TB-2).

The views reach the plan row only through these functions: the guarded
manager is reachable through the access-policy module, and the service
enters policy.system_scope only after the token matches. The arrangement
record and the invalid-input count live in the platform database and hold
nothing about any farmer, so they need no policy scope.

TASK-006: the row stores the rule outputs (JSON-safe, numbers as their
exact display strings), the filled result text and the running attempt
with its start; the stand-in's slot-only text is filled here (ADR-004).
"""
import hashlib
from decimal import Decimal
from string import Formatter

from django.db import IntegrityError, transaction
from django.db.models import F

from apps.core import clock, policy
from apps.planner import wording
from apps.planner.models import Arrangement, InvalidInputCount, Plan


def token_hash(token):
    """The token is stored only as its SHA-256 hash and never logged
    (data handling policy)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def claim(token, inputs):
    """Flow 2b: claim the form token once, by a unique insert of the plan
    row in state writing. A repeat tap, the back button or two taps at
    the same moment meet the existing row: the request then touches no
    plan row of its own and shows that plan, or the busy message while
    its attempt runs. Returns (plan, created). The running attempt and
    its start are recorded on the row (TASK-006's Migration line)."""
    digest = token_hash(token)
    try:
        # One transaction of its own, so the claim is complete and
        # committed before the stand-in is asked, and a repeat tap's
        # failed insert leaves the connection usable.
        with transaction.atomic(using="planner"):
            plan = Plan.objects.create(
                token_hash=digest, state=Plan.STATE_WRITING, inputs=inputs,
                attempt=1, attempt_started_at=clock.now(),
                last_visit=clock.now(),
            )
        return plan, True
    except IntegrityError:
        # The token matches an existing plan; only now does the service
        # enter the policy scope to read it (TB-2).
        with policy.system_scope("planner: repeated submit of a matching token"):
            return Plan.objects.get(token_hash=digest), False


def find(token):
    """The plan of this token if one exists, else None (no row is made)."""
    with policy.system_scope("planner: a repeated submit of a matching token"):
        return Plan.objects.filter(token_hash=token_hash(token)).first()


def discard(plan):
    """A plan that was not made leaves no row: the row claimed for the
    attempt is removed (TASK-007, failure paths)."""
    with policy.system_scope("planner: a plan that was not made leaves no row"):
        Plan.objects.filter(pk=plan.pk).delete()


def fmt(value):
    """One rule number as the page shows it: no trailing zeros."""
    number = value if isinstance(value, Decimal) else Decimal(str(value))
    text = format(number, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def jsonify(outputs):
    """The rule outputs as JSON-safe values: every Decimal as its exact
    display string (whole-number counts keep their int type), so the
    stored row shows exactly the same plan when it is read back (the
    second same-token submit shows the plan, TASK-005 AC6)."""
    converted = {}
    for key, value in outputs.items():
        if isinstance(value, Decimal):
            converted[key] = fmt(value)
        elif isinstance(value, list):
            converted[key] = [
                jsonify(item) if isinstance(item, dict) else item for item in value
            ]
        else:
            converted[key] = value
    return converted


# The named slots the stand-in's text and the plan's fixed texts carry
# (ADR-004), and the rule output each one is filled from.
_SLOTS = {
    "land_length": "land_length",
    "land_width": "land_width",
    "house_length": "house_length",
    "house_width": "house_width",
    "birds": "birds",
    "target": "target",
    "feed_kg": "feed_kg",
    "water_l": "water_l",
    "storage_l": "storage_l",
    "brooder_m2": "brooder_m2",
    "warmth_weeks": "warmth_weeks",
    "young_feed_g": "young_feed_g",
    "vent_opening_m": "vent_opening_m",
}


def fill(text, outputs, lang):
    """Fill the named number slots in one made-up text with the rule
    outputs (ADR-004): numbers enter the text only through these slots.
    A slot the text needs but the plan does not supply raises a clear
    ValueError naming the slot, so a wording typo fails the tests
    instead of showing a farmer an unfilled slot or a 500."""
    slots = {}
    for slot, key in _SLOTS.items():
        value = outputs.get(key)
        if value is None:
            continue
        slots[slot] = fmt(value) if isinstance(value, (Decimal, str)) else str(value)
    slots["warmth_method"] = wording.text(
        "choice_method_" + outputs["warmth_method"], lang)
    for _, name, _, _ in Formatter().parse(text):
        if name is not None and name not in slots:
            raise ValueError(
                f"{name}: the plan text needs a slot this plan does not supply")
    return text.format(**slots)


def finish(plan, outputs, result):
    """The stand-in answered: the row moves to preliminary with the rule
    outputs and the filled result text; outputs["tables_used"] carries
    the version and fingerprint of every table used (ADR-003)."""
    plan.state = Plan.STATE_PRELIMINARY
    plan.outputs = outputs
    plan.result = result
    plan.tables_used = outputs.get("tables_used", [])
    plan.updated_at = clock.now()
    plan.save(update_fields=["state", "outputs", "result", "tables_used", "updated_at"])
    return plan


def arrangement_value():
    """The recorded arrangement (ADR-008). With no record, standard
    keeping applies; a value outside the two allowed ones is read as
    standard until a release fixes it."""
    row = Arrangement.objects.filter(id=1).first()
    if row is not None and row.value in (Arrangement.STANDARD, Arrangement.ZERO):
        return row.value
    return Arrangement.STANDARD


def count_invalid_input():
    """Add one to today's daily count of refused submits (AC3; TASK-009
    shows the counts). One write, exactly one increment per call."""
    day = clock.today_eat()
    InvalidInputCount.objects.get_or_create(day=day, defaults={"count": 0})
    InvalidInputCount.objects.filter(day=day).update(count=F("count") + 1)
