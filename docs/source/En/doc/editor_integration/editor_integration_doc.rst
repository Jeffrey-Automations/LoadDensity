Editors and CI
==============

LoadDensity checks action files while you write them, before you commit them, and in the CI job that runs them.

GitHub Actions
--------------

.. code-block:: yaml

    name: load test
    on: [workflow_dispatch]
    jobs:
      smoke:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v7
          - uses: Jeffrey-Automations/LoadDensity@v0.0.86
            with:
              action-file: load_tests/smoke.json
              extras: http2

It installs Python and LoadDensity, checks the file, runs it, and marks failed requests on the job.

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Input
     - Default
     - Meaning
   * - ``action-file``
     - required
     - The file to run
   * - ``extras``
     - none
     - Extras to install, separated by commas
   * - ``fail-on-error``
     - ``true``
     - Fail the job as soon as one request failed. With ``false`` only failed commands count, such as ``LD_assert_sla``.
   * - ``python-version``
     - 3.11
     - Python to use
   * - ``pip-install-extra``
     - none
     - More packages to install

Other CI systems
----------------

Everywhere else three lines do the same, and the exit code decides:

.. code-block:: bash

    pip install je_load_density
    python -m je_load_density.tools.lint_files load_tests/smoke.json
    loaddensity run load_tests/smoke.json

``LD_generate_junit_report`` writes results that Jenkins and GitLab show. ``deploy/ci`` holds templates for Argo,
Buildkite, Drone, Spinnaker and Tekton.

Before a commit
---------------

.. code-block:: yaml

    # .pre-commit-config.yaml
    repos:
      - repo: https://github.com/Jeffrey-Automations/LoadDensity
        rev: v0.0.86
        hooks:
          - id: loaddensity-lint
            files: ^load_tests/.*\.json$

What the check finds
--------------------

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Rule
     - Severity
     - Finds
   * - ``invalid-shape``
     - error
     - Files that are not a list of commands
   * - ``unknown-command``
     - error
     - ``LD_...`` names that do not exist
   * - ``missing-tasks``
     - error
     - ``LD_start_test`` without ``tasks``
   * - ``hardcoded-url``
     - warning
     - Addresses written out in a task. Put the server into ``host`` or a variable, so that the file runs elsewhere too.
   * - ``oversize-body``
     - warning
     - Request bodies over 1 MiB

``lint_action_file("smoke.json")`` returns the same list in Python, and ``LD_format_action_file`` formats a file.

Visual Studio Code
------------------

The extension in ``editors/vscode`` completes command names and shows the findings while you type. It is not in the
marketplace, so build it once:

.. code-block:: bash

    cd editors/vscode
    npm install
    npm run package
    code --install-extension loaddensity-0.1.0.vsix

When LoadDensity is installed in a virtual environment, set ``loaddensity.python`` to the Python of that environment.

JetBrains and others
--------------------

``editors/jetbrains`` holds a plugin with an entry that runs the open action file. Any editor that supports the Language
Server Protocol can start ``loaddensity-lsp``.

For editors that know JSON Schema, write the schema to a file and assign it to your action files:

.. code-block:: json

    ["LD_export_schema", ["loaddensity-schema.json"]]
