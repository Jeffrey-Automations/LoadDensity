"""File transfer: FTP and SFTP."""

from collections.abc import Mapping
from pathlib import Path, PurePath
from typing import Any

from je_load_density.engine.protocols.base import ClientSession, LoginSession

_FILE_FIELDS = frozenset({"host", "port", "username", "password", "path", "local", "remote"})


def _remote_name(step: Mapping[str, Any]) -> str:
    return str(step.get("remote") or PurePath(step["local"]).name)


class FtpSession(LoginSession):
    """Plain FTP with passive data connections."""

    request_type = "FTP"
    default_host = "127.0.0.1"
    default_timeout = 10.0
    fields = _FILE_FIELDS
    required = {"upload": ("local",), "download": ("remote",)}
    library = "aioftp"
    extra = "ftp"

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect the control connection."""
        client = self.load_library().Client()
        await client.connect(step.get("host") or self.host, int(step.get("port", 21)))
        return client

    async def shut(self, client: Any) -> None:
        """Say goodbye, and close the socket whether or not the server answers."""
        try:
            await client.quit()
        finally:
            client.close()

    async def sign_in(self, client: Any, step: Mapping[str, Any]) -> Any:
        """Log in."""
        await client.login(step.get("username", ""), step.get("password", ""))

    async def do_list(self, step: Mapping[str, Any]) -> int:
        """List a folder as the server writes it."""
        client = await self.client(step)
        async with await client.get_stream(f"LIST {step.get('path', '.')}", "1xx") as stream:
            return sum([len(line.rstrip(b"\r\n")) async for line in stream.iter_by_line()])

    async def do_upload(self, step: Mapping[str, Any]) -> int:
        """Store the file ``local`` as ``remote``."""
        content = Path(step["local"]).read_bytes()
        client = await self.client(step)
        async with client.upload_stream(_remote_name(step)) as stream:
            await stream.write(content)
        return len(content)

    async def do_download(self, step: Mapping[str, Any]) -> int:
        """Read the file ``remote``; keep it when ``local`` is given."""
        client = await self.client(step)
        async with client.download_stream(step["remote"]) as stream:
            content = await stream.read()
        if step.get("local"):
            Path(step["local"]).write_bytes(content)
        return len(content)

    do_quit = ClientSession.do_close


class SftpSession(ClientSession):
    """Files over SSH. As with Locust, the server's key is only checked when ``known_hosts`` names a file."""

    request_type = "SFTP"
    default_host = "127.0.0.1"
    default_timeout = 10.0
    fields = _FILE_FIELDS | {"pkey", "known_hosts"}
    required = {"upload": ("local",), "download": ("remote",)}
    library = "asyncssh"
    extra = "sftp"

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect, sign in and start SFTP; settings and keys of the user who runs the test are not used."""
        options = {"password": step["password"]} if step.get("password") is not None else {}
        connection = await self.load_library().connect(
            step.get("host") or self.host, int(step.get("port", 22)), username=step.get("username", ""),
            client_keys=[step["pkey"]] if step.get("pkey") else None, known_hosts=step.get("known_hosts"),
            agent_path=None, config=None, **options)
        try:
            return connection, await connection.start_sftp_client()
        except BaseException:
            connection.abort()
            raise

    def usable(self, client: Any) -> bool:
        """Tell whether the SSH connection is still open."""
        return not client[0].is_closed()

    async def shut(self, client: Any) -> None:
        """Close the SSH connection with everything in it."""
        client[0].close()
        await client[0].wait_closed()

    async def _files(self, step: Mapping[str, Any]) -> Any:
        return (await self.client(step))[1]

    async def do_list(self, step: Mapping[str, Any]) -> int:
        """List the names in a folder."""
        names = await (await self._files(step)).listdir(step.get("path", "."))
        return sum(len(name) for name in names if name not in {".", ".."})

    async def do_upload(self, step: Mapping[str, Any]) -> int:
        """Store the file ``local`` as ``remote``."""
        await (await self._files(step)).put(step["local"], _remote_name(step))
        return Path(step["local"]).stat().st_size

    async def do_download(self, step: Mapping[str, Any]) -> int:
        """Read the file ``remote``; keep it when ``local`` is given."""
        files = await self._files(step)
        if step.get("local"):
            await files.get(step["remote"], step["local"])
            return Path(step["local"]).stat().st_size
        async with files.open(step["remote"], "rb") as remote:
            return len(await remote.read())

    do_disconnect = ClientSession.do_close
