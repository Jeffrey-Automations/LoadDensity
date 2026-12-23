"""Pass Locust's request events on to exporters, guards and scenarios; importing this registers it."""

from locust import events

from je_load_density.utils.metrics.request_events import request_events
from je_load_density.wrapper.event.step_outcome import note_request


@events.request.add_listener
def publish_request(**event) -> None:
    """Forward one Locust request event unchanged."""
    note_request(event.get("exception"))
    request_events.publish(**event)
