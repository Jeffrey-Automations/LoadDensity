"""Publish Locust's request events to the engine-neutral channel; importing this registers it."""

from locust import events

from je_load_density.utils.metrics.request_events import request_events


@events.request.add_listener
def publish_request(**event) -> None:
    """Forward one Locust request event unchanged."""
    request_events.publish(**event)
