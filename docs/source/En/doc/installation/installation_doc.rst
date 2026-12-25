Installation
============

LoadDensity needs Python 3.11 or later. It runs on Windows, macOS and Linux.

.. code-block:: bash

    pip install je_load_density

This installs `Locust <https://locust.io/>`_, ``httpx``, ``defusedxml`` and ``je_action_core``. It is enough for HTTP,
Server-Sent Events, SOAP, raw sockets, Consul, Vault and FCM, and for every report that is plain text.

Extras
------

Other protocols, exporters and the window need a client library. Install what you use:

.. code-block:: bash

    pip install "je_load_density[redis,mqtt]"
    pip install "je_load_density[all]"

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Extra
     - What it is for
   * - ``gui``
     - The desktop window
   * - ``http2``
     - HTTP/2, and Apple push notifications
   * - ``http3``, ``websocket``, ``grpc``, ``thrift``
     - Web protocols and RPC
   * - ``amqp``, ``kafka``, ``mqtt``, ``nats``, ``pulsar``, ``zmq``
     - Message brokers
   * - ``sql``, ``redis``, ``memcached``, ``mongo``, ``cassandra``, ``couchbase``, ``elasticsearch``, ``neo4j``, ``etcd``
     - Databases. ``sql`` is also needed for ``${db...}`` values and fixtures
   * - ``ldap``, ``webpush``, ``ftp``, ``sftp``, ``smtp``, ``imap``
     - Directory, web push, files and mail
   * - ``modbus``, ``opcua``, ``coap``, ``snmp``
     - Devices
   * - ``prometheus``, ``opentelemetry``, ``metrics``
     - Metrics exporters; ``metrics`` is both
   * - ``datadog``
     - Datadog traces. StatsD metrics need no extra
   * - ``charts``, ``pdf``
     - Reports as PNG and PDF
   * - ``yaml``
     - Action files and OpenAPI descriptions in YAML
   * - ``faker``
     - Made-up values, ``${faker...}``
   * - ``auth``
     - JWTs signed with an RSA key
   * - ``reliability``
     - Ending orphaned test processes
   * - ``aws``, ``gcp``, ``azure``, ``cloud``
     - Launching workers in a cloud; ``cloud`` is all three
   * - ``k8s``
     - The Kubernetes operator in ``deploy/k8s-operator``
   * - ``mcp``
     - Nothing. The MCP server needs no library; the name is kept for old commands
   * - ``all``
     - Everything above

:doc:`../user_types/user_type_reference` names the extra of each user type. Some are needed by only one of the two
engines.

From a checkout
---------------

.. code-block:: bash

    git clone https://github.com/Jeffrey-Automations/LoadDensity.git
    cd LoadDensity
    pip install -e ".[all]"

Check the installation
----------------------

.. code-block:: bash

    python -m je_load_density --help
