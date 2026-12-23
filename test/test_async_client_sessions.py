"""Asyncio sessions around a client library, against servers of this process or a stand-in for the library."""

import asyncio
import socket
import sys
import types
from contextlib import suppress

import pytest

from je_load_density.engine.entrypoints import start_test
from je_load_density.engine.protocols import base, session_class
from je_load_density.engine.protocols.base import ClientSession
from je_load_density.engine.thread_pool import threads_are_greenlets, usable_thread_pool
from je_load_density.wrapper.user_template import _snmp
from je_load_density.wrapper.user_template._snmp import new_engine

from .session_tools import errors, measure, sizes


class _Client:
    """A client that remembers what happened to it."""

    def __init__(self, fail_start=False, hang_close=False):
        self.fail_start = fail_start
        self.hang_close = hang_close
        self.lost = False
        self.closed = False

    async def close(self):
        if self.hang_close:
            await asyncio.sleep(60)
        self.closed = True


class _Session(ClientSession):
    request_type = "TEST"
    fields = frozenset({"fail_start", "hang_close"})
    lost_after = (TimeoutError,)

    def __init__(self):
        super().__init__()
        self.made = []

    def build(self, step):
        self.made.append(_Client(step.get("fail_start", False), step.get("hang_close", False)))
        return self.made[-1]

    async def start(self, client, _step):
        if client.fail_start:
            raise ConnectionRefusedError("nobody there")

    def usable(self, client):
        return not client.lost

    async def do_use(self, step):
        await self.client(step)
        return 1

    async def do_wait(self, step):
        await self.client(step)
        await asyncio.sleep(60)


def _run(session, *steps):
    async def run():
        async with session:
            return [await session.measure(step) for step in steps]

    return asyncio.run(run())


def test_client_session_keeps_one_client_until_a_step_replaces_it():
    session = _Session()
    attempts = _run(session, *({"method": name} for name in ("use", "use", "connect", "use", "close", "use")))
    assert errors(attempts) == [None] * 6
    assert len(session.made) == 3
    assert all(client.closed for client in session.made)


def test_client_session_replaces_a_lost_connection():
    session = _Session()

    async def run():
        async with session:
            await session.measure({"method": "use"})
            session.made[0].lost = True
            await session.measure({"method": "use"})

    asyncio.run(run())
    assert len(session.made) == 2


def test_client_session_ends_a_client_that_could_not_connect():
    session = _Session()
    attempts = _run(session, {"method": "use", "fail_start": True}, {"method": "use"})
    assert errors(attempts) == ["nobody there", None]
    assert attempts[0].entry["error_kind"] == "connection"
    assert session.made[0].closed


def test_client_session_drops_the_connection_of_a_late_answer():
    session = _Session()
    attempts = _run(session, {"method": "wait", "timeout": 0.01}, {"method": "use"})
    assert [error is None for error in errors(attempts)] == [False, True]
    assert len(session.made) == 2


def test_client_that_does_not_close_does_not_hold_up_the_end(monkeypatch):
    monkeypatch.setattr(base, "_CLOSE_SECONDS", 0.01)
    assert errors(_run(_Session(), {"method": "use", "hang_close": True})) == [None]


def test_old_client_library_names_the_upgrade(monkeypatch):
    monkeypatch.setitem(sys.modules, "pymongo", types.ModuleType("pymongo"))
    with pytest.raises(RuntimeError, match=r"pymongo is too old.*--upgrade je_load_density\[mongo\]"):
        start_test({"user": "mongo_user"}, 1, 1, 1, engine="asyncio", tasks=[{"method": "find"}])


def test_sql_user_counts_rows():
    pytest.importorskip("aiosqlite")
    pytest.importorskip("greenlet")
    session_class("sql_user").check_installed()
    if threads_are_greenlets():
        pytest.skip("aiosqlite needs real threads")
    attempts = asyncio.run(measure("sql_user", [
        {"sql": "SELECT 1 UNION SELECT 2", "expect_rows": 2, "name": "two"},
        {"sql": "SELECT :a", "params": {"a": 1}, "expect_rows": 3}, {"sql": "SELEC"}],
        connection={"connection_string": "sqlite:///:memory:"}))
    assert errors(attempts)[:2] == [None, "expected 3 rows, got 1"]
    assert "syntax error" in errors(attempts)[2]
    assert (sizes(attempts)[0], attempts[0].entry["name"], attempts[1].entry["name"]) == (2, "two", "sql")


class _Documents:
    """Stands in for a collection of pymongo's asyncio API."""

    def __init__(self):
        self.stored = [{"n": 1}, {"n": 2}]

    async def find_one(self, query):
        return next((item for item in self.stored if query.items() <= item.items()), None)

    def find(self, _query):
        return self

    def limit(self, count):
        self.count = count
        return self

    async def to_list(self):
        return self.stored[:self.count or None]

    async def insert_one(self, document):
        self.stored.append(document)

    async def count_documents(self, _query):
        return len(self.stored)


def test_mongo_user_checks_the_number_of_documents(monkeypatch):
    seen = {}

    class Client(dict):
        def __init__(self, uri, **options):
            super().__init__(shop={"items": _Documents()})
            seen.update(options, uri=uri)

        async def close(self):
            seen["closed"] = True

    library = types.ModuleType("pymongo")
    library.AsyncMongoClient = Client
    monkeypatch.setitem(sys.modules, "pymongo", library)
    document = {"n": 3}
    attempts = asyncio.run(measure("mongo_user", [
        {"method": "find_one", "filter": {"n": 2}}, {"method": "find_one", "filter": {"n": 9}, "expect_min": 1},
        {"method": "insert_one", "document": document}, {"method": "find", "limit": 2}, {"method": "count"}],
        connection={"uri": "mongodb://db", "database": "shop", "collection": "items", "timeout_ms": 50}))
    assert errors(attempts) == [None, "mongo find_one expected >= 1 rows", None, None, None]
    assert sizes(attempts) == [1, 0, 1, 2, 3]
    assert seen == {"uri": "mongodb://db", "serverSelectionTimeoutMS": 50, "closed": True}


def test_mongo_user_reports_a_server_that_is_not_there():
    pytest.importorskip("pymongo")
    attempts = asyncio.run(measure("mongo_user", [{"method": "count", "timeout_ms": 100}],
                                   host="mongodb://127.0.0.1:1"))
    assert "('127.0.0.1', 1)" in errors(attempts)[0]


def test_neo4j_user_reads_all_records(monkeypatch):
    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_error):
            return False

        async def run(self, cypher, parameters):
            async def records():
                for value in parameters["values"]:
                    yield f"{cypher}{value}"
            return records()

    class Driver:
        def session(self, database):
            assert database == "graph"
            return Session()

        async def close(self):
            """Nothing to end."""

    library = types.ModuleType("neo4j")
    library.AsyncGraphDatabase = types.SimpleNamespace(
        driver=lambda uri, auth: Driver() if (uri, auth) == ("bolt://g", ("u", "p")) else None)
    monkeypatch.setitem(sys.modules, "neo4j", library)
    attempts = asyncio.run(measure("neo4j_user", [{"cypher": "R", "parameters": {"values": [1, 22]}}],
                                   connection={"uri": "bolt://g", "user": "u", "password": "p", "database": "graph"}))
    assert (errors(attempts), sizes(attempts)) == ([None], [5])


def test_neo4j_user_reports_a_server_that_is_not_there():
    pytest.importorskip("neo4j")
    attempts = asyncio.run(measure("neo4j_user", [{"cypher": "RETURN 1"}], host="bolt://127.0.0.1:1"))
    assert "127.0.0.1" in errors(attempts)[0]


def test_modbus_user_reads_and_writes_registers():
    simulator = pytest.importorskip("pymodbus.simulator")
    server_module = pytest.importorskip("pymodbus.server")

    async def run():
        registers = simulator.SimData(0, count=20, values=7, datatype=simulator.DataType.REGISTERS)
        server = server_module.ModbusTcpServer(simulator.SimDevice(1, simdata=[registers]), address=("127.0.0.1", 0))
        await server.serve_forever(background=True)
        port = server.transport.sockets[0].getsockname()[1]
        try:
            return await measure("modbus_user", [
                {"method": "read_holding", "count": 3}, {"method": "write_register", "address": 5, "value": 9},
                {"method": "read_holding", "address": 900}, {"method": "close"}, {"method": "read_holding"},
                {"method": "connect", "port": 1}], connection={"host": "127.0.0.1", "port": port})
        finally:
            await server.shutdown()

    attempts = asyncio.run(run())
    assert [error is None for error in errors(attempts)] == [True, True, False, True, True, False]
    assert sizes(attempts)[:2] == [6, 2]
    assert "exception_code=2" in errors(attempts)[2]


def _run_with_a_server(scenario):
    """Run a scenario that starts a server itself: its address lookup needs a pool even if Locust was imported."""
    async def run():
        with usable_thread_pool(asyncio.get_running_loop()):
            return await scenario()

    return asyncio.run(run())


def test_opcua_user_reads_writes_and_browses():
    asyncua = pytest.importorskip("asyncua")

    async def run():
        server = asyncua.Server()
        await server.init()
        server.set_endpoint("opc.tcp://127.0.0.1:0/plant")
        index = await server.register_namespace("urn:test")
        node = await server.nodes.objects.add_variable(index, "level", 5)
        await node.set_writable()
        name = node.nodeid.to_string()
        async with server:
            port = server.bserver._server.sockets[0].getsockname()[1]
            return await measure("opcua_user", [
                {"method": "read", "node_id": name}, {"method": "write", "node_id": name, "value": 42},
                {"method": "read", "node_id": name}, {"method": "browse", "node_id": "i=85"},
                {"method": "read", "node_id": "ns=2;i=999"}, {"method": "disconnect"},
            ], host=f"opc.tcp://127.0.0.1:{port}/plant")

    attempts = _run_with_a_server(run)
    assert errors(attempts)[:4] == [None] * 4
    assert sizes(attempts)[:3] == [1, 2, 2]
    assert sizes(attempts)[3] > 0
    assert "BadNodeIdUnknown" in errors(attempts)[4]


def _free_udp_port():
    """Find a free port well below the last one: aiocoap's server also opens ports up to 3000 above it."""
    for port in range(20000, 60000):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe, suppress(OSError):
            probe.bind(("127.0.0.1", port))
            return port
    raise OSError("no free UDP port")


def test_coap_user_fails_on_an_error_code():
    aiocoap = pytest.importorskip("aiocoap")
    from aiocoap import resource

    class Sensor(resource.Resource):
        async def render_get(self, _request):
            return aiocoap.Message(payload=b"warm")

        async def render_put(self, request):
            return aiocoap.Message(code=aiocoap.CHANGED, payload=request.payload)

    async def run():
        site = resource.Site()
        site.add_resource(["t"], Sensor())
        port = _free_udp_port()
        server = await aiocoap.Context.create_server_context(site, bind=("127.0.0.1", port))
        try:
            address = f"coap://127.0.0.1:{port}"
            return await measure("coap_user", [
                {"uri": f"{address}/t"}, {"method": "put", "uri": f"{address}/t", "payload": {"a": 1}},
                {"uri": f"{address}/none"}])
        finally:
            await server.shutdown()

    attempts = _run_with_a_server(run)
    assert errors(attempts) == [None, None, "CoAP 4.04 Not Found"]
    assert sizes(attempts) == [4, 8, 0]


def _snmp_agent():
    """Start an SNMP agent on a free port in the running loop; return its engine and port."""
    config = pytest.importorskip("pysnmp.entity.config")
    from pysnmp.carrier.asyncio.dgram import udp
    from pysnmp.entity import engine
    from pysnmp.entity.rfc3413 import cmdrsp, context

    agent = engine.SnmpEngine()
    port = _free_udp_port()
    config.add_transport(agent, udp.DOMAIN_NAME, udp.UdpTransport().open_server_mode(("127.0.0.1", port)))
    config.add_v1_system(agent, "area", "public")
    subtree = (1, 3, 6, 1, 2, 1)
    config.add_vacm_user(agent, 1, "area", "noAuthNoPriv", subtree, subtree)
    agent_context = context.SnmpContext(agent)
    cmdrsp.GetCommandResponder(agent, agent_context)
    cmdrsp.NextCommandResponder(agent, agent_context)
    return agent, port


def test_snmp_user_reads_objects():
    pytest.importorskip("pysnmp.hlapi.v3arch.asyncio")
    try:
        new_engine().close_dispatcher()
    except RuntimeError as error:
        pytest.skip(str(error))

    async def run():
        agent, port = _snmp_agent()
        try:
            return await measure("snmp_user", [
                {"method": "get", "oid": "1.3.6.1.2.1.1.1.0"}, {"method": "walk", "oid": "1.3.6.1.2.1.1"},
                {"method": "get", "oid": "1.3.6.1.2.1.99.0"},
                {"method": "get", "oid": "1.3.6.1.2.1.1.1.0", "port": 1, "timeout": 0.1}],
                connection={"host": "127.0.0.1", "port": port})
        finally:
            agent.close_dispatcher()

    attempts = asyncio.run(run())
    assert [error is None for error in errors(attempts)] == [True, True, False, False]
    assert errors(attempts)[2] == "noSuchName"
    assert sizes(attempts)[1] > sizes(attempts)[0] > 0


def test_snmp_engine_names_the_setting_for_other_text_encodings(monkeypatch):
    def unreadable():
        raise UnicodeDecodeError("cp950", b"\xe2", 0, 1, "illegal multibyte sequence")

    monkeypatch.setattr(_snmp, "import_pysnmp", lambda: types.SimpleNamespace(SnmpEngine=unreadable))
    with pytest.raises(RuntimeError, match="PYTHONUTF8=1"):
        new_engine()
