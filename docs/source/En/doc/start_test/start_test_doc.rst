start_test & prepare_env
========================

Overview
--------

``start_test`` is the high-level entrypoint that picks a user template,
seeds the parameter resolver, and asks ``prepare_env`` to build a Locust
environment in the requested mode (local / master / worker).

Signature
---------

.. code-block:: python

    from je_load_density import start_test

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        user_count=50,
        spawn_rate=10,
        test_time=60,
        web_ui_dict=None,                  # {"host": "...", "port": ...}
        runner_mode="local",               # "local" | "master" | "worker"
        master_bind_host="*",
        master_bind_port=5557,
        master_host="127.0.0.1",
        master_port=5557,
        expected_workers=0,
        tasks=...,
        variables={"host": "https://api.example.com"},
        csv_sources=[{"name": "users", "file_path": "users.csv"}],
    )

Supported user types
--------------------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ``user``
     - Template
   * - ``http_user``
     - ``locust.HttpUser`` wrapper backed by ``requests``.
   * - ``fast_http_user``
     - ``locust.FastHttpUser`` wrapper backed by ``geventhttpclient``.
   * - ``websocket_user``
     - WebSocket frame loop (lazy ``websocket-client`` import).
   * - ``grpc_user``
     - Unary gRPC calls against operator-supplied stubs.
   * - ``mqtt_user``
     - MQTT publish / subscribe loop.
   * - ``socket_user``
     - Raw TCP / UDP send-recv.

``host`` in ``user_detail_dict`` (or as an argument) is what relative URLs of
``http_user`` and ``fast_http_user`` are added to; the default is
``http://localhost``.

Mixed workload
--------------

``users`` runs several kinds of users in one test, also several of the same
type:

.. code-block:: json

    ["LD_start_test", {"user_count": 100, "test_time": 300, "user_detail_dict": {"users": [
      {"user": "http_user", "weight": 7, "host": "https://shop.example",
       "tasks": [{"method": "get", "request_url": "/search"}]},
      {"user": "http_user", "weight": 2, "host": "https://shop.example",
       "tasks": [{"method": "post", "request_url": "/checkout", "json": {"cart": 1}}]},
      {"user": "websocket_user", "weight": 1, "tasks": ["..."]}]}}]

``weight`` is a positive integer, 1 unless given: with 100 users the example
runs 70, 20 and 10. An entry takes the settings that ``start_test`` takes for
one user type, such as ``tasks``, ``host`` or ``connection``. Settings given
to ``start_test`` itself apply to every entry that does not set its own.
``variables``, ``csv_sources`` and ``db_sources`` are shared by all users, so
an entry cannot set them.

Both engines run mixes. ``arrival_rate`` takes a single kind of user. In distributed runs give the master and the
workers the same ``users`` list, because Locust matches the entries by name.

prepare_env
-----------

``prepare_env`` is the lower-level layer behind ``start_test``. It is
useful when you want to build a Locust environment manually, for
example to integrate with another runner.

.. code-block:: python

    from je_load_density import prepare_env
    from je_load_density.wrapper.user_template.fast_http_user_template import (
        FastHttpUserWrapper, set_wrapper_fasthttp_user,
    )

    set_wrapper_fasthttp_user(
        {"user": "fast_http_user"},
        tasks=[{"method": "get", "request_url": "https://example.com/"}],
    )
    prepare_env(
        user_class=FastHttpUserWrapper,
        user_count=50,
        spawn_rate=10,
        test_time=60,
        runner_mode="local",
    )

Distributed mode
----------------

Master::

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        runner_mode="master",
        master_bind_host="0.0.0.0",
        master_bind_port=5557,
        expected_workers=4,
        user_count=200,
        spawn_rate=20,
        test_time=300,
        tasks=[...],
    )

Worker (run on each node, on the same network as master)::

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        runner_mode="worker",
        master_host="10.0.0.10",
        master_port=5557,
        tasks=[...],
    )

The master waits for ``expected_workers`` workers to register before
ramping up. Workers join the master and run the requested user count
proportional to the cluster size.

Native asyncio HTTP
-------------------

Pass ``engine="asyncio"`` to the public ``start_test`` or ``LD_start_test``.
The default stays ``locust``. In an active event loop, use
``await run_async_load(tasks, users, duration_seconds, ...)`` instead.
Package/native imports do not load Locust or patch process I/O.
After selecting Locust, use a fresh interpreter for native I/O; CLI bench and
the desktop supervisor provide this isolation.

Native HTTP supports request parameters/body/headers/cookies/auth/redirects,
all five HTTP assertions and three extractor kinds, independent user sessions,
all four scenario modes, retry, asynchronous think time/token
buckets, ramp and stages/spike/soak shapes. Client TLS/proxy settings are reused
per user. Certificates never modify another user's trust context. If supplying
an SSLContext, configure its certificate directly and omit cert/client_cert.
Malformed or unsupported options are rejected before requests. For
``runner_mode`` see :doc:`../distributed/distributed_doc`.

Every user type runs on this engine too. The tasks take the same fields as with
Locust, and ``host`` and ``connection`` work the same way. Each virtual user has
its own connection: the ``connect`` step opens it, or else the first step that
needs it, and a lost connection is replaced at the next step. A missing client
library is reported before the run starts. Some differences:

* ``grpc_user``, ``ldap_user`` and ``cassandra_user``, and on Windows
  ``zmq_user``, wait in threads. gevent replaces threads, so the run is refused
  in a process that has imported Locust.
* Every variant that ``fuzz_http_user`` sends counts as a request of its own.
* ``memcached_user`` waits until a value is stored. On Locust, ``set`` and
  ``delete`` return before the server has answered.
* ``mqtt_user`` measures a publish with QoS 1 or 2 up to the last
  acknowledgement.
* ``http3_user`` keeps its connection; on Locust every request has a handshake
  of its own.
* ``amqp_user`` takes ``"confirm": true`` in ``connect`` or ``connection``: a
  publish then ends when the broker has the message.
* ``sftp_user`` checks the server's key only when ``known_hosts`` names a file.

``AsyncRunHandle`` exposes awaitable ``start``/``wait`` and ``stop``/``snapshot``.
``stop_requested`` and ``on_environment`` callbacks work with both engines.
Cancellation closes owned tasks and clients, while unexpected worker/cleanup
errors propagate. Each result includes an isolated ``summary`` suitable for
SLA evaluation. Legacy report lists and optional canonical RunContext recording
remain compatible. ``requests`` counts successes; ``summary.totals.requests``
counts all measured attempts. HTTP 4xx/5xx fail unless a passing status-code
assertion explicitly expects that status. Native durations/counts/rates must be
positive finite numbers; counts must be integral.

Arrival-rate load
-----------------

With a number of users, a target that slows down also receives fewer
requests, which hides how it copes with steady traffic. The asyncio engine
can start journeys at a rate instead. A journey is one pass through the
tasks, or one weighted pick:

.. code-block:: json

    {"engine": "asyncio", "user_count": 300, "test_time": 120,
     "load_shape": "arrival_rate",
     "shape_config": {"stages": [{"duration": 60, "rate": 100},
                                 {"duration": 60, "rate": 100}]}}

``shape_config`` is ``{"rate": 100}`` for one rate, or ``stages``. Each stage
moves evenly from the previous stage's rate to its own; the first starts at
``start_rate``, which is 0 unless given. The test ends with the last stage or
at ``test_time``, whichever comes first.

``user_count`` is the most users that may be busy at once, so it has to cover
the rate times the response time in seconds. ``spawn_rate`` is not used. The
summary has an ``arrivals`` entry:

* ``started`` — journeys that began.
* ``dropped`` — journeys that were due while every user was busy. They are
  not sent, so a number above 0 means the target received less than asked.
* ``unfinished`` — journeys cut off when the test ended. Their last request
  has no record.

Locust's shapes can only set the number of users, so ``engine="locust"``
rejects ``arrival_rate``.

Canonical distributed results
-----------------------------

The opt-in master passes ``run_context=DistributedRunContext()`` imported from
``je_load_density.utils.test_record.distributed_context``. Every worker enables
``distributed_records=True``.
Master ingestion preserves worker identity, validates the whole batch before
mutation and globally deduplicates record IDs. Newly accepted records populate
legacy reports once. Inspect ``env.record_delivery.snapshot()`` for diagnostics.

Default limits are 100 records/262144 bytes per batch, 65536 bytes per record,
1000 records/4194304 queued bytes, 0.1-second retries and 2-second drain/terminal
acknowledgement budgets. Configure with ``record_batch_size``,
``record_batch_bytes``, ``record_max_bytes``, ``record_max_pending``,
``record_pending_bytes``, ``record_flush_interval`` and ``record_drain_timeout``.
Queue overflow, conflicting retries and incomplete final delivery fail explicitly.
Storage is in memory until exported. Native ongoing-user rebalancing does not
replay requests, migrate sessions or supply finite shards/exactly-once execution.
