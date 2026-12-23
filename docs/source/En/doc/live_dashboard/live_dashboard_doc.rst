Live page
=========

LoadDensity can show a running test in the browser. It needs no extra package.

.. code-block:: json

    {"load_density": [
      ["LD_start_dashboard", {"port": 8765}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "test_time": 300,
        "tasks": [{"method": "get", "request_url": "/products"}]
      }],
      ["LD_stop_dashboard"]
    ]}

Open http://127.0.0.1:8765 while the test runs. The page shows the state of the test, totals, response times and
requests per second of the last two minutes, and the figures of every request name.

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Setting
     - Default
     - Meaning
   * - ``host``, ``port``
     - ``127.0.0.1``, 8765
     - Where the page is served
   * - ``refresh_seconds``
     - 1
     - How often the figures are sent
   * - ``window_seconds``
     - 10
     - Time over which the current requests per second are averaged

The page has no login. Keep it on ``127.0.0.1`` and reach it from another machine through an SSH tunnel:
``ssh -L 8765:127.0.0.1:8765 load-machine``.

In a distributed test start it on the master. On Locust this needs ``distributed_records``.

For your own programs
---------------------

``/snapshot`` returns the figures once as JSON, and ``/events`` sends them again and again as Server-Sent Events.

.. code-block:: json

    {
      "totals": {"requests": 1234, "successes": 1227, "failures": 7, "failure_rate": 0.0057},
      "latency_overall": {"p50_ms": 42.0, "p95_ms": 180.0},
      "rps": 41.3,
      "run": {"engine": "asyncio", "mode": "local", "state": "running", "target": "https://api.example.com",
              "users": 80, "target_users": 100, "elapsed_seconds": 61.2, "planned_seconds": 300}
    }

There is more in it: the figures per name, and one-second steps for charts. ``run.state`` is ``starting``, ``running``,
``completed``, ``cancelled``, ``aborted`` (by a guard) or ``failed``. ``run`` is ``null`` before the first test.
