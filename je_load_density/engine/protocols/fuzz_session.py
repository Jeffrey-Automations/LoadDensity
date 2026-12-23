"""Mutated variants of an HTTP request."""

import json
from collections.abc import Iterable, Mapping
from typing import Any

import httpx

from je_load_density.engine.async_config import number
from je_load_density.engine.protocols.http_services import HttpSession
from je_load_density.utils.security.fuzz import expand_task_fuzz
from je_load_density.wrapper.user_template._common import absolute_url

_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")


class FuzzHttpSession(HttpSession):
    """Sends ``fuzz_count`` variants of each task, with other ``json`` and ``params``."""

    request_type = "FUZZ"
    default_method = "get"
    fields = frozenset({"request_url", "params", "headers", "json", "fuzz_count"})
    required = dict.fromkeys(_METHODS, ("request_url",))

    @classmethod
    def validate(cls, step: Mapping[str, Any]) -> None:
        """Check the number of variants as well."""
        super().validate(step)
        if "${" not in str(count := step.get("fuzz_count", 5)):
            number(count, "fuzz_count", integer=True, minimum=1)

    def expand(self, task: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
        """Return the variants of ``task``."""
        seed = {**self.connection, **task}
        return expand_task_fuzz(seed, int(seed.get("fuzz_count", 5)))

    def label(self, _method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name every variant after the URL they share."""
        url = absolute_url(self.host, str(step.get("request_url", "")))
        return url, url

    async def _request(self, step: Mapping[str, Any]) -> int:
        url = httpx.URL(self.label("", step)[1])
        if step.get("params"):
            url = url.copy_merge_params(step["params"])
        headers = {str(name): str(value) for name, value in (step.get("headers") or {}).items()}
        content = None
        if step.get("json") is not None:
            content = json.dumps(step["json"]).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        return len((await self._send(self.method_of(step).upper(), str(url), content, headers)).content)

    do_get = do_post = do_put = do_patch = do_delete = do_head = do_options = _request
