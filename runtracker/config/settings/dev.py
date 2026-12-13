from .base import *  # noqa

DEBUG = True
SECRET_KEY = SECRET_KEY or "dev-insecure-key-do-not-use-in-production"
CORS_ALLOWED_ORIGINS = CORS_ALLOWED_ORIGINS or ["http://localhost:3000"]
