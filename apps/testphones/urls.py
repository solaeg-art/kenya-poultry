from django.urls import path

from apps.testphones import views

urlpatterns = [path("", views.phones_page, name="test-phones")]
