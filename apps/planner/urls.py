"""Planner addresses (packet TASK-005): the two form roots and the fixed
per-language submit address, which carries the token in its body, never
in the address (ADR-005). The plan link, open, help, confirm and delete
addresses belong to TASK-006 and TASK-007. TASK-009 owns the front-page
link and the komy planner route.
"""
from django.urls import path

from apps.planner import views

urlpatterns = [
    path("sw/", views.form_page, {"lang": "sw"}, name="planner-form-sw"),
    path("en/", views.form_page, {"lang": "en"}, name="planner-form-en"),
    path("sw/submit/", views.submit, {"lang": "sw"}, name="planner-submit-sw"),
    path("en/submit/", views.submit, {"lang": "en"}, name="planner-submit-en"),
]
