Reliability API
===============

Six controls let LoadDensity survive unattended CI runs. All but the
SLA guard (``je_load_density.utils.sla.sla_guard``) live under ``je_load_density.utils.reliability`` and are re-exported from
the top-level package.

Adaptive retry
--------------

.. code-block:: python

    from je_load_density import (
        AdaptiveRetryPolicy,
        classify_error,
        run_with_retry,
    )

    policy = AdaptiveRetryPolicy(
        transient_budget=5,
        flaky_budget=2,
        permanent_budget=0,
        base_delay=0.1,
        max_delay=5.0,
        backoff_factor=2.0,
        jitter=0.25,
    )
    run_with_retry(lambda: do_request(), policy=policy)

``classify_error(exception)`` returns ``"transient"``, ``"flaky"``,
or ``"permanent"`` based on the exception class name. Replace it via
``AdaptiveRetryPolicy(classifier=...)`` to handle custom exception
types.

Per-task declaration::

    {"method": "post", "request_url": "${var.base}/x",
     "retry": {"transient": 3, "flaky": 1, "base_delay": 0.2}}

Failure budget
--------------

.. code-block:: python

    from je_load_density import (
        FailureBudget,
        CircuitOpenError,
        install_failure_budget,
        uninstall_failure_budget,
    )

    budget = install_failure_budget(
        threshold=0.05,
        window_seconds=30,
        min_samples=50,
    )

* ``FailureBudget.record(failed)`` records one outcome.
* ``FailureBudget.failure_rate()`` computes the current rolling rate.
* ``FailureBudget.is_breached()`` returns ``True`` once
  ``min_samples`` is reached *and* rate > ``threshold``.
* ``CircuitOpenError`` is what ``start_test`` raises after a breach
  stopped the run. With ``runner_quit_callback`` the callback is called
  instead.

SLA guard
---------

.. code-block:: python

    from je_load_density import SlaBreachError, install_sla_guard, uninstall_sla_guard

    install_sla_guard(
        [{"type": "latency_p95", "value": 800}],
        window_seconds=30, min_samples=50, grace_seconds=0, breaches=3,
    )

``start_test`` raises ``SlaBreachError`` when the rules fail in
``breaches`` checks in a row. Both errors derive from
``RunAbortedError``.

Preflight
---------

.. code-block:: python

    from je_load_density import PreflightError
    from je_load_density.utils.reliability.preflight import Target, check_targets

    try:
        check_targets([Target("broker.example", 1883)], timeout=5)
    except PreflightError as error:
        print(error)

``start_test(..., preflight=True)`` builds the targets from the tasks.

Network conditioner
-------------------

.. code-block:: python

    from je_load_density import (
        NetworkConditioner,
        install_network_conditioner,
        uninstall_network_conditioner,
    )

    install_network_conditioner(
        latency_ms=50,
        jitter_ms=20,
        loss_rate=0.01,
        name_filter="/checkout",
    )

A non-zero ``loss_rate`` raises ``ConnectionError`` before the
request fires, so retry budgets see it as a transient failure.

Process supervisor
------------------

.. code-block:: python

    from je_load_density import ProcessSupervisor, with_watchdog

    killed = ProcessSupervisor().kill_orphans()   # requires psutil

    with_watchdog(
        lambda: execute_action(action_json),
        timeout_seconds=600,
        on_timeout=lambda: print("dumping state…"),
    )

Action-JSON commands
--------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Command
     - Summary
   * - ``LD_install_failure_budget`` / ``LD_uninstall_failure_budget``
     - Stop a run whose sliding-window failure rate exceeds the budget.
   * - ``LD_install_sla_guard`` / ``LD_uninstall_sla_guard``
     - Stop a run that keeps breaking SLA rules.
   * - ``LD_install_network_conditioner`` / ``LD_uninstall_network_conditioner``
     - Toggle the latency / jitter / loss injector.
