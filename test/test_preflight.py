"""A test whose targets cannot be reached fails before its users start."""

import json
import socket
import ssl
import urllib.request

import pytest

from je_load_density.__main__ import main
from je_load_density.engine import entrypoints
from je_load_density.utils.parameterization import ParameterResolver, use_resolver
from je_load_density.utils.reliability import preflight as module
from je_load_density.utils.reliability.preflight import PreflightError, Target, check_targets, describe_workloads


def preflight(option, detail, tasks, **options):
    module.preflight(option, describe_workloads(detail, {"tasks": tasks}), **options)


@pytest.fixture(autouse=True)
def no_environment_proxy(monkeypatch):
    monkeypatch.setattr(urllib.request, "getproxies", dict)
    monkeypatch.setattr(urllib.request, "proxy_bypass", lambda host: False)


@pytest.fixture
def listener():
    with socket.create_server(("127.0.0.1", 0)) as server:
        yield server.getsockname()[1]


@pytest.fixture
def closed_port():
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
    return port


@pytest.fixture
def seen(monkeypatch):
    """Collect the targets instead of connecting to them."""
    targets = []
    monkeypatch.setattr(module, "check_targets", lambda found, timeout: targets.extend(found))
    return targets


def _get(url, **fields):
    return {"method": "get", "request_url": url, **fields}


def test_check_targets_accepts_a_listening_port(listener):
    check_targets([Target("127.0.0.1", listener)])


def test_check_targets_names_every_unreachable_target(closed_port, monkeypatch):
    def lookup(host, *args, **kwargs):
        if host == "missing.invalid":
            raise socket.gaierror(11001, "no such host")
        return []

    monkeypatch.setattr(module.socket, "getaddrinfo", lookup)
    monkeypatch.setattr(module.socket, "create_connection",
                        lambda *args, **kwargs: (_ for _ in ()).throw(ConnectionRefusedError("refused")))
    targets = [Target("missing.invalid", 443, "https"), Target("127.0.0.1", closed_port, "http")]
    with pytest.raises(PreflightError) as caught:
        check_targets(targets)
    message = str(caught.value)
    assert "https://missing.invalid:443: host name lookup failed" in message
    assert f"http://127.0.0.1:{closed_port}: connection failed" in message


def test_tls_target_that_speaks_plain_text_fails_the_handshake():
    from threading import Thread

    with socket.create_server(("127.0.0.1", 0)) as server:
        def answer():
            peer, _ = server.accept()
            with peer:
                peer.recv(1024)
                peer.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")

        thread = Thread(target=answer)
        thread.start()
        target = Target("127.0.0.1", server.getsockname()[1], "https", ssl.create_default_context())
        problem = target.problem(5)
        thread.join(5)
    assert problem.startswith("TLS handshake failed")


def test_hosts_are_checked_once_and_shown_without_credentials(seen):
    preflight(True, {}, [_get("http://user:secret@api.example/a?token=1"), _get("http://api.example/b"),
                         _get("https://api.example/c")])
    assert [str(target) for target in seen] == ["http://api.example:80", "https://api.example:443"]


def test_relative_urls_use_the_configured_host(seen):
    preflight(True, {"host": "http://shop.example:8080"}, {"mode": "weighted", "tasks": [_get("/a")]},
              engine="asyncio")
    assert [str(target) for target in seen] == ["http://shop.example:8080"]


def test_variables_are_resolved_without_consuming_csv_rows(seen, tmp_path):
    source = tmp_path / "hosts.csv"
    source.write_text("name\nfirst\nsecond\n", encoding="utf-8")
    resolver = ParameterResolver()
    resolver.register_csv_source("hosts", str(source))
    with use_resolver(resolver):
        preflight(True, {}, [_get("http://${var.host}/"), _get("http://${csv.hosts.name}/")],
                  variables={"host": "api.example"})
        assert [str(target) for target in seen] == ["http://api.example:80"]
        assert resolver.resolve("${csv.hosts.name}") == "first"
        assert resolver.resolve("${var.host}") == "${var.host}"


def test_nothing_to_check_is_an_error():
    tasks = [_get("http://${csv.hosts.name}/")]
    with pytest.raises(PreflightError, match="preflight.targets"):
        preflight(True, {}, tasks)


def test_named_targets_replace_the_tasks(seen):
    preflight({"targets": ["tcp://broker.example:1883"], "timeout": 1}, {"user": "mqtt_user"}, [])
    assert [str(target) for target in seen] == ["tcp://broker.example:1883"]


@pytest.mark.parametrize("option", [
    "yes", {"target": []}, {"targets": ["broker:1883"]}, {"targets": "http://a"}, {"timeout": 0}, {"timeout": True},
])
def test_invalid_options_are_rejected(option):
    tasks = [_get("http://api.example/")]
    with pytest.raises(ValueError):
        preflight(option, {}, tasks)


@pytest.mark.parametrize("engine, user, verify, verified", [
    ("locust", "http_user", True, True), ("locust", "http_user", False, False),
    ("locust", "fast_http_user", True, False), ("locust", "async_http_user", False, True),
    ("asyncio", "fast_http_user", True, True), ("asyncio", "fast_http_user", False, False),
])
def test_certificates_are_checked_as_the_client_checks_them(seen, engine, user, verify, verified):
    preflight(True, {"user": user}, [_get("https://api.example/", verify=verify)], engine=engine)
    assert (seen[0].tls is not None) is verified
    assert not verified or seen[0].tls.verify_mode is ssl.CERT_REQUIRED


@pytest.mark.parametrize("engine, user, expected", [
    ("locust", "http_user", "proxy://proxy.example:3128"), ("asyncio", "http_user", "proxy://proxy.example:3128"),
    ("locust", "fast_http_user", "https://api.example:443"),
])
def test_environment_proxy_is_checked_when_the_client_uses_it(seen, monkeypatch, engine, user, expected):
    monkeypatch.setattr(urllib.request, "getproxies", lambda: {"https": "http://proxy.example:3128"})
    preflight(True, {"user": user}, [_get("https://api.example/")], engine=engine)
    assert [str(target) for target in seen] == [expected]


@pytest.mark.parametrize("engine", ["locust", "asyncio"])
def test_start_test_stops_before_the_engine_starts(engine, closed_port):
    tasks = [_get(f"http://127.0.0.1:{closed_port}/")]
    with pytest.raises(PreflightError, match="connection failed"):
        entrypoints.start_test({"user": "http_user"}, 1, 1, 1, engine=engine, preflight=True, tasks=tasks)


def test_a_master_leaves_the_check_to_its_workers(seen):
    entrypoints._check_reachable(True, {}, "locust", "master", {"tasks": [_get("http://api.example/")]})
    assert seen == []
    entrypoints._check_reachable(True, {}, "locust", "worker", {"tasks": [_get("http://api.example/")]})
    assert len(seen) == 1


def test_bench_exits_nonzero_when_the_target_is_unreachable(closed_port, capsys):
    assert main(["bench", f"http://127.0.0.1:{closed_port}/", "--duration", "1"]) == 1
    output = capsys.readouterr()
    assert "connection failed" in output.err
    assert output.out == ""


@pytest.mark.parametrize("successes, code", [(0, 1), (3, 0)])
def test_bench_exit_code_follows_the_successes(monkeypatch, capsys, successes, code):
    async def load(**options):
        return {"summary": {"totals": {"successes": successes, "failures": 1}}}

    monkeypatch.setattr("je_load_density.engine.asyncio_engine.run_async_load", load)
    assert main(["bench", "http://127.0.0.1:1/", "--no-preflight"]) == code
    assert json.loads(capsys.readouterr().out)["totals"]["successes"] == successes
