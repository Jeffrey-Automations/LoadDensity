執行測試
========

動作檔中的 ``LD_start_test`` 與 Python 的 ``start_test`` 使用相同設定。

.. code-block:: python

    from je_load_density import start_test

    result = start_test(
        {"user": "fast_http_user", "host": "https://api.example.com"},
        user_count=50,
        spawn_rate=10,
        test_time=60,
        engine="asyncio",
        tasks=[{"method": "get", "request_url": "/products"}],
    )

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - 設定
     - 預設
     - 意義
   * - ``user_detail_dict``
     -
     - ``user`` 是使用者類型，``host`` 是伺服器，``connection`` 是其他連線設定。``users`` 可改為列出多種使用者，見
       :doc:`../scenarios/scenarios_doc`。
   * - ``user_count``
     - 50
     - 同時執行的使用者人數
   * - ``spawn_rate``
     - 10
     - 每秒啟動的使用者人數
   * - ``test_time``
     - 60
     - 測試秒數。在 Locust 上設為 ``null``\ （``None``）時，會執行到負載形狀結束或被停止為止。
   * - ``tasks``
     -
     - 使用者的行為，見 :doc:`../scenarios/scenarios_doc`
   * - ``engine``
     - ``locust``
     - ``locust`` 或 ``asyncio``，見 :doc:`../architecture/architecture_doc`
   * - ``variables``、``csv_sources``、``db_sources``
     -
     - 測試資料，見 :doc:`../parameter_resolver/parameter_resolver_doc`
   * - ``load_shape``、``shape_config``
     -
     - 在測試中改變使用者人數，見 :doc:`../load_shapes/load_shapes_doc`
   * - ``preflight``
     - false
     - 先檢查能否連上伺服器，見 :doc:`../reliability/reliability_doc`
   * - ``fresh_records``
     - false
     - 清除此程序中先前測試的紀錄，讓報告只包含這次測試
   * - ``web_ui_dict``
     -
     - Locust：``{"host": "127.0.0.1", "port": 8089}`` 會在測試期間開啟它的網頁介面。Locust 預設沒有登入機制，請只使用
       本機位址。
   * - ``http2``
     - false
     - 在 asyncio 引擎上與 ``async_http_user`` 使用 HTTP/2
   * - ``max_in_flight``
     -
     - asyncio：同時進行中的請求上限
   * - ``runner_mode`` 等
     - ``local``
     - 多台機器，見 :doc:`../distributed/distributed_doc`

傳回內容
--------

測試結束後 ``start_test`` 才會返回，結果包含原本的設定。asyncio 引擎還會提供 ``state`` 與 ``summary``；在 Locust 上請呼叫
``build_summary()``。

.. code-block:: python

    from je_load_density import build_summary

    summary = build_summary()
    print(summary["totals"]["failure_rate"], summary["latency_overall"]["p95_ms"])

每一筆請求都在 :doc:`測試紀錄 <../test_record/test_record_doc>` 中，:doc:`報告 <../generate_report/generate_report_doc>`
就是由紀錄產生的。

同一程序中的多個測試會累加在同一份紀錄。若各自需要獨立的報告，請在第二個測試使用 ``fresh_records``，或先以
``LD_persist_records`` 儲存第一個。

提前停止
--------

* 在命令列按 Ctrl+C，或按視窗的停止按鈕。
* 防護機制發現失敗太多或回應太慢，見 :doc:`../reliability/reliability_doc`。
* 在 Python 中使用 ``stop_requested``：這個函式會不斷被詢問，傳回真時測試就會結束。

在事件迴圈中執行
----------------

``start_test`` 會自行啟動事件迴圈。如果程式已有事件迴圈，請等待 asyncio 引擎：

.. code-block:: python

    import asyncio

    from je_load_density import run_async_load

    async def main() -> None:
        result = await run_async_load(
            [{"method": "get", "request_url": "/products"}],
            users=20,
            duration_seconds=30,
            base_url="https://api.example.com",
        )
        print(result["summary"]["totals"])

    asyncio.run(main())

``AsyncRunHandle`` 的參數相同，並提供 ``start()``、``wait()``、``stop()`` 與 ``snapshot()``，適合需要觀察測試進度的程式。
測試結束時仍在進行中的請求會被取消，不會留下紀錄。

使用自己的 Locust 類別
----------------------

``prepare_env`` 能以相同的設定、紀錄與報告執行任何 Locust 使用者類別，範例見 :doc:`../user_types/user_types_doc`。
``create_env`` 只建立 Locust 環境，供自行啟動與停止的程式使用。
