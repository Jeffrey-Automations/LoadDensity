命令列
======

``pip install je_load_density`` 會安裝 ``loaddensity`` 指令，``python -m je_load_density`` 的作用相同。

.. code-block:: bash

    loaddensity run smoke.json

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 指令
     - 作用
   * - ``run FILE``
     - 執行 JSON 動作檔
   * - ``run-dir FOLDER``
     - 依序執行資料夾中所有 ``.json`` 檔
   * - ``run-str TEXT``
     - 執行以文字提供的 JSON
   * - ``init FOLDER``
     - 建立含有範例的資料夾，方便開始使用
   * - ``bench URL``
     - 不需要動作檔，直接測量一個位址
   * - ``shell``
     - 開啟 Python 互動環境，並以 ``ld`` 載入套件
   * - ``serve``
     - 等待從網路送來的動作檔，見 :doc:`../socket_server/socket_server_doc`

``loaddensity COMMAND --help`` 會列出選項。另外還會安裝兩個程式：``loaddensity-mcp``\ （:doc:`../mcp_claude/mcp_claude_doc`）
與 ``loaddensity-lsp``\ （:doc:`../editor_integration/editor_integration_doc`）。

結束代碼
--------

檔案中所有命令都成功時，``run``、``run-dir`` 與 ``run-str`` 的結束代碼是 0，任何命令失敗則是其他數字。失敗之後的命令仍會執行，
因此報告還是會產生。

只有請求失敗並不算失敗。請加上 ``LD_assert_sla``，說明多少失敗才算過多：

.. code-block:: json

    ["LD_assert_sla", {"rules": [{"type": "failure_rate", "value": 0.01}]}]

測量一個位址
------------

.. code-block:: bash

    loaddensity bench https://api.example.com/health --users 20 --duration 30

摘要會以 JSON 輸出。伺服器連不上，或沒有任何請求成功時，結束代碼是 1。

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 選項
     - 意義
   * - ``--users``、``--duration``
     - 送出請求的使用者人數與秒數
   * - ``--rps``
     - 每秒開始這麼多請求，不論回應需要多久。此時 ``--users`` 是同時進行的上限。
   * - ``--method``、``--body``
     - HTTP 方法與請求內容
   * - ``--http2``
     - 使用 HTTP/2，需要額外套件 ``http2``
   * - ``--max-in-flight``
     - 同時進行中的請求上限
   * - ``--no-preflight``
     - 不先檢查伺服器是否連得上，直接開始

紀錄檔
------

警告會顯示在畫面上，其他訊息寫入 ``~/.je_load_density/logs/LoadDensity.log``；可用 ``LOAD_DENSITY_LOG_FILE`` 指定其他位置。
密碼與 token 會被遮蔽。
