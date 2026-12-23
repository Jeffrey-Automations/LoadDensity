AI assistants (MCP)
===================

LoadDensity is also a server for the `Model Context Protocol <https://modelcontextprotocol.io/>`_. Claude and other
assistants that speak it can then write and run tests and read the results. No extra package is needed.

.. code-block:: bash

    claude mcp add loaddensity -- loaddensity-mcp

That is the command for Claude Code. Other programs take a configuration such as this one:

.. code-block:: json

    {
      "mcpServers": {
        "loaddensity": {
          "command": "loaddensity-mcp",
          "env": {"JE_LOAD_DENSITY_MCP_ROOT": "/home/me/load-tests"}
        }
      }
    }

Then ask, for example: "Run 20 users against https://staging.example.com/health for 30 seconds and show me the slowest
requests."

Which files it may use
----------------------

The server reads and writes files only below ``JE_LOAD_DENSITY_MCP_ROOT``, or below the folder it was started in. Action
files that the assistant runs are ordinary action files, and their commands are not limited to that folder. Have your
program ask before it calls ``run_test`` and ``run_action_json``, because they send real load.

Tools
-----

All names start with ``load_density.``.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Tool
     - What it does
   * - ``run_test``
     - Runs one test
   * - ``run_action_json``
     - Runs an action file given as JSON
   * - ``list_executor_commands``
     - Lists all ``LD_...`` commands
   * - ``create_project``
     - Creates a folder with an example
   * - ``import_har``, ``generate_from_openapi``, ``generate_from_curls``
     - Turn a recording, an OpenAPI file or curl commands into an action file
   * - ``summary``
     - Returns totals and percentiles of the last test
   * - ``generate_reports``
     - Writes reports
   * - ``persist_records``, ``list_runs``, ``fetch_run``
     - Save a run and read saved runs
   * - ``clear_records``
     - Forgets the records before a new test
