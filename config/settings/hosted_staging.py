"""Hosted staging: the staging configuration on a rented host under komy's
own web address. Made-up data only, always (ADR-003); the SMS and ledger
stand-ins, as on komy's PC (Q-078). See docs/runbooks/hosted-staging.md.

What it adds to staging: the host's web address is required, the site is
served over HTTPS only, and the session and form cookies are sent over
HTTPS only. Secrets come from the host's secret store as environment
variables; nothing here is a secret.
"""
from .staging import *  # noqa: F401,F403
from .base import env

SECRET_KEY = env("NAKURU_SECRET_KEY", required=True)
ALLOWED_HOSTS = [h.strip() for h in env("NAKURU_ALLOWED_HOSTS", required=True).split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if not h.startswith(".")]

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
# The host's own health check may call /health/ over plain HTTP inside its network.
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
# The host ends HTTPS in front of the app and says so in this header.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Short on purpose: a test address may move or be dropped.
SECURE_HSTS_SECONDS = 3600

# Test phones (docs/runbooks/hosted-staging.md): the stand-in keeps a copy of
# each SMS in a shared cache table, and a page behind its own password shows
# them. Create the table once with: NAKURU_PROCESS=owner python manage.py createcachetable
SMS_ADAPTER = "apps.testphones.adapter.TestPhoneAdapter"
ROOT_URLCONF = "config.urls_hosted_staging"
TEST_PHONES_PASSWORD = env("NAKURU_TEST_PHONES_PASSWORD", required=True)
if len(TEST_PHONES_PASSWORD) < 16:
    raise RuntimeError("NAKURU_TEST_PHONES_PASSWORD must be at least 16 characters")
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "testphones": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "nakuru_test_phone_inbox"},
}
