"""What every protocol session shares: checking tasks before a run and measuring requests in it."""

import asyncio
import importlib
import time
from collections.abc import Iterable, Mapping
from types import ModuleType
from typing import Any, ClassVar

from je_load_density.engine.async_config import FLOW_FIELDS, number, validate_flow
from je_load_density.engine.attempt import Attempt


def _error_kind(error: Exception) -> str:
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, AssertionError):
        return "assertion"
    return "connection" if isinstance(error, OSError) else "request"


class ProtocolSession:
    """One virtual user's connection to a service.

    A subclass implements ``do_<method>(step)`` for every method that a task may name; it returns
    the number of bytes to record and raises when the request failed. ``connection`` holds default
    fields for all steps. ``library`` is the module of a client library that the extra ``extra``
    of this package installs.
    """

    request_type: ClassVar[str] = ""
    default_method: ClassVar[str] = ""
    default_host: ClassVar[str] = ""
    default_timeout: ClassVar[float] = 5.0
    fields: ClassVar[frozenset[str]] = frozenset()
    required: ClassVar[Mapping[str, tuple[str, ...]]] = {}
    library: ClassVar[str] = ""
    extra: ClassVar[str] = ""

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        self.host = host or self.default_host
        self.connection = dict(connection or {})

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_exception) -> None:
        await self.close()

    async def close(self) -> None:
        """Release the connection at the end of the user's run."""

    @classmethod
    def load_library(cls, module: str = "") -> ModuleType:
        """Import ``module``, by default the client library; name the extra to install when it is missing."""
        module = module or cls.library
        try:
            return importlib.import_module(module)
        except ImportError as error:
            raise RuntimeError(f"{module.split('.')[0]} is required for {cls.request_type} users; "
                               f"install je_load_density[{cls.extra}]") from error

    @classmethod
    def check_installed(cls) -> None:
        """Raise ``RuntimeError`` naming the extra to install when the client library is missing."""
        if cls.library:
            cls.load_library()

    def expand(self, task: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
        """Return the requests that one resolved task stands for: usually the task itself."""
        return (task,)

    @classmethod
    def method_of(cls, step: Mapping[str, Any]) -> str:
        """Return which ``do_`` method performs ``step``."""
        return str(step.get("method") or cls.default_method).lower()

    @classmethod
    def validate(cls, step: Mapping[str, Any]) -> None:
        """Raise ``ValueError`` for a step that could never work; ``step`` includes the defaults."""
        unknown = set(step) - FLOW_FIELDS - cls.fields - {"method", "timeout"}
        if unknown:
            raise ValueError(f"Unsupported {cls.request_type} task fields: {sorted(unknown)}")
        method = cls.method_of(step)
        if not callable(getattr(cls, f"do_{method}", None)):
            choices = sorted(name[3:] for name in dir(cls) if name.startswith("do_"))
            raise ValueError(f"Unsupported {cls.request_type} method {method!r}; choose from {', '.join(choices)}")
        missing = [name for name in cls.required.get(method, ()) if step.get(name) is None]
        if missing:
            raise ValueError(f"{cls.request_type} {method} requires {', '.join(missing)}")
        if "timeout" in step and "${" not in str(step["timeout"]):
            number(step["timeout"], "timeout", minimum=0.000001)
        validate_flow(step)

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Return the request's default name and its URL."""
        return method, method

    def type_of(self, _method: str) -> str:
        """Return the request type that records and exporters show."""
        return self.request_type

    async def measure(self, task: Mapping[str, Any]) -> Attempt:
        """Perform one resolved task and record how long it took and how it ended."""
        step = {**self.connection, **task}
        method = self.method_of(step)
        name, url = self.label(method, step)
        entry = {"Method": self.type_of(method), "test_url": url, "name": str(step.get("name") or name),
                 "start_time": time.time(), "status_code": None, "response_length": 0}
        clock = time.monotonic()
        error: Exception | None = None
        timeout = float(step.get("timeout", self.default_timeout))
        try:
            async with asyncio.timeout(timeout):
                entry["response_length"] = await getattr(self, f"do_{method}")(step)
        except TimeoutError as caught:
            error = caught if str(caught) else TimeoutError(f"no answer within {timeout:g} seconds")
        except Exception as caught:
            error = caught
        entry["response_time_ms"] = (time.monotonic() - clock) * 1000
        entry["error"] = None if error is None else str(error) or repr(error)
        if error is not None:
            entry["error_kind"] = _error_kind(error)
        entry.update({field: step[field] for field in ("step_id", "scenario_id") if step.get(field) is not None})
        return Attempt(entry, error)
