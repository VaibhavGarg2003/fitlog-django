"""
Sentry for the Django service — errors only, and nothing personal.

`data_collection` is the SDK's current privacy switchboard (it replaces the
old send_default_pii / include_local_variables options, which SDK 2.78
deprecates and 3.x rejects). Every setting below turns a kind of data OFF:

  user_info              no user identity or IP address
  cookies, http_headers  no cookies or request headers (bearer tokens)
  http_bodies            no request bodies (share snapshots, relay events)
  url_query_params       no query strings
  stack_frame_variables  no local variables from crashing frames — a view's
                         locals can hold a workout or a relay payload
                         (Codex review, launch round 1)
  database_query_data    no SQL parameters

plus traces_sample_rate=0 (no performance spans) and before_send=scrub_event
as a final strip of request data.
"""

import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

from apps.core.sentry_scrub import scrub_event

OFF = {"mode": "off"}

DATA_COLLECTION = {
    "user_info": False,
    "cookies": OFF,
    "http_headers": {"request": OFF},
    "http_bodies": [],
    "url_query_params": OFF,
    "stack_frame_variables": False,
    "database_query_data": False,
    "gen_ai": {"inputs": False, "outputs": False},
}


def init_sentry(dsn: str, environment: str, transport=None) -> None:
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        integrations=[DjangoIntegration()],
        data_collection=DATA_COLLECTION,
        traces_sample_rate=0.0,
        before_send=scrub_event,
        transport=transport,
    )
