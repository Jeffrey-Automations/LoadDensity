"""The installed network conditioner, applied to the requests of a Locust user."""

import time
from collections.abc import Callable
from typing import Any

from je_load_density.utils.reliability.network_conditioner import current_conditioner

Execute = Callable[[dict[str, Any]], Any]


def through_network(execute: Execute, environment: Any = None) -> Execute:
    """Return ``execute`` behind the installed conditioner, which holds requests back or loses them.

    A lost request is reported to ``environment`` as a failed one, as if the client had tried it.
    """
    conditioner = current_conditioner()
    if conditioner is None:
        return execute

    def send(task: dict[str, Any]) -> None:
        try:
            delay = conditioner.delay_for(task)
        except ConnectionError as lost:
            if environment is None:
                raise
            _report_lost(environment, task, lost)
            return
        time.sleep(delay)
        execute(task)

    return send


def _report_lost(environment: Any, task: dict[str, Any], error: ConnectionError) -> None:
    method = str(task.get("method") or "")
    name = str(task.get("name") or task.get("request_url") or task.get("url") or method)
    environment.events.request.fire(
        request_type=method.upper(), name=name, response_time=0.0, response_length=0, exception=error,
        context={}, url=name, response=None, start_time=time.time())
