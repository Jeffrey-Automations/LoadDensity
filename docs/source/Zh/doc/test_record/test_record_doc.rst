紀錄與儲存的執行結果
====================

每個請求都會留下一筆紀錄，包含方法、位址、名稱、狀態、回應時間、大小、錯誤與開始時間。報告、摘要與 SLA 規則都以這些紀錄
產生。紀錄會留在記憶體中，直到程序結束或執行 ``LD_clear_records``。

保留多少內容
------------

預設會記錄每一筆請求，但只有失敗的請求會保留回應文字，最多 10,000 個字元。

.. code-block:: json

    ["LD_configure_records", {"response_bodies": "all", "max_body_chars": 2000, "max_records": 100000}]

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - 設定
     - 預設
     - 意義
   * - ``response_bodies``
     - ``failures``
     - ``none``、``failures`` 或 ``all``。只有設為 ``all`` 時，HTML 與 JSON 報告才能顯示成功請求的回應。
   * - ``max_body_chars``
     - 10000
     - 保留文字的最大長度，``null`` 表示不限制
   * - ``max_records``
     - ``null``
     - 只保留最新的這麼多筆成功紀錄，失敗紀錄也是相同數量

執行數小時的測試請設定 ``max_records``。總數、百分位數、SLA 規則與即時畫面仍會計算每一筆請求，百分位數與精確值的差距在
1 % 以內。逐筆列出請求的報告與儲存的執行結果，則只包含留下的紀錄。

紀錄包含伺服器回應的內容。如果回應中有個人資料，請勿分享以 ``all`` 產生的報告。

儲存執行結果
------------

``LD_persist_records`` 會將紀錄存成 SQLite 檔中的一次執行，檔案不存在時會自動建立。

.. code-block:: json

    ["LD_persist_records", {
      "database_path": "runs.db",
      "label": "checkout",
      "metadata": {"commit": "${env.GITHUB_SHA}"}
    }]

儲存的執行結果可以互相比較，見 :doc:`../sla/sla_doc`，也可以在 LoadDensity 的視窗中查看。在 Python 中：

.. code-block:: python

    from je_load_density import fetch_run_records, list_runs, persist_records, search_runs_by_tag, tag_run

    run_id = persist_records("runs.db", label="checkout")
    tag_run("runs.db", run_id, {"release": "2.4"})

    print(list_runs("runs.db", limit=5))
    print(search_runs_by_tag("runs.db", "release", "2.4"))
    slow = [record for record in fetch_run_records("runs.db", run_id) if record["response_time_ms"] > 1000]

檔案包含 ``load_density_runs`` 與 ``load_density_records`` 兩個資料表，任何 SQLite 工具都能讀取。回應文字不會儲存。

自行使用紀錄
------------

.. code-block:: python

    from je_load_density import test_record_instance

    for record in test_record_instance.error_record_list:
        print(record["name"], record["status_code"], record["error"])

``test_record_list`` 是成功的紀錄。欄位有 ``Method``、``test_url``、``name``、``status_code``、``response_time_ms``、
``response_length``、``error`` 與 ``start_time``；有保留回應時還有 ``text``。

共同格式的紀錄
--------------

LoadDensity 與 APITestka 可以用同一種格式輸出結果，讓負載測試與功能測試存放在一起。請為測試提供 context：

.. code-block:: python

    from je_load_density import start_test
    from je_load_density.utils.test_record.run_context import RunContext
    from je_load_density.utils.test_record.sqlite_persistence import persist_canonical_records

    context = RunContext(source="loaddensity", engine="asyncio", phase="load")
    start_test({"user": "http_user", "host": "https://api.example.com"}, engine="asyncio", run_context=context,
               tasks=[{"method": "get", "request_url": "/products"}])
    persist_canonical_records("results.db", context)

``context.to_json()`` 會以文字傳回相同的紀錄。重複儲存同一個 context 不會產生重複資料。
