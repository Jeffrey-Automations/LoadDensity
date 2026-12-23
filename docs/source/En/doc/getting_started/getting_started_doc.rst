Getting started
===============

This page runs a first test in three ways: from the command line, from an action file and from Python. Test only
systems that you may put under load.

One address
-----------

.. code-block:: bash

    python -m je_load_density bench https://api.example.com/health --users 10 --duration 10

``bench`` first checks that the target answers, then sends requests with ten users for ten seconds and prints totals
and percentiles as JSON.

An action file
--------------

An action file is a list of commands. Save this as ``smoke.json``:

.. code-block:: json

    {"load_density": [
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "user_count": 20,
        "spawn_rate": 10,
        "test_time": 30,
        "tasks": [
          {"method": "get", "request_url": "/products"},
          {"method": "post", "request_url": "/cart", "json": {"product": 1},
           "assertions": [{"type": "status_code", "value": 201}]}
        ]
      }],
      ["LD_generate_html_report", {"html_name": "smoke"}],
      ["LD_assert_sla", {"rules": [{"type": "failure_rate", "value": 0.01},
                                   {"type": "latency_p95", "value": 500}]}]
    ]}

.. code-block:: bash

    python -m je_load_density run smoke.json

It starts 20 users, ten per second. Each repeats the two requests for 30 seconds. ``smoke.html`` then lists the
requests, and the command fails if more than 1 % of them failed or if the slowest 5 % took longer than 500 ms.

The same in Python
------------------

.. code-block:: python

    from je_load_density import assert_sla, generate_html_report, start_test

    start_test(
        {"user": "fast_http_user", "host": "https://api.example.com"},
        user_count=20,
        spawn_rate=10,
        test_time=30,
        tasks=[
            {"method": "get", "request_url": "/products"},
            {"method": "post", "request_url": "/cart", "json": {"product": 1},
             "assertions": [{"type": "status_code", "value": 201}]},
        ],
    )
    generate_html_report("smoke")
    assert_sla([{"type": "failure_rate", "value": 0.01}, {"type": "latency_p95", "value": 500}])

A project folder
----------------

.. code-block:: bash

    python -m je_load_density init ./load_tests

This creates ``LoadDensity/keyword`` with two action files and ``LoadDensity/executor`` with two scripts that run
them, one file or the whole folder.

Where to go next
----------------

* :doc:`../architecture/architecture_doc` explains the terms: engine, user, task, record.
* :doc:`../action_executor/action_executor_doc` covers action files.
* :doc:`../user_types/user_types_doc` lists the protocols other than HTTP.
* :doc:`../gui/gui_doc` shows the desktop window.
