"""
What a Django error report may contain (Sentry before_send hook).

Request bodies here are share snapshots and chat relay events; headers carry
bearer tokens; query strings can name things. None of that is needed to fix
a bug, so it is removed before the event leaves the server. The error, its
stack trace and the route path remain.
"""


def scrub_event(event, hint):
    event.pop("user", None)
    request = event.get("request")
    if isinstance(request, dict):
        for key in ("data", "headers", "cookies", "query_string", "env"):
            request.pop(key, None)
        url = request.get("url")
        if isinstance(url, str):
            request["url"] = url.split("?", 1)[0].split("#", 1)[0]
    return event
