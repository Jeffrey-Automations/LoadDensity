"""Deliver the asyncio engine's request events to listeners that may block."""

import asyncio
import queue
import sys
import threading

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.metrics.request_events import request_events

_QUEUE_LIMIT = 100_000
_DRAIN_SECONDS = 5.0


def _threads_are_greenlets() -> bool:
    """Tell whether gevent replaced ``threading``: such a thread never runs while asyncio owns the process."""
    monkey = sys.modules.get("gevent.monkey")
    return monkey is not None and monkey.is_module_patched("threading")


class EventPump:
    """Hand events to a thread, so an exporter that waits on the network cannot delay requests.

    The queue is bounded. When listeners fall that far behind, later events are dropped and
    counted instead of filling memory. In a process where gevent replaced ``threading`` the
    listeners are called in place.
    """

    def __init__(self, limit: int = _QUEUE_LIMIT) -> None:
        self.dropped = 0
        self._queue: queue.Queue = queue.Queue(maxsize=limit)
        self._thread: threading.Thread | None = None

    def publish(self, entry: dict, error: Exception | None) -> None:
        """Queue one measured attempt; does nothing while nobody listens."""
        if not request_events.has_listeners:
            return
        event = {
            "request_type": entry["Method"],
            "name": entry["name"],
            "url": entry["test_url"],
            "response_time": entry["response_time_ms"],
            "response_length": entry["response_length"],
            "exception": error,
            "start_time": entry["start_time"],
            "status_code": entry["status_code"],
        }
        if _threads_are_greenlets():
            request_events.publish(**event)
            return
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="loaddensity-events", daemon=True)
            self._thread.start()
        try:
            self._queue.put_nowait(event)
        except queue.Full:
            self.dropped += 1

    def _run(self) -> None:
        while (event := self._queue.get()) is not None:
            request_events.publish(**event)

    async def close(self) -> None:
        """Let listeners finish the queue for a bounded time, then report what they missed."""
        if self._thread is not None:
            deadline = asyncio.get_running_loop().time() + _DRAIN_SECONDS
            while not self._queue.empty() and asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(0.01)
            missed = self._abandon_backlog()
            await asyncio.to_thread(self._thread.join, 1.0)
            self.dropped += missed
        if self.dropped:
            load_density_logger.warning(f"{self.dropped} request events were not delivered: listeners were too slow")

    def _abandon_backlog(self) -> int:
        missed = 0
        while True:
            try:
                self._queue.get_nowait()
                missed += 1
            except queue.Empty:
                self._queue.put(None)
                return missed
