"""Files, mail, memcached, Thrift and HTTP/3 on the asyncio engine, against servers in the same event loop."""

import asyncio
import ssl

import pytest

from je_load_density.engine.protocols import session_class

from .session_tools import errors, measure, run, sizes, tcp_server, write_certificate


def test_ftp_moves_files_and_reports_refusals(tmp_path):
    aioftp = pytest.importorskip("aioftp")
    served, big = tmp_path / "served", tmp_path / "big.bin"
    served.mkdir()
    (served / "small.txt").write_bytes(b"hello")
    big.write_bytes(b"x" * 300_000)

    async def scenario():
        server = aioftp.Server([aioftp.User("user", "secret", base_path=served)])
        await server.start("127.0.0.1", 0)
        connection = {"host": "127.0.0.1", "port": server.server.sockets[0].getsockname()[1]}
        try:
            return await measure("ftp_user", [
                {"method": "connect"},
                {"method": "login", "username": "user", "password": "secret"},
                {"method": "upload", "local": str(big)},
                {"method": "download", "remote": "big.bin"},
                {"method": "download", "remote": "small.txt", "local": str(tmp_path / "copy.txt")},
                {"method": "download", "remote": "missing"},
                {"method": "list"},
                {"method": "quit"},
                {"method": "list"},
                {"method": "login", "username": "user", "password": "wrong"},
            ], connection=connection)
        finally:
            await server.close()

    attempts = run(scenario())
    failed = [error is not None for error in errors(attempts)]
    assert failed == [False] * 5 + [True] + [False] * 3 + [True]
    assert sizes(attempts)[2:5] == [300_000, 300_000, 5]
    assert sizes(attempts)[6] == sizes(attempts)[8] > 0  # signed in again with the name from the login step
    assert (tmp_path / "copy.txt").read_bytes() == b"hello"
    assert (served / "big.bin").stat().st_size == 300_000


def test_sftp_moves_files_and_refuses_a_wrong_password(tmp_path):
    asyncssh = pytest.importorskip("asyncssh")
    served, local = tmp_path / "served", tmp_path / "local.bin"
    served.mkdir()
    (served / "small.txt").write_bytes(b"hello")
    local.write_bytes(b"x" * 100_000)

    class Login(asyncssh.SSHServer):
        def begin_auth(self, _username):
            return True

        def password_auth_supported(self):
            return True

        def validate_password(self, _username, password):
            return password == "secret"

    async def scenario():
        server = await asyncssh.listen(
            "127.0.0.1", 0, server_factory=Login, server_host_keys=[asyncssh.generate_private_key("ssh-ed25519")],
            sftp_factory=lambda channel: asyncssh.SFTPServer(channel, chroot=str(served).encode()))
        connection = {"host": "127.0.0.1", "port": server.sockets[0].getsockname()[1], "username": "user"}
        try:
            return await measure("sftp_user", [
                {"method": "list"},
                {"method": "upload", "local": str(local), "remote": "renamed.bin"},
                {"method": "download", "remote": "renamed.bin"},
                {"method": "download", "remote": "small.txt", "local": str(tmp_path / "copy.txt")},
                {"method": "download", "remote": "missing"},
                {"method": "disconnect"},
            ], connection={**connection, "password": "secret"}), await measure(
                "sftp_user", [{"method": "list"}], connection={**connection, "password": "wrong"})
        finally:
            server.close()

    attempts, refused = run(scenario())
    assert sizes(attempts) == [len("small.txt"), 100_000, 100_000, 5, 0, 0]
    assert [error is not None for error in errors(attempts)] == [False] * 4 + [True, False]
    assert (served / "renamed.bin").stat().st_size == 100_000
    assert "Permission denied" in errors(refused)[0]


def test_smtp_sends_mail_and_reports_a_refused_login():
    pytest.importorskip("aiosmtplib")
    smtp = pytest.importorskip("aiosmtpd.smtp")
    received = []

    class Mailbox:
        async def handle_DATA(self, _server, _session, envelope):  # noqa: N802 - the name aiosmtpd calls
            received.append((envelope.mail_from, envelope.rcpt_tos, envelope.content))
            return "250 stored"

    def sign_in(_server, _session, _envelope, _mechanism, data):
        return smtp.AuthResult(success=data.password == b"secret", handled=False)

    async def scenario():
        server = await asyncio.get_running_loop().create_server(
            lambda: smtp.SMTP(Mailbox(), authenticator=sign_in, auth_require_tls=False), "127.0.0.1", 0)
        try:
            return await measure("smtp_user", [
                {"method": "connect"},
                {"method": "login", "username": "user", "password": "secret"},
                {"method": "send", "from": "a@example.com", "to": ["b@example.com", "c@example.com"],
                 "subject": "hi", "body": "text"},
                {"method": "quit"},
                {"method": "send", "from": "a@example.com", "to": "b@example.com", "body": "again"},
                {"method": "connect"},
                {"method": "login", "username": "user", "password": "wrong"},
            ], connection={"host": "127.0.0.1", "port": server.sockets[0].getsockname()[1]})
        finally:
            server.close()

    attempts = run(scenario())
    assert errors(attempts)[:6] == [None] * 6
    assert "535" in errors(attempts)[6]
    assert [(sender, receivers) for sender, receivers, _content in received] == [
        ("a@example.com", ["b@example.com", "c@example.com"]), ("a@example.com", ["b@example.com"])]
    assert b"Subject: hi" in received[0][2]
    assert sizes(attempts)[2] > 0


_IMAP_ANSWERS = {
    "CAPABILITY": b"* CAPABILITY IMAP4rev1\r\n",
    "SELECT": b"* 2 EXISTS\r\n",
    "SEARCH": b"* SEARCH 1 2\r\n",
    "FETCH": b"* 1 FETCH (RFC822 {5}\r\nhello)\r\n",
    "LOGOUT": b"* BYE\r\n",
}


async def _imap_server(reader, writer):
    writer.write(b"* OK ready\r\n")
    while line := await reader.readline():
        tag, command, *arguments = line.decode().split()
        writer.write(_IMAP_ANSWERS.get(command, b""))
        refused = "wrong" in " ".join(arguments)
        writer.write(f"{tag} {'NO refused' if refused else 'OK done'}\r\n".encode())
        await writer.drain()


def test_imap_reads_a_mailbox_and_reports_a_refused_command():
    pytest.importorskip("aioimaplib")

    async def scenario():
        async with tcp_server(_imap_server) as port:
            return await measure("imap_user", [
                {"method": "connect"},
                {"method": "login", "username": "user", "password": "secret"},
                {"method": "select"},
                {"method": "search"},
                {"method": "fetch", "msg_id": 1},
                {"method": "select", "mailbox": "wrong"},
                {"method": "logout"},
            ], connection={"host": "127.0.0.1", "port": port})

    attempts = run(scenario())
    assert [error is not None for error in errors(attempts)] == [False] * 5 + [True, False]
    assert "imap command failed: NO" in errors(attempts)[5]
    assert sizes(attempts)[3] == len("1 2")
    assert sizes(attempts)[4] > len("hello")


class _Memcached:
    """The text protocol; a value ``slow`` is stored after the client gave up."""

    def __init__(self):
        self.values = {}
        self.connections = 0

    async def __call__(self, reader, writer):
        self.connections += 1
        while line := await reader.readline():
            command, key, *rest = line.split()
            if command == b"set":
                value = (await reader.readexactly(int(rest[2]) + 2))[:-2]
                if value == b"slow":
                    await asyncio.sleep(0.3)
                self.values[key] = value
                writer.write(b"SERVER_ERROR out of memory\r\n" if value == b"big" else b"STORED\r\n")
            elif command == b"get":
                value = self.values.get(key)
                writer.write(b"END\r\n" if value is None else b"VALUE %b 0 %d\r\n%b\r\nEND\r\n" % (
                    key, len(value), value))
            else:
                writer.write(b"DELETED\r\n" if self.values.pop(key, None) is not None else b"NOT_FOUND\r\n")
            await writer.drain()


def test_memcached_reads_what_it_stored_and_drops_a_connection_that_owes_an_answer():
    server = _Memcached()

    async def scenario():
        async with tcp_server(server) as port:
            return await measure("memcached_user", [
                {"method": "set", "key": "one", "value": "a\r\nEND\r\nb"},
                {"method": "get", "key": "one"},
                {"method": "get", "key": "none"},
                {"method": "set", "key": "two", "value": "slow", "timeout": 0.1},
                {"method": "get", "key": "one"},
                {"method": "set", "key": "one", "value": "big"},
                {"method": "delete", "key": "one"},
                {"method": "delete", "key": "one"},
                {"method": "get", "key": "two words"},
                {"method": "close"},
            ], host="127.0.0.1", connection={"port": port})

    attempts = run(scenario())
    assert sizes(attempts) == [9, 9, 0, 0, 9, 0, 0, 0, 0, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [3, 5, 8]
    assert "out of memory" in errors(attempts)[5]
    assert server.connections == 2


def test_thrift_calls_a_service_and_reports_its_error(tmp_path):
    pytest.importorskip("thriftpy2")
    import thriftpy2
    from thriftpy2.contrib.aio.rpc import make_server
    from thriftpy2.contrib.aio.socket import StreamHandler

    description = tmp_path / "echo.thrift"
    description.write_text("exception Refused { 1: string why }\n"
                           "service Echo { string say(1: string text) throws (1: Refused refused) }\n",
                           encoding="utf-8")
    module = thriftpy2.load(str(description), module_name="echo_thrift")

    class Handler:
        async def say(self, text):
            if text == "no":
                raise module.Refused(why="not that")
            return text * 2

    async def scenario():
        server = make_server(module.Echo, Handler(), host="127.0.0.1", port=1, loop=asyncio.get_running_loop())

        async def serve(reader, writer):
            await server.handle(StreamHandler(reader, writer))

        async with tcp_server(serve) as port:
            return await measure("thrift_user", [
                {"method": "connect", "port": port, "thrift_file": str(description), "service": "Echo"},
                {"method": "call", "function": "say", "args": ["abc"]},
                {"method": "call", "function": "say", "kwargs": {"text": "no"}},
                {"method": "call", "function": "say", "args": ["a"]},
                {"method": "close"},
            ])

    attempts = run(scenario())
    assert [error is not None for error in errors(attempts)] == [False, False, True, False, False]
    assert sizes(attempts) == [0, 6, 0, 2, 0]
    assert "not that" in errors(attempts)[2]
    assert [attempt.entry["name"] for attempt in attempts] == ["connect", "say", "say", "say", "close"]


def test_http3_keeps_its_connection_until_the_server_ends_it(tmp_path):
    pytest.importorskip("aioquic")
    from aioquic.asyncio import serve
    from aioquic.h3.connection import H3_ALPN
    from aioquic.quic.configuration import QuicConfiguration

    from .h3_recording_server import RecordingH3Server

    certificate, key = write_certificate(tmp_path)
    connections = []

    def protocol(*arguments, **options):
        connections.append(RecordingH3Server(*arguments, log_path=tmp_path / "requests.log", **options))
        return connections[-1]

    async def scenario():
        settings = QuicConfiguration(is_client=False, alpn_protocols=H3_ALPN)
        settings.load_cert_chain(certificate, key)
        server = await serve("127.0.0.1", 0, configuration=settings, create_protocol=protocol)
        host = f"https://127.0.0.1:{server._transport.get_extra_info('sockname')[1]}"
        try:
            async with session_class("http3_user")(host, {"ca_file": str(certificate)}) as session:
                attempts = [await session.measure(step) for step in (
                    {"request_url": "/one"},
                    {"method": "POST", "request_url": f"{host}/two", "json": {"a": 1}, "expect_status": 200},
                    {"request_url": "/three", "headers": {"x-status": 503}, "expect_status": 200})]
                assert len(connections) == 1
                connections[0].close()
                client = next(iter(session._client.values()))[1]
                while not client.lost:
                    await asyncio.sleep(0.01)
                attempts.append(await session.measure({"request_url": "/four"}))
            return attempts, await measure("http3_user", [{"request_url": "/one"}], host=host)
        finally:
            server.close()

    attempts, untrusted = run(scenario())
    assert errors(attempts) == [None, None, "http3 status expected 200, got 503", None]
    assert sizes(attempts)[:2] == [len("h3:GET:"), len('h3:POST:{"a": 1}')]
    assert attempts[0].entry["name"] == "/one"
    assert attempts[0].entry["test_url"].startswith("https://127.0.0.1:")
    assert len(connections) == 3  # the second for /four, the third for the user who does not trust the server
    assert errors(untrusted)[0] is not None


def test_smtp_over_tls_checks_the_certificate(tmp_path):
    pytest.importorskip("aiosmtplib")
    pytest.importorskip("cryptography")
    smtp = pytest.importorskip("aiosmtpd.smtp")

    certificate, key = write_certificate(tmp_path)
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(certificate, key)

    async def scenario():
        server = await asyncio.get_running_loop().create_server(
            lambda: smtp.SMTP(object()), "127.0.0.1", 0, ssl=context)
        connection = {"host": "127.0.0.1", "port": server.sockets[0].getsockname()[1], "ssl": True}
        try:
            return [errors(await measure("smtp_user", [{"method": "connect"}], connection={**connection, **trust}))[0]
                    for trust in ({"ca_file": str(certificate)}, {})]
        finally:
            server.close()

    trusted, untrusted = run(scenario())
    assert trusted is None
    assert "certificate" in untrusted.lower()
