"""Sessions whose client libraries use threads; ``test_async_threaded_sessions.py`` runs these in their own process.

A process that imported Locust cannot run them, and pytest has imported it as its plugin.
"""

import sys
import time
import types

import pytest

from je_load_density.engine.protocols import session_class
from je_load_density.engine.protocols.base import ThreadedSession

from .session_tools import errors, free_port, measure, run, sizes, tcp_server


async def _ldap_server(reader, writer):
    """Accept one password, and know one entry below ``dc=example``."""
    from ldap3.protocol import rfc4511
    from pyasn1.codec.ber import decoder, encoder

    def answer(number, kind, response, code="success", **values):
        if code is not None:
            response["resultCode"] = code
            response["matchedDN"] = ""
            response["diagnosticMessage"] = ""
        for name, value in values.items():
            response[name] = value
        message = rfc4511.LDAPMessage()
        message["messageID"] = number
        message["protocolOp"].setComponentByName(kind, response)
        writer.write(encoder.encode(message))

    while data := await reader.read(65536):
        message, _rest = decoder.decode(data, asn1Spec=rfc4511.LDAPMessage())
        number, request = message["messageID"], message["protocolOp"]
        kind = request.getName()
        if kind == "bindRequest":
            password = bytes(request["bindRequest"]["authentication"]["simple"])
            answer(number, "bindResponse", rfc4511.BindResponse(),
                   "success" if password in {b"secret", b""} else "invalidCredentials")
        elif kind == "searchRequest":
            base = str(request["searchRequest"]["baseObject"])
            known = base == "dc=example"
            if known:
                answer(number, "searchResEntry", rfc4511.SearchResultEntry(), None, object="cn=one,dc=example")
            answer(number, "searchResDone", rfc4511.SearchResultDone(), "success" if known else "noSuchObject")
        elif kind == "unbindRequest":
            return


def test_ldap_searches_and_reports_refusals():
    pytest.importorskip("ldap3")

    async def scenario():
        async with tcp_server(_ldap_server) as port:
            host = f"ldap://127.0.0.1:{port}"
            return await measure("ldap_user", [
                {"method": "connect", "user": "cn=me", "password": "secret"},
                {"method": "search", "base_dn": "dc=example"},
                {"method": "search", "base_dn": "dc=other"},
                {"method": "unbind"},
                {"method": "connect", "user": "cn=me", "password": "secret", "auto_bind": False},
                {"method": "bind"},
                {"method": "search", "base_dn": "dc=example"},
                {"method": "connect", "user": "cn=me", "password": "wrong"},
            ], host=host)

    attempts = run(scenario())
    assert [index for index, error in enumerate(errors(attempts)) if error] == [2, 7]
    assert "noSuchObject" in errors(attempts)[2]
    assert "invalidCredentials" in errors(attempts)[7]
    assert sizes(attempts)[1] == sizes(attempts)[6] > 0


@pytest.mark.parametrize("bind", [False, True])
def test_zmq_exchanges_messages_and_recovers_from_a_missing_answer(bind):
    zmq = pytest.importorskip("zmq")
    asyncio_zmq = pytest.importorskip("zmq.asyncio")
    if sys.platform == "win32":
        pytest.importorskip("tornado")
    import asyncio

    endpoint = f"tcp://127.0.0.1:{free_port()}"

    async def answer(socket):
        while True:
            message = await socket.recv()
            await asyncio.sleep(0.2 if message == b"slow" else 0)
            await socket.send(message * 2)

    async def scenario():
        peer = asyncio_zmq.Context.instance().socket(zmq.REP)
        (peer.connect if bind else peer.bind)(endpoint)
        worker = asyncio.create_task(answer(peer))
        try:
            return await measure("zmq_user", [
                {"method": "connect", "bind": bind},
                {"method": "send", "payload": "ab"},
                {"method": "recv"},
                {"method": "send", "payload": "slow"},
                {"method": "recv", "timeout_ms": 50},
                {"method": "send", "payload": "abc"},
                {"method": "recv"},
                {"method": "close"},
            ], host=endpoint)
        finally:
            worker.cancel()
            peer.close(linger=0)

    attempts = run(scenario())
    assert sizes(attempts) == [0, 2, 4, 4, 0, 3, 6, 0]
    assert [error for error in errors(attempts) if error] == ["no message within 50 ms"]


def test_zmq_refuses_an_unknown_socket_type():
    pytest.importorskip("zmq")
    attempts = run(measure("zmq_user", [{"method": "connect", "socket_type": "TELEPHONE"}]))
    assert "TELEPHONE" in errors(attempts)[0]


class _Cluster:
    """A Cassandra driver that answers after a while."""

    log = []

    def __init__(self, contact_points, port):
        self.log.append((contact_points, port))

    def connect(self, keyspace):
        if keyspace == "missing":
            raise LookupError("no such keyspace")
        return types.SimpleNamespace(execute=self.execute)

    @staticmethod
    def execute(cql, parameters):
        time.sleep(0.3 if cql == "slow" else 0)
        return [(cql, parameters)]

    def shutdown(self):
        self.log.append("shutdown")


def test_cassandra_statements_do_not_hold_up_the_event_loop(monkeypatch):
    package, cluster = types.ModuleType("cassandra"), types.ModuleType("cassandra.cluster")
    cluster.Cluster = _Cluster
    monkeypatch.setitem(sys.modules, "cassandra", package)
    monkeypatch.setitem(sys.modules, "cassandra.cluster", cluster)
    monkeypatch.setattr(_Cluster, "log", [])
    attempts = run(measure("cassandra_user", [
        {"cql": "one", "parameters": [1]},
        {"cql": "slow", "timeout": 0.05},
        {"cql": "two"},
        {"method": "connect", "keyspace": "missing"},
        {"method": "shutdown"},
    ], host="node"))
    assert sizes(attempts) == [len("('one', [1])"), 0, len("('two', None)"), 0, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [1, 3]
    assert attempts[1].entry["response_time_ms"] < 250
    assert _Cluster.log == [(["node"], 9042), "shutdown", (["node"], 9042), "shutdown", (["node"], 9042), "shutdown"]


def test_sql_keeps_changes_only_with_commit(tmp_path):
    pytest.importorskip("aiosqlite")
    pytest.importorskip("greenlet")
    attempts = run(measure("sql_user", [
        {"sql": "CREATE TABLE t (id INTEGER)", "commit": True},
        {"sql": "INSERT INTO t VALUES (1)", "commit": True},
        {"sql": "INSERT INTO t VALUES (2)"},
        {"sql": "SELECT id FROM t", "expect_rows": 1},
    ], host=f"sqlite:///{(tmp_path / 'test.db').as_posix()}"))
    assert errors(attempts) == [None] * 4
    assert sizes(attempts) == [0, 1, 1, 1]


def test_library_that_cannot_start_says_so(monkeypatch):
    cassandra = session_class("cassandra_user")
    assert issubclass(cassandra, ThreadedSession)

    def refuse(_name):
        raise ValueError("no event loop\nlong explanation")

    monkeypatch.setattr("je_load_density.engine.protocols.base.importlib.import_module", refuse)
    with pytest.raises(RuntimeError, match="cannot start here: no event loop$"):
        cassandra.check_installed()
