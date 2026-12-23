"""Every engine and runner mode reaches the exporters through one channel."""

import asyncio
import subprocess
import sys

import httpx
import pytest

import locust  # noqa: F401 - select the Locust scheduler before requests is imported by its users
from je_load_density.engine.asyncio_engine import run_async_load
from je_load_density.utils.metrics.request_events import RequestEvents, request_events
from je_load_density.wrapper.create_locust_env import create_locust_env

_EVENT = {"request_type": "GET", "name": "home", "url": "http://local/", "response_time": 5.0, "response_length": 2,
          "exception": None, "start_time": 100.0, "context": {}, "response": None}


@pytest.fixture
def heard():
    events = []

    def listener(**event):
        events.append(event)

    request_events.subscribe(listener)
    yield events
    request_events.unsubscribe(listener)


@pytest.fixture
def mock_http(monkeypatch):
    original = httpx.AsyncClient
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, content=b"ok"))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **options: original(transport=transport, **options))


def test_publish_continues_after_a_failing_listener():
    channel, reached = RequestEvents(), []

    def broken(**_event):
        raise OSError("exporter down")

    channel.subscribe(broken)
    channel.subscribe(lambda **event: reached.append(event["name"]))
    channel.publish(name="home")
    assert reached == ["home"]


def test_subscribe_twice_hears_each_request_once():
    channel, reached = RequestEvents(), []

    def listener(**_event):
        reached.append(1)

    channel.subscribe(listener)
    channel.subscribe(listener)
    channel.publish()
    channel.unsubscribe(listener)
    channel.publish()
    assert reached == [1]
    assert not channel.has_listeners


@pytest.mark.parametrize("delivery", [False, True])
def test_isolated_locust_events_reach_the_channel(heard, delivery):
    events = create_locust_env._request_events(locust.events, None, delivery)
    assert events is not locust.events
    events.request.fire(**_EVENT)
    assert [event["name"] for event in heard] == ["home"]


def test_isolated_locust_events_keep_listeners_registered_by_the_caller():
    calls = []

    def on_request(**_event):
        calls.append("request")

    def on_test_start(**_event):
        calls.append("start")

    locust.events.request.add_listener(on_request)
    locust.events.test_start.add_listener(on_test_start)
    try:
        events = create_locust_env._request_events(locust.events, None, False)
        events.request.fire(**_EVENT)
        events.test_start.fire(environment=None)
    finally:
        locust.events.request.remove_listener(on_request)
        locust.events.test_start.remove_listener(on_test_start)
    assert calls == ["request", "start"]


def test_repeated_environments_leave_no_listeners_on_the_global_events():
    before = [len(hook._handlers) for hook in vars(locust.events).values()]
    for _ in range(2):
        create_locust_env.cleanup_env(create_locust_env.create_env(locust.User))
    assert [len(hook._handlers) for hook in vars(locust.events).values()] == before


def test_asyncio_engine_reaches_the_channel(heard, mock_http):
    result = asyncio.run(run_async_load([{"request_url": "http://local/", "name": "home"}], users=1,
                                        duration_seconds=0.05))
    assert result["requests"] == len(heard) > 0
    assert heard[0]["name"] == "home"
    assert heard[0]["status_code"] == "200"
    assert heard[0]["exception"] is None


_BLOCKED_LISTENER_PROGRAM = """
import asyncio, sys, threading
from je_load_density.engine import event_pump
from je_load_density.utils.metrics.request_events import request_events

event_pump._DRAIN_SECONDS = 0.0
entered, release, heard = threading.Event(), threading.Event(), []

def blocked(name, **_event):
    entered.set()
    release.wait(5)
    heard.append(name)

entry = {"Method": "GET", "name": "n", "test_url": "u", "response_time_ms": 1.0, "response_length": 0,
         "start_time": 1.0, "status_code": "200"}

async def overflow():
    pump = event_pump.EventPump(limit=2)
    pump.publish(entry, None)
    await asyncio.to_thread(entered.wait, 5)
    for _ in range(5):
        pump.publish(entry, None)
    assert heard == [], "publishing waited for the listener"
    assert pump.dropped == 3, pump.dropped
    release.set()
    await pump.close()
    assert len(heard) + pump.dropped == 6, (heard, pump.dropped)

request_events.subscribe(blocked)
asyncio.run(overflow())
assert "locust" not in sys.modules
"""


def test_event_pump_never_waits_for_a_blocked_listener_and_counts_drops():
    # A process without Locust: gevent turns threading into greenlets, which asyncio never lets run.
    # Security audit: Fixed literal program runs in the current interpreter without a shell.
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit.dangerous-subprocess-use-audit
    result = subprocess.run([sys.executable, "-c", _BLOCKED_LISTENER_PROGRAM], capture_output=True, text=True,
                            timeout=20, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
