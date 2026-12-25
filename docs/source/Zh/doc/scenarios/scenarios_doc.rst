情境
====

情境決定使用者執行哪些任務、順序與速度。最簡單的情境是一份任務清單：使用者由頭到尾執行，然後重新開始。

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "http_user", "host": "https://shop.example.com"},
      "user_count": 50, "spawn_rate": 10, "test_time": 60,
      "tasks": {
        "mode": "weighted",
        "tasks": [
          {"method": "get", "request_url": "/", "weight": 6, "think_time": {"min": 1, "max": 3}},
          {"method": "get", "request_url": "/search?q=lamp", "weight": 3},
          {"method": "post", "request_url": "/cart", "json": {"product": 1}, "weight": 1}
        ]
      }
    }]

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - ``mode``
     - 使用者的行為
   * - ``sequence``
     - 依序執行所有任務。這是預設值，直接給清單時也是如此。
   * - ``weighted``
     - 每次隨機挑選一個任務。權重 6 的任務被選中的次數是權重 1 的六倍。
   * - ``conditional``
     - 與 ``sequence`` 相同。``run_if`` 與 ``skip_if`` 在所有模式中都有效。
   * - ``fsm``
     - 在狀態之間移動，見下文。

所有使用者類型的情境寫法都相同。

條件
----

``run_if`` 為真時才執行任務；``skip_if`` 為真時略過任務。

.. code-block:: json

    [
      {"method": "post", "request_url": "/login", "json": {"name": "load"},
       "extract": [{"var": "token", "from": "json_path", "path": "token"}],
       "skip_if": "${var.token}"},
      {"method": "get", "request_url": "/admin", "run_if": {"equals": ["${var.role}", "admin"]}},
      {"method": "get", "request_url": "/beta", "run_if": {"in": ["${var.region}", ["eu", "us"]]}}
    ]

條件可以是文字：空白、``0``、``no``、``none``、``null``、``false`` 或沒有內容的佔位符都算假。也可以是
``{"equals": [a, b]}``、``{"not_equals": [a, b]}``、``{"in": [a, list]}`` 或 ``{"truthy": a}``。

佔位符的內容都是文字，因此回應中的數字要與 ``"3"`` 比較，而不是 ``3``。

狀態機
------

使用 ``fsm`` 時，任務的結果決定下一步：

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "http_user", "host": "https://shop.example.com"},
      "tasks": {
        "mode": "fsm",
        "max_steps": 50,
        "tasks": [
          {"state": "login", "method": "post", "request_url": "/login",
           "transitions": {"success": "browse", "failure": "login"}, "max_visits": 3},
          {"state": "browse", "method": "get", "request_url": "/products",
           "transitions": {"success": "checkout"}},
          {"state": "checkout", "method": "post", "request_url": "/checkout"}
        ]
      }
    }]

* 使用者從第一個 ``state`` 開始，走完後重新開始。
* ``transitions`` 指定 ``success``、``failure`` 或 ``skipped``\ （條件使任務沒有執行）之後的狀態。``default`` 代表所有沒有
  列出的結果。
* 沒有下一個狀態、某個狀態將被進入超過 ``max_visits`` 次，或已執行 ``max_steps`` 個任務（預設 100）時，流程結束。
* 狀態名稱重複，或轉移到不存在的狀態，都會在測試開始前回報錯誤。

步調
----

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - 欄位
     - 意義
   * - ``think_time``
     - 任務後的停頓秒數：``2`` 或 ``{"min": 1, "max": 3}``
   * - ``throttle``
     - 所有使用者合計的上限：``{"rps": 20}``，使用者會依序等待。``key`` 相同的任務共用一個上限，數值也必須相同；沒有
       ``key`` 時以 ``name`` 為準。``burst`` 是停頓後可以同時送出的數量。分散式執行時，每個 worker 有自己的上限。

要讓整個測試維持固定速率，請使用負載形狀 ``arrival_rate``，見 :doc:`../load_shapes/load_shapes_doc`。

重試
----

.. code-block:: json

    {"method": "get", "request_url": "/report", "retry": {"transient": 3, "flaky": 1, "base_delay": 0.2}}

``retry`` 會重送失敗的請求。每次嘗試都會記錄，最後一次之後使用者會繼續進行。

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - 欄位
     - 預設
     - 意義
   * - ``transient``
     - 5
     - 連線問題或逾時後的重試次數
   * - ``flaky``
     - 2
     - 斷言不成立後的重試次數
   * - ``permanent``
     - 0
     - 其他錯誤後的重試次數，例如狀態碼在 400 以上
   * - ``base_delay``、``backoff_factor``、``max_delay``
     - 0.1、2、5
     - 第二次嘗試前的等待秒數、之後每次延長的倍數，以及最長等待秒數
   * - ``jitter``
     - 0.25
     - 等待時間隨機延長的最大比例

沒有 ``retry`` 時，失敗的請求只會被記錄。重試會讓已經有問題的系統承受更多負載，只有在真正的用戶端也會重試時才使用。

多種使用者
----------

``users`` 可在同一個測試中執行不同的使用者類型，或同一類型的不同任務：

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"users": [
        {"user": "http_user", "weight": 8, "host": "https://shop.example.com",
         "tasks": [{"method": "get", "request_url": "/products"}]},
        {"user": "redis_user", "weight": 2, "host": "redis://cache.example.com:6379/0",
         "tasks": [{"method": "get", "key": "stock"}]}
      ]},
      "user_count": 100, "spawn_rate": 20, "test_time": 60
    }]

100 位使用者中，80 位瀏覽商品，20 位讀取快取。每個項目可設定 ``user``、``weight``、``tasks``、``host`` 與
``connection``。變數與資料來源由所有使用者共用，因此要寫在 ``LD_start_test`` 本身。

以 Python 自訂情境
------------------

在 Locust 上，任何使用者類別都能以 ``prepare_env`` 執行，範例見 :doc:`../user_types/user_types_doc`。``task``、
``TaskSet`` 與 ``SequentialTaskSet`` 可從 ``je_load_density`` 匯入，它們就是 Locust 的類別。
