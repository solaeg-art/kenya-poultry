"""Enforces session lifetimes, revocation and komy's second factor
(ADR-004, TASK-001 AC5)."""
from django.conf import settings
from django.contrib.auth import logout

from apps.core import clock
from apps.parties import auth


class SessionPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.actor = None
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            if self._expired(request, user):
                logout(request)
            else:
                request.session[auth.SESSION_LAST_SEEN] = clock.now().timestamp()
                request.actor = auth.actor_from_session(request)
        return self.get_response(request)

    def _expired(self, request, user):
        now = clock.now().timestamp()
        started = request.session.get(auth.SESSION_STARTED)
        last_seen = request.session.get(auth.SESSION_LAST_SEEN, started)
        role = request.session.get(auth.SESSION_ROLE)
        if started is None or role is None:
            return True
        if user.sessions_revoked_at and user.sessions_revoked_at.timestamp() >= started:
            return True
        if role == "komy":
            return now - started >= settings.KOMY_SESSION_ABSOLUTE_SECONDS
        if user.party and user.party.ended_at is not None:
            return True
        if now - started >= settings.PARTY_SESSION_ABSOLUTE_SECONDS:
            return True
        return now - last_seen >= settings.PARTY_SESSION_IDLE_SECONDS
