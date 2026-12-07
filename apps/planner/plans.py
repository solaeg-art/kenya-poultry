"""Planner data access for the views (design "Containers and boundaries",
TB-1, TB-2).

The views reach the plan row only through these functions: the guarded
manager is reachable through the access-policy module, and the service
enters policy.system_scope only after the token matches. The arrangement
record and the invalid-input count live in the platform database and hold
nothing about any farmer, so they need no policy scope.
"""
import hashlib

from django.db import IntegrityError, transaction
from django.db.models import F

from apps.core import clock, policy

from apps.planner.models import Arrangement, InvalidInputCount, Plan


def token_hash(token):
    """The token is stored only as its SHA-256 hash and never logged
    (data handling policy)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def claim(token, inputs):
    """Flow 2b: claim the form token once, by a unique insert of the plan
    row in state writing. A repeat tap, the back button or two taps at the
    same moment meet the existing row: the request then touches no plan
    row of its own and shows that plan, or the busy message while its
    attempt runs. Returns (plan, created)."""
    digest = token_hash(token)
    try:
        # One transaction of its own, so the claim is complete and
        # committed before the stand-in is asked, and a repeat tap's
        # failed insert leaves the connection usable.
        with transaction.atomic(using="planner"):
            plan = Plan.objects.create(
                token_hash=digest, state=Plan.STATE_WRITING, inputs=inputs,
                last_visit=clock.now(),
            )
        return plan, True
    except IntegrityError:
        # The token matches an existing plan; only now does the service
        # enter the policy scope to read it (TB-2).
        with policy.system_scope("planner: repeated submit of a matching token"):
            return Plan.objects.get(token_hash=digest), False


def finish(plan):
    """The thinnest stand-in answered, so the plan row moves to its
    interim preliminary state. TASK-006 replaces the interim page."""
    plan.state = Plan.STATE_PRELIMINARY
    plan.updated_at = clock.now()
    plan.save(update_fields=["state", "updated_at"])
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
