"""Protocol users of the asyncio engine against real servers in the same event loop."""

import asyncio
import json
import subprocess
import sys
import types
from contextlib import asynccontextmanager

import pytest

from je_load_density.engine.asyncio_engine import run_async_load
from je_load_density.engine.entrypoints import start_test
from je_load_density.engine.name_lookup import threads_are_greenlets
from je_load_density.engine.protocols import grpc_session, session_class




async def _measure(user, steps, host="", connection=None):
    """Run ``steps`` once in one session, as a virtual user does, and return the attempts."""
    cls = session_class(user)
    for step in steps:
        cls.validate({**(connection or {}), **step})
    async with cls(host, connection) as session:
        return [await session.measure(step) for step in steps]


@asynccontextmanager
async def _tcp(handler):
    async def handle(reader, writer):
        try:
            await handler(reader, writer)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    try:
        yield server.sockets[0].getsockname()[1]
    finally:
        server.close()


def _errors(attempts):
    return [attempt.entry["error"] for attempt in attempts]


def _sizes(attempts):
    return [attempt.entry["response_length"] for attempt in attempts]


def test_socket_user_exchanges_tcp_and_udp():
    async def echo(reader, writer):
        writer.write(await reader.read(100))
        await writer.drain()

    class UdpEcho(asyncio.DatagramProtocol):
        def connection_made(self, transport):
            self.transport = transport

        def datagram_received(self, data, address):
            self.transport.sendto(data, address)

    async def run():
        udp, _ = await asyncio.get_running_loop().create_datagram_endpoint(UdpEcho, local_addr=("127.0.0.1", 0))
        async with _tcp(echo) as port:
            attempts = await _measure("socket_user", [
                {"payload": "ping", "expect_bytes": 4, "expect_substring": "ing"},
                {"payload": "hex:00ff", "expect_bytes": 2},
                {"payload": "ping", "expect_bytes": 4, "expect_substring": "pong"},
                {"protocol": "udp", "target": f"127.0.0.1:{udp.get_extra_info('sockname')[1]}",
                 "payload": "datagram", "expect_bytes": 8, "name": "over udp"},
            ], host=f"127.0.0.1:{port}")
        udp.close()
        return attempts, port

    attempts, port = asyncio.run(run())
    assert _errors(attempts) == [None, None, "expected 'pong' in response", None]
    assert _sizes(attempts) == [8, 4, 0, 16]
    assert attempts[0].entry["Method"] == "TCP"
    assert attempts[0].entry["name"] == f"tcp:127.0.0.1:{port}"
    assert (attempts[3].entry["Method"], attempts[3].entry["name"]) == ("UDP", "over udp")
    assert attempts[2].entry["error_kind"] == "assertion"


def test_silent_server_is_a_timeout():
    async def silent(reader, _writer):
        await reader.read()

    async def run():
        async with _tcp(silent) as port:
            return await _measure("socket_user", [{"expect_bytes": 1, "timeout": 0.05}], host=f"127.0.0.1:{port}")

    entry = asyncio.run(run())[0].entry
    assert entry["error"] == "no answer within 0.05 seconds"
    assert entry["error_kind"] == "timeout"
    assert entry["response_time_ms"] >= 40


def test_websocket_user_keeps_its_socket_and_reconnects_after_the_server_closed_it():
    websockets = pytest.importorskip("websockets.asyncio.server")
    opened = []

    async def echo(socket):
        opened.append(socket)
        async for message in socket:
            if message == "bye":
                return
            await socket.send(message)

    async def run():
        async with websockets.serve(echo, "127.0.0.1", 0) as server:
            url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            return await _measure("websocket_user", [
                {"method": "connect", "request_url": url},
                {"method": "sendrecv", "payload": "hello", "expect": "ell"},
                {"method": "sendrecv", "payload": {"a": 1}, "expect": '"a"'},
                {"method": "sendrecv", "payload": "bye"},
                {"method": "sendrecv", "payload": "again"},
                {"method": "close"},
            ])

    attempts = asyncio.run(run())
    assert [error is None for error in _errors(attempts)] == [True, True, True, False, True, True]
    assert _sizes(attempts)[:3] == [0, 10, 16]
    assert len(opened) == 2


def test_graphql_user_reads_until_the_server_completes():
    websockets = pytest.importorskip("websockets.asyncio.server")

    async def subscriptions(socket):
        assert json.loads(await socket.recv())["type"] == "connection_init"
        await socket.send('{"type": "connection_ack"}')
        async for message in socket:
            request = json.loads(message)
            if request["type"] != "subscribe":
                continue
            if "broken" in request["payload"]["query"]:
                await socket.send(json.dumps({"id": request["id"], "type": "error", "payload": []}))
                continue
            await socket.send(json.dumps({"id": request["id"], "type": "next", "payload": {}}))
            await socket.send(json.dumps({"id": request["id"], "type": "complete"}))

    async def run():
        async with websockets.serve(subscriptions, "127.0.0.1", 0,
                                    subprotocols=["graphql-transport-ws"]) as server:
            return await _measure("graphql_ws_user", [
                {"method": "connect", "headers": ["X-Test: yes"]},
                {"method": "subscribe", "query": "subscription { x }", "max_messages": 10},
                {"method": "subscribe", "query": "broken"},
                {"method": "complete"},
            ], connection={"url": f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"})

    attempts = asyncio.run(run())
    assert [error is None for error in _errors(attempts)] == [True, True, False, True]
    assert "GraphQL error" in attempts[2].entry["error"]


class _HttpServer:
    """Answer each path with what the test set up, and remember the requests."""

    def __init__(self, answers):
        self.answers = answers
        self.requests = []

    async def __call__(self, reader, writer):
        while head := await reader.readuntil(b"\r\n\r\n"):
            lines = head.decode().split("\r\n")
            method, path, _ = lines[0].split(" ")
            headers = dict(line.lower().split(": ", 1) for line in lines[1:] if line)
            body = await reader.readexactly(int(headers.get("content-length", 0)))
            self.requests.append((method, path, headers, body))
            status, content = self.answers.get(path, (404, b""))
            writer.write(f"HTTP/1.1 {status} X\r\nContent-Length: {len(content)}\r\n\r\n".encode() + content)
            await writer.drain()


def _http(user, answers, steps, **options):
    server = _HttpServer(answers)

    async def run():
        async with _tcp(server) as port:
            return await _measure(user, [
                {**step, "endpoint": f"http://127.0.0.1:{port}{step['endpoint']}"} if "endpoint" in step else step
                for step in steps], host=f"http://127.0.0.1:{port}", **options)

    return asyncio.run(run()), server.requests


def test_sse_user_waits_for_an_event():
    stream = b": hi\n\nevent: start\ndata: one\n\ndata: ready now\n\n"
    attempts, _requests = _http("sse_user", {"/": (200, stream)}, [
        {"method": "wait"}, {"method": "open"}, {"method": "wait", "expect": "ready"},
        {"method": "wait", "expect": "never"}, {"method": "wait"}, {"method": "close"}])
    assert _errors(attempts) == ["SSE stream not open", None, None, "SSE stream ended before expected event",
                                 "SSE stream not open", None]
    assert _sizes(attempts)[2] == len("hi" + "start" + "one" + "ready now")


def test_soap_user_posts_the_envelope():
    attempts, requests = _http("soap_user", {"/svc": (200, b"<Done/>"), "/down": (500, b"")}, [
        {"endpoint": "/svc", "action": "urn:Do", "envelope": "<E/>", "expect_contains": "Done"},
        {"endpoint": "/svc", "expect_contains": "Missing"}, {"endpoint": "/down"}])
    assert _errors(attempts) == [None, "soap response missing 'Missing'", "HTTP 500"]
    method, _path, headers, body = requests[0]
    assert (method, headers["soapaction"], body) == ("POST", "urn:do", b"<E/>")
    assert attempts[0].entry["name"] == "urn:Do"


def test_consul_and_vault_users_call_their_apis():
    attempts, requests = _http("consul_user", {"/v1/kv/a/b%20c": (200, b"true"), "/v1/agent/services": (200, b"{}")}, [
        {"method": "put", "key": "a/b c", "value": "yes"}, {"method": "get", "key": "a/b c"},
        {"method": "services"}, {"method": "get", "key": "none"}])
    assert _errors(attempts) == [None, None, None, "HTTP 404"]
    assert _sizes(attempts) == [3, 4, 2, 0]
    assert requests[0][0] == "PUT"
    attempts, requests = _http("vault_user", {"/v1/secret/x": (200, b"{}")}, [
        {"method": "write", "path": "/secret/x", "data": {"k": 1}}, {"method": "list", "path": "secret/x"}],
        connection={"token": "test-token"})
    assert _errors(attempts) == [None, None]
    assert [(method, headers["x-vault-token"]) for method, _path, headers, _body in requests] == [
        ("POST", "test-token"), ("LIST", "test-token")]


async def _redis_server(reader, writer):
    """Speak enough of the Redis protocol for the commands under test."""
    store = {}
    while line := await reader.readline():
        words = []
        for _ in range(int(line[1:])):
            size = int((await reader.readline())[1:])
            words.append((await reader.readexactly(size + 2))[:-2])
        command, key = words[0].upper(), words[1] if len(words) > 1 else b""
        if command == b"SET":
            store[key] = words[2]
            answer = b"+OK\r\n"
        elif command == b"GET":
            answer = b"$%d\r\n%s\r\n" % (len(store[key]), store[key]) if key in store else b"$-1\r\n"
        elif command in {b"INCR", b"INCRBY"}:
            store[key] = str(int(store.get(key, 0)) + 1).encode()
            answer = b":%s\r\n" % store[key]
        else:
            answer = b"-ERR unknown command\r\n"
        writer.write(answer)
        await writer.drain()


def test_redis_user_sends_commands():
    pytest.importorskip("redis")

    async def run():
        async with _tcp(_redis_server) as port:
            return await _measure("redis_user", [
                {"method": "set", "key": "k", "value": "v1"}, {"method": "get", "key": "k", "expect": "v1"},
                {"method": "get", "key": "k", "expect": "other"}, {"method": "get", "key": "none"},
                {"method": "incr", "key": "n"},
            ], connection={"url": f"redis://127.0.0.1:{port}/0?protocol=2"})

    attempts = asyncio.run(run())
    assert _errors(attempts) == [None, None, "redis expected 'other', got 'v1'", None, None]
    assert _sizes(attempts) == [1, 2, 0, 0, 1]


_GRPC_TEST = "test_grpc_user_calls_every_kind_of_rpc"


class _Text:
    """Stands in for a generated message."""

    def __init__(self, text=""):
        self.text = text

    def ByteSize(self):  # noqa: N802 - protobuf's name
        return len(self.text)


class _Stub:
    """Stands in for a generated stub."""

    def __init__(self, channel):
        codec = {"request_serializer": lambda message: message.text.encode(),
                 "response_deserializer": lambda data: _Text(data.decode())}
        self.Unary = channel.unary_unary("/test.Echo/Unary", **codec)
        self.Down = channel.unary_stream("/test.Echo/Down", **codec)
        self.Up = channel.stream_unary("/test.Echo/Up", **codec)
        self.Both = channel.stream_stream("/test.Echo/Both", **codec)


def test_grpc_user_calls_every_kind_of_rpc(monkeypatch):
    grpc = pytest.importorskip("grpc")
    if threads_are_greenlets():  # another test imported Locust, so this one needs a process of its own
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"{__file__}::{_GRPC_TEST}"],
            capture_output=True, text=True, timeout=60, check=False)
        assert completed.returncode == 0, completed.stdout
        return
    from grpc import aio

    module = types.ModuleType("async_protocol_stubs")
    module.EchoStub, module.Text = _Stub, _Text
    monkeypatch.setitem(sys.modules, module.__name__, module)

    async def unary(request, context):
        assert ("x-token", "t") in tuple(context.invocation_metadata())
        return request

    async def down(request, _context):
        for _ in range(3):
            yield request

    async def up(requests, _context):
        return b"".join([request async for request in requests])

    async def both(requests, _context):
        async for request in requests:
            yield request

    async def run():
        server = aio.server()
        server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler("test.Echo", {
            "Unary": grpc.unary_unary_rpc_method_handler(unary), "Down": grpc.unary_stream_rpc_method_handler(down),
            "Up": grpc.stream_unary_rpc_method_handler(up), "Both": grpc.stream_stream_rpc_method_handler(both),
        }),))
        port = server.add_insecure_port("127.0.0.1:0")
        await server.start()
        base = {"stub_path": "async_protocol_stubs.EchoStub", "request_path": "async_protocol_stubs.Text"}
        try:
            return await _measure("grpc_user", [
                {**base, "method": "Unary", "payload": {"text": "four"}, "metadata": {"x-token": "t"}},
                {**base, "method": "Down", "payload": {"text": "ab"}, "rpc": "server_stream"},
                {**base, "method": "Up", "payload": [{"text": "a"}, {"text": "bcd"}], "rpc": "client_stream"},
                {**base, "method": "Both", "payload": [{"text": "a"}, {"text": "bc"}], "rpc": "bidi"},
                {**base, "method": "Missing"},
            ], host=f"127.0.0.1:{port}")
        finally:
            await server.stop(None)

    attempts = asyncio.run(run())
    assert _errors(attempts)[:4] == [None] * 4
    assert _sizes(attempts)[:4] == [4, 6, 4, 3]
    assert "Missing" in attempts[4].entry["error"]
    assert attempts[0].entry["name"] == "async_protocol_stubs.EchoStub.Unary"


@pytest.mark.parametrize("user, task, message", [
    ("socket_user", {"protocol": "sctp"}, "Unsupported SOCKET method 'sctp'; choose from tcp, udp"),
    ("socket_user", {"target": "no-port"}, "host:port"),
    ("redis_user", {"method": "get"}, "REDIS get requires key"),
    ("redis_user", {"method": "get", "key": "k", "ttl": 3}, r"Unsupported REDIS task fields: \['ttl'\]"),
    ("grpc_user", {"method": "Say"}, "requires stub_path, request_path"),
    ("websocket_user", {"timeout": 0}, "timeout"),
    ("websocket_user", {"retry": {"unknown": 1}}, "retry"),
    ("kafka_user", {"method": "produce"}, "does not support 'kafka_user'; choose from async_http_user, consul_user"),
])
def test_tasks_that_cannot_work_are_refused_before_the_run(user, task, message):
    with pytest.raises(ValueError, match=message):
        start_test({"user": user}, 1, 1, 1, engine="asyncio", tasks=[task])


def test_grpc_is_refused_where_it_would_hang(monkeypatch):
    pytest.importorskip("grpc")
    monkeypatch.setattr(grpc_session, "threads_are_greenlets", lambda: True)
    with pytest.raises(RuntimeError, match="process of its own"):
        start_test({"user": "grpc_user"}, 1, 1, 1, engine="asyncio",
                   tasks=[{"method": "Say", "stub_path": "a.B", "request_path": "a.C"}])


def test_missing_client_library_stops_the_run_before_it_starts(monkeypatch):
    monkeypatch.setitem(sys.modules, "redis", None)
    with pytest.raises(RuntimeError, match=r"install je_load_density\[redis\]"):
        start_test({"user": "redis_user"}, 1, 1, 1, engine="asyncio", tasks=[{"method": "get", "key": "k"}])


def test_a_mix_shares_the_users_by_weight():
    users = {"tcp": set(), "http": set()}

    async def run():
        async def tcp(reader, _writer):
            await reader.read(10)

        http = _HttpServer({"/": (200, b"ok")})
        async with _tcp(tcp) as tcp_port, _tcp(http) as http_port:
            handles = []
            result = await run_async_load(None, 8, 0.6, spawn_rate=1000, on_environment=handles.append, user_mix=[
                {"user": "socket_user", "weight": 3, "host": f"127.0.0.1:{tcp_port}",
                 "tasks": [{"payload": "x", "name": "raw", "think_time": 0.05}]},
                {"user": "http_user", "host": f"http://127.0.0.1:{http_port}",
                 "tasks": [{"request_url": "/", "name": "web", "think_time": 0.05}]},
            ], stop_requested=lambda: users["tcp"].update(_kinds(handles[0], "raw")) or users["http"].update(
                _kinds(handles[0], "web")))
            return result

    def _kinds(handle, name):
        return {task for task, load in handle._workload_of.items() if load.users.payload["tasks"][0]["name"] == name}

    summary = asyncio.run(run())["summary"]
    assert (len(users["tcp"]), len(users["http"])) == (6, 2)
    assert set(summary["per_name"]) == {"raw", "web"}
    assert summary["totals"]["failures"] == 0


@pytest.mark.parametrize("detail, options, message", [
    ({"users": [{"user": "kafka_user", "tasks": []}]}, {}, r"users\[0\] needs a supported user type"),
    ({"users": [{"user": "http_user", "tasks": [{"request_url": "http://a/"}], "wait": 1}]}, {}, "wait"),
    ({"users": [{"user": "http_user"}, {"user": "socket_user"}]},
     {"load_shape": "arrival_rate", "shape_config": {"rate": 1}, "tasks": [{"name": "x"}]}, "request_url"),
    ({"users": [{"user": "socket_user"}, {"user": "socket_user"}]},
     {"load_shape": "arrival_rate", "shape_config": {"rate": 1}, "tasks": [{"name": "x"}]}, "one kind of user"),
])
def test_a_mix_that_cannot_work_is_refused(detail, options, message):
    with pytest.raises(ValueError, match=message):
        start_test(detail, 1, 1, 1, engine="asyncio", **options)
