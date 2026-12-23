"""``host`` and ``connection`` of ``start_test``: where they may be given, and what they may refer to."""

import sqlite3

import pytest

from je_load_density.engine import entrypoints
from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.parameterization import parameter_resolver, register_db_source, resolve
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.start_wrapper.locust_start import _user_classes


@pytest.fixture
def _environment(monkeypatch):
    monkeypatch.setenv("LD_TEST_HOST", "files.example")
    monkeypatch.setenv("LD_TEST_PASSWORD", "from-env")
    yield
    parameter_resolver.clear()


@pytest.fixture
def _started(monkeypatch):
    """Record the user detail and the options that reach the asyncio engine."""
    calls = []
    monkeypatch.setattr(entrypoints, "_start_native",
                        lambda arguments, options: calls.append((arguments[0], options)) or {"state": "finished"})
    return calls


def test_connection_settings_take_values_from_environment_and_variables(_environment, _started):
    detail = {"user": "sftp_user", "host": "${env.LD_TEST_HOST}",
              "connection": {"username": "${var.name}", "password": "${env.LD_TEST_PASSWORD}", "port": 22}}
    result = start_test(detail, engine="asyncio", variables={"name": "load"}, tasks=[])
    ((used, _options),) = _started
    assert used == {"user": "sftp_user", "host": "files.example",
                    "connection": {"username": "load", "password": "from-env", "port": 22}}
    assert result["user_detail"] is detail


def test_every_entry_of_a_user_mix_is_filled_in(_environment, _started):
    start_test({"users": [{"user": "redis_user", "host": "redis://${env.LD_TEST_HOST}", "tasks": []}]},
               engine="asyncio", host="${env.LD_TEST_HOST}")
    ((used, options),) = _started
    assert used["users"][0]["host"] == "redis://files.example"
    assert options["host"] == "files.example"


def test_placeholders_without_a_value_stay(_started):
    start_test({"user": "ftp_user", "host": "${env.LD_TEST_MISSING}"}, engine="asyncio", tasks=[])
    assert _started[0][0]["host"] == "${env.LD_TEST_MISSING}"


def test_locust_reads_the_connection_of_the_user_detail():
    _user_classes({"user": "consul_user", "connection": {"token": "a"}}, {"tasks": [{"method": "get", "key": "k"}]})
    assert locust_wrapper_proxy.get_user("consul_user").connection == {"token": "a"}


def test_locust_adds_the_connection_to_tasks_of_types_that_store_none():
    _user_classes({"user": "mqtt_user", "connection": {"broker": "b:1", "qos": 1}},
                  {"tasks": [{"method": "publish", "topic": "t", "qos": 0}]})
    assert locust_wrapper_proxy.get_user("mqtt_user").tasks["tasks"] == [
        {"broker": "b:1", "qos": 0, "method": "publish", "topic": "t"}]


def test_database_source_takes_its_address_from_the_environment(monkeypatch, tmp_path):
    pytest.importorskip("sqlalchemy")
    path = tmp_path / "users.db"
    with sqlite3.connect(path) as database:
        database.execute("CREATE TABLE users (email)")
        database.execute("INSERT INTO users VALUES ('a@example.com')")
    database.close()
    monkeypatch.setenv("LD_TEST_DATABASE", path.as_posix())
    try:
        register_db_source("users", "sqlite:///${env.LD_TEST_DATABASE}", "SELECT email FROM users")
        assert resolve("${db.users.email}") == "a@example.com"
    finally:
        parameter_resolver.clear()
