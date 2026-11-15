"""Local demo on komy's PC: the staging configuration with its own demo
databases, synthetic seed data and a demo phone page (/demo/phones/) that
shows the SMS the platform sends and lets you reply as any synthetic phone.

Never use it for a shared or hosted environment. Synthetic data only
(ADR-003). The staging databases and their evidence are left untouched.
See docs/runbooks/demo.md.
"""
import os

from config import envfile

envfile.load()

# Separate databases, so the demo never mixes with the staging evidence.
# Set before the base settings read them.
os.environ["NAKURU_DB_NAME"] = "nakuru_demo"
os.environ["NAKURU_LEDGER_DB"] = "nakuru_demo_ledger"
os.environ["NAKURU_LEDGER_COPY_DB"] = "nakuru_demo_ledger_copy"

from .base import *  # noqa: E402,F401,F403
from .base import database_settings, env  # noqa: E402

# The stand-ins accept only staging or test; the demo is a staging copy.
ENVIRONMENT = "staging"
DEMO = True
DEBUG = True  # local only: serves static files and shows errors
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
DATABASES = database_settings()
INSTALLED_APPS = [*INSTALLED_APPS, "apps.demo"]  # noqa: F405
ROOT_URLCONF = "config.urls_demo"
SMS_ADAPTER = "apps.demo.phone.DemoPhoneAdapter"
DEMO_DIR = BASE_DIR / "var" / "demo"  # noqa: F405 - gitignored
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = str(DEMO_DIR / "mail")
