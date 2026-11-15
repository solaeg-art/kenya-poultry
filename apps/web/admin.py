"""Remove admin registrations that third-party apps add, so the admin holds
only the allow-listed configuration models (ADR-002, VER-102). This app is
last in INSTALLED_APPS, so its admin module runs after theirs."""
from django.contrib import admin
from django.contrib.auth.models import Group
from django_otp.plugins.otp_totp.models import TOTPDevice

for model in (Group, TOTPDevice):
    if admin.site.is_registered(model):
        admin.site.unregister(model)
