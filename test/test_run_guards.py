"""A failure budget or an SLA guard stops the running test and surfaces why."""

import time

import httpx
import pytest

import locust
from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.executor.action_executor import Executor
from je_load_density.utils.reliability import run_control
from je_load_density.utils.reliability.failure_budget import (
    CircuitOpenError,
    install_failure_budget,
    uninstall_failure_budget,
)
from je_load_density.utils.reliability.run_control import RequestSample, abort_active_runs, controlled_run
from je_load_density.utils.sla.sla_guard import SlaBreachError, SlaGuard, install_sla_guard, uninstall_sla_guard
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.wrapper.create_locust_env.create_locust_env import prepare_env

_PLANNED_SECONDS = 30


class _FailingUser(locust.User):
    """Report failed requests without any network."""

    wait_time = locust.constant(0.01)

    @locust.task
    def fail(self):
        self.environment.events.request.fire(
            start_time=time.time(), url="u", request_type="GET", name="n", context={}, response=None,
            exception=ConnectionError("down"), response_length=0, response_time=1.0)


@pytest.fixture(autouse=True)
def no_leftover_guards():
    test_record_instance.clear_records()
    yield
    uninstall_failure_budget()
    uninstall_sla_guard()
    test_record_instance.clear_records()


@pytest.fixture
def failing_http(monkeypatch):
    original = httpx.AsyncClient
    transport = httpx.MockTransport(lambda _request: httpx.Response(500))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **options: original(transport=transport, **options))


def _run_asyncio():
    return start_test({"user": "http_user"}, engine="asyncio", user_count=1, spawn_rate=1,
                      test_time=_PLANNED_SECONDS, tasks=[{"request_url": "http://local/", "name": "n"}])


def test_failure_budget_stops_a_locust_run():
    budget = install_failure_budget(threshold=0.5, min_samples=5)
    started = time.monotonic()
    with pytest.raises(CircuitOpenError, match="failure rate 100.0%"):
        prepare_env(_FailingUser, user_count=2, spawn_rate=2, test_time=_PLANNED_SECONDS)
    assert time.monotonic() - started < _PLANNED_SECONDS / 2
    assert budget.tripped
    assert len(test_record_instance.error_record_list) >= 5


def test_failure_budget_guards_every_later_run(failing_http):
    install_failure_budget(threshold=0.5, min_samples=5)
    for _ in range(2):
        with pytest.raises(CircuitOpenError):
            _run_asyncio()


def test_failure_budget_callback_replaces_stopping_the_run():
    calls = []
    budget = install_failure_budget(threshold=0.1, min_samples=2, runner_quit_callback=lambda: calls.append(1))
    with controlled_run() as control:
        budget.observe([RequestSample("n", 1.0, True)] * 5)
        budget.observe([RequestSample("n", 1.0, True)])
    assert calls == [1]
    assert not control.aborted


def test_action_file_continues_with_reports_after_the_budget_trips(failing_http):
    results = Executor().execute_action([
        ["LD_install_failure_budget", {"threshold": 0.5, "min_samples": 5}],
        ["LD_start_test", {"user_detail_dict": {"user": "http_user"}, "engine": "asyncio", "user_count": 1,
                           "test_time": _PLANNED_SECONDS, "tasks": [{"request_url": "http://local/"}]}],
        ["LD_summary"],
    ])
    outcomes = list(results.values())
    assert "CircuitOpenError" in str(outcomes[1])
    assert outcomes[2]["totals"]["failure_rate"] == 1.0


def test_sla_guard_stops_an_asyncio_run(failing_http, monkeypatch):
    monkeypatch.setattr("je_load_density.utils.sla.sla_guard._CHECK_SECONDS", 0.05)
    install_sla_guard([{"type": "failure_rate", "value": 0.01}], min_samples=5, breaches=2)
    with pytest.raises(SlaBreachError, match="failure_rate"):
        _run_asyncio()


def _samples(latency, count=10, failed=False):
    return [RequestSample("home", latency, failed)] * count


def test_sla_guard_needs_consecutive_breaches():
    guard = SlaGuard([{"type": "latency_p95", "value": 100}], window_seconds=1.0, min_samples=5, breaches=2)
    start = time.monotonic() + 10
    with controlled_run() as control:
        guard.observe(_samples(500), now=start)
        guard.observe(_samples(10), now=start + 2)
        guard.observe(_samples(500), now=start + 4)
        assert not control.aborted
        guard.observe(_samples(500), now=start + 6)
    assert isinstance(control.error, SlaBreachError)


def test_sla_guard_ignores_the_grace_period_and_small_samples():
    guard = SlaGuard([{"type": "latency_p95", "value": 100}], min_samples=50, grace_seconds=60, breaches=1)
    with controlled_run() as control:
        guard.observe(_samples(500, count=100), now=time.monotonic() + 30)
        assert not control.aborted
        guard.reset()
        guard.observe(_samples(500, count=10), now=time.monotonic() + 90)
        assert not control.aborted


@pytest.mark.parametrize("rules", [
    [],
    [{"type": "requests", "op": "gte", "value": 10}],
    [{"type": "latency_mean", "value": 10}],
    [{"type": "failure_rate", "name": "home", "value": 0.1}],
    [{"type": "latency_p95"}],
])
def test_sla_guard_rejects_rules_it_cannot_judge(rules):
    with pytest.raises(ValueError):
        install_sla_guard(rules)


def test_first_abort_reason_is_kept_and_other_runs_are_untouched():
    with controlled_run() as control:
        assert abort_active_runs(CircuitOpenError("first")) == 1
        abort_active_runs(CircuitOpenError("second"))
    with pytest.raises(CircuitOpenError, match="first"):
        control.raise_if_aborted()
    with controlled_run() as later:
        assert not later.aborted


def test_master_feeds_guards_from_worker_reports():
    budget = install_failure_budget(threshold=0.2, min_samples=4)
    report = {"stats": [{"name": "home", "num_requests": 4, "num_failures": 2, "response_times": {10: 1, 20: 2}}]}
    with controlled_run() as control:
        run_control.observe_worker_report(client_id="w1", data=report)
    assert budget.sample_count() == 4
    assert budget.failure_rate() == 0.5
    assert isinstance(control.error, CircuitOpenError)
