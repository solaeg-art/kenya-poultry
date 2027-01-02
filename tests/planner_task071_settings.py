"""TASK-071: the settings of the web processes of the server runs: the test
settings, mail by SMTP to the made-up loopback server, and the test-only
part of `tests/planner_task071_server.py`. Only those runs name this module."""
import os

from config.settings.test import *  # noqa: F401,F403
from config.settings.test import INSTALLED_APPS, MIDDLEWARE

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "127.0.0.1"
EMAIL_PORT = int(os.environ["NAKURU_TASK071_MAIL_PORT"])
EMAIL_HOST_USER = EMAIL_HOST_PASSWORD = ""
EMAIL_USE_TLS = EMAIL_USE_SSL = False
INSTALLED_APPS = [*INSTALLED_APPS, "tests.planner_task071_server.Task071Server"]
MIDDLEWARE = [*MIDDLEWARE, "tests.planner_closed_copy.served_by"]
# no settings value of the front door: the server's own environment value counts
PLANNER_FRONT_DOOR = None
