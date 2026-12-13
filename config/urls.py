"""Root URL configuration — explicit routing (vs Next.js file-based)."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.core.admin_throttle import throttle_admin_login

urlpatterns = [
    path("api/", include("apps.core.urls")),
    path("api/share-links/", include("apps.sharing.urls")),
    path("", include("apps.chat.urls")),
]

# The admin is a public password form; it exists only when deliberately
# enabled (DJANGO_ADMIN_ENABLED), and its login is rate-limited per IP.
if settings.DJANGO_ADMIN_ENABLED:
    admin.site.login = throttle_admin_login(admin.site.login)
    urlpatterns.insert(0, path("admin/", admin.site.urls))
