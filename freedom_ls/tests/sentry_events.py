"""Capture the events Sentry would send, locals included, to check what they hold."""

from collections.abc import Iterator
from contextlib import contextmanager

import sentry_sdk
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport


class _ListTransport(Transport):
    def __init__(self, events: list[dict[str, object]]) -> None:
        super().__init__()
        self.events = events

    def capture_envelope(self, envelope: Envelope) -> None:
        for item in envelope.items:
            if item.type == "event":
                self.events.append(item.payload.json)


@contextmanager
def sentry_events() -> Iterator[list[dict[str, object]]]:
    events: list[dict[str, object]] = []
    sentry_sdk.init(
        dsn="https://key@example.com/1",
        transport=_ListTransport(events),
        send_default_pii=True,
        include_local_variables=True,
    )
    try:
        yield events
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.init()
