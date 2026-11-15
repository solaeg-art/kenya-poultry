from django.urls import path

from apps.demo import views

urlpatterns = [path("phones/", views.phones, name="demo-phones")]
