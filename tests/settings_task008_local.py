"""The one local-only settings module of TASK-008's AC5 (T-019). It is used
only by the opt-in server run of tests/test_planner_logs.py: DEBUG off, a
made-up ADMINS address, and Django's file-based email backend writing to a
directory the run reads after the server ends. No key, no real address.
No existing file imports it; CI, the hosted copy and production never use
it. It lives outside config/settings/, so no settings module there sets
ADMINS.
"""
import os

from config.settings.test import *  # noqa: F401,F403

DEBUG = False
ADMINS = [("Farm test", "farm-test@example.invalid")]
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = os.environ["NAKURU_TASK008_MAIL_DIR"]
