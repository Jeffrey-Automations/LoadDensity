"""Databases with a wire protocol of their own: MongoDB, Neo4j and what SQLAlchemy speaks."""

from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ClientSession
from je_load_density.engine.thread_pool import threads_are_greenlets

# The asyncio driver for a database URL that names none.
_SQL_DRIVERS = {"sqlite": "aiosqlite", "postgresql": "asyncpg", "mysql": "aiomysql", "mariadb": "aiomysql"}


class MongoSession(ClientSession):
    """MongoDB through pymongo; ``uri`` or the host names the server."""

    request_type = "MONGO"
    default_host = "mongodb://127.0.0.1:27017"
    fields = frozenset({"uri", "timeout_ms", "database", "collection", "filter", "document", "update", "limit",
                        "expect_min"})
    library = "pymongo"
    extra = "mongo"
    symbol = "AsyncMongoClient"

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the client; it connects with the first command."""
        return self.load_library().AsyncMongoClient(
            step.get("uri") or self.host, serverSelectionTimeoutMS=int(step.get("timeout_ms", 5000)))

    async def _collection(self, step: Mapping[str, Any]) -> Any:
        client = await self.client(step)
        return client[step.get("database") or "test"][step.get("collection") or "default"]

    @staticmethod
    def _at_least(step: Mapping[str, Any], count: int) -> int:
        expected = step.get("expect_min")
        if expected is not None and count < int(expected):
            raise AssertionError(f"mongo {step.get('method')} expected >= {expected} rows")
        return count

    async def do_find_one(self, step: Mapping[str, Any]) -> int:
        """Read one document."""
        found = await (await self._collection(step)).find_one(step.get("filter") or {})
        return self._at_least(step, 0 if found is None else 1)

    async def do_find(self, step: Mapping[str, Any]) -> int:
        """Read the documents that match."""
        cursor = (await self._collection(step)).find(step.get("filter") or {}).limit(int(step.get("limit", 0)))
        return self._at_least(step, len(await cursor.to_list()))

    async def do_insert_one(self, step: Mapping[str, Any]) -> int:
        """Store ``document``."""
        # The driver adds an _id to what it is given.
        await (await self._collection(step)).insert_one(dict(step.get("document") or {}))
        return self._at_least(step, 1)

    async def do_update_one(self, step: Mapping[str, Any]) -> int:
        """Change one document."""
        await (await self._collection(step)).update_one(step.get("filter") or {}, step.get("update") or {})
        return self._at_least(step, 1)

    async def do_delete_one(self, step: Mapping[str, Any]) -> int:
        """Delete one document."""
        await (await self._collection(step)).delete_one(step.get("filter") or {})
        return self._at_least(step, 1)

    async def do_count(self, step: Mapping[str, Any]) -> int:
        """Count the documents that match."""
        return self._at_least(step, await (await self._collection(step)).count_documents(step.get("filter") or {}))


class Neo4jSession(ClientSession):
    """Cypher queries."""

    request_type = "NEO4J"
    default_method = "run"
    default_host = "bolt://127.0.0.1:7687"
    fields = frozenset({"uri", "user", "password", "cypher", "parameters", "database"})
    required = {"run": ("cypher",)}
    library = "neo4j"
    extra = "neo4j"

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the driver; it connects with the first query."""
        return self.load_library().AsyncGraphDatabase.driver(
            step.get("uri") or self.host, auth=(step.get("user", "neo4j"), step.get("password", "neo4j")))

    async def do_run(self, step: Mapping[str, Any]) -> int:
        """Run ``cypher`` and read all records."""
        driver = await self.client(step)
        async with driver.session(database=step.get("database")) as session:
            result = await session.run(step["cypher"], step.get("parameters") or {})
            return sum([len(str(record)) async for record in result])


class SqlSession(ClientSession):
    """SQL through SQLAlchemy and an asyncio driver; the changes of a statement stay only with ``commit``."""

    request_type = "SQL"
    default_method = "execute"
    default_host = "sqlite:///:memory:"
    default_timeout = 30.0
    fields = frozenset({"connection_string", "sql", "params", "expect_rows", "commit"})
    required = {"execute": ("sql",)}
    library = "sqlalchemy.ext.asyncio"
    extra = "sql"

    def label(self, _method: str, _step: Mapping[str, Any]) -> tuple[str, str]:
        """Keep the name of the Locust version; the URL would show the password."""
        return "sql", "sql"

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the engine; it connects with the first statement."""
        url = self.load_library("sqlalchemy").make_url(step.get("connection_string") or self.host)
        if url.drivername in _SQL_DRIVERS:
            url = url.set(drivername=f"{url.drivername}+{_SQL_DRIVERS[url.drivername]}")
        if url.get_driver_name() == "aiosqlite" and threads_are_greenlets():
            raise RuntimeError("SQLite needs real threads on the asyncio engine, and Locust replaced them here; "
                               "start this run in a process of its own")
        return self.load_library().create_async_engine(url)

    async def shut(self, client: Any) -> None:
        """Close the engine's connections."""
        await client.dispose()

    async def do_execute(self, step: Mapping[str, Any]) -> int:
        """Run ``sql`` and return the number of rows."""
        engine = await self.client(step)
        async with engine.connect() as connection:
            statement = self.load_library("sqlalchemy").text(step["sql"])
            result = await connection.execute(statement, step.get("params") or {})
            rows = len(result.fetchall()) if result.returns_rows else max(result.rowcount, 0)
            if step.get("commit"):
                await connection.commit()
        expected = step.get("expect_rows")
        if expected is not None and rows != int(expected):
            raise AssertionError(f"expected {expected} rows, got {rows}")
        return rows
