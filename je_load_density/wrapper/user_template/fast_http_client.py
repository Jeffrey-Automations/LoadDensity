"""Per-request options for Locust's fast HTTP session, which has none of its own.

``FastHttpSession`` hands every option it does not know to geventhttpclient, and that sends it as a query
parameter: ``timeout=5`` became ``?timeout=5``, and cookies ended up in the URL.
"""

import ssl
from functools import partial
from typing import Any, Callable, Dict, Optional
from urllib.request import Request

import gevent
from locust import FastHttpUser
from locust.contrib.fasthttp import FastHttpSession, insecure_ssl_context_factory

_UNVERIFIED = (None, False)  # a fast HTTP user checks no certificate unless a request asks for it


def _tls_context(verify: Any, cert: Any) -> ssl.SSLContext:
    """Return the TLS settings of one ``verify`` (true, false or a CA file) and ``cert`` (file or cert/key pair)."""
    if verify in _UNVERIFIED:
        context = insecure_ssl_context_factory()
    else:
        context = ssl.create_default_context(cafile=verify if isinstance(verify, str) else None)
    if cert:
        context.load_cert_chain(*([cert] if isinstance(cert, str) else cert))
    return context


def _with_cookies(session: FastHttpSession, url: str, headers: Optional[dict], cookies: Dict[str, Any]) -> dict:
    """Add the request's cookies to the ones the user already has for ``url``."""
    # The request only carries the URL to the cookie jar; nothing is opened.
    known = Request(session._build_url(url))  # noqa: S310
    session.cookiejar.add_cookie_header(known)
    pairs = [known.get_header("Cookie"), *(f"{name}={value}" for name, value in cookies.items())]
    return {**(headers or {}), "Cookie": "; ".join(pair for pair in pairs if pair)}


class FastHttpClient:
    """The requests of one fast HTTP user, with ``timeout``, ``cookies``, ``verify`` and ``cert``."""

    def __init__(self, user: FastHttpUser) -> None:
        self._user = user
        self._sessions: Dict[tuple, FastHttpSession] = {}

    def method(self, http_method: str) -> Callable[..., Any]:
        """Return the call that sends a request with ``http_method``; it takes what the session's call takes."""
        return partial(self._send, http_method)

    def _send(self, http_method: str, url: str, *, timeout: Any = None, verify: Any = None, cert: Any = None,
              cookies: Optional[dict] = None, **options: Any) -> Any:
        session = self._session(verify, cert)
        if cookies:
            options["headers"] = _with_cookies(session, url, options.get("headers"), cookies)
        limit = gevent.Timeout(None if timeout is None else float(timeout))
        try:
            with limit:
                return getattr(session, http_method)(url, **options)
        except gevent.Timeout as error:
            if error is not limit:
                raise
            # The session reports a timeout itself; this one came after the response, while it was recorded.
            raise TimeoutError(f"no result within {timeout} s") from error

    def _session(self, verify: Any, cert: Any) -> FastHttpSession:
        if verify in _UNVERIFIED and not cert:
            return self._user.client
        key = verify, cert if isinstance(cert, (str, type(None))) else tuple(cert)
        if key not in self._sessions:
            self._sessions[key] = self._open_session(verify, cert)
        return self._sessions[key]

    def _open_session(self, verify: Any, cert: Any) -> FastHttpSession:
        """Open a session with its own TLS settings that shares the cookies of the user."""
        user, context = self._user, _tls_context(verify, cert)
        session = FastHttpSession(
            base_url=user.host, request_event=user.environment.events.request, user=user,
            insecure=verify in _UNVERIFIED, ssl_context_factory=lambda: context,
            network_timeout=user.network_timeout, connection_timeout=user.connection_timeout,
            max_redirects=user.max_redirects, max_retries=user.max_retries, concurrency=user.concurrency)
        session.cookiejar = session.client.cookiejar = user.client.cookiejar
        return session
