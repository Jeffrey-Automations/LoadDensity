"""Raw TCP and UDP exchanges."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from je_load_density.engine.protocols.base import ProtocolSession
from je_load_density.wrapper.user_template._common import require_text, wire_bytes


class _FirstDatagram(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.answer: asyncio.Future = asyncio.get_running_loop().create_future()

    def datagram_received(self, data: bytes, _address: Any) -> None:
        if not self.answer.done():
            self.answer.set_result(data)

    def error_received(self, error: Exception) -> None:
        if not self.answer.done():
            self.answer.set_exception(error)


class SocketSession(ProtocolSession):
    """Opens a connection for each step, like the Locust user."""

    request_type = "SOCKET"
    default_method = "tcp"
    default_host = "127.0.0.1:9000"
    fields = frozenset({"protocol", "target", "host", "payload", "expect_bytes", "expect_substring"})

    @classmethod
    def method_of(cls, step: Mapping[str, Any]) -> str:
        """The step names its transport in ``protocol``."""
        return str(step.get("protocol") or cls.default_method).lower()

    @classmethod
    def validate(cls, step: Mapping[str, Any]) -> None:
        """Also check the target, unless it is only known per request."""
        super().validate(step)
        target = step.get("target") or step.get("host")
        if target and "${" not in str(target):
            _address(target)

    def _target(self, step: Mapping[str, Any]) -> str:
        return str(step.get("target") or step.get("host") or self.host)

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its transport and target."""
        target = self._target(step)
        return f"{method}:{target}", target

    def type_of(self, method: str) -> str:
        """Records say TCP or UDP."""
        return method.upper()

    async def do_tcp(self, step: Mapping[str, Any]) -> int:
        """Send the payload and read up to ``expect_bytes``."""
        payload, expected = wire_bytes(step.get("payload")), int(step.get("expect_bytes", 0))
        reader, writer = await asyncio.open_connection(*_address(self._target(step)))
        try:
            writer.write(payload)
            await writer.drain()
            data = b""
            while len(data) < expected and (chunk := await reader.read(expected - len(data))):
                data += chunk
        finally:
            writer.close()
            with suppress(OSError):
                await writer.wait_closed()
        require_text(data, step.get("expect_substring"))
        return len(payload) + len(data)

    async def do_udp(self, step: Mapping[str, Any]) -> int:
        """Send one datagram and, with ``expect_bytes``, wait for one back."""
        payload, expected = wire_bytes(step.get("payload")), int(step.get("expect_bytes", 0))
        loop = asyncio.get_running_loop()
        transport, received = await loop.create_datagram_endpoint(
            _FirstDatagram, remote_addr=_address(self._target(step)))
        try:
            transport.sendto(payload)
            data = (await received.answer)[:expected] if expected > 0 else b""
        finally:
            transport.close()
        require_text(data, step.get("expect_substring"))
        return len(payload) + len(data)


def _address(target: Any) -> tuple[str, int]:
    host, _, port = str(target).rpartition(":")
    if not host or not port.isdigit():
        raise ValueError(f"A socket target needs host:port, not {target!r}")
    return host.strip("[]"), int(port)
