"""Hosted staging settings (config.settings.hosted_staging): HTTPS only,
secure cookies, the host's web address required, and still a staging
environment on the stand-ins. Each case loads the settings in a separate
process, as the host would. Made-up values only."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PRINT = (
    "import json, django; django.setup(); from django.conf import settings as s; "
    "print(json.dumps({k: getattr(s, k) for k in ['ENVIRONMENT', 'DEBUG', 'ALLOWED_HOSTS', 'CSRF_TRUSTED_ORIGINS', "
    "'SESSION_COOKIE_SECURE', 'CSRF_COOKIE_SECURE', 'SECURE_SSL_REDIRECT', 'SECURE_REDIRECT_EXEMPT', "
    "'SECURE_PROXY_SSL_HEADER', 'SECURE_HSTS_SECONDS', 'SMS_ADAPTER', 'LEDGER_ADAPTER', 'SECRET_KEY', 'ROOT_URLCONF']}))"
)


def load(**overrides):
    env = {k: v for k, v in os.environ.items() if not k.startswith("NAKURU_ALLOWED_HOSTS")}
    env.update({"DJANGO_SETTINGS_MODULE": "config.settings.hosted_staging", "NAKURU_PROCESS": "web",
                "NAKURU_ENV_FILE": "/nonexistent", **overrides})
    env = {k: v for k, v in env.items() if v is not None}
    return subprocess.run([sys.executable, "-c", PRINT], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)


BASE = {"NAKURU_ALLOWED_HOSTS": "test.example.org", "NAKURU_SECRET_KEY": "made-up-test-key",
        "NAKURU_TEST_PHONES_PASSWORD": "made-up-test-phones-pw"}


def test_https_only_secure_cookies_and_still_staging_on_the_stand_ins():
    proc = load(**BASE)
    assert proc.returncode == 0, proc.stderr[-2000:]
    s = json.loads(proc.stdout.strip().splitlines()[-1])
    assert s["ENVIRONMENT"] == "staging" and s["DEBUG"] is False
    assert s["ALLOWED_HOSTS"] == ["test.example.org"]
    assert s["CSRF_TRUSTED_ORIGINS"] == ["https://test.example.org"]
    assert s["SESSION_COOKIE_SECURE"] and s["CSRF_COOKIE_SECURE"] and s["SECURE_SSL_REDIRECT"]
    assert s["SECURE_REDIRECT_EXEMPT"] == [r"^health/$"]
    assert s["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]
    assert 0 < s["SECURE_HSTS_SECONDS"] <= 86400
    assert "standin" in s["LEDGER_ADAPTER"]
    assert s["SECRET_KEY"] == "made-up-test-key"


def test_refuses_to_start_without_the_web_address():
    proc = load(**{**BASE, "NAKURU_ALLOWED_HOSTS": None})
    assert proc.returncode != 0 and "NAKURU_ALLOWED_HOSTS is required" in proc.stderr


def test_refuses_to_start_without_a_secret_key():
    proc = load(**{**BASE, "NAKURU_SECRET_KEY": ""})
    assert proc.returncode != 0 and "NAKURU_SECRET_KEY is required" in proc.stderr


def test_several_addresses_each_trusted_for_forms():
    proc = load(**{**BASE, "NAKURU_ALLOWED_HOSTS": "test.example.org, www.test.example.org"})
    assert proc.returncode == 0, proc.stderr[-2000:]
    s = json.loads(proc.stdout.strip().splitlines()[-1])
    assert s["CSRF_TRUSTED_ORIGINS"] == ["https://test.example.org", "https://www.test.example.org"]


def test_test_phones_are_switched_on_and_need_a_long_password():
    proc = load(**BASE)
    s = json.loads(proc.stdout.strip().splitlines()[-1])
    assert s["SMS_ADAPTER"] == "apps.testphones.adapter.TestPhoneAdapter"
    assert s["ROOT_URLCONF"] == "config.urls_hosted_staging"
    short = load(**{**BASE, "NAKURU_TEST_PHONES_PASSWORD": "too-short"})
    assert short.returncode != 0 and "at least 16 characters" in short.stderr
    missing = load(**{**BASE, "NAKURU_TEST_PHONES_PASSWORD": None})
    assert missing.returncode != 0 and "NAKURU_TEST_PHONES_PASSWORD is required" in missing.stderr
