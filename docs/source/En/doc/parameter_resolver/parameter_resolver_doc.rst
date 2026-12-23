Variables and test data
=======================

Every text in a task may contain placeholders. They are filled in just before the step runs.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Placeholder
     - Value
   * - ``${var.name}``
     - A variable
   * - ``${session.name}``
     - A variable that was extracted with ``"scope": "session"``
   * - ``${env.NAME}``
     - An environment variable. The right place for passwords and tokens.
   * - ``${csv.users.email}``
     - Column ``email`` of the next row of the CSV source ``users``
   * - ``${db.users.email}``
     - The same for a database query (extra ``sql``)
   * - ``${faker.email}``
     - A made-up value from `Faker <https://faker.readthedocs.io/>`_ (extra ``faker``)
   * - ``${uuid()}``
     - A new UUID
   * - ``${now()}``
     - Local date and time
   * - ``${randint(1, 100)}``
     - A random whole number, both limits included

``${env...}`` and ``${var...}`` also work in ``host``, ``connection`` and the ``connection_string`` of a database
source. They are filled in once, when the test starts.

A placeholder without a value stays in the text as it is. Requests to an address that contains ``${`` are a sign of
that.

Variables
---------

.. code-block:: json

    {"load_density": [
      ["LD_register_variables", {"variables": {"tenant": "acme"}}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "variables": {"page": "1"},
        "csv_sources": [{"name": "users", "file_path": "users.csv"}],
        "tasks": [
          {"method": "post", "request_url": "/${var.tenant}/login",
           "json": {"email": "${csv.users.email}", "password": "${csv.users.password}"},
           "extract": [{"var": "token", "from": "json_path", "path": "token"}]},
          {"method": "get", "request_url": "/${var.tenant}/orders?page=${var.page}",
           "auth": {"type": "bearer", "token": "${var.token}"}}
        ]
      }]
    ]}

``variables``, ``csv_sources`` and ``db_sources`` of ``LD_start_test`` do the same as the commands
``LD_register_variables``, ``LD_register_csv_sources`` and ``LD_register_db_sources`` before it. Variables stay until
``LD_clear_resolver``.

A response sets a variable with ``extract``, see :doc:`../assertions/assertions_doc`. On the asyncio engine, and for
HTTP users on Locust, each user has variables of its own, so users do not overwrite each other's tokens. The other user
types on Locust share one set.

Rows from a file or database
----------------------------

A CSV file needs a header line. Rows are handed out one after the other to all users together:

* One step uses one row of a source, so e-mail and password in the example belong together.
* The next step takes the next row. To use the same row again, extract what you need or store it in a variable.
* After the last row it starts from the beginning. With ``"cycle": false`` the placeholders stay unfilled instead.
* A repeated request (``retry``) keeps its row.
* In distributed runs each worker reads its own copy from the start.

.. code-block:: json

    ["LD_register_db_source", {
      "name": "users",
      "connection_string": "postgresql+psycopg://load:${env.DB_PASSWORD}@db.example.com/shop",
      "query": "SELECT email, password FROM test_users"
    }]

The query runs once, when the source is registered.

Preparing a database
--------------------

``LD_apply_db_fixture`` runs SQL before a test. Cleaning up afterwards needs its result, so do this in Python:

.. code-block:: python

    from je_load_density import apply_fixture, run_teardown

    fixture = apply_fixture(
        "sqlite:///shop.db",
        setup_sql=["INSERT INTO users (email) VALUES ('load@example.com')"],
        teardown_sql=["DELETE FROM users WHERE email = 'load@example.com'"],
    )
    try:
        ...                                                 # run the test
    finally:
        run_teardown(fixture)

In Python
---------

.. code-block:: python

    from je_load_density import get_resolver, register_csv_source, register_variable, resolve, use_resolver

    register_variable("tenant", "acme")
    register_csv_source("users", "users.csv", cycle=False)
    print(resolve({"url": "/${var.tenant}"}))               # {'url': '/acme'}

    with use_resolver(get_resolver().fork()):               # changes in here stay in here
        register_variable("tenant", "other")
