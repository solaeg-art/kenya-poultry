"""Production: only on hosts in Kenya (ADR-003, Q-061).

No personal data, real or synthetic, until TASK-001 to TASK-008 are accepted
and the Phase A launch preconditions are recorded (Q-080). The SMS adapter
and ledger adapter for production are chosen through SPIKE-002 and SPIKE-008;
until then this configuration refuses to start with the stand-ins.
"""
from .base import *  # noqa: F401,F403
from .base import database_settings, env

ENVIRONMENT = "production"
DEBUG = False
SECRET_KEY = env("NAKURU_SECRET_KEY", required=True)
ALLOWED_HOSTS = env("NAKURU_ALLOWED_HOSTS", required=True).split(",")
DATABASES = database_settings()
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SMS_ADAPTER = env("NAKURU_SMS_ADAPTER", required=True)
LEDGER_ADAPTER = env("NAKURU_LEDGER_ADAPTER", required=True)
SMS_WEBHOOK_ALLOWED_IPS = env("NAKURU_SMS_WEBHOOK_ALLOWED_IPS", required=True).split(",")
if "standin" in SMS_ADAPTER or "standin" in LEDGER_ADAPTER:
    raise RuntimeError("production cannot run on a staging stand-in (SPIKE-002, SPIKE-008)")
EMAIL_BACKEND = env("NAKURU_EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
