"""The state of the current run, as the dashboard and the desktop window get it from both engines."""

import asyncio
import json

import pytest

from je_load_density.engine.asyncio_engine import AsyncRunHandle
from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.dashboard.live_dashboard import snapshot_metrics
from je_load_density.utils.test_record import run_state as module
from je_load_density.utils.test_record.run_state import name_targets, run_state, target_name, tracked_run

_STATE = {"engine": "asyncio", "mode": "local", "state": "running", "target": "", "users": 1, "target_users": 2,
          "elapsed_seconds": 1.0, "planned_seconds": 5.0, "workers": {}, "health": None, "reason": None}


@pytest.fixture(autouse=True)
def no_earlier_run(monkeypatch):
    monkeypatch.setattr(module, "_last", None)


def test_state_follows_a_run_and_keeps_its_end():
    assert run_state() is None
    state = dict(_STATE)
    with target_name("https://shop.example"), tracked_run(lambda: dict(state)):
        assert run_state() == {**_STATE, "target": "https://shop.example"}
        state.update(users=2, state="completed")
    state["users"] = 99
    assert (run_state()["users"], run_state()["state"]) == (2, "completed")


@pytest.mark.parametrize("described, shown", [("running", "failed"), ("aborted", "aborted"),
                                              ("cancelled", "cancelled")])
def test_run_that_raises_has_failed_unless_it_knows_better(described, shown):
    with pytest.raises(OSError), tracked_run(lambda: {**_STATE, "state": described}):
        raise OSError("broken")
    assert run_state()["state"] == shown


def test_latest_of_several_runs_is_shown():
    with tracked_run(lambda: {**_STATE, "mode": "master"}):
        with tracked_run(lambda: {**_STATE, "mode": "worker"}):
            assert run_state()["mode"] == "worker"
        assert run_state()["mode"] == "master"


def test_targets_are_hosts_without_credentials_or_paths():
    def resolve(text):
        return None if "${csv" in text else text.replace("${var.host}", "api.example")

    workloads = [("https://user:secret@shop.example", [{"request_url": "/a"}, {"request_url": "/b?key=1"}]),
                 ("", [{"url": "http://${var.host}/x"}, {"url": "http://${csv.row}/x"}, {"target": "10.0.0.1:70"}]),
                 ("redis.example:6379", [{"method": "get"}])]
    assert name_targets(workloads, resolve) == (
        "https://shop.example, http://api.example, 10.0.0.1:70 (+1)")


@pytest.mark.parametrize("engine", ["asyncio", "locust"])
def test_both_engines_report_their_run(engine, server_port):
    if engine == "locust":
        pytest.importorskip("locust")
    seen, server = [], f"http://127.0.0.1:{server_port}"

    def watch():
        seen.append(snapshot_metrics()["run"])
        return False

    start_test({"user": "http_user"}, 2, 100, 1, engine=engine, stop_requested=watch,
               tasks=[{"method": "get", "request_url": f"{server}/ok", "name": "page"}])
    running = next(state for state in reversed(seen) if state["users"])
    assert (running["engine"], running["mode"], running["state"]) == (engine, "local", "running")
    assert (running["target"], running["users"], running["target_users"]) == (server, 2, 2)
    assert (running["planned_seconds"], running["workers"]) == (1, {})
    final = run_state()
    assert final["state"] == "completed"
    assert 0.5 < final["elapsed_seconds"] < 10
    assert json.loads(json.dumps(final)) == final


def test_master_reports_its_workers():
    async def run():
        options = {"master_bind_port": 0, "worker_startup_timeout": 0.2}
        handle = AsyncRunHandle([{"request_url": "http://a.example/"}], 3, 1, runner_mode="master", **options)
        await handle.start()
        await asyncio.sleep(0.05)
        waiting = run_state()
        with pytest.raises(TimeoutError):
            await handle.wait()
        return waiting

    waiting = asyncio.run(run())
    assert (waiting["mode"], waiting["state"], waiting["health"]) == ("master", "starting", "connecting")
    final = run_state()
    assert (final["state"], final["health"], final["target"]) == ("failed", "failed", "http://a.example")
    assert "0/1 healthy ready workers" in final["reason"]
