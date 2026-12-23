"""Exercise installed LoadDensity adapters against healthy Compose services."""

import os
import tempfile
import threading
from types import SimpleNamespace

import je_load_density  # noqa: F401 - patch before client networking imports.


def check_events(events: list[dict], expected: int) -> None:
    if len(events) != expected:
        raise RuntimeError(f"Expected {expected} measured requests, got {len(events)}")
    for event in events:
        if event["exception"] is not None:
            raise RuntimeError(f"{event['request_type']} {event['name']} failed") from event["exception"]
        if event["response_time"] < 0 or event["response_length"] < 0:
            raise RuntimeError("Invalid protocol measurement")


def environment():
    events = []
    return SimpleNamespace(events=SimpleNamespace(request=SimpleNamespace(fire=lambda **kw: events.append(kw)))), events


def redis() -> None:
    from je_load_density.wrapper.user_template.redis_user_template import RedisUserWrapper

    env, events = environment()
    user = RedisUserWrapper(env)
    user.host = f"redis://{os.environ.get('REDIS_HOST', 'redis')}:6379/0?socket_timeout=3&socket_connect_timeout=3"
    try:
        for step in [{"method": "set", "key": "smoke", "value": "capacity"},
                     {"method": "get", "key": "smoke", "expect": "capacity"},
                     {"method": "delete", "key": "smoke"}]:
            user._do_step(step)
        check_events(events, 3)
        if events[1]["response_length"] != 8:
            raise RuntimeError("Redis adapter did not measure returned bytes")
    finally:
        if user._client is not None:
            user._client.close()


def mqtt() -> None:
    from paho.mqtt.client import CallbackAPIVersion, Client

    from je_load_density.wrapper.user_template.mqtt_user_template import MqttUserWrapper

    broker = os.environ.get("MQTT_HOST", "mosquitto")
    received = threading.Event()
    subscriber = Client(CallbackAPIVersion.VERSION2)
    subscriber.on_message = lambda _client, _data, message: received.set() if message.payload == b"capacity" else None
    subscriber.connect(broker, 1883)
    subscriber.subscribe("smoke/adapter", qos=1)
    subscriber.loop_start()
    env, events = environment()
    user = MqttUserWrapper(env)
    try:
        user._do_step({"method": "publish", "broker": broker, "topic": "smoke/adapter",
                       "payload": "capacity", "qos": 1, "retain": True, "timeout": 5})
        check_events(events, 1)
        if not received.wait(5):
            raise RuntimeError("MQTT publish was not delivered to the subscriber")
    finally:
        user.on_stop()
        subscriber.disconnect()
        subscriber.loop_stop()


def sql() -> None:
    from je_load_density.wrapper.user_template.sql_user_template import SqlUserWrapper

    env, events = environment()
    user = SqlUserWrapper(env)
    with tempfile.TemporaryDirectory() as folder:
        user.host = f"sqlite:///{folder}/probe.db"
        try:
            for step in [{"sql": "CREATE TABLE t (id INTEGER)", "commit": True},
                         {"sql": "INSERT INTO t VALUES (1)", "commit": True},
                         {"sql": "INSERT INTO t VALUES (2)"},
                         {"sql": "SELECT id FROM t", "expect_rows": 1}]:
                user._do_step(step)
            check_events(events, 4)
        finally:
            if user._engine is not None:
                user._engine.dispose()


def couchbase() -> None:
    from je_load_density.wrapper.user_template.couchbase_user_template import CouchbaseUserWrapper

    env, events = environment()
    user = CouchbaseUserWrapper(env)
    user.host = "couchbase://couchbase"
    try:
        for step in [{"method": "connect", "user": "probe", "password": "probe-password"},
                     {"method": "upsert", "key": "locust", "value": {"x": 1}},
                     {"method": "get", "key": "locust"},
                     {"method": "remove", "key": "locust"}]:
            user._do_step(step)
        check_events(events, 4)
        user._do_step({"method": "get", "key": "locust"})
        if events[2]["response_length"] != 8 or events[4]["exception"] is None:
            raise RuntimeError("Couchbase adapter did not measure the document or missed that it is gone")
    finally:
        user._do_step({"method": "close"})


if __name__ == "__main__":
    for probe in (redis, mqtt, sql, couchbase):
        probe()
        print(f"service adapter passed: {probe.__name__}")
