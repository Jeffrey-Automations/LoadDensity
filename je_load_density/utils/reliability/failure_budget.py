"""
Sliding-window failure budget / circuit breaker.

Watches the requests of either engine and tracks the share of failed ones in a rolling window.
Once the rate exceeds the threshold and the window holds enough samples, the running test is
stopped and ``start_test`` raises :class:`CircuitOpenError`.
"""

import collections
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Deque, Iterable, Optional

from je_load_density.utils.reliability.run_control import (
    RequestSample,
    RunAbortedError,
    abort_active_runs,
    install_guard,
    remove_guard,
)


class CircuitOpenError(RunAbortedError, RuntimeError):
    """Raised when the failure budget trips."""


@dataclass
class FailureBudget:
    threshold: float = 0.05
    window_seconds: float = 30.0
    min_samples: int = 50
    _events: Deque[tuple] = field(default_factory=collections.deque)
    _failures: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _tripped: bool = False
    _on_trip: Optional[Callable[[], None]] = None

    def record(self, failed: bool, now: Optional[float] = None) -> None:
        timestamp = now if now is not None else time.monotonic()
        with self._lock:
            self._events.append((timestamp, bool(failed)))
            self._failures += bool(failed)
            self._evict(timestamp)

    def _evict(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._events and self._events[0][0] < cutoff:
            self._failures -= self._events.popleft()[1]

    def failure_rate(self, now: Optional[float] = None) -> float:
        timestamp = now if now is not None else time.monotonic()
        with self._lock:
            self._evict(timestamp)
            return self._failures / len(self._events) if self._events else 0.0

    def sample_count(self) -> int:
        with self._lock:
            return len(self._events)

    def is_breached(self, now: Optional[float] = None) -> bool:
        if self.sample_count() < self.min_samples:
            return False
        return self.failure_rate(now=now) > self.threshold

    def trip(self) -> None:
        self._tripped = True

    @property
    def tripped(self) -> bool:
        return self._tripped

    def reset(self) -> None:
        """Start a run with an empty window and a closed circuit."""
        with self._lock:
            self._events.clear()
            self._failures = 0
        self._tripped = False

    def observe(self, samples: Iterable[RequestSample]) -> None:
        """Record finished requests; stop the run the first time the budget is exceeded."""
        if self._tripped:
            return
        for sample in samples:
            self.record(sample.failed)
        if self.is_breached():
            self.trip()
            self._stop_run()

    def _stop_run(self) -> None:
        if self._on_trip is not None:
            self._on_trip()
            return
        abort_active_runs(CircuitOpenError(
            f"failure rate {self.failure_rate():.1%} over the last {self.window_seconds:g} s "
            f"exceeded the budget of {self.threshold:.1%}"
        ))


_INSTALLED: Optional[FailureBudget] = None


def install_failure_budget(
    threshold: float = 0.05,
    window_seconds: float = 30.0,
    min_samples: int = 50,
    runner_quit_callback: Optional[Callable[[], None]] = None,
) -> FailureBudget:
    """
    Stop a run whose sliding-window failure rate exceeds ``threshold``.

    The budget starts afresh with each run and stays installed until it is removed. With
    ``runner_quit_callback`` the callback is called once per run instead, and stopping the
    run is up to it.
    """
    global _INSTALLED
    uninstall_failure_budget()
    budget = FailureBudget(threshold=threshold,
                            window_seconds=window_seconds,
                            min_samples=min_samples,
                            _on_trip=runner_quit_callback)
    install_guard(budget)
    _INSTALLED = budget
    return budget


def uninstall_failure_budget() -> None:
    global _INSTALLED
    if _INSTALLED is not None:
        remove_guard(_INSTALLED)
    _INSTALLED = None


def current_budget() -> Optional[FailureBudget]:
    return _INSTALLED
