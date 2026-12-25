Scenarios
=========

A scenario says which tasks a user performs, in which order and how fast. A list of tasks is the simplest one: the user
performs them from first to last and starts again.

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "http_user", "host": "https://shop.example.com"},
      "user_count": 50, "spawn_rate": 10, "test_time": 60,
      "tasks": {
        "mode": "weighted",
        "tasks": [
          {"method": "get", "request_url": "/", "weight": 6, "think_time": {"min": 1, "max": 3}},
          {"method": "get", "request_url": "/search?q=lamp", "weight": 3},
          {"method": "post", "request_url": "/cart", "json": {"product": 1}, "weight": 1}
        ]
      }
    }]

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - ``mode``
     - What a user does
   * - ``sequence``
     - All tasks in order. The default, also for a plain list.
   * - ``weighted``
     - One task at a time, picked at random. A task with weight 6 is picked six times as often as one with weight 1.
   * - ``conditional``
     - The same as ``sequence``. ``run_if`` and ``skip_if`` work in every mode.
   * - ``fsm``
     - Walks from state to state, see below.

Scenarios work the same way for every user type.

Conditions
----------

A task runs when ``run_if`` is true, and is left out when ``skip_if`` is true.

.. code-block:: json

    [
      {"method": "post", "request_url": "/login", "json": {"name": "load"},
       "extract": [{"var": "token", "from": "json_path", "path": "token"}],
       "skip_if": "${var.token}"},
      {"method": "get", "request_url": "/admin", "run_if": {"equals": ["${var.role}", "admin"]}},
      {"method": "get", "request_url": "/beta", "run_if": {"in": ["${var.region}", ["eu", "us"]]}}
    ]

A condition is a text, which is false when it is empty, ``0``, ``no``, ``none``, ``null``, ``false`` or a placeholder
without a value, or one of ``{"equals": [a, b]}``, ``{"not_equals": [a, b]}``, ``{"in": [a, list]}`` and
``{"truthy": a}``.

Placeholders give text, so compare a number from a response with ``"3"``, not with ``3``.

State machine
-------------

With ``fsm``, the outcome of a task decides what comes next:

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "http_user", "host": "https://shop.example.com"},
      "tasks": {
        "mode": "fsm",
        "max_steps": 50,
        "tasks": [
          {"state": "login", "method": "post", "request_url": "/login",
           "transitions": {"success": "browse", "failure": "login"}, "max_visits": 3},
          {"state": "browse", "method": "get", "request_url": "/products",
           "transitions": {"success": "checkout"}},
          {"state": "checkout", "method": "post", "request_url": "/checkout"}
        ]
      }
    }]

* A user starts at the first ``state``. After the last one it starts again.
* ``transitions`` names the next state after ``success``, ``failure`` or ``skipped`` (a condition kept the task from
  running). ``default`` stands for every outcome that is not named.
* The walk ends when there is no next state, when a state would be entered more than ``max_visits`` times, or after
  ``max_steps`` tasks (default 100).
* Two states with one name, or a transition to a state that does not exist, are errors before the test starts.

Pace
----

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Field
     - Meaning
   * - ``think_time``
     - Pause after the task, in seconds: ``2`` or ``{"min": 1, "max": 3}``
   * - ``throttle``
     - Limit for all users together: ``{"rps": 20}``. Users wait their turn. Tasks with the same ``key`` share one limit
       and must name the same numbers; without ``key`` the ``name`` counts. ``burst`` is how many may go at once after a
       pause. Each worker of a distributed run has a limit of its own.

To keep the rate of the whole test constant, use the shape ``arrival_rate``, see
:doc:`../load_shapes/load_shapes_doc`.

Trying again
------------

.. code-block:: json

    {"method": "get", "request_url": "/report", "retry": {"transient": 3, "flaky": 1, "base_delay": 0.2}}

``retry`` repeats a failed request. Every attempt is recorded, and a user goes on after the last one.

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Field
     - Default
     - Meaning
   * - ``transient``
     - 5
     - Further attempts after a connection problem or timeout
   * - ``flaky``
     - 2
     - Further attempts after an assertion that did not hold
   * - ``permanent``
     - 0
     - Further attempts after any other error, for example a status of 400 or more
   * - ``base_delay``, ``backoff_factor``, ``max_delay``
     - 0.1, 2, 5
     - Seconds to wait before the second attempt, how much longer each further wait is, and the longest wait
   * - ``jitter``
     - 0.25
     - How much longer a wait may be at random, as a share of it

Without ``retry`` a failed request is simply recorded. Retries add load to a system that already has trouble, so use them
only where the real client does the same.

Several kinds of users
----------------------

``users`` runs different user types, or one type with different tasks, in one test:

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"users": [
        {"user": "http_user", "weight": 8, "host": "https://shop.example.com",
         "tasks": [{"method": "get", "request_url": "/products"}]},
        {"user": "redis_user", "weight": 2, "host": "redis://cache.example.com:6379/0",
         "tasks": [{"method": "get", "key": "stock"}]}
      ]},
      "user_count": 100, "spawn_rate": 20, "test_time": 60
    }]

Of 100 users, 80 browse and 20 read the cache. An entry takes ``user``, ``weight``, ``tasks``, ``host`` and
``connection``. Variables and data sources belong to ``LD_start_test`` itself, because all users share them.

Custom scenarios in Python
--------------------------

On Locust, any user class runs with ``prepare_env``; :doc:`../user_types/user_types_doc` has an example. ``task``,
``TaskSet`` and ``SequentialTaskSet`` can be imported from ``je_load_density`` and are those of Locust.
