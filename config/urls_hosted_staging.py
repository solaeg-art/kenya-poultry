"""URLs for hosted staging only (config.settings.hosted_staging): the normal
URLs plus the password-protected test-phones page."""
from django.urls import include, path

from config.urls import urlpatterns as platform_urls

urlpatterns = [path("test-phones/", include("apps.testphones.urls")), *platform_urls]
