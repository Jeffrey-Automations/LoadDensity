"""Data stores with an HTTP API: Elasticsearch or OpenSearch, and etcd."""

import base64
import itertools
import json
import urllib.parse
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.http_services import HttpSession
from je_load_density.wrapper.user_template._common import payload_bytes

_JSON = {"Content-Type": "application/json"}


class ElasticsearchSession(HttpSession):
    """Documents and searches; requests take turns on ``hosts``."""

    request_type = "ES"
    default_host = "http://127.0.0.1:9200"
    fields = frozenset({"hosts", "index", "document", "body", "id"})
    required = {"index": ("index",), "search": ("index",), "get": ("index", "id")}

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._hosts = itertools.cycle(self.connection.get("hosts") or [self.host])

    async def do_connect(self, step: Mapping[str, Any]) -> int:
        """Use the step's ``hosts`` from now on; the first request opens a connection."""
        await self.close()
        self._hosts = itertools.cycle(step.get("hosts") or [self.host])
        return 0

    async def _call(self, verb: str, step: Mapping[str, Any], *path: Any, body: Any = None) -> int:
        parts = (urllib.parse.quote(str(part), safe="") for part in (step["index"], *path))
        url = "/".join((str(next(self._hosts)).rstrip("/"), *parts))
        content = None if body is None else json.dumps(body).encode("utf-8")
        return len((await self._send(verb, url, content, None if body is None else _JSON)).content)

    async def do_index(self, step: Mapping[str, Any]) -> int:
        """Store ``document``."""
        return await self._call("POST", step, "_doc", body=step.get("document") or {})

    async def do_search(self, step: Mapping[str, Any]) -> int:
        """Search with the query in ``body``; without one, match everything."""
        return await self._call("POST", step, "_search", body=step.get("body") or {"query": {"match_all": {}}})

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """Read the document ``id``."""
        return await self._call("GET", step, "_doc", step["id"])


class EtcdSession(HttpSession):
    """etcd's keys through the JSON gateway of its v3 API (etcd 3.4 and later)."""

    request_type = "ETCD"
    default_host = "127.0.0.1"
    fields = frozenset({"host", "port", "key", "value"})
    required = dict.fromkeys(("put", "get", "delete"), ("key",))

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._address = self._address_of(self.connection)

    def _address_of(self, step: Mapping[str, Any]) -> str:
        host = str(step.get("host") or self.host).rstrip("/")
        # etcd's own default; an https:// host is used as it is.
        return host if "://" in host else f"http://{host}:{step.get('port', 2379)}"  # NOSONAR S5332

    async def do_connect(self, step: Mapping[str, Any]) -> int:
        """Use the step's ``host`` and ``port`` from now on; the first request opens a connection."""
        await self.close()
        self._address = self._address_of(step)
        return 0

    async def _call(self, action: str, **message: Any) -> dict[str, Any]:
        body = {name: base64.b64encode(payload_bytes(value)).decode("ascii") for name, value in message.items()}
        response = await self._send("POST", f"{self._address}/v3/kv/{action}", json.dumps(body).encode("ascii"), _JSON)
        return response.json()

    async def do_put(self, step: Mapping[str, Any]) -> int:
        """Store ``value`` under ``key``."""
        value = step.get("value", "")
        await self._call("put", key=step["key"], value=value)
        return len(payload_bytes(value))

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """Read ``key``; a missing key counts as an empty value."""
        found = (await self._call("range", key=step["key"])).get("kvs") or [{}]
        return len(base64.b64decode(found[0].get("value", "")))

    async def do_delete(self, step: Mapping[str, Any]) -> int:
        """Delete ``key``."""
        await self._call("deleterange", key=step["key"])
        return 0
