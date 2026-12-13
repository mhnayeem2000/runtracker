from django.urls import path

from . import views

app_name = "dashboard"
urlpatterns = [
    path("", views.home, name="home"),
    path("platform/", views.platform_admin, name="platform"),
    path("platform/users/<int:user_id>/toggle/", views.toggle_user, name="toggle_user"),
]
