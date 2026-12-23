"""Every engine and user type runs the same scenario modes and learns whether a step failed."""

import asyncio
import socket
from collections import Counter

import gevent
import httpx
import pytest
from gevent.pywsgi import WSGIServer
from locust.env import Environment

from je_load_density.engine.entrypoints import start_test
from je_load_density.engine.asyncio_engine import run_async_load
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.wrapper.event.step_outcome import note_request, watch_step
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template import scenario_runner
from je_load_density.wrapper.user_template.redis_user_template import RedisUserWrapper
from je_load_density.wrapper.user_template.scenario_runner import check_scenario, run_steps

_FLOW = {"mode": "fsm", "max_steps": 10, "tasks": [
    {"state": "login", "method": "get", "request_url": "/login", "name": "login", "max_visits": 3,
     "transitions": {"success": "browse", "failure": "login"}},
    {"state": "browse", "method": "get", "request_url": "/browse", "name": "browse",
     "transitions": {"success": "vip"}},
    {"state": "vip", "method": "get", "request_url": "/vip", "name": "vip", "run_if": False,
     "transitions": {"skipped": "checkout"}},
    {"state": "checkout", "method": "get", "request_url": "/checkout", "name": "checkout", "think_time": 60},
]}


@pytest.fixture(autouse=True)
def clean_records():
    test_record_instance.clear_records()
    yield
    test_record_instance.clear_records()


@pytest.fixture
def paths():
    """Requested paths, in order; the first two logins fail."""
    return []


def _status(paths, path):
    paths.append(path)
    return 500 if path == "/login" and paths.count("/login") < 3 else 200


@pytest.fixture
def server(paths):
    def application(environ, start_response):
        status = _status(paths, environ["PATH_INFO"])
        start_response(f"{status} Status", [("Content-Type", "text/plain")])
        return [b"body"]

    listener = socket.create_server(("127.0.0.1", 0))
    wsgi = WSGIServer(listener, application, log=None)
    wsgi.start()
    yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    wsgi.stop(timeout=1)


@pytest.fixture
def transport(monkeypatch, paths):
    client = httpx.AsyncClient
    mock = httpx.MockTransport(lambda request: httpx.Response(_status(paths, request.url.path)))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **options: client(transport=mock, **options))


@pytest.mark.parametrize("user", ["http_user", "fast_http_user"])
def test_fsm_follows_outcomes_on_locust(server, paths, user):
    start_test({"user": user, "host": server}, 1, 1, 2, tasks=_FLOW)
    assert paths == ["/login", "/login", "/login", "/browse", "/checkout"]


def test_fsm_follows_outcomes_on_asyncio(transport, paths):
    asyncio.run(run_async_load(_FLOW, 1, 1.0, base_url="http://target.example"))
    assert paths == ["/login", "/login", "/login", "/browse", "/checkout"]


@pytest.mark.parametrize("user", ["http_user", "fast_http_user"])
def test_declarative_retry_repeats_failed_requests_on_locust(server, paths, user):
    start_test({"user": user, "host": server}, 1, 1, 2, tasks=[
        {"method": "get", "request_url": "/login", "name": "login", "think_time": 60,
         "retry": {"permanent": 5, "base_delay": 0.01, "jitter": 0}},
        {"method": "get", "request_url": "/checked", "name": "checked"}])
    assert paths == ["/login", "/login", "/login"]
    assert len(test_record_instance.error_record_list) == 2


def test_failed_assertion_is_retried_as_flaky(server, paths):
    start_test({"user": "http_user", "host": server}, 1, 1, 2, tasks=[
        {"method": "get", "request_url": "/page", "think_time": 60, "retry": {"flaky": 2, "base_delay": 0.01},
         "assertions": [{"type": "contains", "value": "missing"}]}])
    assert paths == ["/page"] * 3


@pytest.fixture
def redis_user(monkeypatch):
    """A protocol user whose steps are only noted; a step with ``fails`` reports a failed request."""
    monkeypatch.setitem(locust_wrapper_proxy.user_dict, "redis_user",
                        type(locust_wrapper_proxy.user_dict["redis_user"])())
    user, done = RedisUserWrapper(Environment(user_classes=[RedisUserWrapper])), []

    def step(task):
        done.append(task["name"])
        note_request(ConnectionError("down") if task.get("fails") else None)

    monkeypatch.setattr(user, "_do_step", step)

    def run(tasks):
        locust_wrapper_proxy.get_user("redis_user").configure({}, tasks=tasks)
        user.run_tasks()
        return done

    return run


def test_protocol_users_run_the_fsm(redis_user):
    tasks = [{"state": "a", "name": "a", "fails": True, "transitions": {"failure": "c", "success": "b"}},
             {"state": "b", "name": "b"}, {"state": "c", "name": "c"}]
    assert redis_user({"mode": "fsm", "tasks": tasks}) == ["a", "c"]


def test_protocol_users_pick_one_weighted_task(redis_user):
    tasks = [{"name": "never", "weight": 0}, {"name": "always", "weight": 1}]
    assert redis_user({"mode": "weighted", "tasks": tasks}) == ["always"]


def test_protocol_users_honour_conditions_and_think_time(redis_user, monkeypatch):
    sleeps = []
    monkeypatch.setattr(scenario_runner.time, "sleep", sleeps.append)
    assert redis_user([{"name": "a", "run_if": False}, {"name": "b", "think_time": 2}, "junk"]) == ["b"]
    assert sleeps == [2.0]


def test_failed_requests_are_not_logged_as_step_errors(monkeypatch):
    logged = []
    monkeypatch.setattr(scenario_runner.load_density_logger, "error", logged.append)
    run_steps([{"name": "a"}], lambda _task: note_request(ConnectionError("down")))
    assert logged == []
    run_steps([{"name": "a"}], lambda _task: {}["missing"])
    assert len(logged) == 1


def test_step_outcomes_stay_in_their_greenlet():
    results = Counter()

    def user(name, error):
        with watch_step() as step:
            gevent.sleep(0)
            note_request(error)
            gevent.sleep(0)
            results[name] = step.error is not None

    gevent.joinall([gevent.spawn(user, "bad", OSError("x")), gevent.spawn(user, "good", None)], raise_error=True)
    assert results == {"bad": True, "good": False}


@pytest.mark.parametrize("engine", ["locust", "asyncio"])
@pytest.mark.parametrize("tasks, message", [
    ({"mode": "parallel", "tasks": [{"method": "get", "request_url": "http://a/"}]}, "Unknown scenario mode"),
    ({"mode": "fsm", "tasks": [{"method": "get", "request_url": "http://a/"}]}, "state name"),
])
def test_scenarios_that_cannot_work_are_refused_before_the_run(engine, tasks, message):
    with pytest.raises(ValueError, match=message):
        start_test({"user": "http_user"}, 1, 1, 1, engine=engine, tasks=tasks)


@pytest.mark.parametrize("tasks", [None, [], [{"mode": "odd"}], {"get": {"request_url": "/"}},
                                   {"mode": "WEIGHTED", "tasks": []}])
def test_check_scenario_accepts_every_working_form(tasks):
    check_scenario(tasks)
