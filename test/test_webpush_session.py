"""The Web Push session of the asyncio engine.

It has a file of its own because pywebpush imports ``requests``, and Locust cannot be imported after that.
"""

import asyncio
import base64
import json
import sys

import pytest

from je_load_density.engine.entrypoints import start_test

from .session_tools import HttpServer, errors, measure, tcp_server


def test_webpush_user_encrypts_what_it_sends():
    pytest.importorskip("pywebpush")
    http_ece = pytest.importorskip("http_ece")
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    browser = ec.generate_private_key(ec.SECP256R1())
    public = browser.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    secret = b"0123456789abcdef"
    server = HttpServer({"/push": (201, b""), "/gone": (410, b"expired")})

    async def run():
        async with tcp_server(server) as port:
            def subscription(path):
                return {"endpoint": f"http://127.0.0.1:{port}/{path}", "keys": {
                    "p256dh": base64.urlsafe_b64encode(public).decode().rstrip("="),
                    "auth": base64.urlsafe_b64encode(secret).decode().rstrip("=")}}

            return await measure("webpush_user", [
                {"subscription": subscription("push"), "data": {"text": "hello"}, "ttl": 5},
                {"subscription": subscription("gone"), "data": "late"}])

    first, second = errors(asyncio.run(run()))
    assert first is None
    assert "410" in second
    _method, _path, headers, body = server.requests[0]
    assert headers["ttl"] == "5"
    assert json.loads(http_ece.decrypt(body, private_key=browser, auth_secret=secret)) == {"text": "hello"}


def test_missing_client_library_names_the_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "pywebpush", None)
    message = r"pywebpush is required for WEBPUSH users; install je_load_density\[webpush\]"
    with pytest.raises(RuntimeError, match=message):
        start_test({"user": "webpush_user"}, 1, 1, 1, engine="asyncio", tasks=[{"subscription": {}}])
