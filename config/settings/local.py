from config import envfile

envfile.load()

from .base import *  # noqa: E402,F401,F403
from .base import database_settings  # noqa: E402

ENVIRONMENT = "local"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
DATABASES = database_settings()
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
