"""
Sentry really starts with our options, and a real captured event carries no
local variables, request body, headers or query string.

Uses an in-memory transport: nothing leaves the machine.
"""

import sentry_sdk
from sentry_sdk.transport import Transport

from apps.core.sentry_setup import init_sentry


class MemoryTransport(Transport):
    def __init__(self, options=None):
        super().__init__(options)
        self.envelopes = []

    def capture_envelope(self, envelope):
        self.envelopes.append(envelope)


def _events(transport):
    for envelope in transport.envelopes:
        for item in envelope.items:
            if item.type == "event":
                yield item.payload.json


def test_sentry_initialises_and_captured_events_hold_no_personal_data():
    transport = MemoryTransport()
    init_sentry("https://public@o0.ingest.sentry.io/0", "test", transport=transport)
    try:

        # Built at runtime so the value never appears in this file's source:
        # Sentry legitimately attaches a few source lines around each frame,
        # and a literal here would show up there rather than as captured data.
        secret = "-".join(["Squat", str(40 * 3), "reps", str(3 + 4)])

        def crash():
            secret_workout = {"exercises": [secret], "weight_kg": 77.25 + 4}  # noqa: F841
            raise ValueError("boom")

        try:
            crash()
        except ValueError as error:
            sentry_sdk.capture_exception(error)
        sentry_sdk.flush()

        events = list(_events(transport))
        assert events, "Sentry captured nothing — init must have failed"
        serialized = str(events)
        assert secret not in serialized
        assert "81.25" not in serialized
        for frame in events[0]["exception"]["values"][0]["stacktrace"]["frames"]:
            assert "vars" not in frame
    finally:
        sentry_sdk.init(dsn=None)  # switch the SDK back off for other tests
