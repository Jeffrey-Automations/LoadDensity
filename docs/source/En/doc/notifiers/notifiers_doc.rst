Notifications
=============

These commands send the result of the last test to a chat or an on-call service.

.. code-block:: json

    ["LD_post_slack_summary", {"webhook_url": "${env.SLACK_WEBHOOK_URL}", "title": "Nightly load test"}]

.. list-table::
   :header-rows: 1
   :widths: 32 38 30

   * - Command
     - Needs
     - Sends
   * - ``LD_post_slack_summary``
     - ``webhook_url`` of an incoming webhook
     - Requests, failures, failure rate, 95th percentile
   * - ``LD_post_teams_summary``
     - ``webhook_url`` of a Teams webhook that accepts message cards
     - The same
   * - ``LD_post_pagerduty_event``
     - ``routing_key`` of an Events API v2 integration
     - An incident, with ``severity`` (``error``)
   * - ``LD_post_opsgenie_alert``
     - ``api_key``
     - An alert, with ``priority`` (``P3``)
   * - ``LD_post_gitlab_mr_summary``
     - ``project_id``, ``merge_request_iid``, ``token``
     - A note in a merge request with totals and names

Keep addresses and keys in environment variables, as above; a webhook address is a secret too. When a variable is
missing, nothing is sent and the error names it.

Only when something is wrong
----------------------------

The commands send every time. An action file cannot make them depend on the result, so do that in Python:

.. code-block:: python

    import os

    from je_load_density import evaluate_sla, post_pagerduty_event

    results = evaluate_sla([{"type": "failure_rate", "value": 0.01}])
    if not all(result["passed"] for result in results):
        post_pagerduty_event(os.environ["PAGERDUTY_ROUTING_KEY"], title="Checkout is failing under load")

A GitLab job
------------

.. code-block:: json

    ["LD_post_gitlab_mr_summary", {
      "project_id": "${env.CI_PROJECT_ID}",
      "merge_request_iid": "${env.CI_MERGE_REQUEST_IID}",
      "token": "${env.GITLAB_TOKEN}",
      "base_url": "${env.CI_API_V4_URL}"
    }]

The token needs the scope ``api``. GitLab sets the other variables in merge request pipelines.
