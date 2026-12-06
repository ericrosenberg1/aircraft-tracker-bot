"""What leaves for Sentry on sentry-sdk 3, with the options sentry_setup.py ships.

This bot has no web server, so the tests cover two things. The options the SDK
resolves hold cookies, headers, query strings, request bodies, and the user off.
And a real event, sent through a transport that records envelopes with no
network, carries no ``request`` data and no ``user``, and ``logger.error`` and
``logger.exception`` still make events, which 3.x stops doing without
``LoggingIntegration(event_level=...)``.
"""

import json
import logging
import os
import sys

import pytest
import sentry_sdk
from sentry_sdk.transport import Transport

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sentry_setup  # noqa: E402

log = logging.getLogger("tests.sentry_data_collection")
log.setLevel(logging.INFO)

QUERY_MARKER = "query-marker-55de"
LOCAL_MARKER = "local-marker-c40e"


class Capture(Transport):
    def __init__(self):
        super().__init__({"dsn": None})
        self.envelopes = []

    def capture_envelope(self, envelope):
        self.envelopes.append(envelope)

    def items(self, *types):
        return [i for e in self.envelopes for i in e.items if i.type in types]

    def payloads(self):
        out = []
        for envelope in self.envelopes:
            for item in envelope.items:
                payload = item.payload.json
                if payload is None:
                    payload = json.loads(item.payload.get_bytes())
                out.append(payload)
        return out


@pytest.fixture
def capture():
    transport = Capture()
    sentry_setup.init_sentry(
        "https://public@o0.ingest.sentry.io/0", transport=transport
    )
    yield transport
    sentry_sdk.get_client().close()
    sentry_sdk.get_global_scope().set_client(None)


def test_resolved_options_hold_collection_off(capture):
    dc = sentry_sdk.get_client().options["data_collection"]
    assert dc["user_info"] is False
    assert dc["http_bodies"] == []
    assert dc["cookies"]["mode"] == "off"
    assert dc["http_headers"]["request"]["mode"] == "off"
    assert dc["url_query_params"]["mode"] == "off"
    assert dc["database_query_data"] is False


def test_event_has_no_request_user_cookies_headers_or_body(capture):
    log.error("plain error line")
    sentry_sdk.flush()
    event = capture.items("event")[0].payload.json
    assert "request" not in event
    assert not event.get("user")
    wire = json.dumps(capture.payloads(), default=str).lower()
    for key in ('"cookies"', '"headers"', '"query_string"'):
        assert key not in wire


def test_logger_error_and_exception_make_events(capture):
    log.error("plain error line")
    try:
        raise ValueError("kaboom")
    except ValueError:
        log.exception("exception line")
    sentry_sdk.flush()
    wire = json.dumps(capture.payloads(), default=str)
    assert "plain error line" in wire
    assert "exception line" in wire
    assert len(capture.items("event")) == 2


def test_info_logs_are_breadcrumbs_not_events_or_sentry_logs(capture):
    log.info("only an info line")
    log.error("then an error")
    sentry_sdk.flush()
    assert capture.items("log") == []
    assert len(capture.items("event")) == 1
    event = capture.items("event")[0].payload.json
    assert "only an info line" in [
        c.get("message") for c in event["breadcrumbs"]["values"]
    ]


def test_frame_locals_named_like_user_input_are_filtered(capture):
    """A `request` local serialises with its path and query string. The default
    denylist misses the name, so DATA_COLLECTION adds it."""

    def handler():
        request = f"GET /search?token={QUERY_MARKER}"  # noqa: F841
        password = LOCAL_MARKER  # noqa: F841
        raise RuntimeError("boom")

    try:
        handler()
    except RuntimeError:
        log.exception("handler failed")
    sentry_sdk.flush()
    wire = json.dumps(capture.payloads(), default=str)
    assert "handler failed" in wire
    assert QUERY_MARKER not in wire
    assert LOCAL_MARKER not in wire
