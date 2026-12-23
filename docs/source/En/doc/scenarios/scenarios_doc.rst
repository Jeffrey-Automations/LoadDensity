Scenario Modes
==============

Overview
--------

The tasks of every user type can be bundled into a scenario object that
controls *which* tasks run on each tick, in both engines. Four modes are
supported; another name is refused before the test starts:

* ``sequence`` — every task runs in order (default).
* ``weighted`` — one task is picked per tick, weighted by ``weight``.
* ``conditional`` — each task is gated by ``run_if`` / ``skip_if``
  predicates evaluated against the parameter resolver.
* ``fsm`` — a state machine; the outcome of each step picks the next one.

Shape
-----

.. code-block:: json

    {
      "mode": "sequence",
      "tasks": [
        {"method": "get",  "request_url": "${var.base}/products"},
        {"method": "post", "request_url": "${var.base}/cart",
         "json": {"product_id": 1}}
      ]
    }

The legacy ``{"get": {...}}`` map and a bare list also still work; the
runner normalises them to ``{"mode": "sequence", "tasks": [...]}``.

Weighted picks
--------------

Each task may carry a positive integer ``weight``; the runner picks one
task per tick with probability proportional to weight. Tasks without a
``weight`` default to 1.

.. code-block:: json

    {
      "mode": "weighted",
      "tasks": [
        {"method": "get", "request_url": "/", "weight": 3},
        {"method": "get", "request_url": "/expensive", "weight": 1}
      ]
    }

Conditional flow
----------------

``run_if`` and ``skip_if`` accept the same predicate language; ``run_if``
must be truthy for the task to run, ``skip_if`` must be falsy.

Predicates
~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Form
     - Meaning
   * - ``true`` / ``false`` / int
     - Direct truthy check.
   * - ``"${var.x}"``
     - Resolve the placeholder, then truthy check.
   * - ``{"equals": [a, b]}``
     - ``a == b`` after resolution.
   * - ``{"not_equals": [a, b]}``
     - ``a != b`` after resolution.
   * - ``{"in": [needle, haystack]}``
     - ``needle in haystack``.
   * - ``{"truthy": value}``
     - Truthy check after resolution.

Example
~~~~~~~

.. code-block:: json

    {
      "mode": "sequence",
      "tasks": [
        {"method": "post", "request_url": "/login",
         "json": {"email": "${var.email}"},
         "extract": [{"var": "auth", "from": "json_path", "path": "token"}]},
        {"method": "get",  "request_url": "/profile",
         "headers": {"Authorization": "Bearer ${var.auth}"},
         "run_if": {"truthy": "${var.auth}"}},
        {"method": "post", "request_url": "/cart",
         "json": {"product_id": 1},
         "skip_if": {"equals": ["${var.tenant}", "internal"]}}
      ]
    }

State machine
-------------

.. code-block:: json

    {
      "mode": "fsm",
      "max_steps": 50,
      "tasks": [
        {"state": "login", "method": "post", "request_url": "/login",
         "max_visits": 3,
         "transitions": {"success": "browse", "failure": "login"}},
        {"state": "browse", "method": "get", "request_url": "/products",
         "transitions": {"success": "checkout", "default": "login"}},
        {"state": "checkout", "method": "post", "request_url": "/checkout"}
      ]
    }

Every task has a unique ``state``. A user starts at the first one, runs
its task and looks up the outcome in ``transitions``:

* ``success`` / ``failure`` — how the last request of the step ended, after
  its retries. A failed assertion is a failure.
* ``skipped`` — ``run_if`` or ``skip_if`` kept the task from running.
* ``default`` — used when the outcome has no entry of its own.

A transition may lead back to the same state. The journey ends at a state
without a matching transition, when the next state was already visited
``max_visits`` times in this journey, or after ``max_steps`` steps (100
unless given). The next tick starts a new journey.

Missing or repeated state names and transitions to unknown states are
refused before the test starts.

Retries
-------

``retry`` on a task repeats a failed request, whether the client raised an
error or reported it, as Locust's clients do. A repeated request keeps its
CSV and database row. Failed assertions count as ``flaky`` and HTTP error
statuses as ``permanent``; see :doc:`../reliability/reliability_doc`.
