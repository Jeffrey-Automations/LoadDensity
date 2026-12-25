規則與比較
==========

``LD_assert_sla`` 判斷一次執行是否達到要求。任何規則不成立時，命令列會傳回錯誤碼，CI 工作也會失敗。

.. code-block:: json

    ["LD_assert_sla", {"rules": [
      {"type": "failure_rate", "value": 0.01},
      {"type": "latency_p95", "value": 500},
      {"type": "latency_p99", "name": "checkout", "value": 1500},
      {"type": "requests", "op": "gte", "value": 10000}
    ]}]

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - ``type``
     - 意義
   * - ``latency_p50``、``latency_p90``、``latency_p95``、``latency_p99``
     - 該比例的請求在多少毫秒內得到回應
   * - ``latency_mean``
     - 平均毫秒數，必須指定 ``name``
   * - ``failure_rate``
     - 失敗請求的比例，從 0 到 1，只適用於整個測試
   * - ``requests``
     - 請求數；指定 ``name`` 時只計算成功的請求

``name`` 讓規則只套用到該名稱的請求。``op`` 可以是 ``lte``\ （不超過，預設）、``lt``、``gte`` 或 ``gt``。

請一律加上 ``requests`` 規則，因為沒有送出任何請求的測試，失敗率也是 0。

``LD_evaluate_sla`` 只傳回結果，不會失敗。要停止進行中的測試，請使用 :doc:`../reliability/reliability_doc` 的防護機制。

比較兩次執行
------------

以 ``LD_persist_records`` 儲存每次執行，再比較其中兩次：

.. code-block:: python

    from je_load_density import diff_runs, list_runs

    current, baseline = list_runs("runs.db", limit=2)
    report = diff_runs("runs.db", baseline["id"], current["id"], tolerance=0.10)
    for regression in report["regressions"]:
        print(regression["name"], regression["metrics"])

``regressions`` 會列出回應時間或失敗率增加超過容許值的名稱，以及先前沒有失敗、現在卻失敗的名稱。兩次執行本來就會有隨機差異，
因此請使用相同的機器、負載與時間，容許值先從 10 到 20 % 開始。

多次執行
--------

* ``trend_runs("runs.db", limit=10)`` 會依順序傳回最近幾次執行的數據。
* ``calibrate_sla("runs.db", runs_to_use=10, tolerance_pct=10)`` 會傳回這些執行都能通過的規則。使用前請先檢查：如果這些
  執行本來就慢，得到的規則也會過於寬鬆。

發布或退回
----------

``canary_verdict`` 會比較新版本與舊版本的摘要，回答 ``promote`` 或 ``rollback`` 並說明原因。

.. code-block:: python

    from je_load_density import build_summary, canary_verdict, start_test, test_record_instance

    def measure(host: str) -> dict:
        test_record_instance.clear_records()
        start_test({"user": "http_user", "host": host}, engine="asyncio", test_time=60,
                   tasks=[{"method": "get", "request_url": "/products"}])
        return build_summary()

    old = measure("https://stable.example.com")
    new = measure("https://canary.example.com")
    print(canary_verdict(old, new, [{"type": "failure_rate", "value": 0.01}], tolerance_pct=10))

找出原因
--------

``LD_cluster_errors`` 會將上次測試中只有數字或識別碼不同的失敗訊息歸為一組。

``build_root_cause_prompt`` 會將比較結果、上述分組與最近的 git 提交整理成給語言模型的文字。它不會送出任何內容；文字包含錯誤
訊息與提交標題，轉交前請先閱讀。
