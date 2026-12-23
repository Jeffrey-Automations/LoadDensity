Reliability
===========

Overview
--------

Six reliability controls let LoadDensity run unattended in CI without
turning into a flake factory:

* **Adaptive retry** — exponential backoff + jitter + per-error-class
  budgets, so transient flakes recover while real bugs surface
  immediately.
* **Failure budget / circuit breaker** — sliding-window error rate;
  the run aborts itself if a regression starts cascading.
* **SLA guard** — checks SLA rules every second while the test runs and
  stops it once they stay broken.
* **Preflight** — checks that every target can be reached before users
  start.
* **Network conditioner** — inject latency / jitter / loss per task
  without kernel ``tc`` or external proxies.
* **Process supervisor** — kill orphan Locust / gevent workers and
  enforce a hard wall-clock timeout on any callable.

Each control is independently optional. They all live under
``je_load_density.utils.reliability``.

Adaptive retry
--------------

``classify_error`` buckets an exception into one of three categories:

* ``transient`` — connection failures, timeouts, remote disconnects
  (default budget: 5).
* ``flaky`` — ``AssertionError``, ``JSONDecodeError`` (default
  budget: 2).
* ``permanent`` — everything else (budget: 0, raised immediately).

.. code-block:: python

    from je_load_density import AdaptiveRetryPolicy, run_with_retry

    policy = AdaptiveRetryPolicy(
        transient_budget=5, flaky_budget=2,
        base_delay=0.1, max_delay=2.0,
        backoff_factor=2.0, jitter=0.25,
    )
    run_with_retry(lambda: do_request(), policy=policy)

Per-task declaration inside an action JSON:

.. code-block:: json

    {"method": "post", "request_url": "${var.base}/x",
     "retry": {"transient": 3, "flaky": 1, "base_delay": 0.2}}

Failure budget
--------------

.. code-block:: python

    from je_load_density import install_failure_budget

    budget = install_failure_budget(
        threshold=0.05,        # >5% errors
        window_seconds=30,     # …in the last 30s
        min_samples=50,        # …once at least 50 requests have run
    )

A tripped budget stops the running test. ``start_test`` cleans up and
raises ``CircuitOpenError``; the records made until then are kept, so an
action file still runs its report actions and the CLI exits nonzero. The
budget starts afresh with each run and stays installed until
``uninstall_failure_budget()``. It works with both engines and every
runner mode; on a Locust master it judges the statistics its workers
send, every three seconds.

Pass ``runner_quit_callback`` to take over: the callback is called once
per run, and stopping the run is then up to it. ``current_budget()``
returns the installed budget for inspection.

SLA guard
---------

.. code-block:: python

    from je_load_density import install_sla_guard

    install_sla_guard(
        [{"type": "latency_p95", "value": 800},
         {"type": "failure_rate", "value": 0.02}],
        window_seconds=30,     # judge the last 30s
        min_samples=50,        # …once they hold 50 requests
        grace_seconds=30,      # ignore the ramp-up
        breaches=3,            # stop after 3 failed checks in a row
    )

The rules take the same form as ``evaluate_sla``'s. ``requests`` rules
are refused, because a count cannot be judged before the end;
``latency_mean`` needs a ``name`` and ``failure_rate`` takes none. When
the rules stay broken, ``start_test`` raises ``SlaBreachError``. Remove
the guard with ``uninstall_sla_guard()``. On a master, the workers'
reports do not tell which latency belonged to a failed request, so
per-name percentiles are approximate there.

Preflight
---------

``preflight`` connects to every target once before users start, so an
unreachable host gives one error instead of a run full of refused
connections:

.. code-block:: json

    ["LD_start_test", {"user_detail_dict": {"user": "fast_http_user"},
                       "preflight": true, "tasks": ["..."]}]

It looks up the host name, opens a TCP connection and, for HTTPS, does the
TLS handshake. Certificates and proxies are treated as the selected client
treats them: ``fast_http_user`` on Locust accepts any certificate and uses
no proxy, and ``"verify": false`` is honoured. For a client that checks no
certificate, the TLS handshake is left out. No HTTP request is sent. A
failure raises ``PreflightError``, which names every target that failed.

Hosts that come from CSV or database rows, or from an earlier response,
are skipped. When nothing is left to check, ``PreflightError`` asks for
explicit targets, which is also how other protocols are checked:

.. code-block:: json

    {"preflight": {"targets": ["tcp://broker.example:1883"], "timeout": 10}}

``timeout`` is in seconds per target and defaults to 5. In distributed runs
every worker checks from its own machine and the master checks nothing.

Network conditioner
-------------------

Inject latency / jitter / packet loss per task. Drops are simulated by
raising a ``ConnectionError`` before the request fires (so retry
budgets see them as transient).

.. code-block:: python

    from je_load_density import install_network_conditioner

    install_network_conditioner(
        latency_ms=50,
        jitter_ms=20,
        loss_rate=0.01,
        name_filter="/checkout",   # only this endpoint
    )

Process supervisor
------------------

.. code-block:: python

    from je_load_density import ProcessSupervisor, with_watchdog

    # Kill orphan Locust / gevent processes (psutil soft-dep)
    killed_pids = ProcessSupervisor().kill_orphans()

    # Hard wall-clock raise after N seconds
    result = with_watchdog(
        lambda: execute_action(action_json),
        timeout_seconds=600,
        on_timeout=lambda: print("dumping state…"),
    )

The watchdog runs the callable in a daemon thread; on timeout it
raises :class:`TimeoutError` on the caller and leaves the thread to
the process exit.

Action JSON commands
--------------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Command
     - Summary
   * - ``LD_install_failure_budget``
     - Stop a run whose sliding-window failure rate exceeds the budget.
   * - ``LD_install_sla_guard`` / ``LD_uninstall_sla_guard``
     - Stop a run that keeps breaking SLA rules.
   * - ``LD_uninstall_failure_budget``
     - Detach the budget listener.
   * - ``LD_install_network_conditioner``
     - Install global latency / jitter / loss injector.
   * - ``LD_uninstall_network_conditioner``
     - Detach the conditioner.
