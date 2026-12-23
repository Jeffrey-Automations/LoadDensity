"""
Shared helpers for protocol user templates.

Centralises the Locust ``request`` event firing pattern so every new
template (SMTP, IMAP, FTP, AMQP, NATS, etc.) avoids duplicating the same
event-dispatch boilerplate.
"""

import asyncio
import inspect
import json
import time
from email.message import EmailMessage
from functools import partial
from typing import Any, Callable, Coroutine, Dict, Mapping, Optional, TypeVar

from je_load_density.engine.thread_pool import run_inline
from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template.scenario_runner import run_steps

T = TypeVar("T")


def new_template_event_loop() -> asyncio.AbstractEventLoop:
    """Return a new event loop for a template that drives an asyncio client from a Locust user.

    Work for the loop's thread pool, such as a host name lookup, runs in the calling thread.
    Under Locust, gevent turns the pool's threads into greenlets, and on Windows they never run
    while the loop waits on IOCP, so that work would never be done. An inline lookup is
    cooperative under gevent and an ordinary blocking call without it.
    """
    loop = asyncio.new_event_loop()
    loop.run_in_executor = partial(run_inline, loop)  # type: ignore[method-assign]
    return loop


def run_template_coroutine(coro: Coroutine[Any, Any, T]) -> T:
    """Run ``coro`` to completion on a fresh :func:`new_template_event_loop` loop, like ``asyncio.run``.

    The loop is the thread's current event loop while it runs. Tasks still pending when ``coro``
    finishes are cancelled, and the loop is closed.
    """
    loop = new_template_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        try:
            pending = asyncio.all_tasks(loop)
            for leftover in pending:
                leftover.cancel()
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
        finally:
            asyncio.set_event_loop(None)
            loop.close()


def request_start_epoch(monotonic_start: float) -> float:
    """Convert a duration clock start to the wall-clock epoch used by request charts."""
    return time.time() - (time.monotonic() - monotonic_start)


def fire_request_event(
    environment: Any,
    request_type: str,
    name: str,
    start: float,
    response_length: int = 0,
    exception: Optional[BaseException] = None,
) -> None:
    """Fire a Locust ``request`` event with consistent shape."""
    environment.events.request.fire(
        request_type=request_type,
        name=name,
        response_time=(time.monotonic() - start) * 1000,
        response_length=response_length,
        exception=exception,
        context={},
        url=name,
        response=None,
        start_time=request_start_epoch(start),
    )


def run_template_tasks(proxy_key: str, execute: Callable[[Dict[str, Any]], None]) -> None:
    """Run one pass of the scenario configured for a user type; ``execute`` performs one task."""
    proxy_user = locust_wrapper_proxy.get_user(proxy_key)
    if not proxy_user or not proxy_user.tasks:
        return
    raw_tasks = proxy_user.tasks
    listed = raw_tasks.get("tasks") if isinstance(raw_tasks, dict) else raw_tasks
    if not isinstance(listed, list):
        load_density_logger.warning(f"{proxy_key}.tasks must be a list")
        return
    run_steps(raw_tasks, execute, getattr(getattr(execute, "__self__", None), "environment", None))


def absolute_url(host: str, url: str) -> str:
    """Return ``url``, below ``host`` when it is only a path. As with Locust's HTTP users, the host's own path stays."""
    return url if "://" in url or not host else f"{host.rstrip('/')}/{url.lstrip('/')}"


def default_host(proxy_key: str, fallback: Any) -> Any:
    """Return the ``host`` given to the template's ``set_wrapper_*`` setter, or ``fallback``.

    The setter's ``host`` is the user's default host: steps that name their own target still win.
    """
    proxy_user = locust_wrapper_proxy.get_user(proxy_key)
    return getattr(proxy_user, "host", None) or fallback


def with_connection_defaults(proxy_key: str, step: Dict[str, Any]) -> Dict[str, Any]:
    """Merge the ``connection`` dict given to the setter under ``step``; keys in the step win.

    Returns ``step`` itself when no ``connection`` dict was given.
    """
    proxy_user = locust_wrapper_proxy.get_user(proxy_key)
    connection = getattr(proxy_user, "connection", None)
    if not isinstance(connection, dict) or not connection:
        return step
    return {**connection, **step}


def payload_bytes(value: Any) -> bytes:
    """Encode a step's payload for sending.

    Text is UTF-8, bytes pass through, ``None`` is empty, dicts and lists become JSON, and any
    other value is sent as its text form. ``bytes(value)`` is not used: ``bytes(5)`` is five zero
    bytes, and ``bytes({...})`` raises.
    """
    if value is None:
        return b""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if isinstance(value, (dict, list)):
        return json.dumps(value).encode("utf-8")
    return str(value).encode("utf-8")


def mail_message(step: Mapping[str, Any]) -> EmailMessage:
    """Build the message of a step from its ``from``, ``to`` (one address or a list), ``subject`` and ``body``."""
    message = EmailMessage()
    receivers = step.get("to", [])
    message["From"] = step.get("from", "")
    message["To"] = ", ".join(receivers) if isinstance(receivers, list) else str(receivers)
    message["Subject"] = step.get("subject", "")
    message.set_content(step.get("body", ""))
    return message


def check_ldap_result(connection: Any) -> None:
    """Raise ``RuntimeError`` when the server refused the last operation, which ldap3 only returns.

    ldap3's own ``raise_exceptions`` is not used: with it, connecting to a server that hides its schema fails.
    """
    from ldap3.core.results import DO_NOT_RAISE_EXCEPTIONS

    result = connection.result
    if result["result"] not in DO_NOT_RAISE_EXCEPTIONS:
        raise RuntimeError(f"ldap refused: {result['description']} {result['message'] or ''}".rstrip())


def modbus_unit(method: Callable[..., Any], step: Dict[str, Any]) -> Dict[str, int]:
    """Return the step's ``unit`` under the keyword that this pymodbus accepts.

    pymodbus 3.15 renamed ``slave`` to ``device_id``; passing ``slave`` there raises TypeError.
    """
    unit = int(step.get("unit", 1))
    try:
        parameters = inspect.signature(method).parameters
    except (TypeError, ValueError):
        return {"slave": unit}
    return {"device_id": unit} if "device_id" in parameters else {"slave": unit}


def opcua_node(client: Any, node_id: str) -> Any:
    """Return a node of an asyncua client by the text form of its id, which asyncua 3 does not accept itself."""
    from asyncua import ua

    return client.get_node(ua.NodeId.from_string(node_id))


def wire_bytes(value: Any) -> bytes:
    """Encode the payload of a raw socket step; text that starts with ``hex:`` holds bytes in hexadecimal."""
    if isinstance(value, str) and value.startswith("hex:"):
        return bytes.fromhex(value[4:])
    return value if isinstance(value, bytes) else str(value or "").encode("utf-8")


def require_text(data: Any, expected: Any) -> None:
    """Raise ``AssertionError`` unless ``data`` contains ``expected``; ``None`` expects nothing."""
    text = data.decode("utf-8", errors="replace") if isinstance(data, bytes) else str(data)
    if expected is not None and str(expected) not in text:
        raise AssertionError(f"expected {expected!r} in response")


def receive_message(socket: Any) -> Any:
    """Return the next message of a websocket-client socket; raise ``ConnectionError`` when the server closed it.

    websocket-client answers a close frame with an empty message, which would count as a success.
    """
    data = socket.recv()
    if not data and not socket.connected:
        raise ConnectionError("the server closed the WebSocket")
    return data


class SseEvents:
    """Put the lines of a Server-Sent Events stream together to events."""

    def __init__(self) -> None:
        self._event: Dict[str, str] = {}

    def feed(self, line: str) -> Optional[Dict[str, str]]:
        """Take the next line; return an event once an empty line ended it."""
        if not line:
            event, self._event = self._event, {}
            return event or None
        key, _, value = line.partition(":")
        self._event[key.strip()] = value.lstrip()
        return None


def coerce_response_length(value: Any) -> int:
    """Best-effort length for an arbitrary response payload."""
    if value is None:
        return 0
    if isinstance(value, (bytes, bytearray)):
        return len(value)
    if isinstance(value, str):
        return len(value.encode("utf-8"))
    try:
        return len(value)
    except TypeError:
        return 1
