"""One-time codes: stored only as hashes, 15-minute expiry, deleted on use
or expiry (ADR-005). The clear code exists only in the outbound SMS."""
import datetime as dt
import secrets

from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction

from apps.core import clock
from apps.core.models import OneTimeCode

LIFETIME = dt.timedelta(minutes=15)
MAX_ATTEMPTS = 5


def issue(purpose, owner_id):
    """Create a fresh 6-digit code, replacing any earlier one for the same
    owner and purpose. Returns the clear code for the SMS only."""
    OneTimeCode.objects.filter(purpose=purpose, owner_id=owner_id).delete()
    code = f"{secrets.randbelow(1_000_000):06d}"
    OneTimeCode.objects.create(
        purpose=purpose,
        owner_id=owner_id,
        code_hash=make_password(code),
        created_at=clock.now(),
        expires_at=clock.now() + LIFETIME,
    )
    return code


class CodeResult:
    OK = "ok"
    WRONG = "wrong"
    EXPIRED = "expired"
    NONE = "none"


def check(purpose, owner_id, code):
    """Check a code. A correct, live code is consumed. An expired code is
    deleted and reported as expired.

    The whole check runs in one short transaction with the code row locked,
    so simultaneous checks cannot interleave between reading the attempts
    count and writing it back (I-002 Q-093 A): the count stays exact and the
    5-try limit cannot be beaten."""
    with transaction.atomic():
        row = (
            OneTimeCode.objects.select_for_update()
            .filter(purpose=purpose, owner_id=owner_id)
            .first()
        )
        if row is None:
            return CodeResult.NONE
        if row.expires_at <= clock.now():
            row.delete()
            return CodeResult.EXPIRED
        if not check_password(code, row.code_hash):
            row.attempts += 1
            if row.attempts >= MAX_ATTEMPTS:
                row.delete()
            else:
                row.save(update_fields=["attempts"])
            return CodeResult.WRONG
        row.delete()
        return CodeResult.OK


def purge_expired():
    return OneTimeCode.objects.filter(expires_at__lte=clock.now()).delete()[0]
