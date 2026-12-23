"""What the virtual users of the asyncio engine do: their type, their tasks and their connections."""

import ssl
from collections.abc import Mapping
from contextlib import AsyncExitStack
from dataclasses import dataclass
from functools import partial
from typing import Any

from je_load_density.engine.async_config import validate_tasks
from je_load_density.engine.async_http import UserClientPool
from je_load_density.engine.protocols import PROTOCOL_USERS, session_class

HTTP_USERS = frozenset({"http_user", "fast_http_user", "async_http_user"})
ASYNC_USERS = HTTP_USERS | PROTOCOL_USERS
_SETTINGS = frozenset({"user", "weight", "tasks", "host", "base_url", "connection"})


class HttpUsers:
    """Users with a pool of HTTP clients each; they share TLS trust, but no socket or cookie."""

    def __init__(self, tasks: Any, base_url: str, http2: bool) -> None:
        self.payload = validate_tasks(tasks)
        self.host = base_url
        self.http2 = http2
        self._warm_pool: UserClientPool | None = None
        self._verify_context: ssl.SSLContext | None = None
        if not base_url and any((task.get("request_url") or task.get("url")).startswith("/")
                                for task in self.payload["tasks"]):
            raise ValueError("Relative HTTP tasks require base_url")

    def _pool(self) -> UserClientPool:
        import httpx

        return UserClientPool(httpx, self.http2, self._verify_context, self.host)

    async def prepare(self, resources: AsyncExitStack) -> None:
        """Report static TLS and proxy mistakes before the clock starts, on the first user's clients."""
        self._verify_context = ssl.create_default_context()
        self._warm_pool = await resources.enter_async_context(self._pool())
        await self._warm_pool.client({})
        for task in self.payload["tasks"]:
            # Validate independent static options even alongside user-dependent values.
            transport = {key: task[key] for key in ("verify", "cert", "client_cert", "proxy")
                         if key in task and "${" not in repr(task[key])}
            await self._warm_pool.client(transport)

    def session(self) -> UserClientPool:
        """Return the connections of one more user."""
        pool, self._warm_pool = self._warm_pool, None
        return pool or self._pool()


class ProtocolUsers:
    """Users of any other supported protocol."""

    def __init__(self, user: str, tasks: Any, host: str, connection: Mapping[str, Any]) -> None:
        self._session = partial(session_class(user), host, connection)
        self.host = host
        self.payload = validate_tasks(tasks, lambda task: self._session.func.validate({**connection, **task}))

    async def prepare(self, resources: AsyncExitStack) -> None:
        """Report a missing client library, and set up what the users share, before the clock starts."""
        self._session.func.check_installed()
        await self._session.func.prepare(resources)

    def session(self) -> Any:
        """Return the connection of one more user."""
        return self._session()


@dataclass
class Workload:
    """One kind of user, and its share of all users."""

    user: str
    users: HttpUsers | ProtocolUsers
    weight: int = 1


def build_workload(settings: Mapping[str, Any], http2: bool = False) -> Workload:
    """Check the settings of one kind of user: ``user``, ``tasks``, ``host``, ``connection`` and ``weight``."""
    unknown = set(settings) - _SETTINGS
    if unknown:
        raise ValueError(f"Unsupported native user configuration: {sorted(unknown)}")
    user = settings.get("user") or "http_user"
    if user not in ASYNC_USERS:
        raise ValueError(f"The asyncio engine does not support {user!r}; choose from {', '.join(sorted(ASYNC_USERS))}")
    host = settings.get("host") or settings.get("base_url") or ""
    connection = settings.get("connection") or {}
    if not isinstance(host, str):
        raise ValueError("base_url must be a string")
    if not isinstance(connection, Mapping):
        raise ValueError("connection must be a mapping")
    weight = settings.get("weight", 1)
    if user in HTTP_USERS:
        if connection:
            raise ValueError("HTTP users take no connection")
        return Workload(user, HttpUsers(settings.get("tasks"), host, http2), weight)
    return Workload(user, ProtocolUsers(user, settings.get("tasks"), host, connection), weight)
