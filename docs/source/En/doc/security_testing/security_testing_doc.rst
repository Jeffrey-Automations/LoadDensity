Security checks
===============

LoadDensity can send unusual requests and look for common weaknesses in the answers. This is a quick first look, not a
replacement for a security review.

.. warning::

   Use these functions only against systems that you own or that you have written permission to test. Many of them send
   requests that look like an attack, and some can disturb a service.

Look at an answer
-----------------

.. code-block:: python

    import httpx

    from je_load_density import run_owasp_checks

    response = httpx.get("https://staging.example.com/users/1", timeout=10)
    findings = run_owasp_checks(
        response_body=response.json(),
        headers=dict(response.headers),
        records=[],
        sensitive_fields=["password", "ssn"],
    )
    for finding in findings:
        print(finding)

It reports missing security headers, the fields you name, and text that looks like a key or token. ``records`` takes the
records of a test; ids that several users could read are reported then.

Unusual input
-------------

``expand_task_fuzz`` returns copies of a task with changed values: empty, very long, with special characters or with
fields missing. Run them and look for answers with status 500.

.. code-block:: python

    from je_load_density import expand_task_fuzz, start_test

    task = {"method": "post", "request_url": "/orders", "json": {"item": "book", "count": 1}}
    start_test({"user": "http_user", "host": "https://staging.example.com"}, user_count=1, spawn_rate=1, test_time=20,
               tasks=expand_task_fuzz(task, count=10))

Limits on requests
------------------

``probe_rate_limit`` sends a number of requests in a row and tells after how many the server refused them:

.. code-block:: json

    ["LD_probe_rate_limit", {"url": "https://staging.example.com/login", "method": "POST", "burst": 100}]

Prepared requests
-----------------

These functions only return data. Put it into tasks and assert that the server refuses it.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Command
     - Checks that the server
   * - ``LD_craft_jwt_attack_pack``
     - refuses tokens that are unsigned, expired or signed in the wrong way
   * - ``LD_graphql_attack_pack``
     - limits deep and repeated GraphQL queries, and hides its schema
   * - ``LD_render_ssrf_tasks``
     - does not fetch internal addresses given by a user
   * - ``LD_smuggling_attack_pack``
     - and its proxy agree on where a request ends. The payloads are raw HTTP for ``socket_user``. They can affect
       requests of other people on a shared proxy, so use a test system of your own.
