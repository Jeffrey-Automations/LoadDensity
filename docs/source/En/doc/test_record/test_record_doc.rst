Records and saved runs
======================

Every request leaves a record: its method, address, name, status, response time, size, error and start time. Reports,
summaries and SLA rules are made from these records. They stay in memory until the process ends or
``LD_clear_records`` runs.

How much is kept
----------------

By default every request is recorded, and the response text is kept for failures only, up to 10,000 characters.

.. code-block:: json

    ["LD_configure_records", {"response_bodies": "all", "max_body_chars": 2000, "max_records": 100000}]

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Setting
     - Default
     - Meaning
   * - ``response_bodies``
     - ``failures``
     - ``none``, ``failures`` or ``all``. The HTML and JSON reports can show the answers of successful requests only with
       ``all``.
   * - ``max_body_chars``
     - 10000
     - Longest text that is kept, ``null`` for no limit
   * - ``max_records``
     - ``null``
     - Keep only this many of the newest successes and as many failures

Set ``max_records`` for tests that run for hours. Totals, percentiles, SLA rules and the live views still count every
request, with percentiles within 1 % of the exact ones. Reports that list single requests, and saved runs, cover only the
records that are left.

Records hold what the server answered. Do not share reports with ``all`` when answers contain personal data.

Saving runs
-----------

``LD_persist_records`` adds the records as one run to a SQLite file, which is created when it does not exist.

.. code-block:: json

    ["LD_persist_records", {
      "database_path": "runs.db",
      "label": "checkout",
      "metadata": {"commit": "${env.GITHUB_SHA}"}
    }]

Saved runs can be compared, see :doc:`../sla/sla_doc`, and the window of LoadDensity shows them. In Python:

.. code-block:: python

    from je_load_density import fetch_run_records, list_runs, persist_records, search_runs_by_tag, tag_run

    run_id = persist_records("runs.db", label="checkout")
    tag_run("runs.db", run_id, {"release": "2.4"})

    print(list_runs("runs.db", limit=5))
    print(search_runs_by_tag("runs.db", "release", "2.4"))
    slow = [record for record in fetch_run_records("runs.db", run_id) if record["response_time_ms"] > 1000]

The file has the tables ``load_density_runs`` and ``load_density_records``, so any SQLite tool can read it. Response
texts are not saved.

Using the records yourself
--------------------------

.. code-block:: python

    from je_load_density import test_record_instance

    for record in test_record_instance.error_record_list:
        print(record["name"], record["status_code"], record["error"])

``test_record_list`` holds the successes. The fields are ``Method``, ``test_url``, ``name``, ``status_code``,
``response_time_ms``, ``response_length``, ``error`` and ``start_time``, and ``text`` when it was kept.

Records in the common format
----------------------------

LoadDensity and APITestka can write their results in one format, so that load tests and functional tests can be stored
together. Give the test a context for it:

.. code-block:: python

    from je_load_density import start_test
    from je_load_density.utils.test_record.run_context import RunContext
    from je_load_density.utils.test_record.sqlite_persistence import persist_canonical_records

    context = RunContext(source="loaddensity", engine="asyncio", phase="load")
    start_test({"user": "http_user", "host": "https://api.example.com"}, engine="asyncio", run_context=context,
               tasks=[{"method": "get", "request_url": "/products"}])
    persist_canonical_records("results.db", context)

``context.to_json()`` returns the same records as text. Saving the same context twice does not duplicate them.
