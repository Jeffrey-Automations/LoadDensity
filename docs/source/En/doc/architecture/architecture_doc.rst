How it works
============

.. mermaid::

    flowchart LR
      subgraph Input
        A["Action file"]
        P["Python"]
        G["Desktop window"]
        M["MCP or socket client"]
      end
      A & P & G & M --> S["start_test"]
      S --> E{"engine"}
      E --> L["Locust"]
      E --> N["asyncio"]
      L & N --> U["Users run their tasks"]
      U --> R["Test records"]
      U --> X["Metrics exporters"]
      R --> O["Reports, SLA rules, dashboard, saved runs"]

Terms
-----

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Term
     - Meaning
   * - User
     - A simulated client. It repeats its tasks until the test ends, and waits for each answer before it goes on.
   * - User type
     - The protocol a user speaks, for example ``fast_http_user`` or ``redis_user``. There are 41.
   * - Task
     - One step of a user, such as a request, written as a dictionary.
   * - Scenario
     - The tasks of a user and how it goes through them: in order, by weight, by condition or as a state machine.
   * - Engine
     - What runs the users: Locust or LoadDensity's own asyncio engine.
   * - Record
     - The outcome of one request. Reports and rules read the records.
   * - Command
     - A step of an action file, named ``LD_...``.

Choosing an engine
------------------

Locust is the default. ``"engine": "asyncio"`` in ``LD_start_test``, or ``engine="asyncio"`` in Python, selects the
other one. Both take the same tasks and run every user type.

.. list-table::
   :header-rows: 1
   :widths: 40 30 30

   * -
     - Locust
     - asyncio
   * - Load shapes ``stages``, ``spike``, ``soak``
     - yes
     - yes
   * - Constant arrival rate
     - no
     - yes
   * - Master and workers
     - yes
     - yes
   * - Locust's web page
     - yes
     - no
   * - Pause of a user after each pass through its tasks
     - 0.1 to 0.2 seconds
     - none; use ``think_time``
   * - Unknown fields and methods in a task
     - ignored
     - refused before the test starts
   * - Variables extracted by a user
     - kept per user for HTTP, shared by all users otherwise
     - kept per user
   * - Changes the running Python process
     - yes, gevent replaces sockets and threads
     - no

Use the asyncio engine for new tests unless you need Locust's web page or its plugins: it reports mistakes in tasks
before the test starts. Because its users do not pause, the same number of users sends far more requests than on Locust;
set a ``think_time`` when you compare the two. Do not use both in one process. Importing ``je_load_density`` does not load Locust; the first
test on Locust does.

What happens to a request
-------------------------

For every task a user

#. checks ``run_if`` and ``skip_if``,
#. waits for a free slot when the task has a ``throttle``,
#. fills in the ``${...}`` placeholders,
#. sends the request, and sends it again as ``retry`` allows,
#. checks the ``assertions`` and stores what ``extract`` finds,
#. waits for the ``think_time``.

The outcome goes to the test records, and at the same moment to the exporters, the dashboard and the guards that may
stop the test.

In the source tree
------------------

`architecture.md <https://github.com/Jeffrey-Automations/LoadDensity/blob/main/architecture.md>`_ describes the
modules, for people who change LoadDensity itself.
