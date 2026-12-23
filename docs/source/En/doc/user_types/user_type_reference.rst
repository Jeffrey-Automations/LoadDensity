.. This page is written by scripts/docs_reference.py. Edit the texts in docs/reference instead.

User type reference
===================

Methods and fields of every user type except the HTTP ones, which :doc:`../http_users/http_users_doc` describes. :doc:`user_types_doc` explains what all of them have in common.

Web protocols and RPC
---------------------

.. _websocket_user-en:

websocket_user
~~~~~~~~~~~~~~

Exchanges WebSocket messages over one connection per user.

- Extra: ``websocket``
- Default ``host``: ``ws://localhost``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open the socket, unless it is already open to the same URL.
   * - ``send``
     - Send ``payload``. This is the default.
   * - ``recv``
     - Wait for one message.
   * - ``sendrecv``
     - Send ``payload``, then wait for one message.
   * - ``close``
     - Close the socket.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``request_url``
     - ``ws://`` or ``wss://`` address. Later steps keep the last one.
   * - ``url``
     - Other name of ``request_url``.
   * - ``payload``
     - Text to send. Anything that is not text is sent as JSON.
   * - ``expect``
     - Text that the received message must contain.

.. code-block:: json

    [{"method": "connect", "request_url": "wss://echo.example.com/socket"},
     {"method": "sendrecv", "payload": "{\"ping\": 1}", "expect": "ping"},
     {"method": "close"}]

On asyncio a user opens a new connection for the next step after the server closed the old one. On Locust it does not.

.. _graphql_ws_user-en:

graphql_ws_user
~~~~~~~~~~~~~~~

Runs GraphQL subscriptions over WebSocket (``graphql-transport-ws``).

- Extra: ``websocket``
- Default ``host``: ``ws://localhost/graphql``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open the socket and wait until the server accepts the connection.
   * - ``subscribe``
     - Subscribe and read ``max_messages`` messages, fewer if the server completes earlier.
   * - ``complete``
     - End the subscription ``id``.
   * - ``close``
     - Close the socket.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``url``
     - ``ws://`` or ``wss://`` address.
   * - ``protocol``
     - WebSocket subprotocol. Default ``graphql-transport-ws``.
   * - ``headers``
     - Headers of the handshake.
   * - ``init_payload``
     - Payload of ``connection_init``, for example a token.
   * - ``id``
     - Name of the subscription. Default ``1``.
   * - ``query``
     - The subscription. **Required** by ``subscribe``.
   * - ``variables``
     - Variables of the query.
   * - ``operation_name``
     - Which operation of the document to run.
   * - ``max_messages``
     - How many messages to read. Default 1.

.. code-block:: json

    [{"method": "connect", "url": "wss://api.example.com/graphql", "init_payload": {"token": "${env.TOKEN}"}},
     {"method": "subscribe", "id": "1", "query": "subscription { orderCreated { id } }", "max_messages": 3},
     {"method": "complete", "id": "1"},
     {"method": "close"}]

.. _sse_user-en:

sse_user
~~~~~~~~

Reads server-sent events.

- Extra: none
- Default ``host``: ``http://localhost``
- Default ``timeout``: 30 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``open``
     - Start reading a stream.
   * - ``connect``
     - Same as ``open``.
   * - ``wait``
     - Read events until the data of one contains ``expect``. Without ``expect`` the next event ends the step. This is the default.
   * - ``close``
     - Stop reading.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``headers``
     - Request headers.
   * - ``request_url``
     - Address of the stream. Default is ``host``.
   * - ``url``
     - Other name of ``request_url``.
   * - ``expect``
     - Text to wait for.

.. code-block:: json

    [{"method": "open", "request_url": "https://api.example.com/events"},
     {"method": "wait", "expect": "ready", "timeout": 5},
     {"method": "close"}]

.. _http3_user-en:

http3_user
~~~~~~~~~~

Sends HTTP/3 requests over QUIC.

- Extra: ``http3``
- Default ``host``: ``https://127.0.0.1``
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``get``
     - Send a request. This is the default.
   * - ``head``
     - Send a request.
   * - ``options``
     - Send a request.
   * - ``delete``
     - Send a request.
   * - ``post``
     - Send a request.
   * - ``put``
     - Send a request.
   * - ``patch``
     - Send a request.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``ca_file``
     - CA bundle to trust, for a server with a private certificate.
   * - ``headers``
     - Request headers.
   * - ``request_url``
     - URL to request. A path alone is added to ``host``. **Required** by ``get``, ``head``, ``options``, ``delete``, ``post``, ``put``, ``patch``.
   * - ``json``
     - Body, sent as JSON.
   * - ``body``
     - Body, sent as it is.
   * - ``expect_status``
     - Status the response must have.
   * - ``verify_mode``
     - ``0`` accepts any certificate.

.. code-block:: json

    [{"method": "get", "request_url": "https://example.com/"},
     {"method": "post", "request_url": "https://example.com/orders", "json": {"item": 1}, "expect_status": 201}]

On asyncio a user keeps its connection. On Locust every request has a handshake of its own.

.. _fuzz_http_user-en:

fuzz_http_user
~~~~~~~~~~~~~~

Sends mutated variants of an HTTP request, with other ``json`` and ``params``. Test only systems you may attack.

- Extra: none
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``get``
     - Send the variants. This is the default.
   * - ``head``
     - Send the variants.
   * - ``options``
     - Send the variants.
   * - ``delete``
     - Send the variants.
   * - ``post``
     - Send the variants.
   * - ``put``
     - Send the variants.
   * - ``patch``
     - Send the variants.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``headers``
     - Request headers.
   * - ``request_url``
     - URL to request. A path alone is added to ``host``. **Required** by ``get``, ``post``, ``put``, ``patch``, ``delete``, ``head``, ``options``.
   * - ``params``
     - Query parameters; they are mutated.
   * - ``json``
     - JSON body; it is mutated.
   * - ``fuzz_count``
     - Number of variants per task. Default 5.

.. code-block:: json

    [{"method": "post", "request_url": "https://staging.example.com/login",
      "json": {"email": "a@example.com", "password": "x"}, "fuzz_count": 10}]

Each variant is a request of its own in the results.

.. _soap_user-en:

soap_user
~~~~~~~~~

Posts SOAP envelopes.

- Extra: none
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``call``
     - Post ``envelope`` to ``endpoint``. This is the default.
   * - ``close``
     - Close the HTTP connections.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``headers``
     - Request headers.
   * - ``endpoint``
     - Address of the service. **Required** by ``call``.
   * - ``action``
     - Value of the ``SOAPAction`` header; also the name of the request.
   * - ``envelope``
     - The envelope as text.
   * - ``content_type``
     - Default ``text/xml; charset=utf-8``.
   * - ``expect_contains``
     - Text the response must contain.

.. code-block:: json

    [{"method": "call", "endpoint": "https://api.example.com/soap", "action": "urn:GetPrice",
      "envelope": "<soap:Envelope xmlns:soap=\"http://schemas.xmlsoap.org/soap/envelope/\"/>",
      "expect_contains": "PriceResult"}]

.. _grpc_user-en:

grpc_user
~~~~~~~~~

Calls gRPC methods through your own generated ``*_pb2`` modules.

- Extra: ``grpc``
- Default ``host``: ``localhost:50051``
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``method``
     - Method of the stub, for example ``SayHello``. **Required.**
   * - ``target``
     - ``host:port`` of the server.
   * - ``host``
     - Other name of ``target``.
   * - ``stub_path``
     - Dotted path of the stub class. **Required.**
   * - ``request_path``
     - Dotted path of the request message class. **Required.**
   * - ``payload``
     - Fields of the request message; a list of them for a client that streams.
   * - ``metadata``
     - Metadata as a mapping or a list of pairs.
   * - ``rpc``
     - Which side streams: ``unary`` (default), ``server_stream``, ``client_stream`` or ``bidi_stream``.

.. code-block:: json

    [{"name": "say hello", "target": "localhost:50051", "method": "SayHello",
      "stub_path": "greeter_pb2_grpc.GreeterStub", "request_path": "greeter_pb2.HelloRequest",
      "payload": {"name": "world"}, "metadata": {"x-token": "abc"}}]

The modules must be importable where the test runs. Each task is one call, so there is no ``connect`` step.

.. _thrift_user-en:

thrift_user
~~~~~~~~~~~

Calls functions of a Thrift service. The ``.thrift`` file is read directly, without generated code.

- Extra: ``thrift``
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Read the service description and connect.
   * - ``call``
     - Call ``function``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``thrift_file``
     - Path of the ``.thrift`` file. **Required** by ``connect``.
   * - ``service``
     - Name of the service in the file. **Required** by ``connect``.
   * - ``port``
     - Default 9090.
   * - ``function``
     - Function to call. **Required** by ``call``.
   * - ``args``
     - Positional arguments.
   * - ``kwargs``
     - Named arguments.

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 9090, "thrift_file": "calc.thrift", "service": "Calculator"},
     {"method": "call", "function": "add", "args": [1, 2]}]

Message brokers
---------------

.. _amqp_user-en:

amqp_user
~~~~~~~~~

Publishes to and reads from AMQP 0-9-1 queues, for example RabbitMQ.

- Extra: ``amqp``
- Default ``host``: ``amqp://127.0.0.1:5672/%2F``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``declare_queue``
     - Create ``queue`` if it does not exist.
   * - ``publish``
     - Publish ``body``.
   * - ``consume``
     - Take up to ``max_messages`` that are waiting in ``queue``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``url``
     - ``amqp://user:password@host:port/vhost``.
   * - ``queue``
     - Name of the queue.
   * - ``durable``
     - The queue survives a restart of the broker. RabbitMQ 4 refuses queues that are neither durable nor exclusive.
   * - ``exclusive``
     - Only this connection may use the queue.
   * - ``auto_delete``
     - The queue is deleted after its last consumer left.
   * - ``exchange``
     - Exchange to publish to. By default the message goes straight to the queue ``routing_key``.
   * - ``routing_key``
     - Routing key.
   * - ``body``
     - Message content.
   * - ``max_messages``
     - Default 1.
   * - ``auto_ack``
     - Take messages without acknowledging them. Default true.
   * - ``confirm``
     - In ``connect`` or ``connection``: a publish ends when the broker has taken the message. Only on asyncio; Locust ignores it.

.. code-block:: json

    [{"method": "connect", "url": "amqp://guest:guest@127.0.0.1:5672/%2F"},
     {"method": "declare_queue", "queue": "jobs", "durable": true},
     {"method": "publish", "routing_key": "jobs", "body": "hello"},
     {"method": "consume", "queue": "jobs"}]

.. _kafka_user-en:

kafka_user
~~~~~~~~~~

Produces to and consumes from Kafka topics.

- Extra: ``kafka``
- Default ``host``: ``localhost:9092``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``produce``
     - Send ``value`` and wait until the partition leader has it.
   * - ``consume``
     - Read until a message contains ``expect``; without it, read one message.
   * - ``flush``
     - Send what is waiting.
   * - ``close``
     - Disconnect.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``topic``
     - Topic to send to or read from. **Required** by ``produce``, ``consume``.
   * - ``bootstrap_servers``
     - Brokers as ``host:port``. Prefer ``host`` in ``user_detail_dict``, which works on both engines.
   * - ``value``
     - Message content.
   * - ``key``
     - Message key.
   * - ``expect``
     - Text to wait for.

.. code-block:: json

    [{"method": "produce", "topic": "events", "key": "session-1", "value": "hello"},
     {"method": "consume", "topic": "events", "timeout": 5}]

A consumer starts with the newest message, so the first ``consume`` of a topic only sees what is produced after it began.

.. _mqtt_user-en:

mqtt_user
~~~~~~~~~

Publishes and subscribes over MQTT 3.1.1.

- Extra: ``mqtt`` (Locust only)
- Default ``host``: ``127.0.0.1:1883``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``publish``
     - Publish ``payload``. With ``qos`` 1 or 2 the time includes the broker's acknowledgement on asyncio. This is the default.
   * - ``disconnect``
     - End the connection.
   * - ``close``
     - End the connection. The next step opens another.
   * - ``subscribe``
     - Subscribe to ``topic``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``username``
     - Name to sign in with.
   * - ``password``
     - Password to sign in with.
   * - ``topic``
     - Topic to send to or read from. **Required** by ``publish``, ``subscribe``.
   * - ``broker``
     - ``host:port`` of the broker.
   * - ``host``
     - Other name of ``broker``.
   * - ``payload``
     - Message content.
   * - ``qos``
     - Quality of service: 0 (default), 1 or 2.
   * - ``retain``
     - The broker keeps the message for later subscribers.
   * - ``client_id``
     - Default is a random name.
   * - ``keepalive``
     - Seconds between signs of life. Default 60.

.. code-block:: json

    [{"method": "connect", "broker": "127.0.0.1:1883"},
     {"method": "subscribe", "topic": "devices/#", "qos": 1},
     {"method": "publish", "topic": "devices/1/state", "payload": "on", "qos": 1},
     {"method": "disconnect"}]

.. _nats_user-en:

nats_user
~~~~~~~~~

Uses NATS subjects.

- Extra: ``nats``
- Default ``host``: ``nats://127.0.0.1:4222``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``publish``
     - Publish ``payload``. NATS does not acknowledge it.
   * - ``subscribe``
     - Subscribe, read ``max_messages`` and unsubscribe.
   * - ``request``
     - Send ``payload`` and wait for one answer.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``servers``
     - List of server addresses.
   * - ``url``
     - One server address.
   * - ``subject``
     - Subject to use. **Required** by ``publish``, ``subscribe``, ``request``.
   * - ``payload``
     - Message content.
   * - ``max_messages``
     - Default 1.

.. code-block:: json

    [{"method": "connect", "servers": ["nats://127.0.0.1:4222"]},
     {"method": "publish", "subject": "orders", "payload": "hello"},
     {"method": "request", "subject": "price", "payload": "sku-1", "timeout": 1}]

.. _pulsar_user-en:

pulsar_user
~~~~~~~~~~~

Produces to and consumes from Pulsar topics.

- Extra: ``pulsar``
- Default ``host``: ``pulsar://127.0.0.1:6650``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``produce``
     - Send ``payload`` and wait until the broker has it.
   * - ``consume``
     - Read and acknowledge ``max_messages``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``topic``
     - Topic to send to or read from. **Required** by ``produce``, ``consume``.
   * - ``url``
     - ``pulsar://host:port``.
   * - ``payload``
     - Message content.
   * - ``subscription``
     - Name of the subscription. Default ``default``.
   * - ``max_messages``
     - Default 1.
   * - ``timeout_ms``
     - How long each message may take, in milliseconds. Default 1000.

.. code-block:: json

    [{"method": "connect", "url": "pulsar://127.0.0.1:6650"},
     {"method": "produce", "topic": "events", "payload": "hello"},
     {"method": "consume", "topic": "events", "subscription": "load"}]

.. _zmq_user-en:

zmq_user
~~~~~~~~

Uses one ZeroMQ socket per user.

- Extra: ``zmq``
- Default ``host``: ``tcp://127.0.0.1:5555``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Create the socket and connect it, or bind it with ``bind``.
   * - ``send``
     - Send ``payload``.
   * - ``recv``
     - Wait for a message.
   * - ``subscribe``
     - Subscribe a ``SUB`` socket to ``topic``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``endpoint``
     - Address, for example ``tcp://127.0.0.1:5555``.
   * - ``socket_type``
     - ``REQ`` (default), ``PUSH``, ``SUB`` and so on.
   * - ``bind``
     - Bind instead of connecting.
   * - ``payload``
     - Message content.
   * - ``topic``
     - Prefix of the messages to receive; empty takes all.
   * - ``timeout_ms``
     - How long ``recv`` waits, in milliseconds. Default 1000.

.. code-block:: json

    [{"method": "connect", "socket_type": "REQ", "endpoint": "tcp://127.0.0.1:5555"},
     {"method": "send", "payload": "hello"},
     {"method": "recv", "timeout_ms": 1000}]

Databases and stores
--------------------

.. _sql_user-en:

sql_user
~~~~~~~~

Runs SQL statements through SQLAlchemy.

- Extra: ``sql``
- Default ``host``: ``sqlite:///:memory:``
- Default ``timeout``: 30 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``execute``
     - Run ``sql`` and read all rows. This is the default.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``connection_string``
     - Database URL. Prefer ``host`` in ``user_detail_dict``, which works on both engines.
   * - ``sql``
     - The statement, with ``:name`` for parameters. **Required** by ``execute``.
   * - ``params``
     - Values of the parameters.
   * - ``expect_rows``
     - Number of rows the statement must return or change.

.. code-block:: json

    [{"method": "execute", "sql": "SELECT id FROM users WHERE email = :email",
      "params": {"email": "a@example.com"}, "expect_rows": 1, "name": "find user"}]

A statement is not committed, so changes are rolled back. Install the database driver as well. On asyncio a URL without a driver uses ``aiosqlite``, ``asyncpg`` or ``aiomysql``.

.. _redis_user-en:

redis_user
~~~~~~~~~~

Sends Redis commands.

- Extra: ``redis``
- Default ``host``: ``redis://127.0.0.1:6379/0``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``get``
     - Read ``key``.
   * - ``set``
     - Store ``value``.
   * - ``incr``
     - Add one to ``key``.
   * - ``lpush``
     - Put ``value`` at the front of the list ``key``.
   * - ``rpop``
     - Take the last value of the list ``key``.
   * - ``delete``
     - Delete ``key``.
   * - ``exists``
     - Check for ``key``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``key``
     - Key of the entry. **Required.**
   * - ``url``
     - ``redis://host:port/database``. Give it in ``connection`` or as ``host``.
   * - ``value``
     - Value to store.
   * - ``expect``
     - Result the command must have, compared as text.

.. code-block:: json

    [{"method": "set", "key": "greeting", "value": "hello"},
     {"method": "get", "key": "greeting", "expect": "hello"}]

.. _memcached_user-en:

memcached_user
~~~~~~~~~~~~~~

Reads and writes memcached keys.

- Extra: ``memcached`` (Locust only)
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``set``
     - Store ``value``. On Locust the step does not wait until it is stored.
   * - ``get``
     - Read ``key``. A key that does not exist is no failure.
   * - ``delete``
     - Delete ``key``. On Locust the step does not wait for the answer.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``key``
     - Key of the entry. **Required** by ``set``, ``get``, ``delete``.
   * - ``port``
     - Default 11211.
   * - ``value``
     - Value to store.
   * - ``expire``
     - Seconds until the value is dropped. Default 0 keeps it. Only on asyncio; Locust ignores it.

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 11211},
     {"method": "set", "key": "greeting", "value": "hello"},
     {"method": "get", "key": "greeting"}]

.. _mongo_user-en:

mongo_user
~~~~~~~~~~

Reads and writes MongoDB documents.

- Extra: ``mongo``
- Default ``host``: ``mongodb://127.0.0.1:27017``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``find_one``
     - Read one document.
   * - ``find``
     - Read the documents that match.
   * - ``insert_one``
     - Store ``document``.
   * - ``update_one``
     - Change one document.
   * - ``delete_one``
     - Delete one document.
   * - ``count``
     - Count the documents that match.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``uri``
     - ``mongodb://host:port``. Give it in ``connection`` or as ``host``.
   * - ``timeout_ms``
     - In ``connection``: how long to look for a server, in milliseconds. Default 5000.
   * - ``database``
     - Default ``test``.
   * - ``collection``
     - Default ``default``.
   * - ``filter``
     - Which documents to use.
   * - ``document``
     - Document to store.
   * - ``update``
     - Update operators, for example ``{"$set": {"seen": true}}``.
   * - ``limit``
     - Most documents that ``find`` reads. Default 0 reads all.
   * - ``expect_min``
     - Fewest documents the step must find.

.. code-block:: json

    [{"method": "insert_one", "database": "shop", "collection": "orders", "document": {"item": 1}},
     {"method": "count", "database": "shop", "collection": "orders", "filter": {"item": 1}, "expect_min": 1}]

.. _cassandra_user-en:

cassandra_user
~~~~~~~~~~~~~~

Runs CQL on Cassandra or ScyllaDB.

- Extra: ``cassandra``
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 10 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``execute``
     - Run ``cql`` and read all rows. This is the default.
   * - ``shutdown``
     - Same as ``close``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``contact_points``
     - List of nodes to connect to first.
   * - ``port``
     - Default 9042.
   * - ``keyspace``
     - Keyspace to use.
   * - ``cql``
     - The statement, with ``%s`` for parameters. **Required** by ``execute``.
   * - ``parameters``
     - Values of the parameters.

.. code-block:: json

    [{"method": "connect", "contact_points": ["127.0.0.1"], "keyspace": "shop"},
     {"method": "execute", "cql": "SELECT * FROM orders WHERE id = %s", "parameters": [1]}]

.. _couchbase_user-en:

couchbase_user
~~~~~~~~~~~~~~

Reads and writes Couchbase documents.

- Extra: ``couchbase``
- Default ``host``: ``couchbase://127.0.0.1``
- Default ``timeout``: 10 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``upsert``
     - Store ``value`` under ``key``.
   * - ``get``
     - Read ``key``.
   * - ``remove``
     - Delete ``key``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``password``
     - Password to sign in with.
   * - ``key``
     - Key of the entry. **Required** by ``upsert``, ``get``, ``remove``.
   * - ``url``
     - ``couchbase://host``.
   * - ``user``
     - Default ``Administrator``.
   * - ``bucket``
     - Default ``default``.
   * - ``value``
     - Document to store.

.. code-block:: json

    [{"method": "connect", "url": "couchbase://127.0.0.1", "user": "load", "password": "${env.CB_PASSWORD}"},
     {"method": "upsert", "key": "order-1", "value": {"item": 1}},
     {"method": "get", "key": "order-1"}]

.. _elasticsearch_user-en:

elasticsearch_user
~~~~~~~~~~~~~~~~~~

Indexes and searches documents in Elasticsearch or OpenSearch.

- Extra: ``elasticsearch`` (Locust only)
- Default ``host``: ``http://127.0.0.1:9200``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Use the ``hosts`` of this step from now on.
   * - ``index``
     - Store ``document``.
   * - ``search``
     - Search with ``body``; without it, match everything.
   * - ``get``
     - Read the document ``id``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``hosts``
     - List of node addresses; requests take turns on them.
   * - ``index``
     - Name of the index. **Required** by ``index``, ``search``, ``get``.
   * - ``document``
     - Document to store.
   * - ``body``
     - Search request.
   * - ``id``
     - Id of the document. **Required** by ``get``.

.. code-block:: json

    [{"method": "connect", "hosts": ["http://127.0.0.1:9200"]},
     {"method": "index", "index": "logs", "document": {"message": "hello"}},
     {"method": "search", "index": "logs", "body": {"query": {"match": {"message": "hello"}}}}]

.. _neo4j_user-en:

neo4j_user
~~~~~~~~~~

Runs Cypher queries.

- Extra: ``neo4j``
- Default ``host``: ``bolt://127.0.0.1:7687``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``run``
     - Run ``cypher`` and read all records. This is the default.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``uri``
     - ``bolt://host:port`` or ``neo4j://host:port``.
   * - ``user``
     - Default ``neo4j``.
   * - ``password``
     - Default ``neo4j``.
   * - ``cypher``
     - The query, with ``$name`` for parameters. **Required** by ``run``.
   * - ``parameters``
     - Values of the parameters.
   * - ``database``
     - Database to use. Default is the server's.

.. code-block:: json

    [{"method": "connect", "uri": "bolt://127.0.0.1:7687", "user": "neo4j", "password": "${env.NEO4J_PASSWORD}"},
     {"method": "run", "cypher": "MATCH (n:User {id: $id}) RETURN n", "parameters": {"id": 1}}]

.. _etcd_user-en:

etcd_user
~~~~~~~~~

Reads and writes etcd v3 keys.

- Extra: ``etcd`` (Locust only)
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Use the ``host`` and ``port`` of this step from now on.
   * - ``put``
     - Store ``value`` under ``key``.
   * - ``get``
     - Read ``key``. A key that does not exist is no failure.
   * - ``delete``
     - Delete ``key``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``key``
     - Key of the entry. **Required** by ``put``, ``get``, ``delete``.
   * - ``port``
     - Default 2379.
   * - ``value``
     - Value to store.

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 2379},
     {"method": "put", "key": "config/a", "value": "1"},
     {"method": "get", "key": "config/a"}]

The asyncio engine uses the JSON gateway of etcd 3.4 and later, and needs no extra.

Infrastructure services
-----------------------

.. _consul_user-en:

consul_user
~~~~~~~~~~~

Reads and writes Consul's key-value store.

- Extra: none
- Default ``host``: ``http://127.0.0.1:8500``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``put``
     - Store ``value`` under ``key``.
   * - ``get``
     - Read ``key``.
   * - ``delete``
     - Delete ``key``.
   * - ``services``
     - List the services of the agent.
   * - ``close``
     - Close the HTTP connections.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``key``
     - Key of the entry. **Required** by ``put``, ``get``, ``delete``.
   * - ``addr``
     - Address of the agent.
   * - ``value``
     - Value to store.

.. code-block:: json

    [{"method": "put", "key": "config/a", "value": "1"},
     {"method": "get", "key": "config/a"},
     {"method": "services"}]

.. _vault_user-en:

vault_user
~~~~~~~~~~

Uses HashiCorp Vault's HTTP API.

- Extra: none
- Default ``host``: ``https://127.0.0.1:8200``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``read``
     - Read a secret.
   * - ``write``
     - Write ``data``.
   * - ``delete``
     - Delete a secret.
   * - ``list``
     - List the secrets below ``path``.
   * - ``close``
     - Close the HTTP connections.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``addr``
     - Address of the server.
   * - ``path``
     - Path after ``/v1/``. **Required** by ``read``, ``write``, ``delete``, ``list``.
   * - ``token``
     - Vault token. Take it from the environment, not from the file.
   * - ``data``
     - Content to write. The KV engine of version 2 wants it inside another ``data``.

.. code-block:: json

    [{"method": "write", "path": "secret/data/app", "token": "${env.VAULT_TOKEN}", "data": {"data": {"k": "v"}}},
     {"method": "read", "path": "secret/data/app", "token": "${env.VAULT_TOKEN}"}]

.. _ldap_user-en:

ldap_user
~~~~~~~~~

Signs in to and searches an LDAP directory.

- Extra: ``ldap``
- Default ``host``: ``ldap://127.0.0.1:389``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Connect and, unless ``auto_bind`` is false, sign in.
   * - ``bind``
     - Sign in on the open connection.
   * - ``search``
     - Search below ``base_dn``.
   * - ``unbind``
     - Same as ``close``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``password``
     - Password to sign in with.
   * - ``host``
     - ``ldap://host:port`` or ``ldaps://host:port``.
   * - ``user``
     - Distinguished name to sign in with.
   * - ``auto_bind``
     - Sign in while connecting. Default true.
   * - ``base_dn``
     - Where the search starts. **Required** by ``search``.
   * - ``filter``
     - Default ``(objectClass=*)``.
   * - ``attributes``
     - Attributes to read.

.. code-block:: json

    [{"method": "connect", "host": "ldap://127.0.0.1:389", "user": "cn=load,dc=example", "password": "${env.LDAP_PASSWORD}"},
     {"method": "search", "base_dn": "dc=example", "filter": "(uid=alice)", "attributes": ["mail"]}]

Push notifications
------------------

.. _apns_user-en:

apns_user
~~~~~~~~~

Sends notifications to Apple devices over HTTP/2.

- Extra: ``http2``
- Default ``host``: ``https://api.sandbox.push.apple.com``
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``send``
     - Send ``payload`` to one device. This is the default.
   * - ``close``
     - Close the HTTP connections.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``endpoint``
     - Address of the push service.
   * - ``device_token``
     - Token of the device. **Required** by ``send``.
   * - ``topic``
     - Bundle id of the app.
   * - ``payload``
     - The notification.
   * - ``jwt``
     - Provider token.

.. code-block:: json

    [{"method": "send", "device_token": "${csv.devices.token}", "topic": "com.example.app",
      "jwt": "${env.APNS_JWT}", "payload": {"aps": {"alert": "hello"}}}]

.. _fcm_user-en:

fcm_user
~~~~~~~~

Sends messages through Firebase Cloud Messaging (HTTP v1).

- Extra: none
- Default ``host``: ``https://fcm.googleapis.com``
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``send``
     - Send ``message``. This is the default.
   * - ``close``
     - Close the HTTP connections.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``endpoint``
     - Address of the service. Only on asyncio; Locust ignores it.
   * - ``project_id``
     - Firebase project. **Required** by ``send``.
   * - ``token``
     - OAuth 2.0 access token. **Required** by ``send``.
   * - ``message``
     - The message, with the device in ``token``.

.. code-block:: json

    [{"method": "send", "project_id": "my-project", "token": "${env.FCM_TOKEN}",
      "message": {"token": "${csv.devices.token}", "notification": {"title": "hello"}}}]

.. _webpush_user-en:

webpush_user
~~~~~~~~~~~~

Sends encrypted messages to browsers.

- Extra: ``webpush``
- Default ``timeout``: 10 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open the HTTP client.
   * - ``send``
     - Encrypt ``data`` for the subscription and send it. This is the default.
   * - ``close``
     - Close the HTTP connections.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``subscription``
     - Subscription that the browser gave, with ``endpoint`` and ``keys``. **Required** by ``send``.
   * - ``data``
     - Message content.
   * - ``vapid_private_key``
     - Private key of the sender.
   * - ``vapid_claims``
     - Claims of the sender, for example ``sub``.
   * - ``ttl``
     - Seconds the push service may keep the message. Default 60.

.. code-block:: json

    [{"method": "send", "data": "hello", "vapid_private_key": "${env.VAPID_KEY}",
      "vapid_claims": {"sub": "mailto:ops@example.com"},
      "subscription": {"endpoint": "https://push.example.com/abc", "keys": {"p256dh": "...", "auth": "..."}}}]

Files and mail
--------------

.. _ftp_user-en:

ftp_user
~~~~~~~~

Transfers files over plain FTP.

- Extra: ``ftp`` (asyncio only)
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``login``
     - Sign in with ``username`` and ``password``. It is repeated when the connection has to be opened again.
   * - ``list``
     - List a folder.
   * - ``upload``
     - Store the file ``local`` as ``remote``.
   * - ``download``
     - Read the file ``remote``.
   * - ``close``
     - End the connection. The next step opens another.
   * - ``quit``
     - Same as ``close``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``username``
     - Name to sign in with.
   * - ``password``
     - Password to sign in with.
   * - ``port``
     - Default 21.
   * - ``path``
     - Folder to list. Default is the current one.
   * - ``local``
     - Path of the local file. A download without it is read and dropped. **Required** by ``upload``.
   * - ``remote``
     - Path on the server. Default for an upload is the local file name. **Required** by ``download``.

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 21},
     {"method": "login", "username": "load", "password": "${env.FTP_PASSWORD}"},
     {"method": "upload", "local": "./sample.bin", "remote": "sample.bin"},
     {"method": "quit"}]

.. _sftp_user-en:

sftp_user
~~~~~~~~~

Transfers files over SSH.

- Extra: ``sftp``
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 10 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Connect and sign in.
   * - ``list``
     - List the names in a folder.
   * - ``upload``
     - Store the file ``local`` as ``remote``.
   * - ``download``
     - Read the file ``remote``.
   * - ``close``
     - End the connection. The next step opens another.
   * - ``disconnect``
     - Same as ``close``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``username``
     - Name to sign in with.
   * - ``password``
     - Password to sign in with.
   * - ``port``
     - Default 22.
   * - ``pkey``
     - Private key: a file on asyncio, a paramiko key object on Locust.
   * - ``known_hosts``
     - File with the server's key. Without it the key is not checked. Only on asyncio; Locust ignores it.
   * - ``path``
     - Folder to list. Default is the current one.
   * - ``local``
     - Path of the local file. **Required** by ``upload``.
   * - ``remote``
     - Path on the server. **Required** by ``download``.

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "username": "load", "password": "${env.SFTP_PASSWORD}"},
     {"method": "upload", "local": "./sample.bin", "remote": "/tmp/sample.bin"},
     {"method": "list", "path": "/tmp"},
     {"method": "disconnect"}]

.. _smtp_user-en:

smtp_user
~~~~~~~~~

Sends mail.

- Extra: ``smtp`` (asyncio only)
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 10 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``login``
     - Sign in with ``username`` and ``password``. It is repeated when the connection has to be opened again.
   * - ``send``
     - Send one message.
   * - ``close``
     - End the connection. The next step opens another.
   * - ``quit``
     - Same as ``close``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``username``
     - Name to sign in with.
   * - ``password``
     - Password to sign in with.
   * - ``ca_file``
     - CA bundle to trust, for a server with a private certificate. Only on asyncio; Locust ignores it.
   * - ``port``
     - Default 25.
   * - ``ssl``
     - Start with TLS, usually on port 465.
   * - ``tls``
     - Switch to TLS after connecting (STARTTLS), usually on port 587.
   * - ``from``
     - Sender.
   * - ``to``
     - Receiver, or a list of them. **Required** by ``send``.
   * - ``subject``
     - Subject line.
   * - ``body``
     - Text of the message.

.. code-block:: json

    [{"method": "connect", "host": "smtp.example.com", "port": 587, "tls": true},
     {"method": "login", "username": "load", "password": "${env.SMTP_PASSWORD}"},
     {"method": "send", "from": "load@example.com", "to": ["inbox@example.com"], "subject": "hello", "body": "text"},
     {"method": "quit"}]

.. _imap_user-en:

imap_user
~~~~~~~~~

Reads mailboxes.

- Extra: ``imap`` (asyncio only)
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 10 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``login``
     - Sign in with ``username`` and ``password``. It is repeated when the connection has to be opened again.
   * - ``select``
     - Open ``mailbox``.
   * - ``search``
     - Find messages.
   * - ``fetch``
     - Read a message.
   * - ``logout``
     - Same as ``close``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``username``
     - Name to sign in with.
   * - ``password``
     - Password to sign in with.
   * - ``ca_file``
     - CA bundle to trust, for a server with a private certificate. Only on asyncio; Locust ignores it.
   * - ``port``
     - Default 143. With ``ssl`` servers usually use 993.
   * - ``ssl``
     - Start with TLS.
   * - ``mailbox``
     - Default ``INBOX``.
   * - ``criteria``
     - Search criteria. Default ``ALL``.
   * - ``msg_id``
     - Number of the message. Default 1.
   * - ``spec``
     - Parts to read. Default ``(RFC822)``, the whole message.

.. code-block:: json

    [{"method": "connect", "host": "imap.example.com", "port": 993, "ssl": true},
     {"method": "login", "username": "load", "password": "${env.IMAP_PASSWORD}"},
     {"method": "select", "mailbox": "INBOX"},
     {"method": "search", "criteria": "UNSEEN"},
     {"method": "logout"}]

Devices and raw sockets
-----------------------

.. _modbus_user-en:

modbus_user
~~~~~~~~~~~

Reads and writes Modbus TCP registers.

- Extra: ``modbus``
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``read_holding``
     - Read ``count`` holding registers from ``address``.
   * - ``write_register``
     - Write ``value`` to the register ``address``.
   * - ``close``
     - End the connection. The next step opens another.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``port``
     - Default 502.
   * - ``unit``
     - Unit id of the device. Default 1.
   * - ``address``
     - First register. Default 0.
   * - ``count``
     - Default 1.
   * - ``value``
     - Number from 0 to 65535. Default 0.

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 502},
     {"method": "read_holding", "address": 0, "count": 10, "unit": 1},
     {"method": "write_register", "address": 5, "value": 1234, "unit": 1}]

.. _opcua_user-en:

opcua_user
~~~~~~~~~~

Reads and writes OPC UA nodes.

- Extra: ``opcua``
- Default ``host``: ``opc.tcp://127.0.0.1:4840/freeopcua/server/``
- Default ``timeout``: 10 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open a connection in place of the current one.
   * - ``read``
     - Read the value of a node.
   * - ``write``
     - Write ``value`` to a node.
   * - ``browse``
     - Read the children of a node.
   * - ``close``
     - End the connection. The next step opens another.
   * - ``disconnect``
     - Same as ``close``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``url``
     - ``opc.tcp://host:port/path``.
   * - ``node_id``
     - Node id, for example ``ns=2;i=2``. ``browse`` starts at ``i=85`` by default. **Required** by ``read``, ``write``.
   * - ``value``
     - Value to write. **Required** by ``write``.

.. code-block:: json

    [{"method": "connect", "url": "opc.tcp://127.0.0.1:4840/server/"},
     {"method": "read", "node_id": "ns=2;i=2"},
     {"method": "write", "node_id": "ns=2;i=2", "value": 42}]

.. _coap_user-en:

coap_user
~~~~~~~~~

Sends CoAP requests. An answer such as 4.04 is a failure.

- Extra: ``coap``
- Default ``host``: ``coap://127.0.0.1``
- Default ``timeout``: 5 seconds; steps on Locust have no ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``connect``
     - Open the UDP endpoint. No request is sent.
   * - ``get``
     - Send a request. This is the default.
   * - ``post``
     - Send a request with ``payload``.
   * - ``put``
     - Send a request with ``payload``.
   * - ``delete``
     - Send a request.
   * - ``close``
     - Close the UDP endpoint.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``uri``
     - Full ``coap://`` address. **Required** by ``get``, ``post``, ``put``, ``delete``.
   * - ``payload``
     - Body of the request.

.. code-block:: json

    [{"method": "get", "uri": "coap://127.0.0.1/sensors/1"},
     {"method": "put", "uri": "coap://127.0.0.1/sensors/1", "payload": "21"}]

.. _snmp_user-en:

snmp_user
~~~~~~~~~

Reads SNMP v1 objects.

- Extra: ``snmp``
- Default ``host``: ``127.0.0.1``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``get``
     - Read one object.
   * - ``walk``
     - Read all objects below ``oid``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``host``
     - Host name or address of the server.
   * - ``port``
     - Default 161.
   * - ``community``
     - Default ``public``.
   * - ``oid``
     - Object id as numbers. **Required.**

.. code-block:: json

    [{"method": "get", "host": "127.0.0.1", "community": "public", "oid": "1.3.6.1.2.1.1.1.0"},
     {"method": "walk", "host": "127.0.0.1", "oid": "1.3.6.1.2.1.1"}]

pysnmp reads its files with the system's text encoding. Where that fails, for example on a Chinese Windows, set ``PYTHONUTF8=1``.

.. _socket_user-en:

socket_user
~~~~~~~~~~~

Sends bytes over TCP or UDP. Every step opens a connection of its own.

- Extra: none
- Default ``host``: ``127.0.0.1:9000``
- Default ``timeout``: 5 seconds

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Method
     - Meaning
   * - ``tcp``
     - Send ``payload`` and read up to ``expect_bytes``. This is the default.
   * - ``udp``
     - Send one datagram and, with ``expect_bytes``, wait for one back.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``protocol``
     - ``tcp`` (default) or ``udp``. It takes the place of ``method``.
   * - ``target``
     - ``host:port`` of the server.
   * - ``host``
     - Other name of ``target``.
   * - ``payload``
     - Text to send, or bytes written as ``hex:DEADBEEF``.
   * - ``expect_bytes``
     - Most bytes to read. Default 0 reads nothing.
   * - ``expect_substring``
     - Text the answer must contain.

.. code-block:: json

    [{"protocol": "tcp", "target": "127.0.0.1:9000", "payload": "PING\n", "expect_bytes": 64, "expect_substring": "PONG"},
     {"protocol": "udp", "target": "127.0.0.1:9000", "payload": "hex:DEADBEEF", "expect_bytes": 4}]
