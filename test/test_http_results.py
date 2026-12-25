"""The three HTTP user types judge a response and find their target alike, on both engines."""

import socket

import pytest

from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.wrapper.start_wrapper.locust_start import _USER_REGISTRY, _user_classes
from je_load_density.wrapper.user_template import consul_user_template, fuzz_http_user_template
from je_load_density.wrapper.user_template._common import absolute_url

HTTP_USERS = ("http_user", "fast_http_user", "async_http_user")
ENGINES = ("locust", "asyncio")


@pytest.fixture(autouse=True)
def clean_records():
    test_record_instance.clear_records()
    yield
    test_record_instance.clear_records()


def _outcomes(engine, user, host, tasks, seconds=2):
    """Run ``tasks`` with one user and return whether each task name passed, always in the same way."""
    start_test({"user": user, "host": host}, 1, 1, seconds, engine=engine, tasks=tasks)
    outcomes = {}
    for passed, records in ((True, test_record_instance.test_record_list),
                            (False, test_record_instance.error_record_list)):
        for record in records:
            assert outcomes.setdefault(record["name"], passed) is passed
    return outcomes


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("user", HTTP_USERS)
def test_status_and_assertions_decide_the_result(server_port, engine, user):
    broken = {"method": "get", "request_url": "/fail"}
    echo = {"method": "get", "request_url": "/echo"}
    outcomes = _outcomes(engine, user, f"http://127.0.0.1:{server_port}", [
        {**broken, "name": "plain"},
        {**broken, "name": "extract", "extract": [{"var": "value", "path": "value"}]},
        {**broken, "name": "text", "assertions": [{"type": "not_contains", "value": "absent"}]},
        {**broken, "name": "expected", "assertions": [{"type": "status_code", "value": 500}]},
        {**echo, "name": "relative url", "assertions": [{"type": "json_path", "path": "path", "value": "/echo"}]},
        {**echo, "name": "unwanted text", "assertions": [{"type": "not_contains", "value": "/echo"}]},
        {**echo, "name": "header", "assertions": [{"type": "header", "name": "X-Absent", "value": "1"}]},
    ])
    assert outcomes == {"plain": False, "extract": False, "text": False, "expected": True,
                        "relative url": True, "unwanted text": False, "header": False}


@pytest.mark.parametrize("user", HTTP_USERS)
def test_a_target_that_refuses_connections_fails_with_an_extractor_too(user):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))  # bound but not listening
        host = f"http://127.0.0.1:{taken.getsockname()[1]}"
        task = {"method": "get", "request_url": "/", "name": "get", "extract": [{"var": "value", "path": "value"}]}
        assert _outcomes("locust", user, host, [task], seconds=5) == {"get": False}


@pytest.mark.parametrize("user", sorted(_USER_REGISTRY))
def test_locust_users_go_to_the_given_host(user):
    (named,), (default,) = (_user_classes({"user": user, **detail}, {"tasks": []}) for detail in ({"host": "h"}, {}))
    assert named.host == "h"
    assert default is _USER_REGISTRY[user]["actually_user"]
    assert named.__name__ == default.__name__  # a master and its workers match classes by name


def test_templates_send_to_the_host_when_the_step_names_none(monkeypatch):
    sent = []
    monkeypatch.setattr(consul_user_template, "_request", lambda _verb, url, *_rest: sent.append(url) or b"")
    monkeypatch.setattr(fuzz_http_user_template, "_send_variant",
                        lambda variant, _timeout, host: sent.append(absolute_url(host, variant["request_url"])) or 0)
    environment = type("Environment", (), {})()
    monkeypatch.setattr("je_load_density.wrapper.user_template._protocol_base.fire_request_event", lambda *_a: None)
    monkeypatch.setattr(fuzz_http_user_template, "fire_request_event", lambda *_a: None)
    steps = {"consul_user": {"method": "get", "key": "k"}, "fuzz_http_user": {"request_url": "/f", "fuzz_count": 1}}
    for user, step in steps.items():
        (template,) = _user_classes({"user": user, "host": "http://store:1"}, {"tasks": []})
        template(environment)._do_step(step)
    assert sent == ["http://store:1/v1/kv/k", "http://store:1/f"]


@pytest.mark.parametrize("host, url, expected", [
    ("http://a/api", "/x", "http://a/api/x"), ("http://a/", "x", "http://a/x"),
    ("http://a", "https://b/x", "https://b/x"), ("", "/x", "/x"),
])
def test_paths_are_added_to_the_host(host, url, expected):
    assert absolute_url(host, url) == expected


def test_a_misspelt_assertion_fails_the_request(server_port):
    task = {"method": "get", "request_url": "/echo", "name": "get", "assertions": [{"type": "status", "value": 200}]}
    assert _outcomes("locust", "fast_http_user", f"http://127.0.0.1:{server_port}", [task]) == {"get": False}
