"""
Maintenance mode — refuse every write while the database is being restored.

Set MAINTENANCE_MODE=true on Render (and on Vercel for the Next.js app) before
a restore (docs/BACKUP_AND_RESTORE.md in the FitLog repo). Reads keep
working; anything that could change data answers 503, so nothing is written
between the moment the backup was taken and the moment the restore finishes.
"""

from django.conf import settings
from django.http import JsonResponse

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class MaintenanceModeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.MAINTENANCE_MODE and request.method not in SAFE_METHODS:
            return JsonResponse(
                {"error": "FitLog is under maintenance. Please try again shortly."},
                status=503,
                headers={"Retry-After": "600"},
            )
        return self.get_response(request)
