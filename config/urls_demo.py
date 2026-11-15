"""URLs for the local demo only (config.settings.demo): the normal URLs
plus the demo phone page."""
from django.urls import include, path

from config.urls import urlpatterns as platform_urls

urlpatterns = [path("demo/", include("apps.demo.urls")), *platform_urls]
