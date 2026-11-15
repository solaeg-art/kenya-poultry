"""Staging: synthetic data only, the SMS stand-in and the ledger stand-in.

Until a hosted staging exists, this configuration on komy's PC is the
staging environment for SLICE-001 evidence (komy, 2026-11-15).
"""
from config import envfile

envfile.load()

from .base import *  # noqa: E402,F401,F403
from .base import database_settings, env  # noqa: E402

ENVIRONMENT = "staging"
DEBUG = False
ALLOWED_HOSTS = env("NAKURU_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
DATABASES = database_settings()
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = env("NAKURU_EMAIL_DIR", str(BASE_DIR / "var" / "mail"))  # noqa: F405
