import asyncio
import threading
from types import SimpleNamespace

import pytest

from je_load_density.engine import async_http
from je_load_density.engine.async_http import AsyncThrottle
from je_load_density.utils.throttle import rps_throttle
from je_load_density.utils.throttle.rps_throttle import (
    RpsThrottle,
    get_throttle,
    reset_throttles,
)
from je_load_density.wrapper.user_template import scenario_runner
from je_load_density.wrapper.user_template.scenario_runner import (
    _apply_think_time,
    _think_time_seconds,
)


class FakeClock:
    """A clock that only sleeping moves; real ones have steps of 16 ms on some Windows versions."""

    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    async def async_sleep(self, seconds):
        await asyncio.sleep(0)
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    for module in (rps_throttle, async_http, scenario_runner):
        monkeypatch.setattr(module, "time", fake)
    monkeypatch.setattr(async_http, "asyncio", SimpleNamespace(
        Lock=asyncio.Lock, CancelledError=asyncio.CancelledError, sleep=fake.async_sleep))
    return fake


def test_rps_throttle_rejects_nonpositive():
    with pytest.raises(ValueError):
        RpsThrottle(rps=0)


def test_rps_throttle_first_burst_is_immediate(clock):
    throttle = RpsThrottle(rps=10.0, burst=3)
    for _ in range(3):
        throttle.acquire()
    assert clock.now == 0


def test_rps_throttle_blocks_after_burst(clock):
    throttle = RpsThrottle(rps=20.0, burst=1)
    throttle.acquire()
    throttle.acquire()
    assert clock.now == pytest.approx(1 / 20)


def test_rps_throttle_holds_its_rate_with_many_waiting_users(clock):
    throttle = RpsThrottle(rps=50.0, burst=1)
    users = [threading.Thread(target=throttle.acquire) for _ in range(11)]
    for user in users:
        user.start()
    for user in users:
        user.join()
    assert clock.now == pytest.approx(10 / 50)


def test_async_throttle_holds_its_rate_and_returns_the_token_of_a_stopped_user(clock):
    async def scenario() -> None:
        throttle = AsyncThrottle(50.0, 1)
        users = [asyncio.create_task(throttle.acquire()) for _ in range(11)]
        await asyncio.sleep(0)
        users[1].cancel()
        await asyncio.gather(*users, return_exceptions=True)

    asyncio.run(scenario())
    assert clock.now == pytest.approx(9 / 50)


def test_get_throttle_returns_shared_instance():
    reset_throttles()
    a = get_throttle("key", rps=5)
    b = get_throttle("key", rps=999)
    assert a is b


def test_think_time_seconds_fixed_and_range():
    assert _think_time_seconds(0.5) == pytest.approx(0.5)
    assert _think_time_seconds(0) == 0
    assert _think_time_seconds(None) == 0
    spread = _think_time_seconds({"min": 0.1, "max": 0.2})
    assert 0.1 <= spread < 0.2


def test_apply_think_time_sleeps_when_set(clock):
    _apply_think_time({"think_time": 0.05})
    assert clock.now == pytest.approx(0.05)


def test_apply_think_time_noop_when_missing(clock):
    _apply_think_time({})
    assert clock.now == 0
