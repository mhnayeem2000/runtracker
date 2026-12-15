from django.urls import path

from . import views

app_name = "running"
urlpatterns = [
    path("", views.tracker, name="tracker"),
    path("activities/", views.activity_list, name="list"),
    path("activities/export.csv", views.export_history_csv, name="export_csv"),
    path("gear/", views.gear, name="gear"),
    path("gear/<int:pk>/delete/", views.gear_delete, name="gear_delete"),
    path("gear/<int:pk>/toggle-retired/", views.gear_toggle_retired, name="gear_toggle_retired"),
    path("routes/", views.routes_overview, name="routes"),
    path("activities/<uuid:pk>/", views.activity_detail, name="detail"),
    path("activities/<uuid:pk>/update/", views.activity_update, name="update"),
    path("activities/<uuid:pk>/delete/", views.activity_delete, name="delete"),
    path("activities/<uuid:pk>/export.gpx", views.export_gpx, name="export_gpx"),
]
