通知
====

以下命令會將上次測試的結果送到聊天室或值班服務。

.. code-block:: json

    ["LD_post_slack_summary", {"webhook_url": "${env.SLACK_WEBHOOK_URL}", "title": "Nightly load test"}]

.. list-table::
   :header-rows: 1
   :widths: 32 38 30

   * - 命令
     - 需要
     - 送出內容
   * - ``LD_post_slack_summary``
     - incoming webhook 的 ``webhook_url``
     - 請求數、失敗數、失敗率、第 95 百分位數
   * - ``LD_post_teams_summary``
     - 接受 message card 的 Teams webhook 的 ``webhook_url``
     - 同上
   * - ``LD_post_pagerduty_event``
     - Events API v2 整合的 ``routing_key``
     - 一個事件，可設定 ``severity``\ （``error``）
   * - ``LD_post_opsgenie_alert``
     - ``api_key``
     - 一個警示，可設定 ``priority``\ （``P3``）
   * - ``LD_post_gitlab_mr_summary``
     - ``project_id``、``merge_request_iid``、``token``
     - 合併請求中的留言，包含總數與各名稱的數據

請如上例將位址與金鑰放在環境變數中，webhook 位址同樣是機密。變數不存在時不會送出任何內容，錯誤訊息會指出是哪一個變數。

只在有問題時通知
----------------

這些命令每次都會送出。動作檔無法依結果決定是否執行，請改用 Python：

.. code-block:: python

    import os

    from je_load_density import evaluate_sla, post_pagerduty_event

    results = evaluate_sla([{"type": "failure_rate", "value": 0.01}])
    if not all(result["passed"] for result in results):
        post_pagerduty_event(os.environ["PAGERDUTY_ROUTING_KEY"], title="Checkout is failing under load")

GitLab 工作
-----------

.. code-block:: json

    ["LD_post_gitlab_mr_summary", {
      "project_id": "${env.CI_PROJECT_ID}",
      "merge_request_iid": "${env.CI_MERGE_REQUEST_IID}",
      "token": "${env.GITLAB_TOKEN}",
      "base_url": "${env.CI_API_V4_URL}"
    }]

token 需要 ``api`` 權限範圍。其他變數由 GitLab 在合併請求 pipeline 中設定。
