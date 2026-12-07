from django.contrib import admin
from django.urls import include, path

from apps.ops import views as ops_views
from apps.planner import backoffice as planner_backoffice
from apps.sms import views as sms_views

urlpatterns = [
    path("config-admin/", admin.site.urls),
    path("sms/webhook/<str:token>/", sms_views.webhook, name="sms-webhook"),
    path("health/", ops_views.health, name="health"),
    path("ops/uptime/<str:token>/", ops_views.uptime_result, name="uptime-result"),
    path("learn/", include("apps.content.urls")),
    path("komy/content/", include("apps.content.backoffice_urls")),
    path("komy/planner/", planner_backoffice.counts, name="komy-planner"),
    path("planner/", include("apps.planner.urls")),
    path("", include("apps.web.urls")),
]
