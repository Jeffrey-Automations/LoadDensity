"""Thrift, LDAP, Cassandra and Couchbase."""

import math
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ClientSession, ThreadedSession
from je_load_density.wrapper.user_template._common import check_ldap_result


class ThriftSession(ClientSession):
    """Calls of a service that ``thrift_file`` describes."""

    request_type = "THRIFT"
    default_host = "127.0.0.1"
    fields = frozenset({"thrift_file", "service", "host", "port", "function", "args", "kwargs"})
    required = {"connect": ("thrift_file", "service"), "call": ("function",)}
    library = "thriftpy2.contrib.aio.rpc"
    extra = "thrift"
    lost_after = (OSError, EOFError)

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its function."""
        return (str(step.get("function") or method),) * 2

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Read the description and connect."""
        if not step.get("thrift_file") or not step.get("service"):
            raise ValueError("THRIFT needs thrift_file and service, in a connect step or in connection")
        service = getattr(self.load_library("thriftpy2").load(str(step["thrift_file"])), step["service"])
        return await self.load_library().make_client(
            service, host=step.get("host") or self.host, port=int(step.get("port", 9090)))

    async def shut(self, client: Any) -> None:
        """Close the socket."""
        client.close()

    async def do_call(self, step: Mapping[str, Any]) -> int:
        """Call ``function`` and return the size of its answer as text."""
        function = getattr(await self.client(step), step["function"])
        return len(str(await function(*(step.get("args") or []), **(step.get("kwargs") or {}))))


class LdapSession(ThreadedSession):
    """Directory searches through ldap3."""

    request_type = "LDAP"
    default_host = "ldap://127.0.0.1:389"
    fields = frozenset({"host", "user", "password", "auto_bind", "base_dn", "filter", "attributes"})
    required = {"search": ("base_dn",)}
    library = "ldap3"
    extra = "ldap"

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect and, unless ``auto_bind`` is false, sign in."""
        library = self.load_library()
        seconds = math.ceil(float(step.get("timeout", self.default_timeout)))  # outside Windows ldap3 takes no fraction

        def connect() -> Any:
            server = library.Server(step.get("host") or self.host, connect_timeout=seconds)
            client = library.Connection(server, user=step.get("user"), password=step.get("password"),
                                        auto_bind=bool(step.get("auto_bind", True)), receive_timeout=seconds)
            if client.closed:
                client.open()
            return client

        return await self.call(connect)

    def usable(self, client: Any) -> bool:
        """Tell whether the connection is still open."""
        return not client.closed

    async def shut(self, client: Any) -> None:
        """Sign out, which also closes the connection."""
        await self.call(client.unbind)

    async def do_bind(self, step: Mapping[str, Any]) -> int:
        """Sign in."""
        client = await self.client(step)
        await self.call(client.bind)
        check_ldap_result(client)
        return 0

    async def do_search(self, step: Mapping[str, Any]) -> int:
        """Search below ``base_dn`` and return the size of the entries as text."""
        client = await self.client(step)
        await self.call(client.search, search_base=step["base_dn"],
                        search_filter=step.get("filter", "(objectClass=*)"), attributes=step.get("attributes"))
        check_ldap_result(client)
        return sum(len(str(entry)) for entry in client.entries or [])

    do_unbind = ClientSession.do_close


class CassandraSession(ThreadedSession):
    """CQL statements. The driver runs one event loop thread for all users."""

    request_type = "CASSANDRA"
    default_method = "execute"
    default_host = "127.0.0.1"
    default_timeout = 10.0
    fields = frozenset({"contact_points", "port", "keyspace", "cql", "parameters"})
    required = {"execute": ("cql",)}
    library = "cassandra.cluster"
    extra = "cassandra"

    @classmethod
    def load_library(cls, module: str = "") -> Any:
        """Name what is missing when the driver finds no event loop to use."""
        try:
            return super().load_library(module)
        except RuntimeError:
            raise
        except Exception as error:
            raise RuntimeError(f"the Cassandra driver cannot start here: {str(error).splitlines()[0]}") from error

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect to the cluster."""
        cluster = self.load_library().Cluster(contact_points=step.get("contact_points") or [self.host],
                                              port=int(step.get("port", 9042)))
        try:
            return cluster, await self.call(cluster.connect, step.get("keyspace"))
        except BaseException:
            await self.call(cluster.shutdown)
            raise

    async def shut(self, client: Any) -> None:
        """Disconnect from the cluster."""
        await self.call(client[0].shutdown)

    async def do_execute(self, step: Mapping[str, Any]) -> int:
        """Run ``cql`` and return the size of all rows as text."""
        session = (await self.client(step))[1]

        def rows() -> int:
            return sum(len(str(row)) for row in session.execute(step["cql"], step.get("parameters") or None))

        return await self.call(rows)

    do_shutdown = ClientSession.do_close


class CouchbaseSession(ClientSession):
    """Documents of a bucket's default collection."""

    request_type = "COUCHBASE"
    default_host = "couchbase://127.0.0.1"
    default_timeout = 10.0
    fields = frozenset({"url", "user", "password", "bucket", "key", "value"})
    required = dict.fromkeys(("upsert", "get", "remove"), ("key",))
    library = "acouchbase.cluster"
    extra = "couchbase"

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect and open the bucket."""
        signed = self.load_library("couchbase.auth").PasswordAuthenticator(
            step.get("user", "Administrator"), step.get("password", ""))
        cluster = await self.load_library().Cluster.connect(
            step.get("url") or self.host, self.load_library("couchbase.options").ClusterOptions(signed))
        try:
            bucket = cluster.bucket(step.get("bucket", "default"))
            await bucket.on_connect()
            return cluster, bucket.default_collection()
        except BaseException:
            await cluster.close()
            raise

    async def shut(self, client: Any) -> None:
        """Disconnect from the cluster."""
        await client[0].close()

    async def _collection(self, step: Mapping[str, Any]) -> Any:
        return (await self.client(step))[1]

    async def do_upsert(self, step: Mapping[str, Any]) -> int:
        """Store ``value``."""
        await (await self._collection(step)).upsert(step["key"], step.get("value", {}))
        return len(str(step.get("value", "")))

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """Read a document."""
        return len(str((await (await self._collection(step)).get(step["key"])).value))

    async def do_remove(self, step: Mapping[str, Any]) -> int:
        """Delete a document."""
        await (await self._collection(step)).remove(step["key"])
        return 0
