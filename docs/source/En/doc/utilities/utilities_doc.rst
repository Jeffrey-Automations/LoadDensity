More tools
==========

Small helpers around a test. All of them can be imported from ``je_load_density``.

Test data
---------

``build_user_pool`` invents users, for example for a CSV file:

.. code-block:: python

    import csv

    from je_load_density import build_user_pool

    users = build_user_pool(500, overrides={"country": "TW"})
    with open("users.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, users[0].keys())
        writer.writeheader()
        writer.writerows(users)

``LD_apply_db_fixture`` runs SQL before a test. For clean-up afterwards use Python, where ``run_teardown`` runs even when
the test fails:

.. code-block:: python

    import os

    from je_load_density import apply_fixture, execute_files, run_teardown

    fixture = apply_fixture(
        os.environ["TEST_DATABASE_URL"],
        setup_sql=["INSERT INTO products (id, name) VALUES (1, 'book')"],
        teardown_sql=["DELETE FROM products WHERE id = 1"],
    )
    try:
        execute_files(["load.json"])
    finally:
        run_teardown(fixture)

Both need the extra ``sql``.

Personal data
-------------

``pii_scrub`` replaces e-mail addresses, card numbers and phone numbers in texts, lists and dictionaries. Use it on data that
you pass on. It finds common forms only, so look at the result.

.. code-block:: python

    from je_load_density import pii_scrub

    print(pii_scrub({"note": "call ana@example.com"}))

Many action files
-----------------

An action file can describe itself. ``index_catalog`` collects the descriptions of a folder, and ``search_catalog``
filters them.

.. code-block:: json

    {
      "metadata": {"name": "Checkout", "owner": "payments", "tags": ["nightly"], "description": "Cart to receipt"},
      "load_density": [["LD_summary"]]
    }

.. code-block:: python

    from je_load_density import index_catalog, search_catalog

    for entry in search_catalog(index_catalog(["load_tests"]), tag="nightly"):
        print(entry["path"], entry["owner"])

``loaddensity init my_project`` creates a folder with an example to start from.

Who ran what
------------

``LD_append_audit_entry`` adds a line with time, user and text to a log file. The user comes from ``LD_AUDIT_USER``.
Anybody who can write the file can change it, so it is a help for the memory and not a proof.

.. code-block:: json

    ["LD_append_audit_entry", {"log_path": "audit.log", "action": "load test on staging", "details": {"ticket": "OPS-12"}}]

Costs
-----

.. code-block:: json

    ["LD_generate_cost_report", {
      "duration_seconds": 1800, "workers": 4, "hourly_rate_usd": 0.17, "egress_gb": 12, "egress_rate_usd_per_gb": 0.09
    }]

The prices are examples. Take yours from the price list of your provider.

Look into LoadDensity itself
----------------------------

* ``loaddensity shell`` opens a Python prompt with the package loaded as ``ld``.
* ``profile_call(function)`` tells where a Python function spends its time, ``memory_snapshot(function)`` where it uses
  memory.
* ``start_leak_detector()`` takes samples of the memory while a long test runs; ``detect_growing_allocations()`` then
  lists the lines that kept growing.
