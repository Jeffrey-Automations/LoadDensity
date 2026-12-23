"""Brokers and message sockets: NATS, AMQP, Kafka, Pulsar and ZeroMQ."""

import asyncio
import sys
import warnings
from collections.abc import Mapping
from typing import Any

from je_load_density.engine.protocols.base import ClientSession
from je_load_density.wrapper.user_template._common import payload_bytes


class NatsSession(ClientSession):
    """NATS subjects."""

    request_type = "NATS"
    default_host = "nats://127.0.0.1:4222"
    fields = frozenset({"servers", "url", "subject", "payload", "max_messages"})
    required = dict.fromkeys(("publish", "subscribe", "request"), ("subject",))
    library = "nats.aio.client"
    extra = "nats"

    def build(self, _step: Mapping[str, Any]) -> Any:
        """Create the client."""
        return self.load_library().Client()

    async def start(self, client: Any, step: Mapping[str, Any]) -> None:
        """Connect once: a load test should see a lost server, not a client that retries."""
        await client.connect(step.get("servers") or [step.get("url") or self.host], allow_reconnect=False,
                             max_reconnect_attempts=0, error_cb=self._report)

    @staticmethod
    async def _report(_error: Exception) -> None:
        """Keep the library from logging what the failed request reports."""

    def usable(self, client: Any) -> bool:
        """Tell whether the connection is still open."""
        return client.is_connected

    async def do_publish(self, step: Mapping[str, Any]) -> int:
        """Publish ``payload``; NATS does not acknowledge it."""
        payload = payload_bytes(step.get("payload", ""))
        await (await self.client(step)).publish(step["subject"], payload)
        return len(payload)

    async def do_subscribe(self, step: Mapping[str, Any]) -> int:
        """Subscribe, read ``max_messages`` and unsubscribe."""
        subscription = await (await self.client(step)).subscribe(step["subject"])
        try:
            return sum([len((await subscription.next_msg(timeout=None)).data)
                        for _ in range(int(step.get("max_messages", 1)))])
        finally:
            await subscription.unsubscribe()

    async def do_request(self, step: Mapping[str, Any]) -> int:
        """Send ``payload`` and wait for one answer."""
        client = await self.client(step)
        timeout = float(step.get("timeout", self.default_timeout))
        answer = await client.request(step["subject"], payload_bytes(step.get("payload", "")), timeout=timeout)
        return len(answer.data)


class AmqpSession(ClientSession):
    """AMQP 0-9-1 queues. With ``confirm``, a publish ends when the broker has taken the message."""

    request_type = "AMQP"
    default_host = "amqp://127.0.0.1:5672/%2F"
    fields = frozenset({"url", "confirm", "queue", "durable", "exclusive", "auto_delete", "exchange", "routing_key",
                        "body", "max_messages", "auto_ack"})
    library = "aio_pika"
    extra = "amqp"

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Connect and open a channel."""
        connection = await self.load_library().connect(step.get("url") or self.host)
        try:
            return connection, await connection.channel(publisher_confirms=bool(step.get("confirm", False)))
        except BaseException:
            await connection.close()
            raise

    def usable(self, client: Any) -> bool:
        """Tell whether connection and channel are open; the broker closes a channel after a refused command."""
        return not client[0].is_closed and not client[1].is_closed

    async def shut(self, client: Any) -> None:
        """Close the connection with its channel."""
        await client[0].close()

    async def _channel(self, step: Mapping[str, Any]) -> Any:
        return (await self.client(step))[1]

    async def do_declare_queue(self, step: Mapping[str, Any]) -> int:
        """Create ``queue`` if it does not exist."""
        await (await self._channel(step)).declare_queue(
            step.get("queue") or None,
            **{name: bool(step.get(name, False)) for name in ("durable", "exclusive", "auto_delete")})
        return 0

    async def do_publish(self, step: Mapping[str, Any]) -> int:
        """Publish ``body`` to ``exchange``, by default straight to the queue ``routing_key``."""
        body = payload_bytes(step.get("body", ""))
        channel = await self._channel(step)
        exchange = channel.default_exchange
        if step.get("exchange"):
            exchange = await channel.get_exchange(step["exchange"], ensure=False)
        await exchange.publish(self.load_library().Message(body), step.get("routing_key", ""), mandatory=False)
        return len(body)

    async def do_consume(self, step: Mapping[str, Any]) -> int:
        """Take up to ``max_messages`` that are waiting in ``queue``."""
        queue = await (await self._channel(step)).get_queue(step.get("queue", ""), ensure=False)
        total = 0
        for _ in range(int(step.get("max_messages", 1))):
            message = await queue.get(no_ack=bool(step.get("auto_ack", True)), fail=False, timeout=None)
            if message is None:
                break
            total += len(message.body)
        return total


class KafkaSession(ClientSession):
    """Kafka topics: one producer, and one consumer per topic that starts with the newest message."""

    request_type = "KAFKA"
    default_host = "localhost:9092"
    fields = frozenset({"bootstrap_servers", "topic", "value", "key", "expect"})
    required = {"produce": ("topic",), "consume": ("topic",)}
    library = "aiokafka"
    extra = "kafka"

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._consumers: dict[str, Any] = {}

    def _servers(self, step: Mapping[str, Any]) -> Any:
        return step.get("bootstrap_servers") or self.host

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the producer."""
        return self.load_library().AIOKafkaProducer(bootstrap_servers=self._servers(step))

    async def start(self, client: Any, _step: Mapping[str, Any]) -> None:
        """Connect and read which brokers there are."""
        await client.start()

    async def shut(self, client: Any) -> None:
        """Send what is waiting and disconnect."""
        await client.stop()

    async def _consumer(self, step: Mapping[str, Any]) -> Any:
        topic = step["topic"]
        if topic not in self._consumers:
            consumer = self.load_library().AIOKafkaConsumer(
                topic, bootstrap_servers=self._servers(step), auto_offset_reset="latest", enable_auto_commit=False)
            try:
                await consumer.start()
            except BaseException:
                await self._end(consumer)
                raise
            self._consumers[topic] = consumer
        return self._consumers[topic]

    async def do_produce(self, step: Mapping[str, Any]) -> int:
        """Send ``value`` and wait until the leader has it."""
        value, key = payload_bytes(step.get("value", b"")), step.get("key")
        await (await self.client(step)).send_and_wait(
            step["topic"], value, key=None if key is None else payload_bytes(key))
        return len(value)

    async def do_consume(self, step: Mapping[str, Any]) -> int:
        """Read until a message contains ``expect``."""
        consumer, expected = await self._consumer(step), step.get("expect")
        while True:
            value = (await consumer.getone()).value or b""
            if expected is None or str(expected) in value.decode("utf-8", errors="replace"):
                return len(value)

    async def do_flush(self, _step: Mapping[str, Any]) -> int:
        """Send what is waiting."""
        if self._client is not None:
            await self._client.flush()
        return 0

    async def close(self) -> None:
        """Disconnect the consumers and the producer."""
        consumers, self._consumers = self._consumers, {}
        for consumer in consumers.values():
            await self._end(consumer)
        await super().close()

    async def do_close(self, _step: Mapping[str, Any]) -> int:
        """Disconnect; the next step connects again."""
        await self.close()
        return 0


class PulsarSession(ClientSession):
    """Pulsar topics, with one producer per topic and one consumer per topic and subscription."""

    request_type = "PULSAR"
    default_host = "pulsar://127.0.0.1:6650"
    fields = frozenset({"url", "topic", "payload", "subscription", "max_messages", "timeout_ms"})
    required = {"produce": ("topic",), "consume": ("topic",)}
    library = "pulsar.asyncio"
    extra = "pulsar"
    symbol = "Consumer"

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._producers: dict[str, Any] = {}
        self._consumers: dict[tuple[str, str], Any] = {}
        self._waiting: dict[tuple[str, str], asyncio.Future] = {}

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the client; it connects with the first topic."""
        return self.load_library().Client(step.get("url") or self.host)

    async def shut(self, client: Any) -> None:
        """Close the client with its producers and consumers."""
        self._producers, self._consumers = {}, {}
        for waiting in self._waiting.values():
            waiting.cancel()
        self._waiting = {}
        await client.close()

    async def do_produce(self, step: Mapping[str, Any]) -> int:
        """Send ``payload`` and wait until the broker has it."""
        payload, topic, client = payload_bytes(step.get("payload", "")), step["topic"], await self.client(step)
        if topic not in self._producers:
            self._producers[topic] = await client.create_producer(topic)
        await self._producers[topic].send(payload)
        return len(payload)

    async def do_consume(self, step: Mapping[str, Any]) -> int:
        """Read and acknowledge ``max_messages``; each may take ``timeout_ms``."""
        key, client = (step["topic"], step.get("subscription", "default")), await self.client(step)
        if key not in self._consumers:
            self._consumers[key] = await client.subscribe(*key)
        consumer, limit, total = self._consumers[key], int(step.get("timeout_ms", 1000)), 0
        for _ in range(int(step.get("max_messages", 1))):
            message = await self._receive(key, limit)
            total += len(message.data())
            await consumer.acknowledge(message)
        return total

    async def _receive(self, key: tuple[str, str], limit: int) -> Any:
        """Wait ``limit`` ms for a message. The library cannot take back a request for one, so the next step awaits
        the same request; a second one would find that the first has swallowed the message.
        """
        if key not in self._waiting:
            self._waiting[key] = asyncio.ensure_future(self._consumers[key].receive())
        try:
            async with asyncio.timeout(limit / 1000):
                message = await asyncio.shield(self._waiting[key])
        except TimeoutError as error:
            raise TimeoutError(f"no message within {limit} ms") from error
        except Exception:
            del self._waiting[key]
            raise
        del self._waiting[key]
        return message


class ZmqSession(ClientSession):
    """One ZeroMQ socket per user. On Windows, tornado gives asyncio what pyzmq needs from an event loop."""

    request_type = "ZMQ"
    default_host = "tcp://127.0.0.1:5555"
    fields = frozenset({"endpoint", "socket_type", "bind", "payload", "timeout_ms", "topic"})
    library = "zmq.asyncio"
    extra = "zmq"
    needs_threads = sys.platform == "win32"

    @classmethod
    def check_installed(cls) -> None:
        """Look for tornado too, where it is needed."""
        super().check_installed()
        if cls.needs_threads:
            cls.load_library("tornado")

    async def open(self, step: Mapping[str, Any]) -> Any:
        """Create the socket, and connect or bind it."""
        library = self.load_library("zmq")
        kind = str(step.get("socket_type", "REQ"))
        if kind not in library.SocketType.__members__:
            raise ValueError(f"unknown ZeroMQ socket type {kind!r}")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # on Windows: that it uses tornado
            socket = self.load_library().Context.instance().socket(library.SocketType[kind])
        if kind == "REQ":
            # Without these, a request whose answer never came would block the socket for good.
            socket.setsockopt(library.REQ_RELAXED, 1)
            socket.setsockopt(library.REQ_CORRELATE, 1)
        try:
            (socket.bind if step.get("bind") else socket.connect)(step.get("endpoint") or self.host)
        except BaseException:
            socket.close(linger=0)
            raise
        return socket

    async def shut(self, client: Any) -> None:
        """Close the socket without waiting for messages nobody takes."""
        client.close(linger=0)

    async def do_send(self, step: Mapping[str, Any]) -> int:
        """Send ``payload``."""
        payload = payload_bytes(step.get("payload", ""))
        await (await self.client(step)).send(payload)
        return len(payload)

    async def do_recv(self, step: Mapping[str, Any]) -> int:
        """Wait ``timeout_ms`` for a message."""
        socket, limit = await self.client(step), int(step.get("timeout_ms", 1000))
        try:
            async with asyncio.timeout(limit / 1000):
                return len(await self._message(socket))
        except TimeoutError as error:
            raise TimeoutError(f"no message within {limit} ms") from error

    async def _message(self, socket: Any) -> bytes:
        while True:
            try:
                return await socket.recv()
            except self.load_library("zmq").Again:
                continue  # what arrived was the late answer to an earlier request, which ZeroMQ has dropped

    async def do_subscribe(self, step: Mapping[str, Any]) -> int:
        """Subscribe a ``SUB`` socket to ``topic``; an empty one takes all messages."""
        socket = await self.client(step)
        socket.setsockopt(self.load_library("zmq").SUBSCRIBE, payload_bytes(step.get("topic", "")))
        return 0
