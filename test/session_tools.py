"""What the tests of the asyncio engine's protocol sessions share: servers in the same event loop, and a user."""

import asyncio
import datetime
import ipaddress
import socket
from contextlib import AsyncExitStack, asynccontextmanager

from je_load_density.engine.protocols import session_class
from je_load_density.engine.thread_pool import usable_thread_pool


def run(main):
    """``asyncio.run`` for a test with a server: name lookups work although another test imported Locust."""
    async def inside():
        with usable_thread_pool(asyncio.get_running_loop()):
            return await main

    return asyncio.run(inside())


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


def free_port():
    """A TCP port of this machine that nobody listens on right now."""
    with socket.create_server(("127.0.0.1", 0)) as listener:
        return listener.getsockname()[1]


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


def write_certificate(directory):
    """Self-signed certificate for 127.0.0.1; returns ``(cert_path, key_path)``."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), True)
        .sign(key, hashes.SHA256())
    )
    cert_path = directory / "cert.pem"
    key_path = directory / "key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption(),
    ))
    return cert_path, key_path
