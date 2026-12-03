"""Reader routes for the learning section (T-001 spike)."""
from django.urls import path

from apps.content import views

urlpatterns = [
    path("sw/", views.reader, {"lang": "sw"}, name="content-reader-sw"),
    path("en/", views.reader, {"lang": "en"}, name="content-reader-en"),
]
