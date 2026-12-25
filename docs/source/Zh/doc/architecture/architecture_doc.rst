運作方式
========

.. mermaid::

    flowchart LR
      subgraph 輸入
        A["動作檔"]
        P["Python"]
        G["桌面視窗"]
        M["MCP 或 socket 用戶端"]
      end
      A & P & G & M --> S["start_test"]
      S --> E{"引擎"}
      E --> L["Locust"]
      E --> N["asyncio"]
      L & N --> U["使用者執行任務"]
      U --> R["測試紀錄"]
      U --> X["指標匯出"]
      R --> O["報告、SLA 規則、儀表板、已儲存的執行"]

名詞
----

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - 名詞
     - 意義
   * - 使用者（user）
     - 模擬的用戶端。它會重複執行任務直到測試結束，並在收到回應後才進行下一步。
   * - 使用者類型（user type）
     - 使用者所用的協定，例如 ``fast_http_user`` 或 ``redis_user``，共 41 種。
   * - 任務（task）
     - 使用者的一個步驟，例如一個請求，以字典撰寫。
   * - 情境（scenario）
     - 使用者的任務與執行方式：依序、依權重、依條件，或狀態機。
   * - 引擎（engine）
     - 執行使用者的核心：Locust，或 LoadDensity 自己的 asyncio 引擎。
   * - 紀錄（record）
     - 一個請求的結果。報告與規則都讀取紀錄。
   * - 命令（command）
     - 動作檔中的一個步驟，名稱為 ``LD_...``。

選擇引擎
--------

預設是 Locust。在 ``LD_start_test`` 中加入 ``"engine": "asyncio"``，或在 Python 中使用 ``engine="asyncio"``，即可
選擇另一種。兩者的任務寫法相同，也都能執行所有使用者類型。

.. list-table::
   :header-rows: 1
   :widths: 40 30 30

   * -
     - Locust
     - asyncio
   * - 負載形狀 ``stages``、``spike``、``soak``
     - 有
     - 有
   * - 固定到達率
     - 沒有
     - 有
   * - master 與 worker
     - 有
     - 有
   * - Locust 網頁介面
     - 有
     - 沒有
   * - 使用者每輪任務後的停頓
     - 0.1 到 0.2 秒
     - 沒有，請使用 ``think_time``
   * - 任務中未知的欄位與方法
     - 忽略
     - 測試開始前拒絕
   * - 使用者擷取的變數
     - HTTP 為每位使用者各自保留，其他類型由所有使用者共用
     - 每位使用者各自保留
   * - 是否改變目前的 Python 程序
     - 會，gevent 會取代 socket 與執行緒
     - 不會

除非需要 Locust 的網頁介面或外掛，新的測試建議使用 asyncio 引擎，因為它會在測試開始前指出任務中的錯誤。它的使用者
不會停頓，因此相同人數送出的請求遠多於 Locust；要比較兩者時請設定 ``think_time``。不要在同一個程序中使用兩種引擎。匯入 ``je_load_density`` 不會載入 Locust，第一次以 Locust 執行測試時才會。

一個請求的過程
--------------

使用者對每個任務會

#. 檢查 ``run_if`` 與 ``skip_if``；
#. 任務設有 ``throttle`` 時，等待可用的名額；
#. 填入 ``${...}`` 佔位符；
#. 送出請求，並依 ``retry`` 的設定重送；
#. 檢查 ``assertions``，並儲存 ``extract`` 找到的值；
#. 等待 ``think_time``。

結果會寫入測試紀錄，並同時送到指標匯出、儀表板，以及可能停止測試的防護機制。

原始碼
------

`architecture.md <https://github.com/Jeffrey-Automations/LoadDensity/blob/main/architecture.md>`_ 說明各個模組，
供修改 LoadDensity 本身的人參考。
