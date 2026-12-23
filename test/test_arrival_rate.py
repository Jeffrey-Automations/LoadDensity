"""Arrival-rate load starts journeys on time, whatever the target's response time."""

import asyncio
import json

import pytest

from je_load_density.engine.arrivals import ArrivalPlan
from je_load_density.engine.asyncio_engine import AsyncRunHandle, run_async_load
from je_load_density.engine.bench_cli import main as bench_main
from je_load_density.utils.load_shapes import build_load_shape

httpx = pytest.importorskip("httpx")
_TASKS = [{"method": "get", "request_url": "http://target.example/", "timeout": 30}]


@pytest.fixture
def target(monkeypatch):
    """Serve requests in process; set ``answer`` to an async function to change the reply."""
    class Target:
        requests = 0

        async def answer(self):
            return None

    state, client = Target(), httpx.AsyncClient

    async def handle(request):
        state.requests += 1
        await state.answer()
        return httpx.Response(200, text="ok")

    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **options: client(transport=transport, **options))
    return state


async def _never():
    await asyncio.Event().wait()


def _run(users, duration, **shape):
    return asyncio.run(run_async_load(_TASKS, users, duration, load_shape="arrival_rate", shape_config=shape))


@pytest.mark.parametrize("elapsed, planned", [(0, 0), (0.001, 1), (0.1, 5), (1, 50), (2.5, 125)])
def test_constant_rate_plans_evenly_spaced_journeys(elapsed, planned):
    assert ArrivalPlan({"rate": 50}).planned(elapsed) == planned


@pytest.mark.parametrize("elapsed, planned", [(5, 25), (10, 100), (20, 300), (25, 375), (30, 400), (99, 400)])
def test_stages_ramp_between_their_rates(elapsed, planned):
    plan = ArrivalPlan({"stages": [
        {"duration": 10, "rate": 20}, {"duration": 10, "rate": 20}, {"duration": 10, "rate": 0}]})
    assert plan.duration == 30
    assert plan.planned(elapsed) == planned


def test_first_stage_starts_at_the_start_rate():
    plan = ArrivalPlan({"start_rate": 10, "stages": [{"duration": 10, "rate": 10}]})
    assert plan.planned(5) == 50


@pytest.mark.parametrize("config", [
    None, [], {}, {"rate": 0}, {"rate": "5"}, {"rate": 5, "stages": []}, {"stages": []}, {"stages": [{"rate": 5}]},
    {"stages": [{"duration": 0, "rate": 5}]}, {"stages": [{"duration": 5, "rate": -1}]}, {"rate": 5, "users": 3},
])
def test_invalid_configuration_is_rejected(config):
    with pytest.raises(ValueError):
        ArrivalPlan(config)


def test_a_slow_target_does_not_lower_the_rate(target):
    target.answer = _never
    arrivals = _run(1000, 0.5, rate=100)["summary"]["arrivals"]
    assert arrivals["dropped"] == 0
    assert 10 <= arrivals["started"] <= 50
    assert arrivals["unfinished"] == arrivals["started"]


def test_journeys_without_a_free_user_are_counted_as_dropped(target):
    target.answer = _never
    arrivals = _run(2, 0.5, rate=100)["summary"]["arrivals"]
    assert arrivals["started"] == 2
    assert 5 <= arrivals["dropped"] <= 48


def test_idle_users_are_reused(target):
    handle = None

    async def scenario():
        nonlocal handle
        handle = AsyncRunHandle(_TASKS, 50, 0.5, load_shape="arrival_rate", shape_config={"rate": 40})
        spawned = []
        original = handle._spawn
        handle._spawn = lambda module: (spawned.append(1), original(module))
        await handle.start()
        return await handle.wait(), len(spawned)

    result, spawned = asyncio.run(scenario())
    assert result["summary"]["arrivals"]["started"] == target.requests
    assert target.requests >= 5
    assert spawned < target.requests


def test_run_ends_after_the_last_stage(target):
    result = _run(5, 30, stages=[{"duration": 0.2, "rate": 20}])
    assert result["elapsed_seconds"] < 5
    assert result["state"] == "completed"


def test_locust_refuses_the_shape():
    with pytest.raises(ValueError, match="engine='asyncio'"):
        build_load_shape("arrival_rate", {"rate": 5})


def test_bench_rps_sends_at_the_rate_and_reports_dropped_requests(target, capsys):
    target.answer = _never
    code = bench_main(["http://target.example/", "--rps", "100", "--users", "1", "--duration", "0.5", "--no-preflight"])
    output = capsys.readouterr()
    assert code == 1
    assert json.loads(output.out)["arrivals"]["started"] == 1
    assert "raise --users" in output.err


def test_bench_rps_defaults_to_enough_users_for_one_second_answers(target, capsys):
    target.answer = _never
    bench_main(["http://target.example/", "--rps", "60", "--duration", "0.5", "--no-preflight"])
    assert json.loads(capsys.readouterr().out)["arrivals"]["dropped"] == 0
