"""WebSocket messages, plain or as GraphQL subscriptions."""

import json
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ProtocolSession
from je_load_density.wrapper.user_template._common import payload_bytes, require_text


def _import_connect():
    try:
        from websockets.asyncio.client import connect
    except ImportError as error:
        raise RuntimeError("WebSocket users of the asyncio engine need the websockets package; "
                           "install je_load_density[websocket]") from error
    return connect


class _SocketOwner(ProtocolSession):
    """Keeps one WebSocket open between steps."""

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._socket = None
        self._url = ""

    @staticmethod
    def check_installed() -> None:
        """The client library is an extra."""
        _import_connect()

    async def close(self) -> None:
        """Close the socket; the next step may open another."""
        socket, self._socket = self._socket, None
        if socket is not None:
            await socket.close()

    async def do_close(self, _step: Mapping[str, Any]) -> int:
        """Close the socket."""
        await self.close()
        return 0

    async def _open(self, url: str, **options: Any) -> None:
        await self.close()
        # The timeout of the step covers the handshake. A load test must not reject large messages.
        self._socket = await _import_connect()(url, open_timeout=None, max_size=None, **options)
        self._url = url

    async def _send(self, message: str | bytes) -> int:
        await self._guard(self._connected().send(message))
        return len(message)

    async def _receive(self) -> str | bytes:
        return await self._guard(self._connected().recv())

    def _connected(self):
        if self._socket is None:
            raise RuntimeError(f"{self.request_type} connection not established")
        return self._socket

    async def _guard(self, operation: Any) -> Any:
        """Forget a socket that the other side closed, so that a later step can reconnect."""
        from websockets.exceptions import ConnectionClosed

        try:
            return await operation
        except ConnectionClosed:
            self._socket = None
            raise


class WebSocketSession(_SocketOwner):
    """Steps ``connect``, ``send``, ``recv``, ``sendrecv`` and ``close``."""

    request_type = "WS"
    default_method = "send"
    default_host = "ws://localhost"
    fields = frozenset({"request_url", "url", "payload", "expect"})

    def _target(self, step: Mapping[str, Any]) -> str:
        return str(step.get("request_url") or step.get("url") or self._url or self.host)

    def label(self, _method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its URL."""
        url = self._target(step)
        return url, url

    async def _ready(self, step: Mapping[str, Any]) -> None:
        if self._socket is None:
            await self._open(self._target(step))

    async def do_connect(self, step: Mapping[str, Any]) -> int:
        """Open the socket, unless it is open to the same URL."""
        if self._socket is None or self._target(step) != self._url:
            await self._open(self._target(step))
        return 0

    async def do_send(self, step: Mapping[str, Any]) -> int:
        """Send ``payload``: text and bytes as they are, anything else as JSON."""
        await self._ready(step)
        payload = step.get("payload", "")
        return await self._send(payload if isinstance(payload, (str, bytes)) else payload_bytes(payload).decode())

    async def do_recv(self, step: Mapping[str, Any]) -> int:
        """Wait for one message and check it for ``expect``."""
        await self._ready(step)
        data = await self._receive()
        require_text(data, step.get("expect"))
        return len(data)

    async def do_sendrecv(self, step: Mapping[str, Any]) -> int:
        """Send, then wait for one message."""
        return await self.do_send(step) + await self.do_recv(step)


class GraphQLSession(_SocketOwner):
    """GraphQL subscriptions with the ``graphql-transport-ws`` protocol."""

    request_type = "GRAPHQL-WS"
    default_host = "ws://localhost/graphql"
    fields = frozenset({"url", "protocol", "headers", "init_payload", "id", "query", "variables",
                        "operation_name", "max_messages"})
    required = {"subscribe": ("query",)}

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after the method."""
        return method, str(step.get("url") or self._url or self.host)

    async def do_connect(self, step: Mapping[str, Any]) -> int:
        """Open the socket and wait until the server accepts the connection."""
        headers = step.get("headers")
        if isinstance(headers, list):
            headers = [tuple(part.strip() for part in line.split(":", 1)) for line in headers]
        await self._open(str(step.get("url") or self.host), additional_headers=headers,
                         subprotocols=[step.get("protocol", "graphql-transport-ws")])
        await self._send(json.dumps({"type": "connection_init", "payload": step.get("init_payload", {})}))
        return len(await self._receive())

    async def do_subscribe(self, step: Mapping[str, Any]) -> int:
        """Subscribe and read ``max_messages`` messages, fewer if the server completes earlier."""
        query = {"query": step["query"], "variables": step.get("variables", {}),
                 "operationName": step.get("operation_name")}
        await self._send(json.dumps({"id": str(step.get("id", "1")), "type": "subscribe", "payload": query}))
        total = 0
        for _ in range(int(step.get("max_messages", 1))):
            data = await self._receive()
            total += len(data)
            kind = json.loads(data).get("type")
            if kind == "error":
                raise RuntimeError(f"GraphQL error: {str(data)[:200]}")
            if kind == "complete":
                break
        return total

    async def do_complete(self, step: Mapping[str, Any]) -> int:
        """End a subscription."""
        return await self._send(json.dumps({"id": str(step.get("id", "1")), "type": "complete"}))
