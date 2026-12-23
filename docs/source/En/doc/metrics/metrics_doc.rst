Metrics for other systems
=========================

Exporters send the figures of every request to a monitoring system while the test runs, so that you can see them next
to the figures of your servers. Start one before the test:

.. code-block:: json

    {"load_density": [
      ["LD_start_prometheus_exporter", {"port": 9646}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "tasks": [{"method": "get", "request_url": "/products"}]
      }],
      ["LD_stop_prometheus_exporter"]
    ]}

.. list-table::
   :header-rows: 1
   :widths: 40 18 42

   * - Command
     - Extra
     - Sends
   * - ``LD_start_prometheus_exporter``
     - ``prometheus``
     - Counters and histograms for Prometheus to collect at ``http://127.0.0.1:9646/metrics``
   * - ``LD_start_influxdb_sink``
     -
     - One point per request over UDP, or over HTTP with ``url`` and ``token``
   * - ``LD_start_statsd_sink``
     -
     - Counters and timings with DogStatsD tags over UDP, port 8125
   * - ``LD_start_opentelemetry_exporter``
     - ``opentelemetry``
     - OpenTelemetry metrics over OTLP/gRPC
   * - ``LD_start_opentelemetry_tracing_exporter``
     - ``opentelemetry``
     - One OpenTelemetry span per request
   * - ``LD_start_datadog_apm_exporter``
     - ``datadog``
     - One Datadog span per request

Every command has a counterpart that starts with ``LD_stop_``. Addresses and secrets can come from the environment:

.. code-block:: json

    ["LD_start_influxdb_sink", {
      "transport": "http",
      "url": "https://influx.example.com/api/v2/write?org=load&bucket=load",
      "token": "${env.INFLUX_TOKEN}"
    }]

Names of the metrics
--------------------

.. list-table::
   :header-rows: 1
   :widths: 25 45 30

   * - System
     - Metrics
     - Labels
   * - Prometheus
     - ``loaddensity_requests_total``, ``loaddensity_request_latency_ms``, ``loaddensity_response_bytes``
     - ``request_type``, ``name``, ``outcome`` (requests only)
   * - OpenTelemetry
     - ``loaddensity.requests``, ``loaddensity.request.latency``, ``loaddensity.response.size``
     - ``request_type``, ``name``, ``outcome``
   * - StatsD
     - ``loaddensity.requests``, ``loaddensity.request.latency``, ``loaddensity.response.size``
     - ``method``, ``name``, ``outcome``

``deploy/grafana`` holds a dashboard for the Prometheus metrics.

Good to know
------------

* Give tasks a ``name`` when their address contains ids. Otherwise every id becomes a metric of its own.
* Prometheus listens on this machine only. Set ``addr`` to ``0.0.0.0`` when it runs elsewhere, on a network you trust.
* In a distributed test start the exporter on every worker, because the workers send the requests.
* On the asyncio engine an exporter that is too slow loses requests and logs a warning. It does not slow the test down.

Your own exporter
-----------------

.. code-block:: python

    from je_load_density.utils.metrics.request_events import request_events

    def on_request(name, response_time, exception, **_details):
        if exception is not None:
            print(name, response_time, exception)

    request_events.subscribe(on_request)

The function gets the arguments of Locust's ``request`` event, on both engines. Accept ``**_details``, because there may
be more in later versions.
