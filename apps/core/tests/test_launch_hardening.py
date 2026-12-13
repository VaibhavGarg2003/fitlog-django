"""Launch-audit hardening: health HEAD, JWT issuer, admin gate, Sentry scrub."""

import pytest
from django.test import override_settings
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from apps.core.sentry_scrub import scrub_event
from apps.core.tests.test_authentication import auth, make_request, make_token  # noqa: F401

ISSUER = "https://example.supabase.co/auth/v1"


def test_healthz_answers_head():
    assert APIClient().head("/api/healthz").status_code == 200


@override_settings(SUPABASE_JWT_ISSUER=ISSUER)
def test_token_from_the_right_issuer_is_accepted(auth):  # noqa: F811
    user, _ = auth.authenticate(make_request(make_token(iss=ISSUER)))
    assert user.id


@override_settings(SUPABASE_JWT_ISSUER=ISSUER)
def test_token_from_another_issuer_is_refused(auth):  # noqa: F811
    with pytest.raises(AuthenticationFailed):
        auth.authenticate(
            make_request(make_token(iss="https://other.supabase.co/auth/v1"))
        )


@override_settings(SUPABASE_JWT_ISSUER=ISSUER)
def test_token_without_issuer_is_refused(auth):  # noqa: F811
    with pytest.raises(AuthenticationFailed):
        auth.authenticate(make_request(make_token()))


def test_admin_login_is_rate_limited_per_ip(settings):
    from django.core.cache import cache
    from django.http import HttpResponse
    from django.test import RequestFactory

    from apps.core.admin_throttle import throttle_admin_login

    cache.clear()
    settings.ADMIN_LOGIN_ATTEMPTS_PER_WINDOW = 3
    view = throttle_admin_login(lambda request: HttpResponse("login form"))
    factory = RequestFactory()

    def attempt(ip):
        return view(factory.post("/admin/login/", HTTP_X_FORWARDED_FOR=ip)).status_code

    assert [attempt("1.1.1.1") for _ in range(3)] == [200, 200, 200]
    assert attempt("1.1.1.1") == 429
    assert attempt("2.2.2.2") == 200  # other people are unaffected
    # Viewing the form (GET) never counts.
    assert view(factory.get("/admin/login/")).status_code == 200


@pytest.mark.django_db
def test_admin_is_absent_unless_enabled(settings):
    import importlib

    import config.urls

    settings.DJANGO_ADMIN_ENABLED = False
    importlib.reload(config.urls)
    try:
        with override_settings(ROOT_URLCONF="config.urls"):
            assert APIClient().get("/admin/login/").status_code == 404
    finally:
        settings.DJANGO_ADMIN_ENABLED = True
        importlib.reload(config.urls)


def test_sentry_events_lose_bodies_headers_and_query():
    event = {
        "user": {"id": "u1"},
        "request": {
            "url": "https://x.onrender.com/api/share-links/abc?token=1",
            "data": '{"exercises": []}',
            "headers": {"Authorization": "Bearer secret"},
            "cookies": {"sessionid": "x"},
            "query_string": "token=1",
        },
    }
    scrubbed = scrub_event(event, None)
    assert "user" not in scrubbed
    assert scrubbed["request"] == {"url": "https://x.onrender.com/api/share-links/abc"}


def test_issuer_setting_follows_supabase_url():
    from django.conf import settings as live

    if live.SUPABASE_URL:
        assert live.SUPABASE_JWT_ISSUER == f"{live.SUPABASE_URL}/auth/v1"
    else:
        assert live.SUPABASE_JWT_ISSUER == ""


@pytest.mark.django_db
def test_maintenance_mode_refuses_everything_but_health(settings):
    from apps.sharing.models import ShareLink

    settings.MAINTENANCE_MODE = True
    client = APIClient()
    assert client.post("/api/share-links/", {}, format="json").status_code == 503
    # Reads too: opening a shared plan would count a view (a write).
    link = ShareLink.objects.create(
        owner_user_id="o", kind=ShareLink.Kind.WORKOUT_TEMPLATE, title="t", payload={}
    )
    assert client.get(f"/api/share-links/{link.slug}").status_code == 503
    link.refresh_from_db()
    assert link.view_count == 0
    assert client.get("/api/healthz").status_code == 200


def test_supabase_url_tolerates_whitespace_and_trailing_slash(monkeypatch):
    import importlib

    import config.settings.base as base

    monkeypatch.setenv("SUPABASE_URL", " https://example.supabase.co/ \n")
    reloaded = importlib.reload(base)
    try:
        assert reloaded.SUPABASE_URL == "https://example.supabase.co"
        assert reloaded.SUPABASE_JWT_ISSUER == "https://example.supabase.co/auth/v1"
    finally:
        monkeypatch.delenv("SUPABASE_URL")
        importlib.reload(base)
