"""Frames between a master and its workers, and the proof that both know the token.

A frame is a 4-byte big-endian length and a JSON object with a ``type``. The token itself never
crosses the network: each side answers the other's random challenge with an HMAC. The traffic is
not encrypted, so it belongs on a network you trust or in a tunnel.
"""

import asyncio
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

PROTOCOL = 1
HANDSHAKE_SECONDS = 10.0
_MAX_FRAME = 16 * 1024 * 1024
# Before the other side proved that it knows the token.
_MAX_GREETING = 4096


class ClusterError(RuntimeError):
    """The connection between a master and a worker ended or broke the protocol."""


class RefusedError(ClusterError):
    """The other side does not accept this connection; trying again would not help."""


class Channel:
    """One connection; remembers when the other side was last heard of."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._reader = reader
        self._writer = writer
        self._heard = time.monotonic()

    @property
    def silence(self) -> float:
        """Seconds since the last frame arrived."""
        return time.monotonic() - self._heard

    def send(self, kind: str, **fields: Any) -> None:
        """Queue one frame."""
        data = json.dumps({"type": kind, **fields}, default=str).encode("utf-8")
        self._writer.write(len(data).to_bytes(4, "big") + data)

    async def receive(self, limit: int = _MAX_FRAME) -> dict:
        """Return the next frame; raise :class:`ClusterError` when there is none or it is malformed."""
        try:
            size = int.from_bytes(await self._reader.readexactly(4), "big")
            if size > limit:
                raise ClusterError(f"a frame of {size} bytes is too large")
            message = json.loads(await self._reader.readexactly(size))
        except (EOFError, OSError) as error:
            raise ClusterError("the connection ended") from error
        except (ValueError, RecursionError) as error:
            raise ClusterError("a frame is not JSON") from error
        if not isinstance(message, dict) or not isinstance(message.get("type"), str):
            raise ClusterError("a frame has no type")
        self._heard = time.monotonic()
        if message["type"] == "refused":
            raise RefusedError(f"refused: {message.get('reason')}")
        return message

    def abort(self) -> None:
        """Cut the connection at once."""
        self._writer.transport.abort()

    async def close(self) -> None:
        """Send what is queued, if the other side still takes it, and close."""
        self._writer.close()
        try:
            await asyncio.wait_for(self._writer.wait_closed(), 1.0)
        except OSError:  # a timeout is one too
            self.abort()


def _proof(token: str, *parts: str) -> str:
    return hmac.new(token.encode("utf-8"), json.dumps(parts).encode("utf-8"), hashlib.sha256).hexdigest()


def _text(message: dict, key: str) -> str:
    value = message.get(key)
    if not isinstance(value, str) or not value:
        raise ClusterError(f"a frame lacks {key}")
    return value


async def _expect(channel: Channel, kind: str) -> dict:
    message = await channel.receive(_MAX_GREETING)
    if message["type"] != kind or message.get("protocol") != PROTOCOL:
        raise RefusedError("the other side is not a LoadDensity of the same protocol version")
    return message


async def greet_worker(channel: Channel, token: str) -> tuple[dict, str]:
    """Challenge a new connection; return its hello and the master's own proof."""
    nonce = secrets.token_hex(16)
    channel.send("challenge", protocol=PROTOCOL, nonce=nonce)
    hello = await _expect(channel, "hello")
    worker_id, epoch, answer = (_text(hello, key) for key in ("worker_id", "epoch", "nonce"))
    expected = _proof(token, "worker", nonce, answer, worker_id, epoch)
    if not hmac.compare_digest(expected.encode(), _text(hello, "proof").encode()):
        raise RefusedError("the tokens differ")
    return hello, _proof(token, "master", answer, nonce, worker_id, epoch)


async def greet_master(channel: Channel, token: str, worker_id: str, epoch: str, kinds: list[str]) -> dict:
    """Prove to the master that this worker knows the token, check the same of it, and return its welcome.

    ``epoch`` names this process, and ``kinds`` the user types of its script.
    """
    nonce = _text(await _expect(channel, "challenge"), "nonce")
    answer = secrets.token_hex(16)
    channel.send("hello", protocol=PROTOCOL, worker_id=worker_id, epoch=epoch, nonce=answer, kinds=kinds,
                 proof=_proof(token, "worker", nonce, answer, worker_id, epoch))
    welcome = await _expect(channel, "welcome")
    if not hmac.compare_digest(_proof(token, "master", answer, nonce, worker_id, epoch).encode(),
                               _text(welcome, "proof").encode()):
        raise RefusedError("the tokens differ")
    return welcome
