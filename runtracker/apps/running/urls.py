from django.urls import path

from . import views

app_name = "running"
urlpatterns = [
    path("", views.tracker, name="tracker"),
    path("activities/", views.activity_list, name="list"),
    path("routes/", views.routes_overview, name="routes"),
    path("activities/<uuid:pk>/", views.activity_detail, name="detail"),
    path("activities/<uuid:pk>/update/", views.activity_update, name="update"),
    path("activities/<uuid:pk>/delete/", views.activity_delete, name="delete"),
    path("activities/<uuid:pk>/export.gpx", views.export_gpx, name="export_gpx"),
]
