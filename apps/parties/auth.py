"""Phone-code sign-in for parties (TB1) and komy (TB2, plus TOTP).

Session limits (ADR-004): parties 12 hours idle and 14 days absolute; komy
12 hours absolute and a verified second factor. Revocation ends every
session of a party at once. A session holds exactly one role.
"""
from django.contrib.auth import login
from django.contrib.auth.backends import BaseBackend

from apps.core import audit, clock, codes, policy
from apps.core.models import OneTimeCode
from apps.parties.models import Account, RoleAssignment

SESSION_ROLE = "nk_role"
SESSION_STARTED = "nk_started"
SESSION_LAST_SEEN = "nk_last_seen"


class AccountBackend(BaseBackend):
    def get_user(self, user_id):
        return Account.objects.filter(pk=user_id, is_active=True).first()

    def authenticate(self, request, account=None, **kwargs):
        return account


def start_signin(phone):
    """Send a sign-in code to a known account's phone. Unknown numbers get
    the same response, so the page reveals nothing."""
    from apps.farmers import phones
    from apps.sms import outbox

    try:
        number = phones.normalise(phone)
    except phones.InvalidNumber:
        return None
    account = Account.objects.filter(phone=number, is_active=True).first()
    if account is None:
        return None
    outbox.queue_template(number, "party.signin_code", "en", {}, party=account.party,
                          code=(OneTimeCode.PURPOSE_SIGNIN, account.id))
    return account


def roles_for(account):
    if account.is_komy:
        return [policy.ROLE_KOMY]
    if account.party is None or account.party.ended_at is not None:
        return []
    return list(RoleAssignment.objects.filter(party=account.party, active=True).values_list("role", flat=True))


def finish_signin(request, phone, code, role):
    """Check the code and start a session holding exactly one role."""
    from apps.farmers import phones

    try:
        number = phones.normalise(phone)
    except phones.InvalidNumber:
        return None, "Check the number and code."
    account = Account.objects.filter(phone=number, is_active=True).first()
    if account is None:
        return None, "Check the number and code."
    result = codes.check(OneTimeCode.PURPOSE_SIGNIN, account.id, code)
    if result != codes.CodeResult.OK:
        return None, "The code is wrong or has expired. Ask for a new code."
    if role not in roles_for(account):
        return None, "That role is not available for this account."
    request.session.flush()
    login(request, account, backend="apps.parties.auth.AccountBackend")
    now = clock.now().timestamp()
    request.session[SESSION_ROLE] = role
    request.session[SESSION_STARTED] = now
    request.session[SESSION_LAST_SEEN] = now
    actor = actor_from_session(request)
    audit.event(actor, "session.started")
    return account, None


def actor_from_session(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return None
    role = request.session.get(SESSION_ROLE)
    if role is None:
        return None
    party_id = str(user.party_id) if user.party_id else None
    return policy.Actor(account_id=str(user.id), role=role, party_id=party_id)
