情境模式
========

概觀
----

每種 user 類型的 tasks 都可包成情境物件，控制每個 tick *要跑哪些 task*，兩種引擎皆適用。支援四種模式，其他名稱在測試開始前就會被拒絕：

* ``sequence`` — 每個 task 依序執行（預設）。
* ``weighted`` — 每 tick 依 ``weight`` 加權挑一個。
* ``conditional`` — 以 ``run_if`` / ``skip_if`` 預測式（透過參數解析器評估）控制。
* ``fsm`` — 狀態機，由每一步的結果決定下一步。

格式
----

.. code-block:: json

    {
      "mode": "sequence",
      "tasks": [
        {"method": "get",  "request_url": "${var.base}/products"},
        {"method": "post", "request_url": "${var.base}/cart",
         "json": {"product_id": 1}}
      ]
    }

舊式 ``{"get": {...}}`` map 與裸列表也仍可用，runner 會 normalise 成 ``{"mode": "sequence", "tasks": [...]}``。

加權挑選
--------

每個 task 可帶正整數 ``weight``；runner 每 tick 挑一個，機率與 weight 成正比。未提供 ``weight`` 預設 1。

.. code-block:: json

    {
      "mode": "weighted",
      "tasks": [
        {"method": "get", "request_url": "/", "weight": 3},
        {"method": "get", "request_url": "/expensive", "weight": 1}
      ]
    }

條件流程
--------

``run_if`` 與 ``skip_if`` 皆使用相同預測式語言；``run_if`` 必須為真才執行該 task，``skip_if`` 必須為假才執行。

預測式
~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 形式
     - 意義
   * - ``true`` / ``false`` / int
     - 直接 truthy 檢查。
   * - ``"${var.x}"``
     - 解析占位符後 truthy 檢查。
   * - ``{"equals": [a, b]}``
     - 解析後 ``a == b``。
   * - ``{"not_equals": [a, b]}``
     - 解析後 ``a != b``。
   * - ``{"in": [needle, haystack]}``
     - ``needle in haystack``。
   * - ``{"truthy": value}``
     - 解析後 truthy 檢查。

範例
~~~~

.. code-block:: json

    {
      "mode": "sequence",
      "tasks": [
        {"method": "post", "request_url": "/login",
         "json": {"email": "${var.email}"},
         "extract": [{"var": "auth", "from": "json_path", "path": "token"}]},
        {"method": "get",  "request_url": "/profile",
         "headers": {"Authorization": "Bearer ${var.auth}"},
         "run_if": {"truthy": "${var.auth}"}},
        {"method": "post", "request_url": "/cart",
         "json": {"product_id": 1},
         "skip_if": {"equals": ["${var.tenant}", "internal"]}}
      ]
    }

狀態機
------

.. code-block:: json

    {
      "mode": "fsm",
      "max_steps": 50,
      "tasks": [
        {"state": "login", "method": "post", "request_url": "/login",
         "max_visits": 3,
         "transitions": {"success": "browse", "failure": "login"}},
        {"state": "browse", "method": "get", "request_url": "/products",
         "transitions": {"success": "checkout", "default": "login"}},
        {"state": "checkout", "method": "post", "request_url": "/checkout"}
      ]
    }

每個 task 都有唯一的 ``state``。使用者從第一個開始，執行 task 後依結果查 ``transitions``：

* ``success`` / ``failure`` — 該步驟最後一個請求（含重試）的結果。斷言失敗算失敗。
* ``skipped`` — ``run_if`` 或 ``skip_if`` 使 task 沒有執行。
* ``default`` — 結果沒有對應項目時使用。

轉移可以回到同一個狀態。遇到沒有對應轉移的狀態、下一個狀態在這次流程中已造訪 ``max_visits`` 次，或已執行 ``max_steps`` 步（預設 100）時，流程結束，下一個 tick 會開始新的流程。

缺少或重複的狀態名稱，以及指向未知狀態的轉移，在測試開始前就會被拒絕。

重試
----

task 的 ``retry`` 會重送失敗的請求，不論 client 是拋出例外，或像 Locust 的 client 那樣只回報錯誤。重送時沿用同一筆 CSV 與資料庫列。斷言失敗歸為 ``flaky``，HTTP 錯誤狀態碼歸為 ``permanent``；見 :doc:`../reliability/reliability_doc`。
