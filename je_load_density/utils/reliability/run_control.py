"""Let guards watch the requests of a running test and stop it before its planned end."""

import threading
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, NamedTuple, Protocol

from je_load_density.utils.exception.exceptions import LoadDensityTestException
from je_load_density.utils.metrics.request_events import request_events


class RunAbortedError(LoadDensityTestException):
    """A guard stopped the load test; the records made until then are kept."""


class RequestSample(NamedTuple):
    """What a guard needs to know about one finished request."""

    name: str
    latency_ms: float
    failed: bool


class Guard(Protocol):
    """Judge the requests of the current run and call :func:`abort_active_runs` to stop it."""

    def reset(self) -> None:
        """Forget the previous run."""

    def observe(self, samples: Iterable[RequestSample]) -> None:
        """Take in finished requests, in the order they are reported."""


class RunControl:
    """The stop request of one run; its engine polls :attr:`aborted`."""

    def __init__(self) -> None:
        self.error: RunAbortedError | None = None

    @property
    def aborted(self) -> bool:
        return self.error is not None

    def raise_if_aborted(self) -> None:
        """Raise the guard's error once the engine has cleaned up."""
        if self.error is not None:
            raise self.error


_lock = threading.Lock()
_active: list[RunControl] = []
_guards: list[Guard] = []


def _observe_request(name=None, response_time=None, exception=None, **_event) -> None:
    observe_samples([RequestSample(str(name), float(response_time or 0), exception is not None)])


def install_guard(guard: Guard) -> None:
    """Watch every run of either engine with ``guard`` until it is removed."""
    with _lock:
        _guards.append(guard)
    request_events.subscribe(_observe_request)


def remove_guard(guard: Guard) -> None:
    """Stop watching with ``guard``; removing one that is not installed does nothing."""
    with _lock:
        if guard in _guards:
            _guards.remove(guard)
        idle = not _guards
    if idle:
        request_events.unsubscribe(_observe_request)


def abort_active_runs(error: RunAbortedError) -> int:
    """Ask every active run to stop and raise ``error``; the first reason given to a run wins."""
    with _lock:
        for control in _active:
            if control.error is None:
                control.error = error
        return len(_active)


@contextmanager
def controlled_run() -> Iterator[RunControl]:
    """Register one run for its whole life. Guards start afresh when no other run is active."""
    control = RunControl()
    with _lock:
        guards = () if _active else tuple(_guards)
        _active.append(control)
    for guard in guards:
        guard.reset()
    try:
        yield control
    finally:
        with _lock:
            _active.remove(control)


def observe_samples(samples: list[RequestSample]) -> None:
    """Show guards requests that another process made."""
    for guard in tuple(_guards):
        guard.observe(samples)


def observe_worker_report(data: Mapping[str, Any], **_event) -> None:
    """Feed guards on a Locust master, which sees statistics from its workers instead of requests.

    A report gives latencies as counted buckets and the failures as a number, so which latency
    belonged to a failed request is unknown; the total and the failure rate are exact.
    """
    if _guards:
        for entry in data.get("stats", ()):
            observe_samples(_entry_samples(entry))


def _entry_samples(entry: Mapping[str, Any]) -> list[RequestSample]:
    failures = int(entry.get("num_failures") or 0)
    latencies = [float(latency) for latency, count in (entry.get("response_times") or {}).items()
                 for _ in range(count)]
    latencies += [0.0] * (int(entry.get("num_requests") or 0) - len(latencies))
    return [RequestSample(str(entry.get("name")), latency, index < failures)
            for index, latency in enumerate(latencies)]
