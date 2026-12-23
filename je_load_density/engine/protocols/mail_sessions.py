"""Mail: SMTP and IMAP. ``ca_file`` names a CA bundle to trust, for servers with a private certificate."""

import ssl
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ClientSession, LoginSession
from je_load_density.wrapper.user_template._common import mail_message


def _tls(step: Mapping[str, Any]) -> ssl.SSLContext:
    return ssl.create_default_context(cafile=step.get("ca_file"))


class SmtpSession(LoginSession):
    """Send mail. ``ssl`` starts with TLS, ``tls`` switches to it after connecting."""

    request_type = "SMTP"
    default_host = "127.0.0.1"
    default_timeout = 10.0
    fields = frozenset({"host", "port", "ssl", "tls", "ca_file", "username", "password", "from", "to", "subject",
                        "body"})
    required = {"send": ("to",)}
    library = "aiosmtplib"
    extra = "smtp"

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect."""
        encrypted, upgraded = bool(step.get("ssl", False)), bool(step.get("tls", False))
        client = self.load_library().SMTP(
            hostname=step.get("host") or self.host, port=int(step.get("port", 25)), timeout=None, use_tls=encrypted,
            start_tls=upgraded and not encrypted, tls_context=_tls(step) if encrypted or upgraded else None)
        await client.connect()
        return client

    def usable(self, client: Any) -> bool:
        """Tell whether the connection is still open."""
        return client.is_connected

    async def shut(self, client: Any) -> None:
        """Say goodbye, and close the socket whether or not the server answers."""
        try:
            await client.quit()
        finally:
            client.close()

    async def sign_in(self, client: Any, step: Mapping[str, Any]) -> Any:
        """Log in."""
        return await client.login(step.get("username", ""), step.get("password", ""))

    async def do_send(self, step: Mapping[str, Any]) -> int:
        """Send one message and return its size."""
        message = mail_message(step)
        await (await self.client(step)).send_message(message)
        return len(message.as_bytes())

    do_quit = ClientSession.do_close


class ImapSession(LoginSession):
    """Read mailboxes."""

    request_type = "IMAP"
    default_host = "127.0.0.1"
    default_timeout = 10.0
    fields = frozenset({"host", "port", "ssl", "ca_file", "username", "password", "mailbox", "criteria", "msg_id",
                        "spec"})
    library = "aioimaplib"
    extra = "imap"

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the client; the step's timeout ends a command, not one of its own."""
        library, address = self.load_library(), (step.get("host") or self.host, int(step.get("port", 143)))
        if step.get("ssl"):
            return library.IMAP4_SSL(*address, timeout=None, ssl_context=_tls(step))
        return library.IMAP4(*address, timeout=None)

    async def start(self, client: Any, _step: Mapping[str, Any]) -> None:
        """Wait for the connection and the server's greeting."""
        await client._client_task
        await client.wait_hello_from_server()

    async def shut(self, client: Any) -> None:
        """Log out."""
        await client.logout()

    @staticmethod
    def _size(answer: Any) -> int:
        """Count the data of an answer, without its closing line; a status other than OK is an error."""
        if answer.result not in {"OK", "BYE"}:
            raise RuntimeError(f"imap command failed: {answer.result} {answer.lines[-1:]!r}")
        return sum(len(line) for line in answer.lines[:-1])

    async def sign_in(self, client: Any, step: Mapping[str, Any]) -> Any:
        """Log in."""
        return self._size(await client.login(step.get("username", ""), step.get("password", "")))

    async def do_select(self, step: Mapping[str, Any]) -> int:
        """Open a mailbox."""
        return self._size(await (await self.client(step)).select(step.get("mailbox", "INBOX")))

    async def do_search(self, step: Mapping[str, Any]) -> int:
        """Find messages."""
        return self._size(await (await self.client(step)).search(step.get("criteria", "ALL"), charset=None))

    async def do_fetch(self, step: Mapping[str, Any]) -> int:
        """Read a message."""
        client = await self.client(step)
        return self._size(await client.fetch(str(step.get("msg_id", "1")), step.get("spec", "(RFC822)")))

    do_logout = ClientSession.do_close
