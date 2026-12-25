報告
====

報告以記憶體中的紀錄產生，因此命令要放在 ``LD_start_test`` 之後。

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

   * - 命令
     - 檔案
     - 用途
   * - ``LD_generate_html_report``
     - ``.html``
     - 閱讀：數據、圖表與每一筆請求
   * - ``LD_generate_markdown_report``
     - ``.md``
     - 合併請求與 CI 工作頁面
   * - ``LD_generate_pdf_report``
     - ``.pdf``
     - 單頁文件，方便轉交。需要額外套件 ``pdf``。
   * - ``LD_generate_summary_report``
     - ``.json``
     - 供程式使用：整體與各名稱的總數與百分位數
   * - ``LD_generate_csv_report``、``LD_generate_excel_report``
     - ``.csv``、``.xlsx``
     - 試算表：每筆請求一列
   * - ``LD_generate_json_report``、``LD_generate_xml_report``
     - 各兩個檔案
     - 供程式使用：所有請求，成功與失敗分開
   * - ``LD_generate_chart_report``
     - 兩個 ``.png``
     - 回應時間與每秒請求數的變化。需要額外套件 ``charts``。
   * - ``LD_generate_histogram_report``
     - 兩個 ``.png``
     - 回應時間的分布。需要額外套件 ``charts``。
   * - ``LD_generate_junit_report``
     - ``.xml``
     - Jenkins、GitLab 與其他 CI 系統
   * - ``LD_generate_allure_report``
     - 一個資料夾
     - Allure
   * - ``LD_generate_sarif_report``
     - ``.sarif.json``
     - GitHub 的程式碼掃描，將失敗列為發現項目
   * - ``LD_generate_service_map``
     - ``.json``
     - 請求的先後關係，以節點與連線表示。請以一位使用者執行。
   * - ``LD_generate_cost_report``
     - ``.json``
     - 依你提供的單價計算機器與流量的成本
   * - ``LD_generate_cyclonedx_report``
     - ``.json``
     - 已安裝的 Python 套件，供稽核使用

參數列在 :doc:`命令參考 <../action_executor/command_reference>`。名稱不需要加上副檔名。沒有任何紀錄時，HTML、JSON 與 XML
報告會產生錯誤。

設定 ``TEST_PIONEER_ARTIFACT_DIR`` 後，使用相對名稱的報告會寫入該資料夾。

在合併請求中顯示結果
--------------------

.. code-block:: json

    ["LD_generate_markdown_report", {
      "report_name": "load",
      "rules": [{"type": "latency_p95", "value": 500}],
      "github_step_summary": true
    }]

報告包含總數、每條規則的結果、最慢的 50 個名稱與最常見的 10 種錯誤。``github_step_summary`` 會同時顯示在 GitHub 工作頁面上。
這裡只會顯示違反的規則；要讓執行失敗，請使用 ``LD_assert_sla``。

GitLab 可用 ``LD_post_gitlab_mr_summary`` 將相同內容寫入合併請求，見 :doc:`../notifiers/notifiers_doc`。
``LD_emit_github_annotations`` 會輸出失敗項目，讓 GitHub 標示在工作上。

解讀數據
--------

* ``p95_ms`` 表示 100 筆請求中有 95 筆在這段時間內得到回應。整個測試的數據包含失敗的請求，單一名稱的數據只包含成功的
  請求。
* 平均值會掩蓋較慢的請求，請以 ``p95_ms`` 或 ``p99_ms`` 判斷。
* 隨時間變化的圖表中，每個點代表一秒。

限時分享報告
------------

``LD_issue_share_link`` 會簽署一個有期限的網址。你的網頁伺服器必須以 ``verify_share_link`` 驗證；LoadDensity 不提供檔案
服務。

.. code-block:: json

    ["LD_issue_share_link", {
      "base_url": "https://reports.example.com/view",
      "report_path": "load.html",
      "secret": "${env.SHARE_LINK_SECRET}",
      "expires_in_seconds": 86400
    }]
