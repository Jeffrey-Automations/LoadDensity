"""Memcached's text protocol. Every command waits for its answer, unlike pymemcache's ``set`` and ``delete``."""

import asyncio
import re
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ClientSession
from je_load_density.wrapper.user_template._common import payload_bytes

_KEY = re.compile(rb"[^\x00-\x20\x7f]{1,250}")


class MemcachedSession(ClientSession):
    """Keys of one memcached server."""

    request_type = "MEMCACHED"
    default_host = "127.0.0.1"
    fields = frozenset({"host", "port", "key", "value", "expire"})
    required = dict.fromkeys(("set", "get", "delete"), ("key",))
    lost_after = (OSError, EOFError)

    async def open(self, step: Mapping[str, Any]) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """Connect."""
        return await asyncio.open_connection(step.get("host") or self.host, int(step.get("port", 11211)))

    async def shut(self, client: Any) -> None:
        """Close the socket."""
        client[1].close()
        await client[1].wait_closed()

    @staticmethod
    def _key(step: Mapping[str, Any]) -> bytes:
        key = payload_bytes(step["key"])
        if _KEY.fullmatch(key) is None:
            raise ValueError("a memcached key is 1 to 250 bytes without spaces or control characters")
        return key

    async def _command(self, step: Mapping[str, Any], command: bytes) -> tuple[bytes, asyncio.StreamReader]:
        reader, writer = await self.client(step)
        writer.write(command)
        await writer.drain()
        line = await reader.readline()
        if not line.endswith(b"\r\n"):
            raise ConnectionResetError("memcached closed the connection")
        return line[:-2], reader

    async def do_set(self, step: Mapping[str, Any]) -> int:
        """Store a value; ``expire`` is in seconds, and 0 keeps it."""
        value = payload_bytes(step.get("value", ""))
        head = b"set %b 0 %d %d\r\n" % (self._key(step), int(step.get("expire", 0)), len(value))
        answer, _reader = await self._command(step, head + value + b"\r\n")
        if answer != b"STORED":
            raise RuntimeError(f"memcached did not store the value: {answer.decode(errors='replace')}")
        return len(value)

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """Read a value; a key that does not exist has the length 0."""
        answer, reader = await self._command(step, b"get %b\r\n" % self._key(step))
        if answer == b"END":
            return 0
        if not answer.startswith(b"VALUE "):
            raise RuntimeError(f"memcached refused the command: {answer.decode(errors='replace')}")
        size = int(answer.split(b" ")[3])
        await reader.readexactly(size + len(b"\r\nEND\r\n"))
        return size

    async def do_delete(self, step: Mapping[str, Any]) -> int:
        """Delete a key, which need not exist."""
        answer, _reader = await self._command(step, b"delete %b\r\n" % self._key(step))
        if answer not in {b"DELETED", b"NOT_FOUND"}:
            raise RuntimeError(f"memcached refused the command: {answer.decode(errors='replace')}")
        return 0
