"""Phone numbers: Kenyan format, keyed-hash lookup, party-number bar
(Q-053 c, 05 Data concepts: Phone and phone lookup key)."""
import hashlib
import hmac
import re

from django.conf import settings

from apps.core import policy
from apps.core.retention import three_years_from
from apps.farmers.models import Phone


class InvalidNumber(ValueError):
    pass


def normalise(raw):
    """Return the number as +254XXXXXXXXX, or raise InvalidNumber."""
    digits = re.sub(r"[^\d+]", "", raw or "")
    if digits.startswith("+254"):
        rest = digits[4:]
    elif digits.startswith("254"):
        rest = digits[3:]
    elif digits.startswith("0"):
        rest = digits[1:]
    else:
        raise InvalidNumber("not a Kenyan mobile number")
    if not re.fullmatch(r"[17]\d{8}", rest):
        raise InvalidNumber("not a Kenyan mobile number")
    return "+254" + rest


def lookup_key(number):
    key = (settings.PHONE_LOOKUP_KEY or "").encode()
    return hmac.new(key, number.encode(), hashlib.sha256).hexdigest()


def find(number):
    with policy.system_scope("phones.lookup"):
        return Phone.objects.filter(lookup_key=lookup_key(number)).select_related("farmer", "party").first()


def register_party_phone(party, number):
    with policy.system_scope("phones.party"):
        return Phone.objects.create(
            number=number,
            lookup_key=lookup_key(number),
            kind=Phone.KIND_PARTY,
            party=party,
            retain_until=three_years_from(),
        )


def party_numbers_matching(number):
    with policy.system_scope("phones.party_bar"):
        return list(Phone.objects.filter(lookup_key=lookup_key(number), kind=Phone.KIND_PARTY).select_related("party"))
