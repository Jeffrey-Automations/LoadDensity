"""HTTP/3 requests over QUIC; each user keeps one connection per server."""

from collections.abc import Mapping
from contextlib import AsyncExitStack
from typing import Any
from urllib.parse import urlsplit

from je_load_density.engine.protocols.base import ClientSession
from je_load_density.wrapper.user_template._common import absolute_url
from je_load_density.wrapper.user_template._http3 import h3_connection, h3_request


class Http3Session(ClientSession):
    """The user's client is a mapping from a server to the open connection."""

    request_type = "HTTP/3"
    default_method = "get"
    default_host = "https://127.0.0.1"
    default_timeout = 10.0
    fields = frozenset({"request_url", "headers", "json", "body", "verify_mode", "ca_file", "expect_status"})
    required = dict.fromkeys(("get", "head", "options", "delete", "post", "put", "patch"), ("request_url",))
    library = "aioquic.asyncio.client"
    extra = "http3"
    lost_after = (TimeoutError,)  # QUIC notices only after a minute that a server is gone

    def label(self, _method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its URL."""
        url = str(step.get("request_url", ""))
        return url, absolute_url(self.host, url)

    def build(self, _step: Mapping[str, Any]) -> dict[tuple, tuple[AsyncExitStack, Any]]:
        """Start without a connection."""
        return {}

    async def shut(self, client: Any) -> None:
        """Close every connection."""
        for resources, _connection in client.values():
            await resources.aclose()

    async def _connection(self, step: Mapping[str, Any], url: str) -> Any:
        """Return the connection to the server of ``url``, and open it when there is none."""
        client = await self.client(step)
        server = urlsplit(url).netloc, step.get("verify_mode"), step.get("ca_file")
        if server in client and client[server][1].lost:
            await client.pop(server)[0].aclose()
        if server not in client:
            resources = AsyncExitStack()
            connection = await resources.enter_async_context(h3_connection(step, url))
            client[server] = resources, connection
        return client[server][1]

    async def _request(self, step: Mapping[str, Any]) -> int:
        """Send a request and return the size of the response body."""
        url = absolute_url(self.host, step["request_url"])
        return await h3_request(await self._connection(step, url), step, self.method_of(step).upper(), url)

    do_get = do_head = do_options = do_delete = do_post = do_put = do_patch = _request
