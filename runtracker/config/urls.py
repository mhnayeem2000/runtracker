from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from .views import service_worker, web_manifest

urlpatterns = [
    path("service-worker.js", service_worker, name="service_worker"),
    path("manifest.webmanifest", web_manifest, name="web_manifest"),
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("run/", include("apps.running.urls")),
    path("shop/", include("apps.store.urls")),
    path("groups/", include("apps.groups.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("achievements/", include("apps.achievements.urls")),
    path("api/v1/", include("config.api_urls")),
    path("", include("apps.dashboard.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
