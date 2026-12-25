Action files
============

An action file lists commands that run one after the other. It can be written by hand, saved from the desktop window or
made by an importer.

.. code-block:: json

    {"load_density": [
      ["LD_register_variables", {"variables": {"base": "https://api.example.com"}}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user"},
        "user_count": 20, "spawn_rate": 10, "test_time": 30,
        "tasks": [{"method": "get", "request_url": "${var.base}/health"}]
      }],
      ["LD_generate_summary_report", {"report_name": "smoke"}]
    ]}

.. code-block:: bash

    python -m je_load_density run smoke.json

Form
----

A command is a list: its name, and its parameters by name or in order. ``{"load_density": [...]}`` around the commands
is optional.

.. code-block:: json

    [
      ["LD_clear_records"],
      ["LD_persist_records", {"database_path": "runs.db", "label": "nightly"}],
      ["LD_persist_records", ["runs.db", "nightly"]]
    ]

:doc:`command_reference` lists all commands and their parameters. Besides them only 22 harmless Python functions such
as ``print`` and ``len`` can be called.

Every command runs, also after one that failed, so reports are written in any case. ``run`` exits with an error when a
command failed. In Python, ``execute_action`` returns a dictionary with the result or the error of each command.

A command cannot use the result of an earlier one. Commands that return data, such as ``LD_summary`` or
``LD_har_to_tasks``, are therefore meant for Python, the :doc:`control socket <../socket_server/socket_server_doc>`
and :doc:`MCP <../mcp_claude/mcp_claude_doc>`. Values that one request passes to the next are
:doc:`variables <../parameter_resolver/parameter_resolver_doc>`.

From Python
-----------

.. code-block:: python

    from je_load_density import execute_action, execute_files, get_dir_files_as_list, read_action_json

    execute_action(read_action_json("smoke.json"))
    execute_files(get_dir_files_as_list("load_tests"))      # every .json file below the folder

YAML and TOML
~~~~~~~~~~~~~

The command line reads JSON. In Python, action files can be YAML (extra ``yaml``) or TOML as well. The desktop window
runs JSON and YAML files.

.. code-block:: python

    from je_load_density import execute_action, read_action_yaml, write_action_yaml

    actions = read_action_yaml("smoke.yaml")
    write_action_yaml("copy.yaml", actions)
    execute_action(actions)

Commands of your own
--------------------

.. code-block:: python

    from je_load_density import add_command_to_executor, execute_action

    def warm_up(url: str) -> None:
        ...

    add_command_to_executor({"LD_warm_up": warm_up})
    execute_action([["LD_warm_up", {"url": "https://api.example.com"}]])

.. _package-gate-en:

Functions of a package
~~~~~~~~~~~~~~~~~~~~~~

``LD_add_package_to_executor`` turns the functions of an installed package into commands. A package can do anything,
so the program that runs the file decides which ones it may load, not the file itself:

.. code-block:: bash

    LOAD_DENSITY_ALLOWED_PACKAGES=my_utils,company.helpers python -m je_load_density run test.json

.. code-block:: python

    from je_load_density import executor

    executor.allow_packages("my_utils")

Either way includes the submodules. Every other package is refused before it is imported, and the command fails. The
variable is read once, at the start. ``executor.set_allow_arbitrary_packages(True)`` lifts the limit; use it only for
files you trust completely.

A function after a test
~~~~~~~~~~~~~~~~~~~~~~~

``callback_executor`` runs a function once a test or a report is done, and returns what the first one returned:

.. code-block:: python

    from je_load_density import callback_executor

    callback_executor.callback_function(
        trigger_function_name="user_test",
        callback_function=print,
        callback_function_param=["finished"],
        callback_param_method="args",
        user_detail_dict={"user": "fast_http_user", "host": "https://api.example.com"},
        user_count=10, spawn_rate=5, test_time=5,
        tasks=[{"method": "get", "request_url": "/health"}],
    )

The trigger is ``user_test`` or one of the ``LD_generate_...`` commands for HTML, JSON and XML.
