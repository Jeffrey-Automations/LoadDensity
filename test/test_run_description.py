import logging

import pytest

from je_load_density.utils.logging.run_description import describe_run

_SECRET = "Bearer never-log-me"


def test_describe_run_names_options_without_their_values():
    text = describe_run(
        {"user": "http_user", "connection": {"password": _SECRET}},
        {"tasks": [{"headers": {"Authorization": _SECRET}}], "variables": {"token": _SECRET}},
    )
    assert text == "user=http_user, tasks=1, options=[connection, variables]"


@pytest.mark.parametrize("tasks, count", [
    ({"mode": "weighted", "tasks": [{}, {}]}, 2),
    ({"get": {"request_url": "/"}}, 1),
    (None, 0),
])
def test_describe_run_counts_every_task_form(tasks, count):
    assert f"tasks={count}," in describe_run({}, {"tasks": tasks})


def test_start_test_logs_no_credentials(monkeypatch, caplog):
    from je_load_density.wrapper.start_wrapper import locust_start

    monkeypatch.setattr(locust_start, "prepare_env", lambda **_options: None)
    logger = logging.getLogger("LoadDensity")
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, logger="LoadDensity"):
            locust_start.start_test(
                {"user": "http_user"}, tasks=[{"headers": {"Authorization": _SECRET}}], variables={"key": _SECRET}
            )
    finally:
        logger.removeHandler(caplog.handler)
    assert "start_test, user=http_user, tasks=1" in caplog.text
    assert "never-log-me" not in caplog.text
