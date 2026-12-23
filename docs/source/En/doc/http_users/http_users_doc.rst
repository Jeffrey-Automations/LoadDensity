HTTP users
==========

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - User type
     - Client on Locust
   * - ``fast_http_user``
     - geventhttpclient. Sends the most requests per processor core and is the default.
   * - ``http_user``
     - requests
   * - ``async_http_user``
     - httpx

On the asyncio engine all three use httpx.

``host`` holds the start of the address. A ``request_url`` that is only a path is added to it, so
``http://api.example.com/v2`` and ``/orders`` give ``http://api.example.com/v2/orders``. A full address is used as it
is.

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
      "user_count": 50, "spawn_rate": 10, "test_time": 60,
      "tasks": [
        {"method": "post", "request_url": "/login", "json": {"email": "a@example.com", "password": "${env.PASSWORD}"},
         "extract": [{"var": "token", "from": "json_path", "path": "data.token", "required": true}]},
        {"method": "get", "request_url": "/profile", "name": "profile",
         "auth": {"type": "bearer", "token": "${var.token}"},
         "assertions": [{"type": "status_code", "value": 200}]}
      ]
    }]

Fields of a task
----------------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Meaning
   * - ``method``
     - ``get``, ``post``, ``put``, ``patch``, ``delete``, ``head`` or ``options``
   * - ``request_url``
     - Address or path. ``url`` is another name for it.
   * - ``name``
     - Name in reports. Without it every address counts as an endpoint of its own, so give one name to addresses that
       differ only in an id.
   * - ``params``
     - Query parameters
   * - ``headers``, ``cookies``
     - Sent with this request. Cookies that the server sets are kept per user.
   * - ``json``, ``data``, ``files``
     - Body: JSON, form fields or text, file upload
   * - ``auth``
     - ``{"type": "basic", "username": "...", "password": "..."}`` or ``{"type": "bearer", "token": "..."}``
   * - ``timeout``
     - Seconds until the request fails
   * - ``allow_redirects``
     - Whether to follow redirects. Default true.
   * - ``verify``
     - ``false`` accepts any certificate; a path names a CA file. ``fast_http_user`` on Locust checks certificates only
       when ``verify`` is set.
   * - ``cert``
     - Client certificate: one file, or a list of certificate and key. ``client_cert`` is another name for it.
   * - ``proxy``
     - Address of a proxy, on the asyncio engine and for ``async_http_user``
   * - ``assertions``, ``extract``
     - :doc:`../assertions/assertions_doc`
   * - ``weight``, ``run_if``, ``skip_if``, ``think_time``, ``throttle``, ``retry`` and others
     - :doc:`../scenarios/scenarios_doc`
   * - ``step_id``, ``scenario_id``
     - Your own ids for records in the common format, see :doc:`../test_record/test_record_doc`

A request fails when there is no answer, when an assertion does not hold, or when the status is 400 or more and no
``status_code`` assertion expects it.

HTTP/2 and HTTP/3
-----------------

HTTP/2 needs the ``http2`` extra. On the asyncio engine add ``"http2": true`` to ``LD_start_test``; on Locust use
``async_http_user`` with the same setting. HTTP/3 is a user type of its own, see ``http3_user`` in
:doc:`../user_types/user_type_reference`.

GraphQL
-------

A GraphQL request is a POST request. ``graphql_to_http_task`` writes the task:

.. code-block:: python

    from je_load_density import graphql_to_http_task, start_test

    task = graphql_to_http_task(
        "/graphql",
        "query Product($id: ID!) { product(id: $id) { name } }",
        variables={"id": "1"},
        operation_name="Product",
        assertions=[{"type": "json_path", "path": "data.product.name", "value": "Lamp"}],
    )
    start_test({"user": "fast_http_user", "host": "https://api.example.com"}, 10, 5, 30, tasks=[task])

GraphQL servers often answer 200 with an ``errors`` list, so check the data too. Subscriptions have the user type
``graphql_ws_user``.
