"""What the tests of the asyncio engine's protocol sessions share: servers in the same event loop, and a user."""

import asyncio
from contextlib import AsyncExitStack, asynccontextmanager

from je_load_density.engine.protocols import session_class
from je_load_density.engine.thread_pool import usable_thread_pool


async def measure(user, steps, host="", connection=None):
    """Run ``steps`` once in one session, as a virtual user does, and return the attempts."""
    cls = session_class(user)
    for step in steps:
        cls.validate({**(connection or {}), **step})
    async with AsyncExitStack() as resources:
        resources.enter_context(usable_thread_pool(asyncio.get_running_loop()))
        await cls.prepare(resources)
        session = await resources.enter_async_context(cls(host, connection))
        return [await session.measure(step) for step in steps]


@asynccontextmanager
async def tcp_server(handler):
    """Serve ``handler(reader, writer)`` on a free port of this machine, and yield the port."""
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


def errors(attempts):
    """The error of every request, ``None`` for the ones that passed."""
    return [attempt.entry["error"] for attempt in attempts]


def sizes(attempts):
    """The response length of every request."""
    return [attempt.entry["response_length"] for attempt in attempts]


class HttpServer:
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


def run_http(user, answers, steps, **options):
    """Run ``steps`` against an :class:`HttpServer`; return the attempts and the requests it saw."""
    server = HttpServer(answers)

    async def run():
        async with tcp_server(server) as port:
            return await measure(user, [
                {**step, "endpoint": f"http://127.0.0.1:{port}{step['endpoint']}"} if "endpoint" in step else step
                for step in steps], host=f"http://127.0.0.1:{port}", **options)

    return asyncio.run(run()), server.requests
