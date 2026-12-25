Rules and comparisons
=====================

``LD_assert_sla`` decides whether a run was good enough. When a rule does not hold, the command line returns an error
code and the CI job fails.

.. code-block:: json

    ["LD_assert_sla", {"rules": [
      {"type": "failure_rate", "value": 0.01},
      {"type": "latency_p95", "value": 500},
      {"type": "latency_p99", "name": "checkout", "value": 1500},
      {"type": "requests", "op": "gte", "value": 10000}
    ]}]

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - ``type``
     - Meaning
   * - ``latency_p50``, ``latency_p90``, ``latency_p95``, ``latency_p99``
     - Milliseconds within which that share of the requests was answered
   * - ``latency_mean``
     - Average in milliseconds; needs a ``name``
   * - ``failure_rate``
     - Share of failed requests from 0 to 1, for the whole test only
   * - ``requests``
     - Number of requests; with a ``name``, only the successful ones

``name`` limits a rule to the requests with that name. ``op`` is ``lte`` (at most, the default), ``lt``, ``gte`` or
``gt``.

Always add a ``requests`` rule. A test that sent nothing has a failure rate of 0.

``LD_evaluate_sla`` returns the results without failing. To stop a running test, use the guards in
:doc:`../reliability/reliability_doc`.

Compare two runs
----------------

Save each run with ``LD_persist_records``, then compare two of them:

.. code-block:: python

    from je_load_density import diff_runs, list_runs

    current, baseline = list_runs("runs.db", limit=2)
    report = diff_runs("runs.db", baseline["id"], current["id"], tolerance=0.10)
    for regression in report["regressions"]:
        print(regression["name"], regression["metrics"])

``regressions`` lists the names whose response times or failure rate rose by more than the tolerance, and names that
fail now but did not before. Two runs differ by chance as well, so use the same machine, load and duration, and start with
a tolerance of 10 to 20 %.

Several runs
------------

* ``trend_runs("runs.db", limit=10)`` returns the figures of the latest runs in order.
* ``calibrate_sla("runs.db", runs_to_use=10, tolerance_pct=10)`` returns rules that these runs would have passed. Read
  them before you use them: runs that were slow give generous rules.

Release or roll back
--------------------

``canary_verdict`` compares the summary of a new version with that of the old one. It answers ``promote`` or
``rollback`` and gives the reasons.

.. code-block:: python

    from je_load_density import build_summary, canary_verdict, start_test, test_record_instance

    def measure(host: str) -> dict:
        test_record_instance.clear_records()
        start_test({"user": "http_user", "host": host}, engine="asyncio", test_time=60,
                   tasks=[{"method": "get", "request_url": "/products"}])
        return build_summary()

    old = measure("https://stable.example.com")
    new = measure("https://canary.example.com")
    print(canary_verdict(old, new, [{"type": "failure_rate", "value": 0.01}], tolerance_pct=10))

Find the cause
--------------

``LD_cluster_errors`` groups the failures of the last test whose messages differ only in numbers or ids.

``build_root_cause_prompt`` collects a comparison, these groups and the recent git commits into a text for a language
model. It sends nothing; read the text before you pass it on, because it contains error messages and commit titles.
