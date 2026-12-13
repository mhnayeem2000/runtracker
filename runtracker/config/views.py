from django.conf import settings
from django.http import FileResponse
from django.views.decorators.http import require_GET


@require_GET
def service_worker(request):
    worker = settings.BASE_DIR / "static" / "service-worker.js"
    response = FileResponse(worker.open("rb"), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


@require_GET
def web_manifest(request):
    manifest = settings.BASE_DIR / "static" / "manifest.webmanifest"
    response = FileResponse(manifest.open("rb"), content_type="application/manifest+json")
    response["Cache-Control"] = "no-cache"
    return response
