"""One measured request of the asyncio engine, whatever protocol it used."""

from dataclasses import dataclass


@dataclass
class Attempt:
    """The record of a request, and the error that made it fail."""

    entry: dict
    error: Exception | None
