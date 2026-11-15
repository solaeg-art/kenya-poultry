from django.apps import AppConfig


class DemoConfig(AppConfig):
    """Local demo helpers. Installed only by config.settings.demo."""

    name = "apps.demo"
    label = "demo"
