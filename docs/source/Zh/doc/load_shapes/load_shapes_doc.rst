負載形狀
========

沒有指定形狀時，使用者會以 ``spawn_rate`` 的速度啟動到 ``user_count`` 人，並維持到結束。負載形狀則會在測試期間改變負載。

``test_time`` 仍會結束測試，預設只有 60 秒，請設定得不短於形狀的長度。除了 ``arrival_rate`` 之外，不會使用
``user_count``。

階段
----

.. code-block:: json

    ["LD_start_test", {
      "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
      "tasks": [{"method": "get", "request_url": "/products"}],
      "test_time": 480,
      "load_shape": "stages",
      "shape_config": {"stages": [
        {"duration": 120, "users": 50, "spawn_rate": 5},
        {"duration": 300, "users": 200, "spawn_rate": 10},
        {"duration": 60, "users": 20, "spawn_rate": 10}
      ]}
    }]

每個階段持續 ``duration`` 秒，並逐漸調整到指定的 ``users`` 人數。

尖峰
----

先是一般負載，接著突然湧入，再回到一般負載，用來觀察系統能否恢復。

.. code-block:: json

    {"load_shape": "spike", "test_time": 150,
     "shape_config": {"baseline_users": 20, "spike_users": 400, "spawn_rate": 100,
                      "pre_seconds": 60, "spike_seconds": 30, "post_seconds": 60}}

長時間
------

長時間維持穩定負載，用來找出洩漏與逐漸變慢的問題。

.. code-block:: json

    {"load_shape": "soak", "test_time": 14520,
     "shape_config": {"users": 100, "spawn_rate": 10,
                      "ramp_seconds": 60, "hold_seconds": 14400, "cooldown_seconds": 60}}

長時間測試必須限制保留的紀錄才能節省記憶體，見 :doc:`../test_record/test_record_doc`。

.. list-table::
   :header-rows: 1
   :widths: 40 20 40

   * - 設定
     - 預設
     - 形狀
   * - ``pre_seconds``、``spike_seconds``、``post_seconds``
     - 各 30
     - ``spike``
   * - ``ramp_seconds``、``hold_seconds``、``cooldown_seconds``
     - 60、600、60
     - ``soak``
   * - ``spawn_rate``
     - 1、10、``users`` 的十分之一
     - ``stages``、``spike``、``soak``

固定到達率
----------

使用者收到回應後才會繼續。系統變慢時，送出的請求也會變少，因此看不出它能否應付持續湧入的訪客。``arrival_rate`` 則以固定
速率開始流程，不論回應需要多久。這個形狀需要 asyncio 引擎。

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "http_user", "host": "https://api.example.com"},
      "tasks": [{"method": "get", "request_url": "/products"}],
      "user_count": 300, "test_time": 180,
      "load_shape": "arrival_rate",
      "shape_config": {"stages": [{"duration": 60, "rate": 100}, {"duration": 120, "rate": 100}]}
    }]

一次流程是執行一輪任務，在 ``weighted`` 模式中則是一次抽選。``{"rate": 100}`` 會維持單一速率。每個階段會從前一個速率平穩
變化到自己的速率；第一個階段從 ``start_rate`` 開始，預設為 0。範例會在一分鐘內升到每秒 100 次流程，並維持兩分鐘。

``user_count`` 是同時進行的流程上限，必須大於速率乘以一次流程的秒數：每秒 100 次、每次 2 秒，就會有 200 位使用者忙碌。

``summary.arrivals`` 顯示是否維持了速率：

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - 項目
     - 意義
   * - ``started``
     - 已開始的流程
   * - ``dropped``
     - 應該開始但所有使用者都在忙碌的流程。它們沒有送出，代表系統承受的負載低於計畫：請提高 ``user_count``，或將它視為
       測試結果。
   * - ``unfinished``
     - 測試結束時被中斷的流程

找出極限
--------

``find_breaking_point`` 會尋找失敗率仍低於上限的最大使用者人數。每次測試都會將範圍減半，因此 1 到 1000 人約需十次測試。

.. code-block:: python

    from je_load_density import find_breaking_point, start_test

    def failure_rate(users: int) -> float:
        result = start_test(
            {"user": "http_user", "host": "https://api.example.com"}, users, users, 30, engine="asyncio",
            tasks=[{"method": "get", "request_url": "/products"}],
        )
        return result["summary"]["totals"]["failure_rate"]

    print(find_breaking_point(failure_rate, min_users=1, max_users=1000, failure_threshold=0.01))

``AutoTuner`` 以回應時間為目標進行相同的搜尋：``AutoTuner(target_p95_ms=300).run(iterations, measure_step)`` 會呼叫
``measure_step(users, spawn_rate, step_seconds)``，由它執行測試並傳回第 95 百分位數。
