"""
HTTP/3 (QUIC) user template (aioquic, lazy import).

Each task entry::

    {"method": "get",  "request_url": "https://example.com/x"}
    {"method": "post", "request_url": "https://example.com/x",
     "json": {...}, "expect_status": 201, "timeout": 5}

The step succeeds once the whole response has arrived; its length is the response body's size.
``expect_status`` fails the step on any other status. ``timeout`` (seconds, default 10) bounds
the handshake and the exchange together. ``ca_file`` adds a CA bundle to trust, for servers with
a private certificate.

aioquic is async-only; this template runs an event loop per task to keep
the dispatch contract identical to the other sync templates.

A ``connection`` dict given to the setter supplies default step fields; keys in the step win.
"""

import asyncio
import time
from typing import Any, Dict

from locust import User, between, task

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import (
    parameter_resolver,
    register_csv_sources,
    register_variables,
)
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template._common import (
    absolute_url,
    fire_request_event,
    run_template_coroutine,
    run_template_tasks,
    with_connection_defaults,
)
from je_load_density.wrapper.user_template._http3 import h3_connection, h3_request


def set_wrapper_http3_user(user_detail_dict: Dict[str, Any], **kwargs) -> type:
    if isinstance(kwargs.get("variables"), dict):
        register_variables(kwargs["variables"])
    if isinstance(kwargs.get("csv_sources"), list):
        register_csv_sources(kwargs["csv_sources"])
    locust_wrapper_proxy.get_user("http3_user").configure(user_detail_dict, **kwargs)
    return Http3UserWrapper


DEFAULT_TIMEOUT_SECONDS = 10.0


async def _exchange(step: Dict[str, Any], url: str) -> int:
    async with h3_connection(step, url) as client:
        return await h3_request(client, step, str(step.get("method", "GET")).upper(), url)


async def _send_h3_request(step: Dict[str, Any]) -> int:
    """Send the step's request over a connection of its own and return the size of the response body.

    Raises ``TimeoutError`` when handshake and exchange take longer than ``timeout`` seconds.
    """
    return await asyncio.wait_for(
        _exchange(step, step["request_url"]), float(step.get("timeout", DEFAULT_TIMEOUT_SECONDS)))


class Http3UserWrapper(User):
    """Locust user driving aioquic-based HTTP/3 calls."""

    host = "https://127.0.0.1"
    wait_time = between(0.1, 0.2)

    def _do_step(self, raw_task: Dict[str, Any]) -> None:
        step = with_connection_defaults("http3_user", parameter_resolver.resolve(raw_task))
        name = step.get("name") or step.get("request_url", "")
        start = time.monotonic()
        try:
            step = {**step, "request_url": absolute_url(self.host, step["request_url"])}
            length = run_template_coroutine(_send_h3_request(step))
            fire_request_event(self.environment, "HTTP/3", name, start, length)
        except Exception as error:
            load_density_logger.debug(f"http3 step failed: {error!r}")
            fire_request_event(self.environment, "HTTP/3", name, start, 0, error)

    @task
    def run_tasks(self) -> None:
        run_template_tasks("http3_user", self._do_step)
