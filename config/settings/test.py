from config import envfile

envfile.load()

from .base import *  # noqa: E402,F401,F403
from .base import database_settings  # noqa: E402

ENVIRONMENT = "test"
DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
# Tests connect as the schema owner, which is also a member of the app and
# retention roles so that tests can prove each role's limits with SET ROLE.
import os  # noqa: E402

os.environ["NAKURU_PROCESS"] = "owner"
DATABASES = database_settings()
LEDGER = {**LEDGER, "PRIMARY_DB": "test_nakuru_ledger", "COPY_DB": "test_nakuru_ledger_copy"}  # noqa: F405
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
# Fast hasher for one-time codes in tests only; production uses the default
# PBKDF2 hasher (a current algorithm, ADR-005).
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
