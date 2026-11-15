from functools import wraps

from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render

from apps.core.policy import Refused


def party_required(*roles):
    """A signed-in party session in one of `roles`. Policy refusals become
    a 403 page; the refusal is already in the access log."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            actor = getattr(request, "actor", None)
            if actor is None:
                return redirect("signin")
            if roles and actor.role not in roles:
                return _refused(request, actor, view.__name__)
            try:
                return view(request, *args, **kwargs)
            except Refused as exc:
                if exc.reason == "current terms not accepted":
                    return redirect("terms")
                return render(request, "web/refused.html", {"reason": exc.reason}, status=403)

        return wrapper

    return decorator


def komy_required(view):
    """komy with a verified authenticator second factor (TB2)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        actor = getattr(request, "actor", None)
        if actor is None:
            return redirect("signin")
        if not actor.is_komy:
            return _refused(request, actor, view.__name__)
        if not request.user.is_verified():
            return redirect("komy-otp")
        try:
            return view(request, *args, **kwargs)
        except Refused as exc:
            return render(request, "web/refused.html", {"reason": exc.reason}, status=403)

    return wrapper


def _refused(request, actor, action):
    from apps.core import policy

    try:
        policy.refuse(actor, f"view.{action}", reason="wrong role")
    except Refused:
        pass
    return HttpResponseForbidden(render(request, "web/refused.html", {"reason": "Not available in this role."}).content)
