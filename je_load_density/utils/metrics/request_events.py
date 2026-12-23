"""One channel of finished requests, whichever engine sent them.

Exporters and run guards subscribe here instead of on ``locust.events.request``: every Locust
environment and the asyncio engine publish to it, and importing it does not load Locust.
"""

import sys
import threading
from collections.abc import Callable

from je_load_density.utils.logging.loggin_instance import load_density_logger

RequestListener = Callable[..., None]


class RequestEvents:
    """Call every listener with Locust's ``request`` event keywords.

    ``request_type``, ``name``, ``url``, ``response_time`` (ms), ``response_length``, ``exception``
    and ``start_time`` (epoch seconds) are always present. The asyncio engine adds ``status_code``;
    Locust adds ``response`` and ``context``. Listeners accept further keywords.
    """

    def __init__(self) -> None:
        self._listeners: tuple[RequestListener, ...] = ()
        self._lock = threading.Lock()

    @property
    def has_listeners(self) -> bool:
        """Let a publisher skip building an event nobody reads."""
        return bool(self._listeners)

    def subscribe(self, listener: RequestListener) -> None:
        """Add ``listener`` once; it hears every run in this process until it is removed."""
        _connect_loaded_locust()
        with self._lock:
            if listener not in self._listeners:
                self._listeners += (listener,)

    def unsubscribe(self, listener: RequestListener) -> None:
        """Remove ``listener``; removing one that is not subscribed does nothing."""
        with self._lock:
            self._listeners = tuple(known for known in self._listeners if known != listener)

    def publish(self, **event) -> None:
        """Deliver one finished request. A failing listener is logged and does not stop the others."""
        for listener in self._listeners:
            try:
                listener(**event)
            except Exception as error:
                # Listeners are user code that may raise anything; a broken exporter must not fail requests.
                load_density_logger.warning(f"request listener failed: {type(error).__name__}")


def _connect_loaded_locust() -> None:
    """Cover a caller's own Locust environment, which never goes through ``create_env``."""
    if "locust" in sys.modules:
        from je_load_density.wrapper.event import publish_hook  # noqa: F401 - registers the publisher


request_events = RequestEvents()
