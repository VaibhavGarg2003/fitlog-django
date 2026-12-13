"""
Maintenance mode — this service stops touching the database during a restore.

Set MAINTENANCE_MODE=true on Render (and on Vercel for the Next.js app) before
a restore (docs/BACKUP_AND_RESTORE.md in the FitLog repo). EVERY request is
answered 503 except the liveness check — reads included, because some reads
write (opening a shared plan counts a view; Codex review, launch round 2).
WebSocket admission is refused too (apps.chat.consumers): it consumes a
ticket row.
"""

from django.conf import settings
from django.http import JsonResponse

ALWAYS_OPEN = {"/api/healthz", "/api/chat/healthz"}


class MaintenanceModeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.MAINTENANCE_MODE and request.path not in ALWAYS_OPEN:
            return JsonResponse(
                {"error": "FitLog is under maintenance. Please try again shortly."},
                status=503,
                headers={"Retry-After": "600"},
            )
        return self.get_response(request)
