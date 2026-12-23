"""Asyncio sessions of services with an HTTP API, against a server in the same event loop."""

import asyncio
import base64
import json

import pytest

from je_load_density.engine.asyncio_engine import run_async_load
from je_load_density.engine.entrypoints import start_test

from .session_tools import HttpServer, errors, measure, run_http, sizes, tcp_server


def test_elasticsearch_user_stores_searches_and_reads():
    attempts, requests = run_http("elasticsearch_user", {
        "/logs/_doc": (201, b'{"_id": "1"}'), "/logs/_search": (200, b'{"hits": {}}'),
        "/logs/_doc/a%2Fb": (200, b"{}")}, [
        {"method": "index", "index": "logs", "document": {"msg": "hi"}}, {"method": "search", "index": "logs"},
        {"method": "get", "index": "logs", "id": "a/b"}, {"method": "get", "index": "logs", "id": 2},
        {"method": "close"}])
    assert errors(attempts) == [None, None, None, "HTTP 404", None]
    assert sizes(attempts) == [12, 12, 2, 0, 0]
    assert [(method, path) for method, path, _headers, _body in requests[:2]] == [
        ("POST", "/logs/_doc"), ("POST", "/logs/_search")]
    assert json.loads(requests[0][3]) == {"msg": "hi"}
    assert json.loads(requests[1][3]) == {"query": {"match_all": {}}}


def test_elasticsearch_user_takes_turns_on_its_hosts():
    servers = [HttpServer({"/i/_doc/1": (200, b"{}")}) for _ in range(2)]

    async def run():
        async with tcp_server(servers[0]) as first, tcp_server(servers[1]) as second:
            hosts = [f"http://127.0.0.1:{port}" for port in (first, second)]
            return await measure("elasticsearch_user", [{"method": "connect", "hosts": hosts}] + [
                {"method": "get", "index": "i", "id": 1}] * 4)

    assert errors(asyncio.run(run())) == [None] * 5
    assert [len(server.requests) for server in servers] == [2, 2]


def test_etcd_user_speaks_to_the_json_gateway():
    value = base64.b64encode(b"stored").decode()
    server = HttpServer({"/v3/kv/put": (200, b"{}"), "/v3/kv/deleterange": (200, b"{}"),
                         "/v3/kv/range": (200, json.dumps({"kvs": [{"value": value}]}).encode())})

    async def run():
        async with tcp_server(server) as port:
            return await measure("etcd_user", [
                {"method": "connect", "host": "127.0.0.1", "port": port},
                {"method": "put", "key": "k", "value": "stored"},
                {"method": "get", "key": "k"}, {"method": "delete", "key": "k"}])

    attempts = asyncio.run(run())
    assert errors(attempts) == [None] * 4
    assert sizes(attempts) == [0, 6, 6, 0]
    assert json.loads(server.requests[0][3]) == {"key": base64.b64encode(b"k").decode(), "value": value}


def test_etcd_user_counts_a_missing_key_as_empty():
    attempts, _requests = run_http("etcd_user", {"/v3/kv/range": (200, b"{}")}, [{"method": "get", "key": "none"}])
    assert (errors(attempts), sizes(attempts)) == ([None], [0])


def test_fcm_user_sends_a_message():
    attempts, requests = run_http("fcm_user", {"/v1/projects/shop/messages:send": (200, b'{"name": "m"}')}, [
        {"message": {"token": "device"}}, {"project_id": "other"}], connection={"project_id": "shop", "token": "t0"})
    assert errors(attempts) == [None, "HTTP 404"]
    assert requests[0][2]["authorization"] == "bearer t0"
    assert json.loads(requests[0][3]) == {"message": {"token": "device"}}


def test_apns_user_reports_the_reason_of_a_refusal():
    pytest.importorskip("h2")
    attempts, requests = run_http("apns_user", {
        "/3/device/good": (200, b""), "/3/device/bad": (400, b'{"reason":"BadDeviceToken"}')}, [
        {"device_token": "good", "payload": {"aps": {}}}, {"device_token": "bad"}],
        connection={"topic": "com.example", "jwt": "j0"})
    assert errors(attempts) == [None, 'HTTP 400 {"reason":"BadDeviceToken"}']
    assert (requests[0][2]["apns-topic"], requests[0][2]["authorization"]) == ("com.example", "bearer j0")


def test_fuzz_user_measures_every_variant():
    server = HttpServer({"/form": (200, b"ok")})

    async def run():
        async with tcp_server(server) as port:
            return await run_async_load(None, 1, 5, on_environment=handles.append, user_mix=[{
                "user": "fuzz_http_user", "host": f"http://127.0.0.1:{port}", "tasks": [
                    {"method": "post", "request_url": "/form", "json": {"a": "seed"}, "fuzz_count": 4}],
            }], stop_requested=lambda: len(server.requests) >= 8)

    handles = []
    result = asyncio.run(run())
    assert result["failures"] == 0
    assert result["requests"] >= 8
    entry = handles[0].successes[0]
    assert (entry["Method"], entry["name"].endswith("/form")) == ("FUZZ", True)
    bodies = [json.loads(body) for _method, _path, _headers, body in server.requests]
    assert any(body != {"a": "seed"} for body in bodies)


@pytest.mark.parametrize("user, task, message", [
    ("elasticsearch_user", {"method": "get", "index": "i"}, "ES get requires id"),
    ("etcd_user", {"method": "put"}, "ETCD put requires key"),
    ("fcm_user", {"message": {}}, "FCM send requires project_id, token"),
    ("fuzz_http_user", {"request_url": "http://a/", "fuzz_count": 0}, "fuzz_count"),
    ("fuzz_http_user", {"request_url": "http://a/", "data": "x"}, r"Unsupported FUZZ task fields: \['data'\]"),
])
def test_tasks_that_cannot_work_are_refused_before_the_run(user, task, message):
    with pytest.raises(ValueError, match=message):
        start_test({"user": user}, 1, 1, 1, engine="asyncio", tasks=[task])
