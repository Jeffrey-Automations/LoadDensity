"""What every protocol session shares: checking tasks before a run and measuring requests in it."""

import asyncio
import importlib
import time
from collections.abc import Iterable, Mapping
from contextlib import AsyncExitStack
from types import ModuleType
from typing import Any, ClassVar

from je_load_density.engine.async_config import FLOW_FIELDS, number, validate_flow
from je_load_density.engine.attempt import Attempt
from je_load_density.engine.thread_pool import threads_are_greenlets
from je_load_density.utils.logging.loggin_instance import load_density_logger

_CLOSE_SECONDS = 2.0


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
    of this package installs; ``symbol`` is a name that old versions of it lack. ``needs_threads``
    marks a library with Python threads of its own, which cannot run where gevent replaced threads.
    """

    request_type: ClassVar[str] = ""
    default_method: ClassVar[str] = ""
    default_host: ClassVar[str] = ""
    default_timeout: ClassVar[float] = 5.0
    fields: ClassVar[frozenset[str]] = frozenset()
    required: ClassVar[Mapping[str, tuple[str, ...]]] = {}
    library: ClassVar[str] = ""
    extra: ClassVar[str] = ""
    symbol: ClassVar[str] = ""
    needs_threads: ClassVar[bool] = False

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
        """Raise ``RuntimeError`` when the client library is missing or old, or cannot run in this process."""
        if cls.library and cls.symbol and not hasattr(cls.load_library(), cls.symbol):
            raise RuntimeError(f"{cls.library.split('.')[0]} is too old for {cls.request_type} users on the asyncio "
                               f"engine; upgrade it with pip install --upgrade je_load_density[{cls.extra}]")
        if cls.library:
            cls.load_library()
        if cls.needs_threads and threads_are_greenlets():
            raise RuntimeError(f"{cls.request_type} users cannot run on the asyncio engine in a process that imported "
                               "Locust; start this run in a process of its own")

    @classmethod
    async def prepare(cls, resources: AsyncExitStack) -> None:
        """Set up what all users of a run share, before its clock starts; ``resources`` is closed after the run."""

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


class ClientSession(ProtocolSession):
    """A session around one client object: the step ``connect`` opens it, or else the first step that needs it.

    A subclass creates the client in :meth:`build`, connects it in :meth:`start` and ends it in
    :meth:`shut`. ``drop_on_timeout`` closes a connection whose answer did not come in time, for
    protocols that would take the late answer for that of the next request.
    """

    drop_on_timeout: ClassVar[bool] = False

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._client: Any = None

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the client for the server that ``step`` names."""
        raise NotImplementedError

    async def start(self, client: Any, step: Mapping[str, Any]) -> None:
        """Connect ``client``; clients that connect with their first request need nothing."""

    async def shut(self, client: Any) -> None:
        """End ``client``."""
        await client.close()

    def usable(self, _client: Any) -> bool:
        """Tell whether the client still works; when not, the next step opens another."""
        return True

    async def client(self, step: Mapping[str, Any]) -> Any:
        """Return the user's client, connected."""
        if self._client is not None and not self.usable(self._client):
            await self.close()
        if self._client is None:
            self._client = self.build(step)
            try:
                await self.start(self._client, step)
            except BaseException:
                await self.close()
                raise
        return self._client

    async def close(self) -> None:
        """End the client; an error of a connection that is already lost is only logged."""
        client, self._client = self._client, None
        if client is None:
            return
        try:
            async with asyncio.timeout(_CLOSE_SECONDS):
                await self.shut(client)
        except Exception as error:
            load_density_logger.debug(f"closing a {self.request_type} client failed: {error!r}")

    async def measure(self, task: Mapping[str, Any]) -> Attempt:
        """Perform one resolved task; see ``drop_on_timeout``."""
        attempt = await super().measure(task)
        if self.drop_on_timeout and isinstance(attempt.error, TimeoutError):
            await self.close()
        return attempt

    async def do_connect(self, step: Mapping[str, Any]) -> int:
        """Open a connection in place of the current one."""
        await self.close()
        await self.client(step)
        return 0

    async def do_close(self, _step: Mapping[str, Any]) -> int:
        """End the connection."""
        client, self._client = self._client, None
        if client is not None:
            await self.shut(client)
        return 0
