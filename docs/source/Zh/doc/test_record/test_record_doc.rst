測試紀錄
========

概觀
----

``test_record_instance`` 為 Locust ``request`` hook 寫入的記憶體紀錄。所有報告產生器（HTML / JSON / XML / CSV / JUnit / summary）都從此物件讀取，SQLite 持久化 helper 將其寫入磁碟。

紀錄欄位
--------

每筆紀錄為 dict，欄位如下：

* ``Method`` — HTTP method 或協定標籤（``GET``、``POST``、``WS``、``GRPC``、``MQTT``、``TCP``、``UDP``）。
* ``test_url`` — 目標 URL 或位址。
* ``name`` — Locust 事件名（未指定時為 ``request_url``）。
* ``status_code`` — 回應 status（字串）或 ``None``。
* ``response_time_ms`` — Locust 回報的回應時間（ms）。
* ``response_length`` — 回應大小（bytes）。
* ``error`` — 成功為 ``None``；失敗為 exception 字串。
* ``start_time`` — Locust 開始這個請求的時間（epoch 秒），沒有時為 ``None``。成功與失敗分放兩個清單，需要請求順序的報表（service map、Allure）依它排序。
* ``text``、``content``、``headers`` — 有保留時的回應內容（見下節）；失敗只有 ``text``。

保留多少內容
------------

預設只保留失敗請求的回應內容，並截到 10,000 個字元。可在測試前變更：

.. code-block:: python

    from je_load_density import configure_records

    configure_records(
        response_bodies="all",   # "none"、"failures"（預設）或 "all"
        max_body_chars=2000,     # None 表示不截斷
        max_records=100_000,     # None（預設）保留每一筆
    )

或透過 executor::

    ["LD_configure_records", {"response_bodies": "all", "max_records": 100000}]

只有 ``"all"`` 時 HTML 與 JSON 報告才會顯示成功請求的內容。``max_records`` 只留最新的這麼多筆成功與同樣多筆失敗，供記憶體放不下的長時間測試使用。摘要、SLA gate 與即時畫面仍計入每一筆請求，百分位數與精確值相差 1% 以內；逐筆列出請求的報告與 ``LD_persist_records`` 只涵蓋留下來的紀錄，存入的 metadata 會有 ``dropped_records``。

清除
----

.. code-block:: python

    from je_load_density import test_record_instance
    test_record_instance.clear_records()

或透過 executor::

    ["LD_clear_records", {}]

清除之前，紀錄會累積同一行程中的所有測試，因此報告、``build_summary()`` 與
``LD_persist_records`` 都涵蓋全部測試。``start_test`` 傳入 ``fresh_records=True``
可在該次測試開始時清除::

    ["LD_start_test", {"user_detail_dict": {"user": "http_user"}, "fresh_records": true, "tasks": ["..."]}]

SQLite 持久化
-------------

見 :doc:`../sqlite_persistence/sqlite_persistence_doc`。

隔離的 canonical 執行紀錄
-------------------------

選用模組 ``utils.test_record.run_context`` 提供 ActionCore 的 ``RunContext`` 與
``use_run_context``。APITestka 的功能測試匯出相同格式的紀錄，兩個專案的結果可以一起保存與比較；
原紀錄清單與報表不變。
建立 context 時指定 ``source="loaddensity"``、``phase="load"`` 與引擎。
以 ``run_context=context`` 傳給 ``run_async_load`` 或 ``start_test``；Locust 將 context
綁定隔離的 environment 事件，greenlet 不依賴 ContextVar 繼承。
``context.to_json()`` 輸出 v1 紀錄，包含識別、數字／null 狀態碼與結構化錯誤。
預設不擷取完整內容；async 回傳摘要不納入前次呼叫的紀錄。

Canonical SQLite 匯出使用 `utils.test_record.sqlite_persistence` 的 `persist_canonical_records(database_path, context)` 與 `fetch_canonical_records(database_path, run_id)`。獨立的版本化表保留舊紀錄。寫入驗證 snapshot、去除同一 run 內相同 ID 重複項、拒絕衝突重送，失敗時回復整批；讀取重新驗證保存的紀錄。JSON 匯出為 `context.to_json()`。
