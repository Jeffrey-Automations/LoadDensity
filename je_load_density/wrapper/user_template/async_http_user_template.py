"""
Async / HTTP-2 user template.

Drives ``httpx.Client`` per user; opt-in HTTP/2 via the ``http2=True``
flag on ``start_test``. Reuses the same task schema as the FastHttp
template (method, request_url, headers, json, data, assertions, etc.).

True asyncio is incompatible with Locust's gevent loop; this template
uses the sync httpx client and runs *N* users in parallel for high
concurrency without spawning extra loops.
"""

import time
from http.cookiejar import CookieJar
from typing import Any, Dict, Optional

from locust import User, between, task

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import (
    parameter_resolver,
    register_csv_sources,
    register_db_sources,
    register_variables,
    use_resolver,
)
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template._common import absolute_url, request_start_epoch, run_template_tasks
from je_load_density.wrapper.user_template.request_executor import _build_kwargs, judge_response


def set_wrapper_async_http_user(user_detail_dict: Dict[str, Any], **kwargs) -> type:
    if isinstance(kwargs.get("variables"), dict):
        register_variables(kwargs["variables"])
    if isinstance(kwargs.get("csv_sources"), list):
        register_csv_sources(kwargs["csv_sources"])
    if isinstance(kwargs.get("db_sources"), list):
        register_db_sources(kwargs["db_sources"])
    locust_wrapper_proxy.get_user("async_http_user").configure(user_detail_dict, **kwargs)
    return AsyncHttpUserWrapper


class AsyncHttpUserWrapper(User):
    """Locust user backed by ``httpx.Client`` (HTTP/2 optional)."""

    host = "http://localhost"
    wait_time = between(0.1, 0.2)

    def __init__(self, environment):
        super().__init__(environment)
        self._parameter_resolver = parameter_resolver.fork()
        self._clients: Dict[str, Any] = {}
        self._cookies = CookieJar()

    def _client(self, step: Dict[str, Any]) -> Any:
        """Return the client with the TLS and proxy settings of ``step``; all clients of a user share its cookies."""
        try:
            import httpx
        except ImportError as error:
            raise RuntimeError(
                "httpx is required for AsyncHttpUser; install with: pip install httpx[http2]"
            ) from error
        settings = {"verify": step.get("verify"), "cert": step.get("cert", step.get("client_cert")),
                    "proxy": step.get("proxy")}
        settings = {name: value for name, value in settings.items() if value is not None}
        key = repr(settings)
        if key not in self._clients:
            proxy_user = locust_wrapper_proxy.get_user("async_http_user")
            self._clients[key] = httpx.Client(
                http2=bool(getattr(proxy_user, "http2", False)), timeout=30.0, cookies=self._cookies, **settings)
        return self._clients[key]

    @staticmethod
    def _request_kwargs(step: Dict[str, Any]) -> Dict[str, Any]:
        kwargs = _build_kwargs(step)
        for key in ("name", "verify", "cert"):
            kwargs.pop(key, None)
        kwargs["follow_redirects"] = bool(step.get("follow_redirects", kwargs.pop("allow_redirects", True)))
        return kwargs

    def _fire(self, name: str, url: str, start: float, response: Any, exception: Optional[Exception]) -> None:
        self.environment.events.request.fire(
            request_type="HTTPX",
            name=name,
            response_time=(time.monotonic() - start) * 1000,
            response_length=0 if response is None else len(response.content or b""),
            exception=exception,
            context={},
            url=url,
            response=response,
            start_time=request_start_epoch(start),
        )

    def _do_step(self, raw_task: Dict[str, Any]) -> None:
        with use_resolver(self._parameter_resolver):
            self._execute_step(raw_task)

    def _execute_step(self, raw_task: Dict[str, Any]) -> None:
        step = parameter_resolver.resolve(raw_task)
        method = str(step.get("method", "")).lower()
        written = step.get("request_url") or step.get("url")
        if not method or not written:
            return
        name, url = step.get("name") or written, absolute_url(self.host, written)
        start, response = time.monotonic(), None
        try:
            response = self._client(step).request(method.upper(), url, **self._request_kwargs(step))
            error, _results = judge_response(response, step)
        except Exception as caught:
            load_density_logger.debug(f"async_http step failed: {caught!r}")
            error = caught
        self._fire(name, url, start, response, error)

    @task
    def run_tasks(self) -> None:
        with use_resolver(self._parameter_resolver):
            run_template_tasks("async_http_user", self._do_step)
