"""Tell a scenario whether the step it ran failed.

Clients of load tests report a failed request through Locust's request event and return normally, so a
scenario cannot learn about it from an exception. It watches the events of its own step instead.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any


class StepOutcome:
    """The error of the last request that the watched step made; ``None`` when it succeeded."""

    def __init__(self) -> None:
        self.error: Exception | None = None

    def clear(self) -> None:
        """Forget the previous attempt."""
        self.error = None

    def raise_error(self) -> None:
        """Raise what the last request reported, if it failed."""
        if self.error is not None:
            raise self.error


_watched: ContextVar[StepOutcome | None] = ContextVar("load_density_step_outcome", default=None)


@contextmanager
def watch_step() -> Iterator[StepOutcome]:
    """Collect the outcome of the requests made in this scope by the current greenlet."""
    outcome = StepOutcome()
    token = _watched.set(outcome)
    try:
        yield outcome
    finally:
        _watched.reset(token)


def note_request(exception: Any) -> None:
    """Record how a request ended; called for every request event of a run."""
    outcome = _watched.get()
    if outcome is not None:
        reported = exception is None or isinstance(exception, Exception)
        outcome.error = exception if reported else RuntimeError(str(exception))
