"""HTTP/3 exchanges over aioquic that both engines use."""

import asyncio
import json
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, AsyncContextManager, Dict, List, Mapping, Tuple
from urllib.parse import urlsplit

_BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})


def import_aioquic() -> SimpleNamespace:
    """Import what an HTTP/3 client needs of aioquic, or say how to install it."""
    try:
        from aioquic.asyncio.client import connect
        from aioquic.asyncio.protocol import QuicConnectionProtocol
        from aioquic.h3.connection import H3_ALPN, H3Connection
        from aioquic.h3.events import DataReceived, HeadersReceived
        from aioquic.quic.configuration import QuicConfiguration
        from aioquic.quic.events import ConnectionTerminated, StreamReset
    except ImportError as error:
        raise RuntimeError("aioquic is required for Http3User; install with: pip install aioquic") from error
    return SimpleNamespace(
        connect=connect, QuicConnectionProtocol=QuicConnectionProtocol, H3_ALPN=H3_ALPN, H3Connection=H3Connection,
        DataReceived=DataReceived, HeadersReceived=HeadersReceived, QuicConfiguration=QuicConfiguration,
        ConnectionTerminated=ConnectionTerminated, StreamReset=StreamReset)


@dataclass
class H3Response:
    """One request's response, filled in by the protocol as HTTP/3 events arrive."""

    done: "asyncio.Future[None]"
    status: int = 0
    body: bytearray = field(default_factory=bytearray)

    def fail(self, reason: str) -> None:
        """End the wait for a response that will not come."""
        if not self.done.done():
            self.done.set_exception(ConnectionResetError(reason))


def _status_of(headers: List[Tuple[bytes, bytes]]) -> int:
    return next((int(value) for name, value in headers if name == b":status"), 0)


class _H3Client:
    """The part of a client protocol that is ours; :func:`_client_protocol` puts it on top of aioquic's."""

    aioquic: SimpleNamespace

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._http = self.aioquic.H3Connection(self._quic)
        self._responses: Dict[int, H3Response] = {}
        self._terminated = False

    @property
    def lost(self) -> bool:
        """Tell whether the connection takes no more requests.

        aioquic reports the end only after a pause in which late packets may arrive, so ask it as well
        (``is_closing`` exists since aioquic 1.10).
        """
        return self._terminated or getattr(self._quic, "is_closing", lambda: False)()

    async def request(self, headers: List[Tuple[bytes, bytes]], body: bytes) -> H3Response:
        """Send one request and wait until its response stream ends."""
        if self.lost:
            raise ConnectionResetError("the HTTP/3 connection has ended")
        stream_id = self._quic.get_next_available_stream_id()
        response = H3Response(done=asyncio.get_running_loop().create_future())
        self._responses[stream_id] = response
        try:
            self._http.send_headers(stream_id, headers, end_stream=not body)
            if body:
                self._http.send_data(stream_id, body, end_stream=True)
            self.transmit()
            await response.done
        finally:
            del self._responses[stream_id]
        return response

    def quic_event_received(self, event: Any) -> None:
        """Hand the event to the responses that wait for it."""
        if isinstance(event, self.aioquic.ConnectionTerminated):
            self._terminated = True
            for response in self._responses.values():
                response.fail(f"the HTTP/3 connection ended: {event.reason_phrase or event.error_code}")
        elif isinstance(event, self.aioquic.StreamReset) and event.stream_id in self._responses:
            self._responses[event.stream_id].fail(f"the server reset the stream: {event.error_code}")
        for h3_event in self._http.handle_event(event):
            response = self._responses.get(getattr(h3_event, "stream_id", None))
            if response is not None:
                self._fill(response, h3_event)

    def _fill(self, response: H3Response, event: Any) -> None:
        if isinstance(event, self.aioquic.HeadersReceived):
            response.status = response.status or _status_of(event.headers)
        elif isinstance(event, self.aioquic.DataReceived):
            response.body.extend(event.data)
        if getattr(event, "stream_ended", False) and not response.done.done():
            response.done.set_result(None)


def _client_protocol(aioquic: SimpleNamespace) -> type:
    """Build the client protocol class; aioquic is imported lazily, so its class is only known now."""
    return type("H3ClientProtocol", (_H3Client, aioquic.QuicConnectionProtocol), {"aioquic": aioquic})


def _request_body(step: Mapping[str, Any]) -> bytes:
    if "json" in step:
        return json.dumps(step["json"]).encode("utf-8")
    body = step.get("body", "")
    return body.encode("utf-8") if isinstance(body, str) else bytes(body)


def _request_headers(step: Mapping[str, Any], method: str, url: str) -> List[Tuple[bytes, bytes]]:
    parsed = urlsplit(url)
    authority = f"{parsed.hostname}:{parsed.port}" if parsed.port else str(parsed.hostname)
    path = (parsed.path or "/") + (f"?{parsed.query}" if parsed.query else "")
    pseudo = {":method": method, ":scheme": "https", ":authority": authority, ":path": path}
    given = {str(key).lower(): value for key, value in (step.get("headers") or {}).items()}
    return [(key.encode(), str(value).encode()) for key, value in (*pseudo.items(), *given.items())]


def h3_connection(step: Mapping[str, Any], url: str) -> AsyncContextManager[Any]:
    """Return a context manager that connects to the server of ``url`` and yields the client."""
    aioquic, parsed = import_aioquic(), urlsplit(url)
    settings = aioquic.QuicConfiguration(alpn_protocols=aioquic.H3_ALPN, is_client=True)
    settings.verify_mode = step.get("verify_mode", settings.verify_mode)
    if step.get("ca_file"):
        settings.load_verify_locations(cafile=step["ca_file"])
    return aioquic.connect(parsed.hostname, parsed.port or 443, configuration=settings,
                           create_protocol=_client_protocol(aioquic))


async def h3_request(client: Any, step: Mapping[str, Any], method: str, url: str) -> int:
    """Send the step's request and return the size of the response body.

    Raises ``AssertionError`` when ``expect_status`` is given and the status differs.
    """
    body = _request_body(step) if method in _BODY_METHODS else b""
    response = await client.request(_request_headers(step, method, url), body)
    expected = step.get("expect_status")
    if expected is not None and response.status != int(expected):
        raise AssertionError(f"http3 status expected {expected}, got {response.status}")
    return len(response.body)
