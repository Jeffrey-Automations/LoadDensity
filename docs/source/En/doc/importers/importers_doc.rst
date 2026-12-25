Import and record
=================

You do not have to write tasks by hand. LoadDensity turns recordings and files of other tools into action files.

.. code-block:: python

    from je_load_density import har_to_action_json, load_har, write_action_json

    action = har_to_action_json(
        load_har("session.har"),
        include=[r"^https://api\.example\.com/"],
        user_count=20, spawn_rate=5, test_time=120,
    )
    write_action_json("session.json", action)

.. code-block:: bash

    loaddensity run session.json

.. list-table::
   :header-rows: 1
   :widths: 25 35 40

   * - From
     - Functions
     - What is taken over
   * - Browser recording (HAR)
     - ``load_har``, ``har_to_action_json``
     - Requests with headers and body; the recorded status becomes an assertion
   * - Postman collection v2.1
     - ``load_postman_collection``, ``postman_to_action_json``
     - Requests of all folders. Scripts are left out.
   * - OpenAPI 3
     - ``generate_from_openapi``
     - One request per operation. ``{id}`` in a path becomes ``${var.id}``, whose value you give in ``variables``.
   * - curl commands
     - ``generate_from_curls``, ``curl_to_task``
     - Method, headers, body, login and cookies
   * - k6 script
     - ``load_k6_script``, ``k6_script_to_action_json``
     - Calls such as ``http.get(...)`` and their status checks. The script is not run, so loops, variables and functions
       are lost.
   * - JMeter plan (``.jmx``)
     - ``load_jmeter_jmx``, ``jmeter_to_action_json``
     - HTTP samplers with their headers. Timers, loops and thread groups are left out.

``..._to_tasks`` instead of ``..._to_action_json`` returns only the tasks. YAML files need the extra ``yaml``.

.. code-block:: python

    from je_load_density import generate_from_curls, generate_from_openapi, write_action_json

    write_action_json("api.json", generate_from_openapi(
        "openapi.yaml", base_url="https://staging.example.com", variables={"id": "42"}))

    write_action_json("login.json", generate_from_curls([
        "curl https://staging.example.com/login -H 'Content-Type: application/json' -d '{\"user\": \"ana\"}'",
    ]))

Before you run an import
------------------------

* **Remove secrets.** Recordings contain cookies, tokens and passwords as they were sent. Replace them with
  ``${env.NAME}``, or log in as in :doc:`../auth/auth_doc`.
* **Remove requests to others.** A recorded page also loads fonts, statistics and advertising. Keep only your own servers
  with ``include``.
* **Replace ids that change.** A recorded order number exists once. Take it from an earlier response with ``extract``, see
  :doc:`../assertions/assertions_doc`.
* **Give names** to requests whose address contains ids.

Record in the browser
---------------------

In the developer tools of Chrome, Edge or Firefox open the network tab, use the site, and save everything as a HAR file.

The extension in ``editors/chrome-extension`` does this with two buttons. It records all tabs, so close the others first.

A program can record as well. Start Chrome with ``--remote-debugging-port=9222`` and a profile of its own
(``--user-data-dir``), and install the extra ``websocket``:

.. code-block:: python

    from je_load_density import capture_cdp_to_har, cdp_discover_targets

    page = next(target for target in cdp_discover_targets() if target["type"] == "page")
    capture_cdp_to_har(page["webSocketDebuggerUrl"], "session.har", duration_seconds=60)

Record an app
-------------

`mitmproxy <https://mitmproxy.org>`_ records the traffic of phones and programs that use it as a proxy. Install it as a
program of its own, not next to LoadDensity:

.. code-block:: bash

    mitmproxy -s je_load_density/utils/recording/mitmproxy_addon.py \
        --set ld_har=session.har --set ld_filter=api\\.example\\.com

The file is written when mitmproxy ends.
