from django.urls import include, path

urlpatterns = [
    path("", include("apps.accounts.api_urls")),
    path("", include("apps.running.api.urls")),
    path("", include("apps.dashboard.api_urls")),
    path("", include("apps.groups.api_urls")),
]
