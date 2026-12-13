"""Small cache-based rate limiter for HTML views (DRF has its own throttles)."""
import functools

from django.core.cache import cache
from django.http import HttpResponse


def client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def ratelimit(scope: str, limit: int, window: int, methods=("POST",)):
    def deco(view):
        @functools.wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method in methods:
                key = f"rl:{scope}:{client_ip(request)}"
                cache.add(key, 0, window)
                try:
                    count = cache.incr(key)
                except ValueError:
                    cache.set(key, 1, window)
                    count = 1
                if count > limit:
                    return HttpResponse("Too many attempts. Please wait and try again.", status=429)
            return view(request, *args, **kwargs)

        return wrapper

    return deco
