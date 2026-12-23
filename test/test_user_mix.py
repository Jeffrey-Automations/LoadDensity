"""Several kinds of users share one Locust run, each with its own settings."""

import socket
from collections import Counter

import gevent
import pytest
from gevent.pywsgi import WSGIServer

from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.logging.run_description import describe_run
from je_load_density.utils.reliability import preflight
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.start_wrapper.locust_start import _USER_REGISTRY
from je_load_density.wrapper.user_mix import build_user_mix


def _get(path, name):
    return {"method": "get", "request_url": path, "name": name}


@pytest.fixture(autouse=True)
def clean_records():
    test_record_instance.clear_records()
    yield
    test_record_instance.clear_records()


@pytest.fixture
def server():
    """Answer every request on a loopback port and remember the paths."""
    paths = Counter()

    def application(environ, start_response):
        paths[environ["PATH_INFO"]] += 1
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [b"ok"]

    listener = socket.create_server(("127.0.0.1", 0))
    wsgi = WSGIServer(listener, application, log=None)
    wsgi.start()
    wsgi.paths = paths
    wsgi.url = f"http://127.0.0.1:{listener.getsockname()[1]}"
    yield wsgi
    wsgi.stop(timeout=1)


def _build(entries, **shared):
    return build_user_mix(entries, _USER_REGISTRY, shared)


def test_entries_of_one_type_keep_their_own_tasks(server):
    result = start_test({"users": [
        {"user": "http_user", "weight": 1, "host": server.url, "tasks": [_get("/browse", "browse")]},
        {"user": "http_user", "weight": 1, "tasks": [_get(f"{server.url}/buy", "buy")]},
        {"user": "fast_http_user", "weight": 2, "host": server.url, "tasks": [_get("/search", "search")]},
    ]}, user_count=4, spawn_rate=50, test_time=2)
    names = Counter(record["name"] for record in test_record_instance.test_record_list)
    assert set(names) == {"browse", "buy", "search"}
    assert set(server.paths) == {"/browse", "/buy", "/search"}
    assert not test_record_instance.error_record_list
    assert result["user_detail"]["users"][1]["user"] == "http_user"


def test_single_user_type_uses_its_host_for_relative_urls(server):
    start_test({"user": "fast_http_user", "host": server.url}, 1, 1, 1, tasks=[_get("/only", "only")])
    assert set(server.paths) == {"/only"}


def test_classes_have_distinct_names_and_the_given_weights():
    classes = _build([
        {"user": "http_user", "weight": 8}, {"user": "http_user"}, {"user": "websocket_user", "weight": 2}])
    assert [cls.weight for cls in classes] == [8, 1, 2]
    assert [cls.__name__ for cls in classes] == ["HttpUserWrapper_1", "HttpUserWrapper_2", "WebSocketUserWrapper_3"]


@pytest.mark.parametrize("user_type", sorted(_USER_REGISTRY))
def test_every_user_type_can_be_mixed_without_touching_the_shared_settings(user_type):
    before = dict(vars(locust_wrapper_proxy.get_user(user_type)))
    classes = _build([{"user": user_type, "tasks": [{"method": "a"}]}, {"user": user_type, "tasks": [{"method": "b"}]}])
    assert len(set(classes)) == 2
    assert vars(locust_wrapper_proxy.get_user(user_type)) == before


def test_entry_settings_win_over_the_shared_ones():
    shared = {"host": "http://shared", "tasks": [_get("/", "shared")]}
    seen = []

    class Recorder:
        def configure(self, detail, **options):
            seen.append((detail, options))

    def init(detail, **options):
        locust_wrapper_proxy.get_user("http_user").configure(detail, **options)
        return _USER_REGISTRY["http_user"]["actually_user"]

    original = locust_wrapper_proxy.user_dict["http_user"]
    locust_wrapper_proxy.set_user("http_user", Recorder())
    try:
        build_user_mix([{"user": "http_user", "host": "http://own"}, {"user": "http_user"}],
                       {"http_user": {"init": init}}, shared)
    finally:
        locust_wrapper_proxy.set_user("http_user", original)
    assert [options["host"] for _, options in seen] == ["http://own", "http://shared"]
    assert [options["tasks"][0]["name"] for _, options in seen] == ["shared", "shared"]


def test_selected_settings_stay_in_their_greenlet():
    results = {}

    def read(name):
        with locust_wrapper_proxy.select("http_user", name):
            gevent.sleep(0)
            results[name] = locust_wrapper_proxy.get_user("http_user")

    gevent.joinall([gevent.spawn(read, name) for name in ("first", "second")], raise_error=True)
    assert results == {"first": "first", "second": "second"}
    assert locust_wrapper_proxy.get_user("http_user") is locust_wrapper_proxy.user_dict["http_user"]


@pytest.mark.parametrize("entries, message", [
    ([], "non-empty"), ({"user": "http_user"}, "non-empty"), ([{"user": "nope"}], r"users\[0\]"),
    (["http_user"], r"users\[0\]"), ([{"user": "http_user", "weight": 0}], "weight"),
    ([{"user": "http_user", "weight": True}], "weight"),
    ([{"user": "http_user", "variables": {"a": 1}}], "variables"),
])
def test_invalid_entries_are_rejected(entries, message):
    with pytest.raises(ValueError, match=message):
        start_test({"users": entries})


def test_user_and_users_cannot_be_combined():
    with pytest.raises(ValueError, match="not both"):
        start_test({"user": "http_user", "users": [{"user": "http_user"}]})


def test_asyncio_engine_refuses_a_mix():
    with pytest.raises(ValueError, match="engine='locust'"):
        start_test({"users": [{"user": "http_user"}]}, engine="asyncio")


def test_preflight_covers_every_entry():
    workloads = preflight.describe_workloads(
        {"users": [{"user": "http_user", "host": "http://a", "tasks": [1]}, {"user": "mqtt_user"}]},
        {"tasks": [2], "host": "http://shared"})
    assert workloads == [preflight.Workload("http_user", [1], "http://a"),
                         preflight.Workload("mqtt_user", [2], "http://shared")]


def test_run_description_names_the_types_and_no_values():
    text = describe_run({"users": [{"user": "http_user", "tasks": [{"auth": "secret"}]}, {"user": "sql_user"}]}, {})
    assert "http_user+sql_user" in text
    assert "tasks=1" in text
    assert "secret" not in text
