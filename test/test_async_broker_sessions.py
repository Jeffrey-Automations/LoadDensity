"""Brokers on the asyncio engine: small servers that speak the protocol, or a stand-in for the client library."""

import asyncio
import struct
import sys
import types

import pytest

from je_load_density.engine.protocols import session_class

from .session_tools import errors, measure, run, sizes, tcp_server


async def _mqtt_packet(reader):
    head = (await reader.readexactly(1))[0]
    length = (await reader.readexactly(1))[0]  # no packet of these tests is longer than 127 bytes
    return head, await reader.readexactly(length)


class _Broker:
    """An MQTT broker that answers in the bytes of the specification, and hands messages to its subscriber."""

    def __init__(self, refusal=0):
        self.refusal = refusal
        self.packets = []

    async def __call__(self, reader, writer):
        _head, connect = await _mqtt_packet(reader)
        self.packets.append(connect)
        writer.write(bytes([0x20, 2, 0, self.refusal]))
        while True:
            head, body = await _mqtt_packet(reader)
            self.packets.append((head, body))
            if head >> 4 == 3:
                self._publish(writer, head, body)
            elif head >> 4 == 6:
                writer.write(bytes([0x70, 2]) + body[:2])
            elif head >> 4 == 8:
                writer.write(bytes([0x90, 3]) + body[:2] + (b"\x80" if b"private" in body else b"\x01"))
                writer.write(b"\x32\x08\x00\x01t\x00\x09abc")  # a message with QoS 1 and the identifier 9

    @staticmethod
    def _publish(writer, head, body):
        quality = head >> 1 & 3
        after = 2 + struct.unpack(">H", body[:2])[0]
        if b"lost" in body:
            writer.close()
        elif quality:
            writer.write(bytes([0x40 if quality == 1 else 0x50, 2]) + body[after:after + 2])


def test_mqtt_waits_for_the_acknowledgement_of_each_quality():
    broker = _Broker()

    async def scenario():
        async with tcp_server(broker) as port:
            return port, await measure("mqtt_user", [
                {"topic": "t", "payload": "none"},
                {"topic": "t", "payload": "once", "qos": 1, "retain": True},
                {"topic": "t", "payload": {"a": 1}, "qos": 2},
                {"method": "subscribe", "topic": "t", "qos": 1},
                {"method": "subscribe", "topic": "private"},
                {"topic": "t", "payload": "lost", "qos": 1},
                {"topic": "t", "payload": "back", "qos": 1},
                {"method": "disconnect"},
            ], host=f"127.0.0.1:{port}", connection={"username": "me", "password": "pw", "client_id": "id"})

    port, attempts = run(scenario())
    assert sizes(attempts) == [4, 4, 8, 0, 0, 0, 4, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [4, 5]
    assert "private" in errors(attempts)[4]
    assert "closed the connection" in errors(attempts)[5]
    assert attempts[0].entry["name"] == "publish:t"
    assert attempts[0].entry["test_url"] == f"127.0.0.1:{port}"
    assert broker.packets[0] == b"\x00\x04MQTT\x04\xc2\x00\x3c\x00\x02id\x00\x02me\x00\x02pw"
    assert broker.packets[1] == (0x30, b"\x00\x01tnone")
    assert broker.packets[2] == (0x33, b"\x00\x01t\x00\x01once")
    assert (0x62, b"\x00\x02") in broker.packets  # PUBREL of the message with QoS 2
    assert (0x40, b"\x00\x09") in broker.packets  # the acknowledgement of what the subscription brought


def test_mqtt_names_the_reason_of_a_refusal():
    async def scenario():
        async with tcp_server(_Broker(refusal=5)) as port:
            return await measure("mqtt_user", [{"topic": "t"}], host=f"127.0.0.1:{port}")

    assert errors(run(scenario())) == ["the broker refused the connection: not authorized"]


def test_mqtt_checks_the_quality_before_the_run():
    with pytest.raises(ValueError, match="qos must be 0, 1 or 2"):
        run(measure("mqtt_user", [{"topic": "t", "qos": 3}]))


async def _nats_server(reader, writer):
    """Deliver every message to every subscription whose subject matches, and answer on ``echo``."""
    writer.write(b'INFO {"server_id":"x","version":"2.10.0","max_payload":1048576,"headers":true}\r\n')
    subscriptions = {}
    while line := await reader.readline():
        command, *words = line.split()
        if command == b"PING":
            writer.write(b"PONG\r\n")
        elif command == b"SUB":
            subscriptions[words[0]] = words[-1]
            if words[0] == b"news":
                writer.write(b"MSG news %b 2\r\nhi\r\nMSG news %b 3\r\nyou\r\n" % (words[-1], words[-1]))
        elif command == b"PUB":
            payload = (await reader.readexactly(int(words[-1]) + 2))[:-2]
            if words[0] == b"echo":
                reply = words[1]
                number = next(sid for subject, sid in subscriptions.items()
                              if reply.startswith(subject.rstrip(b"*")))
                writer.write(b"MSG %b %b %d\r\n%b\r\n" % (reply, number, len(payload), payload))


def test_nats_publishes_subscribes_and_asks():
    pytest.importorskip("nats")

    async def scenario():
        async with tcp_server(_nats_server) as port:
            return await measure("nats_user", [
                {"method": "connect"},
                {"method": "publish", "subject": "news", "payload": "one"},
                {"method": "subscribe", "subject": "news", "max_messages": 2},
                {"method": "request", "subject": "echo", "payload": "four"},
                {"method": "subscribe", "subject": "silence", "timeout": 0.2},
                {"method": "request", "subject": "nobody", "timeout": 0.2},
                {"method": "publish", "subject": "news", "payload": "still here"},
                {"method": "close"},
            ], host=f"nats://127.0.0.1:{port}")

    attempts = run(scenario())
    assert sizes(attempts) == [0, 3, 5, 4, 0, 0, 10, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [4, 5]


class _AmqpServer:
    """The part of AMQP 0-9-1 that the session uses, with one queue per routing key."""

    def __init__(self):
        self.queues = {}
        self.connections = 0

    async def __call__(self, reader, writer):
        self.connections += 1
        await reader.readexactly(8)
        client = _AmqpClient(self.queues, writer)
        while True:
            head = await reader.readexactly(7)
            client.take(head + await reader.readexactly(struct.unpack(">I", head[3:])[0] + 1))


class _AmqpClient:
    """One connection to the server: ``take`` a frame and answer it."""

    def __init__(self, queues, writer):
        from pamqp import commands

        self.queues, self.writer, self.commands = queues, writer, commands
        self.confirms, self.routing_key = False, ""
        self.fixed = {
            "Connection.StartOk": commands.Connection.Tune(10, 131072, 0),
            "Connection.Open": commands.Connection.OpenOk(),
            "Connection.Close": commands.Connection.CloseOk(),
            "Channel.Open": commands.Channel.OpenOk(),
            "Confirm.Select": commands.Confirm.SelectOk(),
        }
        abilities = {"capabilities": {"publisher_confirms": True, "basic.nack": True}}
        self.send(0, commands.Connection.Start(mechanisms="PLAIN", locales="en_US", server_properties=abilities))

    def send(self, channel, *values):
        from pamqp import frame

        for value in values:
            self.writer.write(frame.marshal(value, channel))

    def take(self, data):
        from pamqp import body, frame

        _size, channel, value = frame.unmarshal(data)
        name = getattr(value, "name", "")
        self.confirms |= name == "Confirm.Select"
        if name in self.fixed:
            self.send(channel, self.fixed[name])
        elif name == "Queue.Declare":
            waiting = self.queues.setdefault(value.queue, [])
            self.send(channel, self.commands.Queue.DeclareOk(value.queue, len(waiting), 0))
        elif name == "Basic.Publish":
            self.routing_key = value.routing_key
        elif name == "Basic.Get":
            self.get(channel, value.queue)
        elif isinstance(value, body.ContentBody):
            self.queues.setdefault(self.routing_key, []).append(value.value)
            if self.confirms:
                self.send(channel, self.commands.Basic.Ack(1))

    def get(self, channel, queue):
        from pamqp import body, header

        if queue not in self.queues:
            self.send(channel, self.commands.Channel.Close(404, f"NOT_FOUND - no queue '{queue}'", 60, 70))
        elif not self.queues[queue]:
            self.send(channel, self.commands.Basic.GetEmpty())
        else:
            content = self.queues[queue].pop(0)
            self.send(channel, self.commands.Basic.GetOk(1, False, "", queue, len(self.queues[queue])),
                      header.ContentHeader(0, len(content), self.commands.Basic.Properties()),
                      body.ContentBody(content))


def test_amqp_declares_publishes_and_consumes():
    pytest.importorskip("aio_pika")
    server = _AmqpServer()

    async def scenario():
        async with tcp_server(server) as port:
            return await measure("amqp_user", [
                {"method": "connect"},
                {"method": "declare_queue", "queue": "jobs", "durable": True},
                {"method": "publish", "routing_key": "jobs", "body": "one"},
                {"method": "publish", "routing_key": "jobs", "body": {"a": 1}},
                {"method": "consume", "queue": "jobs", "max_messages": 5},
                {"method": "consume", "queue": "missing"},
                {"method": "consume", "queue": "jobs"},
                {"method": "connect", "confirm": True},
                {"method": "publish", "routing_key": "jobs", "body": "sure"},
                {"method": "close"},
            ], host=f"amqp://guest:guest@127.0.0.1:{port}/")

    attempts = run(scenario())
    assert sizes(attempts) == [0, 0, 3, 8, 11, 0, 0, 0, 4, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [5]
    assert "NOT_FOUND" in errors(attempts)[5]
    assert server.queues["jobs"] == [b"sure"]
    assert server.connections == 3


def _library(monkeypatch, name, **contents):
    """Put a stand-in where the session imports its client library, with its parent packages."""
    module = types.ModuleType(name)
    vars(module).update(contents)
    parts = name.split(".")
    for end in range(1, len(parts)):
        monkeypatch.setitem(sys.modules, ".".join(parts[:end]), types.ModuleType(".".join(parts[:end])))
    monkeypatch.setitem(sys.modules, name, module)


class _Kafka:
    """What producer and consumer share: topics in memory."""

    topics = {}
    log = []

    def __init__(self, *topics, **options):
        self.topic = topics[0] if topics else None
        self.options = options

    async def start(self):
        if self.options["bootstrap_servers"] == "nowhere":
            raise ConnectionError("Unable to bootstrap from nowhere")
        self.log.append(("start", self.topic))

    async def stop(self):
        self.log.append(("stop", self.topic))

    async def flush(self):
        self.log.append(("flush", self.topic))

    async def send_and_wait(self, topic, value, key=None):
        self.topics.setdefault(topic, asyncio.Queue()).put_nowait(types.SimpleNamespace(value=value, key=key))

    async def getone(self):
        return await self.topics.setdefault(self.topic, asyncio.Queue()).get()


def test_kafka_keeps_a_producer_and_a_consumer_per_topic(monkeypatch):
    _library(monkeypatch, "aiokafka", AIOKafkaProducer=_Kafka, AIOKafkaConsumer=_Kafka)
    monkeypatch.setattr(_Kafka, "topics", {})
    monkeypatch.setattr(_Kafka, "log", [])
    attempts = run(measure("kafka_user", [
        {"method": "produce", "topic": "t", "value": "one", "key": 7},
        {"method": "produce", "topic": "t", "value": {"id": 2}},
        {"method": "consume", "topic": "t", "expect": "id"},
        {"method": "consume", "topic": "t", "timeout": 0.05},
        {"method": "flush"},
        {"method": "close"},
        {"method": "produce", "topic": "t", "value": "x", "bootstrap_servers": "nowhere"},
    ], host="broker:9092"))
    assert sizes(attempts) == [3, 9, 9, 0, 0, 0, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [3, 6]
    assert _Kafka.log == [("start", None), ("start", "t"), ("flush", None), ("stop", "t"), ("stop", None),
                          ("stop", None)]


class _Pulsar:
    """A client with one topic. As in the library, a message goes to the oldest ``receive``, cancelled or not."""

    made = []

    def __init__(self, url):
        self.url, self.messages, self.receivers, self.log = url, [], [], []
        self.made.append(self)

    def _deliver(self):
        while self.messages and self.receivers:
            content, receiver = self.messages.pop(0), self.receivers.pop(0)
            if not receiver.done():
                receiver.set_result(types.SimpleNamespace(data=lambda content=content: content))

    async def create_producer(self, topic):
        self.log.append(("producer", topic))

        async def send(content):
            self.messages.append(content)
            self._deliver()

        return types.SimpleNamespace(send=send)

    async def subscribe(self, topic, name):
        self.log.append(("consumer", topic, name))

        async def receive():
            self.receivers.append(asyncio.get_running_loop().create_future())
            receiver = self.receivers[-1]
            self._deliver()
            return await receiver

        async def acknowledge(message):
            self.log.append(("acknowledged", message.data()))

        return types.SimpleNamespace(receive=receive, acknowledge=acknowledge)

    async def close(self):
        self.log.append(("closed",))


def test_pulsar_keeps_producers_and_consumers(monkeypatch):
    _library(monkeypatch, "pulsar.asyncio", Client=_Pulsar, Consumer=object)
    monkeypatch.setattr(_Pulsar, "made", [])
    attempts = run(measure("pulsar_user", [
        {"method": "produce", "topic": "t", "payload": "one"},
        {"method": "produce", "topic": "t", "payload": "three"},
        {"method": "consume", "topic": "t", "max_messages": 2},
        {"method": "consume", "topic": "t", "timeout_ms": 30},
        {"method": "close"},
    ], host="pulsar://broker:6650"))
    assert sizes(attempts) == [3, 5, 8, 0, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [3]
    assert [client.url for client in _Pulsar.made] == ["pulsar://broker:6650"]
    assert _Pulsar.made[0].log == [("producer", "t"), ("consumer", "t", "default"), ("acknowledged", b"one"),
                                   ("acknowledged", b"three"), ("closed",)]


def test_pulsar_delivers_what_arrives_after_a_consume_gave_up(monkeypatch):
    _library(monkeypatch, "pulsar.asyncio", Client=_Pulsar, Consumer=object)
    attempts = run(measure("pulsar_user", [
        {"method": "consume", "topic": "t", "timeout_ms": 20},
        {"method": "consume", "topic": "t", "timeout_ms": 5000, "timeout": 0.02},
        {"method": "produce", "topic": "t", "payload": "one"},
        {"method": "produce", "topic": "t", "payload": "three"},
        {"method": "consume", "topic": "t", "max_messages": 2},
    ]))
    assert [index for index, error in enumerate(errors(attempts)) if error] == [0, 1]
    assert sizes(attempts)[-1] == len("one") + len("three")


def test_pulsar_without_asyncio_consumers_names_the_upgrade(monkeypatch):
    _library(monkeypatch, "pulsar.asyncio", Client=_Pulsar)
    session = session_class("pulsar_user")
    with pytest.raises(RuntimeError, match=r"too old .*je_load_density\[pulsar\]"):
        session.check_installed()


class _CouchbaseCluster:
    """A cluster with one bucket."""

    log = []

    def __init__(self):
        self.documents = {}

    @classmethod
    async def connect(cls, url, options):
        cls.log.append((url, options))
        return cls()

    def bucket(self, name):
        async def on_connect():
            if name != "default":
                raise LookupError(f"no bucket {name}")

        return types.SimpleNamespace(on_connect=on_connect, default_collection=lambda: self)

    async def upsert(self, key, value):
        self.documents[key] = value

    async def get(self, key):
        return types.SimpleNamespace(value=self.documents[key])

    async def remove(self, key):
        del self.documents[key]

    async def close(self):
        self.log.append("closed")


def test_couchbase_stores_reads_and_removes_documents(monkeypatch):
    _library(monkeypatch, "acouchbase.cluster", Cluster=_CouchbaseCluster)
    _library(monkeypatch, "couchbase.auth", PasswordAuthenticator=lambda user, password: (user, password))
    _library(monkeypatch, "couchbase.options", ClusterOptions=lambda authenticator: authenticator)
    monkeypatch.setattr(_CouchbaseCluster, "log", [])
    attempts = run(measure("couchbase_user", [
        {"method": "connect", "user": "me", "password": "pw"},
        {"method": "upsert", "key": "k", "value": {"a": 1}},
        {"method": "get", "key": "k"},
        {"method": "remove", "key": "k"},
        {"method": "get", "key": "k"},
        {"method": "connect", "bucket": "other"},
        {"method": "close"},
    ]))
    assert sizes(attempts) == [0, 8, 8, 0, 0, 0, 0]
    assert [index for index, error in enumerate(errors(attempts)) if error] == [4, 5]
    assert _CouchbaseCluster.log == [("couchbase://127.0.0.1", ("me", "pw")), "closed",
                                     ("couchbase://127.0.0.1", ("Administrator", "")), "closed"]
