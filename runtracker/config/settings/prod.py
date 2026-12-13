import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa

DEBUG = False
if not SECRET_KEY or SECRET_KEY.startswith("change-me"):
    raise ImproperlyConfigured("Set a strong DJANGO_SECRET_KEY in the environment.")

PRODUCTION_HOST = "runner.webnestle.com"
PRODUCTION_ORIGIN = f"https://{PRODUCTION_HOST}"
ALLOWED_HOSTS = list(dict.fromkeys([*ALLOWED_HOSTS, PRODUCTION_HOST]))
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([*CSRF_TRUSTED_ORIGINS, PRODUCTION_ORIGIN]))
SITE_URL = os.getenv("SITE_URL", PRODUCTION_ORIGIN).rstrip("/")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

# File cache shared by local Passenger workers; use Redis when scaling across hosts.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": str(BASE_DIR / ".cache"),
    }
}
