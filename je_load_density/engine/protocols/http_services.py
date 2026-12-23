"""Services with an API of their own on top of HTTP: SSE streams, SOAP, Consul and Vault."""

import json
import urllib.parse
from collections.abc import Mapping
from typing import Any, ClassVar

import httpx

from je_load_density.engine.protocols.base import ProtocolSession
from je_load_density.wrapper.user_template._common import SseEvents, payload_bytes

# The timeout of the step ends a request earlier; a client must not wait forever on its own.
_BACKSTOP_SECONDS = 3600.0


class HttpSession(ProtocolSession):
    """Keeps one HTTP client per user. The step's timeout covers the whole request."""

    http2: ClassVar[bool] = False

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._client: httpx.AsyncClient | None = None

    async def close(self) -> None:
        """Close the client's connections."""
        client, self._client = self._client, None
        if client is not None:
            await client.aclose()

    async def do_close(self, _step: Mapping[str, Any]) -> int:
        """Close the client's connections; the next step opens another."""
        await self.close()
        return 0

    def refusal(self, response: httpx.Response) -> str:
        """Describe an answer with an error status."""
        return f"HTTP {response.status_code}"

    async def _send(self, method: str, url: str, content: bytes | None = None,
                    headers: Mapping[str, str] | None = None, stream: bool = False) -> httpx.Response:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=_BACKSTOP_SECONDS, follow_redirects=True, http2=self.http2)
        request = self._client.build_request(method, url, content=content, headers=headers)
        response = await self._client.send(request, stream=stream)
        if response.status_code >= 400:
            await response.aclose()
            raise RuntimeError(self.refusal(response))
        return response


class SseSession(HttpSession):
    """Steps ``open``, ``wait`` for an event whose data contains ``expect``, and ``close``."""

    request_type = "SSE"
    default_method = "wait"
    default_host = "http://localhost"
    default_timeout = 30.0
    fields = frozenset({"request_url", "url", "headers", "expect"})

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._stream: httpx.Response | None = None
        self._lines = None
        self._url = ""

    def label(self, _method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its URL."""
        url = str(step.get("request_url") or step.get("url") or self._url or self.host)
        return url, url

    async def _close_stream(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            await stream.aclose()

    async def close(self) -> None:
        """Close the stream and the client."""
        await self._close_stream()
        await super().close()

    async def do_open(self, step: Mapping[str, Any]) -> int:
        """Start reading a stream."""
        await self._close_stream()
        self._url = self.label("open", step)[1]
        headers = {"Accept": "text/event-stream", **(step.get("headers") or {})}
        self._stream = await self._send("GET", self._url, headers=headers, stream=True)
        self._lines = self._stream.aiter_lines()
        return 0

    do_connect = do_open

    async def do_close(self, _step: Mapping[str, Any]) -> int:
        """Stop reading."""
        await self._close_stream()
        return 0

    async def do_wait(self, step: Mapping[str, Any]) -> int:
        """Read events until one matches."""
        if self._stream is None:
            raise RuntimeError("SSE stream not open")
        expected, events, total, found = step.get("expect"), SseEvents(), 0, False
        try:
            async for line in self._lines:
                event = events.feed(line)
                if event is None:
                    continue
                total += sum(len(value) for value in event.values())
                if expected is None or str(expected) in event.get("data", ""):
                    found = True
                    return total
        finally:
            if not found:
                await self._close_stream()  # an interrupted read cannot be continued
        raise RuntimeError("SSE stream ended before expected event")


class SoapSession(HttpSession):
    """Posts SOAP envelopes."""

    request_type = "SOAP"
    default_method = "call"
    default_timeout = 10.0
    fields = frozenset({"endpoint", "action", "envelope", "content_type", "headers", "expect_contains"})
    required = {"call": ("endpoint",)}

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its action."""
        return str(step.get("action") or method), str(step.get("endpoint", ""))

    async def do_call(self, step: Mapping[str, Any]) -> int:
        """Post ``envelope`` and look for ``expect_contains`` in the answer."""
        headers = {"Content-Type": step.get("content_type", "text/xml; charset=utf-8"),
                   "SOAPAction": step.get("action", "")}
        headers.update({str(key): str(value) for key, value in (step.get("headers") or {}).items()})
        response = await self._send("POST", step["endpoint"], payload_bytes(step.get("envelope", "")), headers)
        expected = step.get("expect_contains")
        if expected and expected not in response.content.decode("utf-8", errors="replace"):
            raise AssertionError(f"soap response missing {expected!r}")
        return len(response.content)


class ConsulSession(HttpSession):
    """Consul's key-value store and service list."""

    request_type = "CONSUL"
    default_host = "http://127.0.0.1:8500"
    fields = frozenset({"addr", "key", "value"})
    required = dict.fromkeys(("put", "get", "delete"), ("key",))

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after the method."""
        return method, self._url(step, method)

    def _url(self, step: Mapping[str, Any], method: str) -> str:
        address = str(step.get("addr") or self.host).rstrip("/")
        if method == "services":
            return f"{address}/v1/agent/services"
        return f"{address}/v1/kv/{urllib.parse.quote(str(step.get('key', '')), safe='/')}"

    async def do_put(self, step: Mapping[str, Any]) -> int:
        """Store ``value`` under ``key``."""
        body = payload_bytes(step.get("value", ""))
        await self._send("PUT", self._url(step, "put"), body)
        return len(body)

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """Read ``key``."""
        return len((await self._send("GET", self._url(step, "get"))).content)

    async def do_delete(self, step: Mapping[str, Any]) -> int:
        """Delete ``key``."""
        await self._send("DELETE", self._url(step, "delete"))
        return 0

    async def do_services(self, step: Mapping[str, Any]) -> int:
        """List the agent's services."""
        return len((await self._send("GET", self._url(step, "services"))).content)


class VaultSession(HttpSession):
    """Vault's HTTP API."""

    request_type = "VAULT"
    default_host = "https://127.0.0.1:8200"
    fields = frozenset({"addr", "path", "token", "data"})
    required = dict.fromkeys(("read", "write", "delete", "list"), ("path",))

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after the method."""
        return method, self._url(step)

    def _url(self, step: Mapping[str, Any]) -> str:
        return f"{str(step.get('addr') or self.host).rstrip('/')}/v1/{str(step.get('path', '')).lstrip('/')}"

    async def _call(self, verb: str, step: Mapping[str, Any], body: bytes | None = None) -> bytes:
        headers = {"Content-Type": "application/json"}
        if step.get("token"):
            headers["X-Vault-Token"] = str(step["token"])
        return (await self._send(verb, self._url(step), body, headers)).content

    async def do_read(self, step: Mapping[str, Any]) -> int:
        """Read a secret."""
        return len(await self._call("GET", step))

    async def do_write(self, step: Mapping[str, Any]) -> int:
        """Write ``data``."""
        body = json.dumps(step.get("data") or {}).encode("utf-8")
        await self._call("POST", step, body)
        return len(body)

    async def do_delete(self, step: Mapping[str, Any]) -> int:
        """Delete a secret."""
        await self._call("DELETE", step)
        return 0

    async def do_list(self, step: Mapping[str, Any]) -> int:
        """List the secrets below a path."""
        return len(await self._call("LIST", step))
