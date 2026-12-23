Reports
=======

Reports are written from the records in memory, so their commands follow ``LD_start_test``.

.. code-block:: json

    {"load_density": [
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "tasks": [{"method": "get", "request_url": "/products"}]
      }],
      ["LD_generate_html_report", {"html_name": "load"}],
      ["LD_generate_summary_report", {"report_name": "load-summary"}],
      ["LD_generate_junit_report", {"report_name": "load-junit"}]
    ]}

.. list-table::
   :header-rows: 1
   :widths: 34 22 44

   * - Command
     - Files
     - For
   * - ``LD_generate_html_report``
     - ``.html``
     - Reading: figures, charts and the single requests
   * - ``LD_generate_markdown_report``
     - ``.md``
     - Pull requests and the page of a CI job
   * - ``LD_generate_pdf_report``
     - ``.pdf``
     - One page to hand on. Extra ``pdf``.
   * - ``LD_generate_summary_report``
     - ``.json``
     - Programs: totals and percentiles, overall and for each name
   * - ``LD_generate_csv_report``, ``LD_generate_excel_report``
     - ``.csv``, ``.xlsx``
     - Spreadsheets: one row per request
   * - ``LD_generate_json_report``, ``LD_generate_xml_report``
     - two files each
     - Programs: every request, successes and failures apart
   * - ``LD_generate_chart_report``
     - two ``.png``
     - Response times and requests per second over time. Extra ``charts``.
   * - ``LD_generate_histogram_report``
     - two ``.png``
     - How the response times are spread. Extra ``charts``.
   * - ``LD_generate_junit_report``
     - ``.xml``
     - Jenkins, GitLab and other CI systems
   * - ``LD_generate_allure_report``
     - a folder
     - Allure
   * - ``LD_generate_sarif_report``
     - ``.sarif.json``
     - Code scanning on GitHub: failures as findings
   * - ``LD_generate_service_map``
     - ``.json``
     - Which request followed which, as nodes and edges. Run it with one user.
   * - ``LD_generate_cost_report``
     - ``.json``
     - Cost of the machines and the traffic, from the prices you give
   * - ``LD_generate_cyclonedx_report``
     - ``.json``
     - The installed Python packages, for audits

The :doc:`command reference <../action_executor/command_reference>` lists the arguments. Names are given without the
ending. A report without any record is an error for HTML, JSON and XML.

When ``TEST_PIONEER_ARTIFACT_DIR`` is set, reports with a relative name go into that folder.

Results in a pull request
-------------------------

.. code-block:: json

    ["LD_generate_markdown_report", {
      "report_name": "load",
      "rules": [{"type": "latency_p95", "value": 500}],
      "github_step_summary": true
    }]

The report has the totals, the result of each rule, the 50 slowest names and the 10 most frequent errors.
``github_step_summary`` also shows it on the page of the GitHub job. A broken rule is only shown here;
``LD_assert_sla`` makes the run fail.

For GitLab, ``LD_post_gitlab_mr_summary`` writes the same into a merge request, see
:doc:`../notifiers/notifiers_doc`. ``LD_emit_github_annotations`` prints failures so that GitHub marks them on the job.

Reading the figures
-------------------

* ``p95_ms`` is the time within which 95 of 100 requests were answered. The figures of the whole test include failed
  requests, those of a single name only successful ones.
* The average hides slow requests. Judge by ``p95_ms`` or ``p99_ms``.
* In charts over time, each point covers one second.

Pass on a report for a limited time
-----------------------------------

``LD_issue_share_link`` signs an address with an end date. Your web server has to check it with ``verify_share_link``;
LoadDensity does not serve the files.

.. code-block:: json

    ["LD_issue_share_link", {
      "base_url": "https://reports.example.com/view",
      "report_path": "load.html",
      "secret": "${env.SHARE_LINK_SECRET}",
      "expires_in_seconds": 86400
    }]
