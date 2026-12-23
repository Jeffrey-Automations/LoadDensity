"""Run the asyncio engine's sessions of brokers and stores against the services of ``docker/ci-services.yml``.

Each entry of ``CHECKS`` is a user type, its host, the default step fields, and the steps with the
response length that each must report. ``FAILS`` marks a step that has to end with an error.
"""

import asyncio

from je_load_density.engine.protocols import session_class

FAILS = -1
CHECKS = [
    ("mqtt_user", "mosquitto:1883", {}, [
        ({"method": "subscribe", "topic": "probe/#", "qos": 2}, 0),
        ({"topic": "probe/a", "payload": "none"}, 4),
        ({"topic": "probe/a", "payload": "once", "qos": 1}, 4),
        ({"topic": "probe/a", "payload": "exactly", "qos": 2}, 7),
        ({"method": "disconnect"}, 0),
    ]),
    ("memcached_user", "memcached", {}, [
        ({"method": "set", "key": "k", "value": "a\r\nb"}, 4),
        ({"method": "get", "key": "k"}, 4),
        ({"method": "delete", "key": "k"}, 0),
        ({"method": "get", "key": "k"}, 0),
    ]),
    ("nats_user", "nats://nats:4222", {}, [
        ({"method": "publish", "subject": "probe", "payload": "one"}, 3),
        ({"method": "request", "subject": "nobody", "timeout": 1}, FAILS),
        ({"method": "publish", "subject": "probe", "payload": "two"}, 3),
    ]),
    ("amqp_user", "amqp://probe:probe@rabbitmq:5672/%2F", {"confirm": True}, [
        ({"method": "declare_queue", "queue": "jobs", "durable": True}, 0),
        ({"method": "publish", "routing_key": "jobs", "body": "one"}, 3),
        ({"method": "publish", "routing_key": "jobs", "body": "three"}, 5),
        ({"method": "consume", "queue": "jobs", "max_messages": 5}, 8),
        ({"method": "consume", "queue": "missing"}, FAILS),
        ({"method": "consume", "queue": "jobs"}, 0),
    ]),
    ("kafka_user", "kafka:9092", {"timeout": 20}, [
        ({"method": "produce", "topic": "probe", "value": "first"}, 5),
        ({"method": "consume", "topic": "probe", "timeout": 3}, FAILS),  # reading starts with the next message
        ({"method": "produce", "topic": "probe", "value": "second", "key": "k"}, 6),
        ({"method": "consume", "topic": "probe", "expect": "second"}, 6),
        ({"method": "flush"}, 0),
    ]),
    ("cassandra_user", "scylla", {"timeout": 20}, [
        ({"cql": "CREATE KEYSPACE probe WITH replication = "
                 "{'class': 'SimpleStrategy', 'replication_factor': 1}"}, 0),
        ({"cql": "CREATE TABLE probe.t (id int PRIMARY KEY, name text)"}, 0),
        ({"cql": "INSERT INTO probe.t (id, name) VALUES (%s, %s)", "parameters": [1, "one"]}, 0),
        ({"cql": "SELECT name FROM probe.t"}, len("Row(name='one')")),
        ({"cql": "SELECT * FROM probe.missing"}, FAILS),
    ]),
    ("pulsar_user", "pulsar://pulsar:6650", {"timeout": 20}, [
        ({"method": "consume", "topic": "probe", "timeout_ms": 500}, FAILS),  # creates the subscription
        ({"method": "produce", "topic": "probe", "payload": "one"}, 3),
        ({"method": "produce", "topic": "probe", "payload": "three"}, 5),
        ({"method": "consume", "topic": "probe", "max_messages": 2, "timeout_ms": 5000}, 8),
    ]),
    ("couchbase_user", "couchbase://couchbase", {"user": "probe", "password": "probe-password", "timeout": 20}, [
        ({"method": "upsert", "key": "async", "value": {"x": 1}}, 8),
        ({"method": "get", "key": "async"}, 8),
        ({"method": "remove", "key": "async"}, 0),
        ({"method": "get", "key": "async"}, FAILS),
        ({"method": "upsert", "key": "async", "value": {"x": 12}}, 9),  # a missing document does not end the session
        ({"method": "connect", "password": "wrong-password", "timeout": 5}, FAILS),
    ]),
]


async def check(user: str, host: str, defaults: dict, steps: list) -> None:
    """Run the steps of one user type and raise for the first that ends in another way than expected."""
    session = session_class(user)
    session.check_installed()
    async with session(host, defaults) as connection:
        for step, expected in steps:
            session.validate({**defaults, **step})
            attempt = await connection.measure(step)
            got = FAILS if attempt.error else attempt.entry["response_length"]
            if got != expected:
                raise RuntimeError(f"{user} {step}: expected {expected}, got {got}: {attempt.error!r}")


async def main() -> None:
    """Check every service, so that one failure does not hide another."""
    failed = []
    for user, *rest in CHECKS:
        try:
            await check(user, *rest)
        except Exception as error:
            failed.append(user)
            print(f"asyncio session FAILED: {user}: {error!r}", flush=True)
        else:
            print(f"asyncio session passed: {user}", flush=True)
    if failed:
        raise SystemExit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    asyncio.run(main())
