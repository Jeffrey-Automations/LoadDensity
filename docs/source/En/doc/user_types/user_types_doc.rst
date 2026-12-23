Other protocols
===============

38 user types speak something other than plain HTTP: message brokers, databases, files and mail, devices, and more.
:doc:`user_type_reference` lists the methods and fields of each. This page explains what they share.

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "redis_user", "host": "redis://127.0.0.1:6379/0"},
      "user_count": 20, "spawn_rate": 10, "test_time": 30,
      "tasks": [
        {"method": "set", "key": "greeting", "value": "hello"},
        {"method": "get", "key": "greeting", "expect": "hello", "name": "read greeting"}
      ]
    }]

Steps
-----

Each task is one step. ``method`` says what to do, and the other fields belong to it. A step without ``method`` uses the
default of its type. ``name`` is the name in reports.

A step fails when the server refuses it, when an ``expect...`` field does not hold, or when it takes longer than
``timeout`` seconds.

``assertions`` and ``extract`` belong to HTTP tasks. The fields that control the flow, such as ``weight``, ``run_if``,
``think_time`` or ``retry``, work for every type; see :doc:`../scenarios/scenarios_doc`.

Connections
-----------

Every user has a connection of its own. Three places can say where it goes, and the first one that does wins:

#. a field of the step, such as ``host`` or ``url`` in ``connect``,
#. ``connection`` in ``user_detail_dict``: default fields for all steps, for example user name and password,
#. ``host`` in ``user_detail_dict``.

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {
        "user": "sftp_user",
        "host": "files.example.com",
        "connection": {"username": "load", "password": "${env.SFTP_PASSWORD}"}
      },
      "tasks": [{"method": "list", "path": "/incoming"}]
    }]

A ``connect`` step is needed only to measure how long connecting takes. Otherwise the first step connects. On the
asyncio engine a user whose connection broke connects again at its next step.

Engines
-------

The tasks are the same on both engines. A missing client library is an error: on asyncio before the test starts, on
Locust as a failure of every step.

``grpc_user``, ``ldap_user`` and ``cassandra_user``, and on Windows ``zmq_user``, wait in threads on the asyncio engine.
They refuse to run in a process that has already run a test on Locust, because gevent has replaced its threads.

Protocols of your own
---------------------

For a client library that LoadDensity does not cover, write a Locust user class and run it with ``prepare_env``:

.. code-block:: python

    from locust import User, constant, task

    from je_load_density import prepare_env

    class PingUser(User):
        wait_time = constant(1)

        @task
        def ping(self):
            self.environment.events.request.fire(
                request_type="PING", name="ping", response_time=1.5, response_length=0, exception=None, context={})

    prepare_env(PingUser, user_count=5, spawn_rate=5, test_time=10)

Requests that it reports this way appear in the records and reports like all others.
