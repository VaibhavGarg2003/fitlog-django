"""
Brute-force protection for the Django admin login.

The admin is off in production unless DJANGO_ADMIN_ENABLED is set. When it
is on, it sits on the public internet with a username/password form, so each
client IP gets ADMIN_LOGIN_ATTEMPTS_PER_WINDOW login POSTs per
ADMIN_LOGIN_WINDOW_SECONDS; past that it answers 429 until the window ends.

The counter lives in Django's cache (per process — one process on Render).
A restart resets it, which is acceptable for a rate limit on a rarely used page.
"""

from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse


def _client_ip(request) -> str:
    # Render's proxy puts the real client first in X-Forwarded-For.
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "unknown")


def throttle_admin_login(login_view):
    @wraps(login_view)
    def wrapped(request, *args, **kwargs):
        if request.method == "POST":
            key = f"admin-login:{_client_ip(request)}"
            window = settings.ADMIN_LOGIN_WINDOW_SECONDS
            cache.add(key, 0, timeout=window)
            attempts = cache.incr(key)
            if attempts > settings.ADMIN_LOGIN_ATTEMPTS_PER_WINDOW:
                return HttpResponse(
                    "Too many login attempts. Try again in 15 minutes.",
                    status=429,
                    headers={"Retry-After": str(window)},
                )
        return login_view(request, *args, **kwargs)

    return wrapped
