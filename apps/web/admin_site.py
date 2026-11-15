"""The built-in admin, limited to komy with a verified second factor and to
the allow-listed configuration models (ADR-002, 04 back-office contract).
Every change made in it is written to the event log (VER-102)."""
from django_otp.admin import OTPAdminSite


class KomyAdminSite(OTPAdminSite):
    site_header = "Platform configuration (no personal data)"

    def has_permission(self, request):
        user = request.user
        actor = getattr(request, "actor", None)
        return bool(
            user.is_active and getattr(user, "is_komy", False) and user.is_verified()
            and actor is not None and actor.is_komy
        )


def _log_admin_change(sender, instance, created, **kwargs):
    if not created:
        return
    from apps.core import audit
    from apps.core.policy import Actor

    actor = Actor(account_id=str(instance.user_id), role="komy")
    action = {1: "admin.added", 2: "admin.changed", 3: "admin.deleted"}.get(instance.action_flag, "admin.other")
    audit.event(actor, action, record_type=f"{instance.content_type.app_label}.{instance.content_type.model}",
                record_id=str(instance.object_id or ""))
