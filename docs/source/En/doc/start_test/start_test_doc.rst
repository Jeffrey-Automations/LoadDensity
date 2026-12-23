Running a test
==============

``LD_start_test`` in an action file and ``start_test`` in Python take the same settings.

.. code-block:: python

    from je_load_density import start_test

    result = start_test(
        {"user": "fast_http_user", "host": "https://api.example.com"},
        user_count=50,
        spawn_rate=10,
        test_time=60,
        engine="asyncio",
        tasks=[{"method": "get", "request_url": "/products"}],
    )

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Setting
     - Default
     - Meaning
   * - ``user_detail_dict``
     -
     - ``user`` names the user type, ``host`` the server, ``connection`` further connection settings. ``users`` lists
       several kinds of users instead, see :doc:`../scenarios/scenarios_doc`.
   * - ``user_count``
     - 50
     - How many users run at the same time
   * - ``spawn_rate``
     - 10
     - How many users start per second
   * - ``test_time``
     - 60
     - Seconds until the test ends. With ``null`` (``None``) a test on Locust runs until its load shape ends or it is
       stopped.
   * - ``tasks``
     -
     - What the users do, see :doc:`../scenarios/scenarios_doc`
   * - ``engine``
     - ``locust``
     - ``locust`` or ``asyncio``, see :doc:`../architecture/architecture_doc`
   * - ``variables``, ``csv_sources``, ``db_sources``
     -
     - Test data, see :doc:`../parameter_resolver/parameter_resolver_doc`
   * - ``load_shape``, ``shape_config``
     -
     - Change the number of users during the test, see :doc:`../load_shapes/load_shapes_doc`
   * - ``preflight``
     - false
     - Check first that the servers can be reached, see :doc:`../reliability/reliability_doc`
   * - ``fresh_records``
     - false
     - Forget the records of earlier tests in this process, so that reports cover this one only
   * - ``web_ui_dict``
     -
     - Locust: ``{"host": "127.0.0.1", "port": 8089}`` opens its web page while the test runs. Locust has no login by
       default, so keep the address local.
   * - ``http2``
     - false
     - HTTP/2 on the asyncio engine and for ``async_http_user``
   * - ``max_in_flight``
     -
     - asyncio: the most requests that may be under way at once
   * - ``runner_mode`` and others
     - ``local``
     - Several machines, see :doc:`../distributed/distributed_doc`

What comes back
---------------

``start_test`` returns when the test is over. The result repeats the settings. On the asyncio engine it also has the
``state`` and a ``summary``; on Locust call ``build_summary()``.

.. code-block:: python

    from je_load_density import build_summary

    summary = build_summary()
    print(summary["totals"]["failure_rate"], summary["latency_overall"]["p95_ms"])

The single requests are in the :doc:`test records <../test_record/test_record_doc>`, from which
:doc:`reports <../generate_report/generate_report_doc>` are made.

Several tests in one process add to the same records. Give the second one ``fresh_records`` or save the first with
``LD_persist_records`` when each needs a report of its own.

Stopping early
--------------

* Ctrl+C on the command line, or the stop button of the window.
* A guard that finds too many failures or too slow answers, see :doc:`../reliability/reliability_doc`.
* In Python, ``stop_requested``: a function that is asked again and again and ends the test when it returns true.

Inside an event loop
--------------------

``start_test`` starts an event loop of its own. In a program that has one already, wait for the asyncio engine:

.. code-block:: python

    import asyncio

    from je_load_density import run_async_load

    async def main() -> None:
        result = await run_async_load(
            [{"method": "get", "request_url": "/products"}],
            users=20,
            duration_seconds=30,
            base_url="https://api.example.com",
        )
        print(result["summary"]["totals"])

    asyncio.run(main())

``AsyncRunHandle`` takes the same arguments and has ``start()``, ``wait()``, ``stop()`` and ``snapshot()`` for programs
that watch a running test. Requests that are still under way when a test ends are cancelled and not recorded.

With your own Locust classes
----------------------------

``prepare_env`` runs any Locust user class with the same settings, records and reports; see the example in
:doc:`../user_types/user_types_doc`. ``create_env`` only builds the Locust environment, for programs that start and stop
it themselves.
