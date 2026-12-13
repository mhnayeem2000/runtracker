from django.urls import path

from . import views

app_name = "notifications"
urlpatterns = [
    path("", views.listing, name="list"),
    path("read/", views.mark_all_read, name="read_all"),
]
