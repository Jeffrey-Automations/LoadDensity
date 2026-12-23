"""The network conditioner during a test: lost requests are failures, and a delay holds up one user only."""

import pytest

from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.reliability.network_conditioner import (
    install_network_conditioner,
    uninstall_network_conditioner,
)
from je_load_density.utils.test_record.test_record_class import test_record_instance

ENGINES = ("locust", "asyncio")


@pytest.fixture(autouse=True)
def clean_state():
    test_record_instance.clear_records()
    yield
    uninstall_network_conditioner()
    test_record_instance.clear_records()


def _names(records):
    return [record["name"] for record in records]


@pytest.mark.parametrize("engine", ENGINES)
def test_a_lost_request_is_a_failure_that_retry_repeats(server_port, engine):
    install_network_conditioner(loss_rate=1.0, name_filter="lost")
    start_test({"user": "http_user", "host": f"http://127.0.0.1:{server_port}"}, 1, 1, 2, engine=engine, tasks={
        "mode": "fsm", "max_steps": 2, "tasks": [
            {"state": "a", "method": "get", "request_url": "/echo", "name": "lost",
             "retry": {"transient": 2, "base_delay": 0.001}, "transitions": {"failure": "b"}},
            {"state": "b", "method": "get", "request_url": "/echo", "name": "kept", "think_time": 30},
        ]})
    assert _names(test_record_instance.test_record_list) == ["kept"]
    assert _names(test_record_instance.error_record_list) == ["lost"] * 3
    assert "simulated drop" in test_record_instance.error_record_list[0]["error"]


@pytest.mark.parametrize("engine", ENGINES)
def test_requests_of_other_protocols_are_lost_as_well(engine):
    install_network_conditioner(loss_rate=1.0)
    start_test({"user": "consul_user", "host": "http://127.0.0.1:9"}, 1, 1, 1, engine=engine,
               tasks=[{"method": "get", "key": "k", "name": "read", "think_time": 30}])
    assert _names(test_record_instance.error_record_list) == ["read"]


@pytest.mark.parametrize("engine", ENGINES)
def test_a_delay_holds_up_only_the_user_that_waits(server_port, engine):
    install_network_conditioner(latency_ms=400)
    start_test({"user": "http_user", "host": f"http://127.0.0.1:{server_port}"}, 10, 10, 2, engine=engine,
               tasks=[{"method": "get", "request_url": "/echo", "name": "slow"}])
    assert len(test_record_instance.test_record_list) >= 10  # one after the other, 2 seconds allow 5
