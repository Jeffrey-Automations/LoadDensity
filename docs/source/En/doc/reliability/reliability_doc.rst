Stopping and stressing
======================

These settings stop a test that has no point any more, and make the network or the server worse on purpose.

Check the servers first
-----------------------

``preflight`` connects to every server once before users start. A wrong address then gives one clear error instead of
thousands of failed requests.

.. code-block:: json

    ["LD_start_test", {
      "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
      "preflight": true,
      "tasks": [{"method": "get", "request_url": "/products"}]
    }]

It looks up the name, connects, and does the TLS handshake for HTTPS. It sends no request. ``PreflightError`` names
every server that could not be reached.

Addresses that come from a CSV file or an earlier response cannot be checked. Name the servers yourself in that case, and
for other protocols:

.. code-block:: json

    {"preflight": {"targets": ["tcp://broker.example.com:1883"], "timeout": 10}}

``timeout`` counts per server, 5 seconds by default. In a distributed test every worker checks, and the master does not.

Stop when too much fails
------------------------

.. code-block:: json

    ["LD_install_failure_budget", {"threshold": 0.05, "window_seconds": 30, "min_samples": 50}]

Put it before ``LD_start_test``. The test ends with ``CircuitOpenError`` when more than 5 % of the requests of the last
30 seconds failed, and there were at least 50 of them.

Stop when a limit stays broken
------------------------------

.. code-block:: json

    ["LD_install_sla_guard", {
      "rules": [{"type": "latency_p95", "value": 800}, {"type": "failure_rate", "value": 0.02}],
      "window_seconds": 30, "min_samples": 50, "grace_seconds": 60, "breaches": 3
    }]

The guard checks the rules every second against the last ``window_seconds``. It ends the test with ``SlaBreachError``
after ``breaches`` failed checks in a row. ``grace_seconds`` leaves out the start, while connections are opened and caches
are empty. The rules are those of :doc:`../sla/sla_doc`, except ``requests``, which can only be judged at the end.

After either stop the records are kept, so the report commands of the action file still run, and the command line returns
an error code. Both guards stay for later tests in the same process until ``LD_uninstall_failure_budget`` and
``LD_uninstall_sla_guard``. On a Locust master they judge the figures that workers send every three seconds.

A worse network
---------------

.. code-block:: json

    ["LD_install_network_conditioner", {"latency_ms": 50, "jitter_ms": 20, "loss_rate": 0.01, "name_filter": "checkout"}]

Every request whose name contains ``name_filter`` waits 50 ms, give or take 20, and one in a hundred is lost. Without
``name_filter`` it applies to all requests.

* The delay lowers the number of requests per user. It is not part of the response times.
* A lost request is never sent. It counts as a failure, and a ``retry`` setting tries it again.

``LD_uninstall_network_conditioner`` ends it.

To disturb the connection between two of your own services, use one of these:

* `Toxiproxy <https://github.com/Shopify/toxiproxy>`_ is a proxy that you run between them. The ``LD_toxiproxy_...``
  commands create proxies in it and make them slow or narrow. They expect it at ``http://127.0.0.1:8474``.
* `Chaos Mesh <https://chaos-mesh.org>`_ does it inside Kubernetes. ``LD_chaos_network_delay`` returns a manifest that
  delays the traffic of some pods; ``LD_chaos_apply_manifest`` and ``LD_chaos_delete_manifest`` hand it to ``kubectl``.

.. code-block:: json

    {"load_density": [
      ["LD_toxiproxy_create_proxy", {"name": "db", "listen": "127.0.0.1:15432", "upstream": "db.internal:5432"}],
      ["LD_toxiproxy_install_latency", {"proxy_name": "db", "latency_ms": 200, "jitter_ms": 50}]
    ]}

A stand-in server
-----------------

The stub server gives fixed answers. Use it to try an action file, or in place of a service that your tests should not
reach.

.. code-block:: json

    ["LD_start_stub_server", {"port": 8900, "rules": [
      {"method": "GET", "path": "/health", "json": {"ok": true}},
      {"method": "POST", "path_regex": "^/orders", "status": 201, "json": {"id": 1}, "delay_ms": 40}
    ]}]

The first rule that fits answers, and any other request gets 404. ``body`` sends text instead of ``json``, and
``headers`` adds headers. It runs in the same process as the test and is not fast, so do not measure with it.

Running unattended
------------------

.. code-block:: python

    from je_load_density import execute_files, with_watchdog

    with_watchdog(execute_files, ["load.json"], timeout_seconds=1800)

``with_watchdog`` raises ``TimeoutError`` when a call takes too long. The call itself goes on in the background until
the process ends, so exit after it.

``ProcessSupervisor().kill_orphans()`` ends processes that an earlier test left behind; it needs ``psutil``. It ends
**every** process on the machine that has ``locust`` or ``gevent`` in its name or command line, also those of other
people and projects. Use it on machines that do nothing else, or name your own processes:
``ProcessSupervisor(name_substrings=("load-worker",))``.
