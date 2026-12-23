即時頁面
========

LoadDensity 可以在瀏覽器中顯示執行中的測試，不需要額外套件。

.. code-block:: json

    {"load_density": [
      ["LD_start_dashboard", {"port": 8765}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "test_time": 300,
        "tasks": [{"method": "get", "request_url": "/products"}]
      }],
      ["LD_stop_dashboard"]
    ]}

測試執行時請開啟 http://127.0.0.1:8765。頁面會顯示測試狀態、總數、最近兩分鐘的回應時間與每秒請求數，以及各請求名稱的數據。

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - 設定
     - 預設
     - 意義
   * - ``host``、``port``
     - ``127.0.0.1``、8765
     - 提供頁面的位址
   * - ``refresh_seconds``
     - 1
     - 傳送數據的間隔
   * - ``window_seconds``
     - 10
     - 計算目前每秒請求數所用的時間範圍

頁面沒有登入機制，請維持在 ``127.0.0.1``，並透過 SSH 通道從其他機器連線：
``ssh -L 8765:127.0.0.1:8765 load-machine``。

分散式測試請在 master 上啟動。使用 Locust 時需要 ``distributed_records``。

供自己的程式使用
----------------

``/snapshot`` 以 JSON 傳回一次數據，``/events`` 則以 Server-Sent Events 持續傳送。

.. code-block:: json

    {
      "totals": {"requests": 1234, "successes": 1227, "failures": 7, "failure_rate": 0.0057},
      "latency_overall": {"p50_ms": 42.0, "p95_ms": 180.0},
      "rps": 41.3,
      "run": {"engine": "asyncio", "mode": "local", "state": "running", "target": "https://api.example.com",
              "users": 80, "target_users": 100, "elapsed_seconds": 61.2, "planned_seconds": 300}
    }

其中還有更多內容：各名稱的數據，以及供圖表使用的每秒資料。``run.state`` 可能是 ``starting``、``running``、``completed``、
``cancelled``、``aborted``\ （由防護機制停止）或 ``failed``。第一個測試開始前，``run`` 是 ``null``。
