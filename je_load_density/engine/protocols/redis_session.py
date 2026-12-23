"""Redis commands."""

from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ProtocolSession

_KEY = ("key",)


def _import_redis():
    try:
        from redis import asyncio as redis
    except ImportError as error:
        raise RuntimeError("redis is required for redis_user; install je_load_density[redis]") from error
    return redis


class RedisSession(ProtocolSession):
    """One client per user; ``connection.url`` or the host names the server."""

    request_type = "REDIS"
    default_host = "redis://127.0.0.1:6379/0"
    fields = frozenset({"url", "key", "value", "expect"})
    required = dict.fromkeys(("get", "set", "incr", "lpush", "rpop", "delete", "exists"), _KEY)

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._client = None

    @staticmethod
    def check_installed() -> None:
        """The client library is an extra."""
        _import_redis()

    async def close(self) -> None:
        """Close the client's connections."""
        client, self._client = self._client, None
        if client is not None:
            await client.aclose()

    async def _run(self, step: Mapping[str, Any], command: str, *values: Any) -> int:
        if self._client is None:
            self._client = _import_redis().Redis.from_url(step.get("url") or self.host)
        result = await getattr(self._client, command)(step["key"], *values)
        expected = step.get("expect")
        if expected is not None and str(expected) != (text := _text(result)):
            raise AssertionError(f"redis expected {expected!r}, got {text!r}")
        if result is None:
            return 0
        return len(result) if isinstance(result, (bytes, str)) else 1

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """GET."""
        return await self._run(step, "get")

    async def do_set(self, step: Mapping[str, Any]) -> int:
        """SET."""
        return await self._run(step, "set", step.get("value", ""))

    async def do_incr(self, step: Mapping[str, Any]) -> int:
        """INCR."""
        return await self._run(step, "incr")

    async def do_lpush(self, step: Mapping[str, Any]) -> int:
        """LPUSH."""
        return await self._run(step, "lpush", step.get("value", ""))

    async def do_rpop(self, step: Mapping[str, Any]) -> int:
        """RPOP."""
        return await self._run(step, "rpop")

    async def do_delete(self, step: Mapping[str, Any]) -> int:
        """DEL."""
        return await self._run(step, "delete")

    async def do_exists(self, step: Mapping[str, Any]) -> int:
        """EXISTS."""
        return await self._run(step, "exists")


def _text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return "" if value is None else str(value)
