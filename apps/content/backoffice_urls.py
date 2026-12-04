"""The content back office's own addresses, mounted at /komy/content/ by
the routing line in config/urls.py (packet TASK-002). A separate file so
the reader routes in apps/content/urls.py stay untouched."""
from django.urls import path

from apps.content import backoffice

urlpatterns = [
    path("", backoffice.item_list, name="content-backoffice-list"),
    path("new/", backoffice.item_new, name="content-backoffice-new"),
    path("<uuid:item_id>/", backoffice.item_edit, name="content-backoffice-edit"),
    path("<uuid:item_id>/preview/<str:lang>/", backoffice.item_preview, name="content-backoffice-preview"),
    # packet TASK-003 (owner's answer to open question 5): the approval
    # page (GET) and approve action (POST) at /approve/, withdrawal
    # (POST only) at /withdraw/.
    path("<uuid:item_id>/approve/", backoffice.item_approval, name="content-backoffice-approval"),
    path("<uuid:item_id>/withdraw/", backoffice.item_withdraw, name="content-backoffice-withdraw"),
]
