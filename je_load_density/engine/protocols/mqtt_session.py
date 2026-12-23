"""MQTT 3.1.1 over asyncio streams.

The time of a publish with QoS 1 or 2 ends with the broker's last acknowledgement. A client of
its own, because the common one waits in a thread per user.
"""

import asyncio
import secrets
import struct
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ClientSession
from je_load_density.wrapper.user_template._common import payload_bytes

_CONNECT, _CONNACK, _PUBLISH, _PUBACK, _PUBREC, _PUBREL, _PUBCOMP = range(1, 8)
_SUBSCRIBE, _SUBACK = 8, 9
_PINGREQ, _DISCONNECT = 12, 14
_REFUSALS = {1: "unacceptable protocol version", 2: "client id rejected", 3: "server unavailable",
             4: "bad user name or password", 5: "not authorized"}
_MAX_IDENTIFIER = 0xFFFF


def _text(value: Any) -> bytes:
    encoded = payload_bytes(value)
    return struct.pack(">H", len(encoded)) + encoded


def packet(kind: int, flags: int, body: bytes) -> bytes:
    """Return a control packet: type and flags, the length in groups of seven bits, and the body."""
    length, encoded = len(body), bytearray()
    while True:
        length, group = divmod(length, 128)
        encoded.append(group | (0x80 if length else 0))
        if not length:
            return bytes([kind << 4 | flags]) + bytes(encoded) + body


async def read_packet(reader: asyncio.StreamReader) -> tuple[int, int, bytes]:
    """Return the type, the flags and the body of the next control packet."""
    head = (await reader.readexactly(1))[0]
    length = 0
    for position in range(4):
        group = (await reader.readexactly(1))[0]
        length |= (group & 0x7F) << 7 * position
        if not group & 0x80:
            return head >> 4, head & 0x0F, await reader.readexactly(length)
    raise ConnectionError("the broker sent a malformed packet")


class MqttConnection:
    """One client's connection to a broker. Messages of subscriptions are acknowledged and dropped."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._reader, self._writer = reader, writer
        self._answers: dict[tuple[int, int], asyncio.Future[bytes]] = {}
        self._identifier = 0
        self._tasks: list[asyncio.Task[None]] = []
        self.closed = False

    @classmethod
    async def open(cls, host: str, port: int, step: Mapping[str, Any]) -> "MqttConnection":
        """Connect with a clean session and wait until the broker accepts."""
        connection = cls(*await asyncio.open_connection(host, port))
        try:
            await connection._shake_hands(step)
        except BaseException:
            connection._writer.close()
            raise
        return connection

    async def _shake_hands(self, step: Mapping[str, Any]) -> None:
        user, password = step.get("username"), step.get("password")
        keepalive = int(step.get("keepalive", 60))
        flags = 0x02 | (0x80 if user else 0) | (0x40 if user and password else 0)
        fields = [step.get("client_id") or f"loaddensity-{secrets.token_hex(4)}"]
        fields += [value for value in (user, password if user else None) if value]
        self._writer.write(packet(_CONNECT, 0, _text("MQTT") + bytes([4, flags]) + struct.pack(">H", keepalive)
                                  + b"".join(map(_text, fields))))
        kind, _flags, body = await read_packet(self._reader)
        if kind != _CONNACK or len(body) != 2:
            raise ConnectionError("the broker did not answer as an MQTT broker")
        if body[1]:
            raise ConnectionRefusedError(f"the broker refused the connection: {_REFUSALS.get(body[1], body[1])}")
        self._tasks = [asyncio.create_task(self._receive())]
        if keepalive:
            self._tasks.append(asyncio.create_task(self._keep_alive(keepalive / 2)))

    async def _keep_alive(self, seconds: float) -> None:
        while True:
            await asyncio.sleep(seconds)
            self._writer.write(packet(_PINGREQ, 0, b""))

    async def _receive(self) -> None:
        try:
            while True:
                self._take(*await read_packet(self._reader))
        except (OSError, EOFError):
            self.closed = True
            for answer in self._answers.values():
                if not answer.done():
                    answer.set_exception(ConnectionResetError("the broker closed the connection"))

    def _take(self, kind: int, flags: int, body: bytes) -> None:
        if kind == _PUBLISH:
            quality = flags >> 1 & 3
            if quality:
                start = 2 + int.from_bytes(body[:2], "big")
                self._writer.write(packet(_PUBACK if quality == 1 else _PUBREC, 0, body[start:start + 2]))
        elif kind == _PUBREL:
            self._writer.write(packet(_PUBCOMP, 0, body[:2]))
        else:
            answer = self._answers.get((kind, int.from_bytes(body[:2], "big")))
            if answer is not None and not answer.done():
                answer.set_result(body[2:])

    def _next_identifier(self) -> int:
        self._identifier = self._identifier % _MAX_IDENTIFIER + 1
        return self._identifier

    async def _ask(self, message: bytes, kind: int, identifier: int) -> bytes:
        """Send a packet and wait for its answer."""
        if self.closed:
            raise ConnectionResetError("the broker closed the connection")
        key = kind, identifier
        answer = self._answers[key] = asyncio.get_running_loop().create_future()
        try:
            self._writer.write(message)
            await self._writer.drain()
            return await answer
        finally:
            del self._answers[key]

    async def publish(self, topic: str, payload: bytes, quality: int, retain: bool) -> None:
        """Publish, and wait for as much acknowledgement as the quality of service promises."""
        flags = quality << 1 | retain
        if not quality:
            self._writer.write(packet(_PUBLISH, flags, _text(topic) + payload))
            await self._writer.drain()
            return
        identifier = self._next_identifier()
        number = struct.pack(">H", identifier)
        await self._ask(packet(_PUBLISH, flags, _text(topic) + number + payload),
                        _PUBACK if quality == 1 else _PUBREC, identifier)
        if quality == 2:
            await self._ask(packet(_PUBREL, 2, number), _PUBCOMP, identifier)

    async def subscribe(self, topic: str, quality: int) -> None:
        """Subscribe, and wait until the broker accepts."""
        identifier = self._next_identifier()
        answer = await self._ask(
            packet(_SUBSCRIBE, 2, struct.pack(">H", identifier) + _text(topic) + bytes([quality])), _SUBACK, identifier)
        if answer[-1:] == b"\x80":
            raise PermissionError(f"the broker refused the subscription to {topic!r}")

    async def close(self) -> None:
        """Say goodbye and close the socket."""
        for task in self._tasks:
            task.cancel()
        try:
            if not self.closed:
                self._writer.write(packet(_DISCONNECT, 0, b""))
                await self._writer.drain()
        finally:
            self.closed = True
            self._writer.close()


class MqttSession(ClientSession):
    """Publish to a broker; a step that names another ``broker`` moves the user there."""

    request_type = "MQTT"
    default_method = "publish"
    default_host = "127.0.0.1:1883"
    fields = frozenset({"broker", "host", "topic", "payload", "qos", "retain", "username", "password", "client_id",
                        "keepalive"})
    required = {"publish": ("topic",), "subscribe": ("topic",)}

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._broker = ""

    def _named(self, step: Mapping[str, Any]) -> str:
        return str(step.get("broker") or step.get("host") or self._broker or self.host)

    @classmethod
    def validate(cls, step: Mapping[str, Any]) -> None:
        """Check the quality of service too."""
        super().validate(step)
        if "${" not in str(step.get("qos", 0)) and int(step.get("qos", 0)) not in {0, 1, 2}:
            raise ValueError("MQTT qos must be 0, 1 or 2")

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its topic."""
        return f"{method}:{step.get('topic', '')}", self._named(step)

    async def open(self, step: Mapping[str, Any]) -> MqttConnection:
        """Connect to the broker, ``host:port``."""
        host, _, port = self._broker.partition(":")
        return await MqttConnection.open(host, int(port or 1883), step)

    def usable(self, client: MqttConnection) -> bool:
        """Tell whether the connection is still open."""
        return not client.closed

    async def client(self, step: Mapping[str, Any]) -> MqttConnection:
        """Return the connection to the step's broker."""
        broker = self._named(step)
        if broker != self._broker:
            await self.close()
            self._broker = broker
        return await super().client(step)

    async def do_publish(self, step: Mapping[str, Any]) -> int:
        """Publish ``payload`` and return its size."""
        payload = payload_bytes(step.get("payload", ""))
        connection = await self.client(step)
        await connection.publish(step["topic"], payload, int(step.get("qos", 0)), bool(step.get("retain", False)))
        return len(payload)

    async def do_subscribe(self, step: Mapping[str, Any]) -> int:
        """Subscribe to ``topic``."""
        await (await self.client(step)).subscribe(step["topic"], int(step.get("qos", 0)))
        return 0

    do_disconnect = ClientSession.do_close
