"""
SNMP user template (pysnmp, lazy import).

Each task entry::

    {"method": "get",  "host": "127.0.0.1", "community": "public",
     "oid": "1.3.6.1.2.1.1.1.0"}
    {"method": "walk", "host": "127.0.0.1", "community": "public",
     "oid": "1.3.6.1.2.1.1"}

A ``connection`` dict given to the setter supplies default step fields; keys in the step win.
"""

import time
from typing import Any, Callable, Coroutine, Dict, Optional

from locust import User, between, task

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import (
    parameter_resolver,
    register_csv_sources,
    register_variables,
)
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template._common import (
    fire_request_event,
    new_template_event_loop,
    run_template_tasks,
    with_connection_defaults,
)
from je_load_density.wrapper.user_template._snmp import new_engine, snmp_get, snmp_walk


def set_wrapper_snmp_user(user_detail_dict: Dict[str, Any], **kwargs) -> type:
    if isinstance(kwargs.get("variables"), dict):
        register_variables(kwargs["variables"])
    if isinstance(kwargs.get("csv_sources"), list):
        register_csv_sources(kwargs["csv_sources"])
    locust_wrapper_proxy.get_user("snmp_user").configure(user_detail_dict, **kwargs)
    return SnmpUserWrapper


class SnmpUserWrapper(User):
    """Locust user driving pysnmp calls."""

    host = "127.0.0.1"
    wait_time = between(0.1, 0.2)

    def __init__(self, environment):
        super().__init__(environment)
        self._engine = None
        self._loop = new_template_event_loop()

    def _exchange(self, request: Callable[..., Coroutine[Any, Any, int]], step: Dict[str, Any]) -> int:
        """Send one request with the user's SNMP engine, which belongs to the user's event loop."""
        async def exchange() -> int:
            if self._engine is None:
                self._engine = new_engine()
            return await request(self._engine, {"host": self.host, **step})

        return self._loop.run_until_complete(exchange())

    def _get(self, step: Dict[str, Any]) -> int:
        return self._exchange(snmp_get, step)

    def _walk(self, step: Dict[str, Any]) -> int:
        return self._exchange(snmp_walk, step)

    def _command_for(self, method: str) -> Optional[Callable[[Dict[str, Any]], int]]:
        return {"get": self._get, "walk": self._walk}.get(method)

    def _do_step(self, raw_task: Dict[str, Any]) -> None:
        step = with_connection_defaults("snmp_user", parameter_resolver.resolve(raw_task))
        method = str(step.get("method", "")).lower()
        name = step.get("name") or step.get("oid", method)
        handler = self._command_for(method)
        if handler is None:
            return
        start = time.monotonic()
        try:
            length = handler(step)
            fire_request_event(self.environment, "SNMP", name, start, length)
        except Exception as error:
            load_density_logger.debug(f"snmp step failed: {error!r}")
            fire_request_event(self.environment, "SNMP", name, start, 0, error)

    @task
    def run_tasks(self) -> None:
        run_template_tasks("snmp_user", self._do_step)
