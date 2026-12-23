"""Push notification services: Firebase, Apple and browsers."""

import json
import urllib.parse
from collections.abc import Mapping
from typing import Any

import httpx

from je_load_density.engine.protocols.base import ProtocolSession
from je_load_density.engine.protocols.http_services import HttpSession


class FcmSession(HttpSession):
    """Firebase Cloud Messaging, HTTP v1; ``token`` is an OAuth 2.0 access token."""

    request_type = "FCM"
    default_method = "send"
    default_host = "https://fcm.googleapis.com"
    default_timeout = 10.0
    fields = frozenset({"endpoint", "project_id", "token", "message"})
    required = {"send": ("project_id", "token")}

    async def do_send(self, step: Mapping[str, Any]) -> int:
        """Send ``message``."""
        address = str(step.get("endpoint") or self.host).rstrip("/")
        project = urllib.parse.quote(str(step["project_id"]), safe="")
        response = await self._send(
            "POST", f"{address}/v1/projects/{project}/messages:send",
            json.dumps({"message": step.get("message") or {}}).encode("utf-8"),
            {"Authorization": f"Bearer {step['token']}", "Content-Type": "application/json"})
        return len(response.content)


class ApnsSession(HttpSession):
    """Apple's push service, which speaks HTTP/2 only; ``jwt`` is the provider token."""

    request_type = "APNS"
    default_method = "send"
    default_host = "https://api.sandbox.push.apple.com"
    default_timeout = 10.0
    fields = frozenset({"endpoint", "device_token", "topic", "payload", "jwt"})
    required = {"send": ("device_token",)}
    library = "h2"
    extra = "http2"
    http2 = True

    def refusal(self, response: httpx.Response) -> str:
        """Add the reason that APNs gives in the body."""
        return f"{super().refusal(response)} {response.text}".rstrip()

    async def do_send(self, step: Mapping[str, Any]) -> int:
        """Send ``payload`` to one device."""
        headers = {"apns-topic": str(step.get("topic", "")), "content-type": "application/json"}
        if step.get("jwt"):
            headers["authorization"] = f"bearer {step['jwt']}"
        address = str(step.get("endpoint") or self.host).rstrip("/")
        device = urllib.parse.quote(str(step["device_token"]), safe="")
        response = await self._send("POST", f"{address}/3/device/{device}",
                                    json.dumps(step.get("payload") or {}).encode("utf-8"), headers)
        return len(response.content)


class WebPushSession(ProtocolSession):
    """Encrypted messages for browsers, through pywebpush."""

    request_type = "WEBPUSH"
    default_method = "send"
    default_timeout = 10.0
    fields = frozenset({"subscription", "data", "vapid_private_key", "vapid_claims", "ttl"})
    required = {"send": ("subscription",)}
    library = "pywebpush"
    extra = "webpush"

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._client: Any = None

    @classmethod
    def check_installed(cls) -> None:
        """pywebpush has an asyncio function since 2.1."""
        if not hasattr(cls.load_library(), "webpush_async"):
            raise RuntimeError("webpush_user needs pywebpush 2.1 or later on the asyncio engine")

    async def close(self) -> None:
        """Close the client's connections."""
        client, self._client = self._client, None
        if client is not None:
            await client.close()

    async def do_send(self, step: Mapping[str, Any]) -> int:
        """Encrypt ``data`` for the subscription and send it."""
        if self._client is None:
            self._client = self.load_library("aiohttp").ClientSession()
        data = step.get("data", "")
        response = await self.load_library().webpush_async(
            subscription_info=step["subscription"], data=data if isinstance(data, (str, bytes)) else json.dumps(data),
            vapid_private_key=step.get("vapid_private_key"), vapid_claims=dict(step.get("vapid_claims") or {}),
            ttl=int(step.get("ttl", 60)), aiohttp_session=self._client)
        return len(await response.read())
