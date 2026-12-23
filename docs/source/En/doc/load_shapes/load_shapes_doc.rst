Load shapes
===========

Without a shape, users start at the ``spawn_rate`` until ``user_count`` is reached, and stay until the end. A shape
changes the load while the test runs.

``test_time`` still ends the test, and its default is 60 seconds. Set it at least as long as the shape. ``user_count`` is
not used, except with ``arrival_rate``.

Stages
------

.. code-block:: json

    ["LD_start_test", {
      "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
      "tasks": [{"method": "get", "request_url": "/products"}],
      "test_time": 480,
      "load_shape": "stages",
      "shape_config": {"stages": [
        {"duration": 120, "users": 50, "spawn_rate": 5},
        {"duration": 300, "users": 200, "spawn_rate": 10},
        {"duration": 60, "users": 20, "spawn_rate": 10}
      ]}
    }]

Each stage lasts ``duration`` seconds and works towards its number of ``users``.

Spike
-----

A normal load, a sudden rush, and the normal load again. It shows whether the system recovers.

.. code-block:: json

    {"load_shape": "spike", "test_time": 150,
     "shape_config": {"baseline_users": 20, "spike_users": 400, "spawn_rate": 100,
                      "pre_seconds": 60, "spike_seconds": 30, "post_seconds": 60}}

Soak
----

A steady load for a long time. It shows leaks and slow decay.

.. code-block:: json

    {"load_shape": "soak", "test_time": 14520,
     "shape_config": {"users": 100, "spawn_rate": 10,
                      "ramp_seconds": 60, "hold_seconds": 14400, "cooldown_seconds": 60}}

A long test needs little memory only when it does not keep every record; see :doc:`../test_record/test_record_doc`.

.. list-table::
   :header-rows: 1
   :widths: 40 20 40

   * - Setting
     - Default
     - Shape
   * - ``pre_seconds``, ``spike_seconds``, ``post_seconds``
     - 30 each
     - ``spike``
   * - ``ramp_seconds``, ``hold_seconds``, ``cooldown_seconds``
     - 60, 600, 60
     - ``soak``
   * - ``spawn_rate``
     - 1, 10, a tenth of ``users``
     - ``stages``, ``spike``, ``soak``

Constant arrival rate
---------------------

Users wait for an answer before they go on. When the system slows down, they send less, and the test hides how it copes
with visitors who keep coming. ``arrival_rate`` starts journeys at a set rate instead, however long the answers take. It
needs the asyncio engine.

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "http_user", "host": "https://api.example.com"},
      "tasks": [{"method": "get", "request_url": "/products"}],
      "user_count": 300, "test_time": 180,
      "load_shape": "arrival_rate",
      "shape_config": {"stages": [{"duration": 60, "rate": 100}, {"duration": 120, "rate": 100}]}
    }]

A journey is one pass through the tasks, or one pick in ``weighted`` mode. ``{"rate": 100}`` keeps one rate. A stage moves
evenly from the rate before it to its own; the first starts at ``start_rate``, which is 0 by default. The example rises to
100 journeys per second within a minute and holds them for two.

``user_count`` is the most journeys that may run at once. It has to cover the rate times the seconds that a journey takes:
100 per second at 2 seconds each keep 200 users busy.

``summary.arrivals`` shows whether the rate was kept:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Entry
     - Meaning
   * - ``started``
     - Journeys that began
   * - ``dropped``
     - Journeys that were due while every user was busy. They were not sent, so the system received less than planned:
       raise ``user_count``, or take it as the result.
   * - ``unfinished``
     - Journeys that the end of the test cut off

Finding the limit
-----------------

``find_breaking_point`` searches for the largest number of users that keeps the failure rate below a limit. It halves the
range with every try, so 1 to 1000 users take about ten tests.

.. code-block:: python

    from je_load_density import find_breaking_point, start_test

    def failure_rate(users: int) -> float:
        result = start_test(
            {"user": "http_user", "host": "https://api.example.com"}, users, users, 30, engine="asyncio",
            tasks=[{"method": "get", "request_url": "/products"}],
        )
        return result["summary"]["totals"]["failure_rate"]

    print(find_breaking_point(failure_rate, min_users=1, max_users=1000, failure_threshold=0.01))

``AutoTuner`` does the same for a response time: ``AutoTuner(target_p95_ms=300).run(iterations, measure_step)`` calls
``measure_step(users, spawn_rate, step_seconds)``, which runs a test and returns its 95th percentile.
