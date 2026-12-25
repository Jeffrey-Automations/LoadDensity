Command line
============

``pip install je_load_density`` adds the command ``loaddensity``. ``python -m je_load_density`` does the same.

.. code-block:: bash

    loaddensity run smoke.json

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Command
     - What it does
   * - ``run FILE``
     - Runs an action file in JSON
   * - ``run-dir FOLDER``
     - Runs all ``.json`` files of a folder, one after the other
   * - ``run-str TEXT``
     - Runs JSON given as text
   * - ``init FOLDER``
     - Creates a folder with an example to start from
   * - ``bench URL``
     - Measures one address without an action file
   * - ``shell``
     - Opens a Python prompt with the package loaded as ``ld``
   * - ``serve``
     - Waits for action files sent over the network, see :doc:`../socket_server/socket_server_doc`

``loaddensity COMMAND --help`` lists the options. Two more programs are installed: ``loaddensity-mcp``
(:doc:`../mcp_claude/mcp_claude_doc`) and ``loaddensity-lsp`` (:doc:`../editor_integration/editor_integration_doc`).

Exit codes
----------

``run``, ``run-dir`` and ``run-str`` end with 0 when every command of the file succeeded, and with another number when one
failed. The commands after a failed one still run, so reports are written.

Failed requests alone do not count as a failure. Add ``LD_assert_sla`` to say how many are too many:

.. code-block:: json

    ["LD_assert_sla", {"rules": [{"type": "failure_rate", "value": 0.01}]}]

Measure one address
-------------------

.. code-block:: bash

    loaddensity bench https://api.example.com/health --users 20 --duration 30

The summary is printed as JSON. The exit code is 1 when the server cannot be reached or no request succeeded.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Meaning
   * - ``--users``, ``--duration``
     - How many users send requests, and for how many seconds
   * - ``--rps``
     - Start this many requests per second, however long the answers take. ``--users`` is then the most that may run at
       once.
   * - ``--method``, ``--body``
     - HTTP method and request body
   * - ``--http2``
     - Use HTTP/2; needs the extra ``http2``
   * - ``--max-in-flight``
     - The most requests under way at once
   * - ``--no-preflight``
     - Start without checking first that the server can be reached

Log
---

Warnings appear on the screen. Everything else goes to ``~/.je_load_density/logs/LoadDensity.log``; set
``LOAD_DENSITY_LOG_FILE`` for another place. Passwords and tokens are masked.
