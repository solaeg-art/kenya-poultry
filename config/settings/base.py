"""Settings shared by every environment.

Secrets and connection details come only from environment variables
(Build-test-constraints: credentials never in the repository). Local and
test settings may load them from a file outside the repository.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(f"environment variable {name} is required")
    return value

# Which environment this is: local, staging, test, production. Only
# production may ever hold personal data (ADR-003).
ENVIRONMENT = "base"

INSTALLED_APPS = [
    "apps.web.admin_apps.KomyAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "apps.core",
    "apps.parties",
    "apps.farmers",
    "apps.sms",
    "apps.orders",
    "apps.ledger",
    "apps.privacy",
    "apps.ops",
    "apps.academy",
    "apps.content",
    "apps.web",
    "apps.planner",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "apps.parties.middleware.SessionPolicyMiddleware",
    "apps.core.middleware.NoStoreMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
DATABASE_ROUTERS = ["apps.planner.routers.PlannerRouter", "apps.core.routers.AuditRouter"]
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "parties.Account"
AUTHENTICATION_BACKENDS = ["apps.parties.auth.AccountBackend"]
LOGIN_URL = "/signin/"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.web.context.session_role",
            ],
        },
    }
]

def database_settings():
    common = {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env("NAKURU_DB_HOST", "localhost"),
        "PORT": env("NAKURU_DB_PORT", "5432"),
        "NAME": env("NAKURU_DB_NAME", "nakuru"),
        "ATOMIC_REQUESTS": False,
        "CONN_MAX_AGE": 0,
    }
    # The process role decides the database user: the web process runs as
    # the app role, the worker as a user that may also take the retention
    # role (ADR-004), migrations as the schema owner (TB6).
    process = env("NAKURU_PROCESS", "web")
    user_var = {"web": "WEB", "worker": "WORKER", "owner": "OWNER"}[process]
    default = {
        **common,
        "USER": env(f"NAKURU_DB_{user_var}_USER"),
        "PASSWORD": env(f"NAKURU_DB_{user_var}_PASSWORD"),
        "TEST": {"NAME": "test_nakuru"},
    }
    # The access log is written on its own connection, so a refused attempt
    # stays recorded even when the request's transaction rolls back
    # (NFR-008). Same database, same credentials.
    # The planner database (ADR-002): plans only. On test copies and in the
    # build it is a second database in the existing server, created by the
    # planner command as the existing schema owner. The defaults need no
    # new value in the build: the entry inherits the process role's login,
    # so it uses the same roles as the platform database (ADR-002), and it
    # has a database and test-database name of its own.
    planner = {
        **default,
        "HOST": env("NAKURU_DB_PLANNER_HOST", common["HOST"]),
        "PORT": env("NAKURU_DB_PLANNER_PORT", common["PORT"]),
        "NAME": env("NAKURU_DB_PLANNER_NAME", "nakuru_planner"),
        "TEST": {"NAME": "test_nakuru_planner"},
    }
    return {
        "default": default,
        "audit": {**default, "TEST": {"NAME": "test_nakuru"}},
        "planner": planner,
    }

LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Nairobi"  # East Africa Time; all day boundaries use it
USE_I18N = False
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 14 * 24 * 3600
SESSION_SAVE_EVERY_REQUEST = True
CSRF_COOKIE_HTTPONLY = True

# Session limits fixed by ADR-004 (not delegated).
PARTY_SESSION_IDLE_SECONDS = 12 * 3600
PARTY_SESSION_ABSOLUTE_SECONDS = 14 * 24 * 3600
KOMY_SESSION_ABSOLUTE_SECONDS = 12 * 3600

# The built-in admin may register only these configuration models, which
# hold no personal data (ADR-002, 04 back-office contract). A build test
# fails if anything else is registered (VER-102).
ADMIN_ALLOWLIST = {
    "orders.product",
    "farmers.noticeversion",
    "parties.termsversion",
    "privacy.reportdefinition",
}

# SMS. The adapter is the only boundary to an aggregator (ADR-005). No
# aggregator vendor is chosen until SPIKE-002; staging uses the stand-in.
SMS_ADAPTER = "apps.sms.standin.StandInAdapter"
SMS_WEBHOOK_TOKEN = env("NAKURU_SMS_WEBHOOK_TOKEN")
UPTIME_TOKEN = env("NAKURU_UPTIME_TOKEN")
SMS_WEBHOOK_ALLOWED_IPS = ["127.0.0.1"]
SMS_MAX_RETRIES = 3
SMS_RETRY_WINDOW_SECONDS = 30 * 60

# Keyed hash for phone lookups (05 Data concepts: phone lookup key).
PHONE_LOOKUP_KEY = env("NAKURU_PHONE_LOOKUP_KEY")

# Deletion ledger (ADR-007). Staging uses the stand-in store, a separate
# PostgreSQL database outside the application database.
LEDGER_ADAPTER = "apps.ledger.standin.StandInLedger"
LEDGER = {
    "HOST": env("NAKURU_DB_HOST", "localhost"),
    "PORT": env("NAKURU_DB_PORT", "5432"),
    "PRIMARY_DB": env("NAKURU_LEDGER_DB", "nakuru_ledger"),
    "COPY_DB": env("NAKURU_LEDGER_COPY_DB", "nakuru_ledger_copy"),
    "APP_USER": env("NAKURU_LEDGER_APP_USER"),
    "APP_PASSWORD": env("NAKURU_LEDGER_APP_PASSWORD"),
    "OWNER_USER": env("NAKURU_LEDGER_OWNER_USER"),
    "OWNER_PASSWORD": env("NAKURU_LEDGER_OWNER_PASSWORD"),
}

# Alerts go to komy by SMS and email (04 Observability). Payloads carry no
# personal data (ADR-003).
KOMY_ALERT_EMAIL = env("NAKURU_KOMY_ALERT_EMAIL", "komy-alerts@example.invalid")
KOMY_ALERT_PHONE = env("NAKURU_KOMY_ALERT_PHONE", "+254700000000")
DEFAULT_FROM_EMAIL = "platform@example.invalid"
KOMY_SUPPORT_NUMBER = env("NAKURU_KOMY_SUPPORT_NUMBER", "+254700000000")

# Application logs: no message bodies, phone numbers, phone hashes or farm
# data; internal ids only (04 Observability). Kept at most 5 days by the host journal (ADR-005).
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django.db.backends": {"level": "WARNING"}},
}

SECRET_KEY = env("NAKURU_SECRET_KEY", required=False) or "unset"
DEBUG = False
ALLOWED_HOSTS = []

# The picture company (TASK-048, ADR-021, ADR-022). No test copy holds a key:
# the key's default is empty, and an empty key means the gate gives "no key" in
# production and the picture stand-in answers everywhere else. The stand-in
# switch needs no value: unset, it is on off production and off in production;
# production startup refuses it set on.
PLANNER_PICTURE_CREDENTIAL = env("NAKURU_PLANNER_PICTURE_CREDENTIAL", "")
PLANNER_PICTURE_STANDIN = env("NAKURU_PLANNER_PICTURE_STANDIN")
# Every SMTP send gives up after 10 silent seconds (ADR-025, TASK-071).
EMAIL_TIMEOUT = 10
