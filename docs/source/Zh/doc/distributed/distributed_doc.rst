分散式 Master / Worker
======================

概觀
----

雲端 adapter 在聯絡 provider 前驗證 worker／資源設定。
``je_load_density.cloud.CloudLaunchError`` 保留先前接受的回應、失敗 worker 索引與失敗回應細節，
並串接 provider 例外。Fargate 拒絕部分失敗或格式錯誤的提交。Lambda 區分執行成功、Event 接受與
DryRun 驗證，保留 FunctionError payload 並關閉 payload stream。ACI 等待 provisioning，
回傳唯一 ``name``、``status="Succeeded"`` 與 ``resource_id``。
Cloud Run 每次刷新 credentials；parallelism 請設定於部署的 Job，執行覆寫支援 ``task_count``，
但拒絕 ``parallelism``。Launcher 不重試啟動，也不回滾已接受的資源。

必要契約測試使用可控 SDK double 與本機 HTTP；選用 cloud extra 測試另驗證官方 SDK serializer／stub，
不建立真實資源。接受啟動不代表 worker 已就緒或負載執行成功。

LoadDensity 透過 ``start_test`` / ``prepare_env`` 的 ``runner_mode`` 參數開放 Locust 的分散式 runner。三種模式：

* ``local`` — 單一程序（預設）。
* ``master`` — 協調 worker 群，可選擇啟動 Locust Web UI。
* ``worker`` — 加入 master 並執行指定的 user count。

Master
------

.. code-block:: python

    from je_load_density import start_test

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        runner_mode="master",
        master_bind_host="0.0.0.0",
        master_bind_port=5557,
        expected_workers=4,                # 等待 4 個 worker
        web_ui_dict={"host": "0.0.0.0", "port": 8089},
        user_count=400,
        spawn_rate=40,
        test_time=600,
        tasks=[...],
    )

Master 在 ramp 前等待健康且 ready 的 worker。設定包含 ``worker_startup_timeout``
（預設 60 秒）、``worker_heartbeat_interval``（5 秒）、``worker_lost_timeout``（15 秒）
與 ``worker_startup_policy``（``"fail"``）。人數不足時清理資源後拋出 ``TimeoutError``。
明確選擇 ``"degraded"`` 可接受不足的人數，但至少須有一個 ready worker，
即使 ``expected_workers=0`` 也適用。

每個節點須使用相同 heartbeat 設定；原生失聯偵測依 interval tick 判定。
Locust 在失聯／重連後重新分配虛擬使用者，所有 worker 失聯時終止執行。
master 結果包含 ``distributed_health``、觀測容量與受影響 ID。
有狀態流程可能重新開始；不重放請求。有限工作租約與 canonical worker record 彙整仍待實作。

``on_environment(env)`` 在執行執行緒、啟動前呼叫；``stop_requested()`` 可協作取消啟動、ramp 或執行，
callback 錯誤在清理後传回。``prepare_env`` 負責 runner／UI／RPC／輔助 task 的資源生命週期；
直接呼叫 ``create_env`` 的使用者須在完成後呼叫 ``cleanup_env(env)``。

Worker
------

於每個壓測節點執行：

.. code-block:: python

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        runner_mode="worker",
        master_host="10.0.0.10",
        master_port=5557,
        tasks=[...],
    )

Worker 不啟動 Web UI 並跳過本地 stats greenlet — 由 master 集中收集與發佈整體統計。

asyncio 引擎
------------

``engine="asyncio"`` 支援相同的模式、``expected_workers`` 與 ``worker_*`` 選項。每個節點執行同一份腳本：

.. code-block:: python

    start_test({"user": "http_user"}, 400, 40, 600, engine="asyncio", runner_mode="master",
               master_bind_host="0.0.0.0", expected_workers=4, tasks=[...])

    start_test({"user": "http_user"}, engine="asyncio", runner_mode="worker",
               master_host="10.0.0.10", tasks=[...])

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 選項
     - 意義
   * - ``cluster_token``
     - master 與 worker 共用的密鑰，預設讀取 ``LOAD_DENSITY_CLUSTER_TOKEN``。建議使用環境變數，
       避免寫進 action 檔。雙方互相證明知道密鑰，但不會傳送它。
   * - ``master_bind_host``、``master_bind_port``
     - 預設 ``127.0.0.1`` 與 ``5557``。非本機位址必須有密鑰；``*`` 監聽所有位址。
   * - ``master_host``、``master_port``
     - worker 連線的 master，預設 ``127.0.0.1`` 與 ``5557``，會持續嘗試到 ``worker_startup_timeout``。
   * - ``worker_id``
     - ``distributed_health`` 中的名稱，預設為主機名稱加上隨機字串。

連線沒有加密，請使用可信任的網路或通道。

* 時間、負載形狀與 ``users`` 的權重由 master 對全部 worker 一起套用，每一筆請求紀錄也會送回 master。
  因此 master 的報告、SLA 門檻、failure budget 與 dashboard 涵蓋整個測試。metrics exporter 在 worker 上執行。
  紀錄不會註明由哪個 worker 產生。
* 連線中斷，或超過 ``worker_lost_timeout`` 沒有回應的 worker 視為失聯，它的使用者會依生成速率在其他 worker 重新開始。
  worker 在連線中斷時，或經過該時間的三分之二仍無回應時，會先停止自己的使用者，避免負載加倍。
* 連線中斷的 worker 會以原名稱重新加入，並重送 master 尚未確認的紀錄；master 每筆只計算一次。最多保留 100,000 筆。
* 測試結束時，worker 有十秒送出最後的紀錄。結束時缺少 worker 或回報 ``missing_records``，
  ``distributed_health`` 為 ``degraded``。被強制終止的 worker 尚未送出的紀錄會遺失，``affected_workers`` 會列出它。
* 所有 worker 都失聯時，測試以錯誤結束，已收到的紀錄會保留。
* ``throttle`` 上限與 CSV 資料列以每個 worker 計算。``arrival_rate`` 只能用於本機執行，此引擎也沒有 Web UI。

提示
----

* 在防火牆開啟 master 的 ``master_bind_port``。Locust 預設埠 ``5557``。
* 僅在 master 對 worker 可達時用 ``master_bind_host="0.0.0.0"``；否則綁定私網 IP。
* Master 與 worker 的 user 模板（``http_user`` / ``fast_http_user`` / ...）需一致 — master 廣播 user class 名稱。
* 若用 ``${csv.X.col}`` 參數化 task，每個 worker 都需註冊相同 CSV 檔（不共享狀態）。
