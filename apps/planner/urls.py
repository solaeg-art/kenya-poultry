"""Planner addresses (packet TASK-005): the two form roots and the fixed
per-language submit address, which carries the token in its body, never
in the address (ADR-005). TASK-008 adds the private link, the open and
help addresses and the catch-all; TASK-027 adds confirm; TASK-030 adds delete.
TASK-009 owns the front-page
link and the komy planner route.
"""
from django.urls import path, re_path

from apps.planner import views

urlpatterns = [
    path("sw/", views.form_page, {"lang": "sw"}, name="planner-form-sw"),
    path("en/", views.form_page, {"lang": "en"}, name="planner-form-en"),
    path("sw/submit/", views.submit, {"lang": "sw"}, name="planner-submit-sw"),
    path("en/submit/", views.submit, {"lang": "en"}, name="planner-submit-en"),
    # TASK-008: the private link (GET) and the two fixed POST addresses
    # that carry the token in the body.
    re_path(r"^(?P<lang>sw|en)/p/(?P<token>[^/]+)/$", views.link_page, name="planner-link"),
    path("sw/open/", views.open_plan, {"lang": "sw"}, name="planner-open-sw"),
    path("en/open/", views.open_plan, {"lang": "en"}, name="planner-open-en"),
    path("sw/help/", views.help_plan, {"lang": "sw"}, name="planner-help-sw"),
    path("en/help/", views.help_plan, {"lang": "en"}, name="planner-help-en"),
    # TASK-027: Confirm, a fixed POST address that carries the token in the body.
    path("sw/confirm/", views.confirm_plan, {"lang": "sw"}, name="planner-confirm-sw"),
    path("en/confirm/", views.confirm_plan, {"lang": "en"}, name="planner-confirm-en"),
    # TASK-030: "Delete my plan now": ask for confirmation, then delete; both
    # fixed POST addresses that carry the token in the body.
    path("sw/delete/", views.delete_ask, {"lang": "sw"}, name="planner-delete-sw"),
    path("en/delete/", views.delete_ask, {"lang": "en"}, name="planner-delete-en"),
    path("sw/delete/confirm/", views.delete_confirmed, {"lang": "sw"},
         name="planner-delete-confirm-sw"),
    path("en/delete/confirm/", views.delete_confirmed, {"lang": "en"},
         name="planner-delete-confirm-en"),
    # TASK-052: "Show pictures", a fixed POST address with the token in the
    # body (it shows the plan and counts as a visit, as "Open my plan" does),
    # and the picture address: any text after pic/, always 200.
    path("sw/show/", views.open_plan, {"lang": "sw"}, name="planner-show-sw"),
    path("en/show/", views.open_plan, {"lang": "en"}, name="planner-show-en"),
    re_path(r"^pic/(?P<key>[\s\S]*)$", views.picture, name="planner-picture"),
    # Every other path under /planner/ (including /planner/ itself), any
    # method, answers the same fixed page. Keep this entry last.
    re_path(r"^.*$", views.unmatched, name="planner-unmatched"),
]
