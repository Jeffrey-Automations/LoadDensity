AI 助理（MCP）
==============

LoadDensity 也是 `Model Context Protocol <https://modelcontextprotocol.io/>`_ 的伺服器。Claude 與其他支援這項協定的助理
可以藉此撰寫與執行測試，並讀取結果。不需要額外套件。

.. code-block:: bash

    claude mcp add loaddensity -- loaddensity-mcp

以上是 Claude Code 的指令。其他程式則使用類似以下的設定：

.. code-block:: json

    {
      "mcpServers": {
        "loaddensity": {
          "command": "loaddensity-mcp",
          "env": {"JE_LOAD_DENSITY_MCP_ROOT": "/home/me/load-tests"}
        }
      }
    }

接著就可以提出要求，例如：「以 20 位使用者對 https://staging.example.com/health 測試 30 秒，並列出最慢的請求。」

可以使用哪些檔案
----------------

伺服器只會讀寫 ``JE_LOAD_DENSITY_MCP_ROOT`` 之下的檔案；沒有設定時，則是啟動時所在的資料夾。助理執行的是一般動作檔，其中的
命令不受這個資料夾限制。``run_test`` 與 ``run_action_json`` 會產生真正的負載，請讓你的程式在呼叫前先徵求同意。

工具
----

所有名稱都以 ``load_density.`` 開頭。

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - 工具
     - 作用
   * - ``run_test``
     - 執行一個測試
   * - ``run_action_json``
     - 執行以 JSON 提供的動作檔
   * - ``list_executor_commands``
     - 列出所有 ``LD_...`` 命令
   * - ``create_project``
     - 建立含有範例的資料夾
   * - ``import_har``、``generate_from_openapi``、``generate_from_curls``
     - 將錄製內容、OpenAPI 檔或 curl 指令轉換成動作檔
   * - ``summary``
     - 傳回上次測試的總數與百分位數
   * - ``generate_reports``
     - 產生報告
   * - ``persist_records``、``list_runs``、``fetch_run``
     - 儲存執行結果並讀取
   * - ``clear_records``
     - 在新測試之前清除紀錄
