start_test 與 prepare_env
=========================

概觀
----

``start_test`` 是高層進入點，挑選 user 模板、種入參數解析器、請 ``prepare_env`` 以指定模式（local / master / worker）建立 Locust 環境。

簽章
----

.. code-block:: python

    from je_load_density import start_test

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        user_count=50,
        spawn_rate=10,
        test_time=60,
        web_ui_dict=None,                 # {"host": "...", "port": ...}
        runner_mode="local",              # "local" | "master" | "worker"
        master_bind_host="*",
        master_bind_port=5557,
        master_host="127.0.0.1",
        master_port=5557,
        expected_workers=0,
        tasks=...,
        variables={"host": "https://api.example.com"},
        csv_sources=[{"name": "users", "file_path": "users.csv"}],
    )

支援的 user 類型
----------------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ``user``
     - 模板
   * - ``http_user``
     - ``locust.HttpUser`` 封裝（以 ``requests`` 為底）。
   * - ``fast_http_user``
     - ``locust.FastHttpUser`` 封裝（以 ``geventhttpclient`` 為底）。
   * - ``websocket_user``
     - WebSocket 框架收送迴圈（lazy import ``websocket-client``）。
   * - ``grpc_user``
     - 對 operator 提供的 stub 進行 unary gRPC 呼叫。
   * - ``mqtt_user``
     - MQTT 發佈／訂閱迴圈。
   * - ``socket_user``
     - 原生 TCP / UDP 收送。

``user_detail_dict`` 中的 ``host``（或同名參數）是 ``http_user`` 與 ``fast_http_user`` 相對 URL 的主機，預設為 ``http://localhost``。

混合負載
--------

``users`` 可在一次測試中執行多種使用者，同一類型也可以有多組：

.. code-block:: json

    ["LD_start_test", {"user_count": 100, "test_time": 300, "user_detail_dict": {"users": [
      {"user": "http_user", "weight": 7, "host": "https://shop.example",
       "tasks": [{"method": "get", "request_url": "/search"}]},
      {"user": "http_user", "weight": 2, "host": "https://shop.example",
       "tasks": [{"method": "post", "request_url": "/checkout", "json": {"cart": 1}}]},
      {"user": "websocket_user", "weight": 1, "tasks": ["..."]}]}}]

``weight`` 為正整數，未指定時為 1；以 100 位使用者為例，上面會執行 70、20 與 10 位。項目可用的設定與單一使用者類型時的 ``start_test`` 相同，例如 ``tasks``、``host`` 或 ``connection``。直接給 ``start_test`` 的設定會套用到沒有自行指定的項目。``variables``、``csv_sources`` 與 ``db_sources`` 由所有使用者共用，因此不能寫在項目裡。

兩個引擎都支援混合負載；``arrival_rate`` 只接受一種使用者。分散式測試時，master 與 worker 要給相同的 ``users`` 清單，因為 Locust 以名稱對應各項目。

prepare_env
-----------

``prepare_env`` 是 ``start_test`` 之下的較低階 API。當你想自行整合至其他 runner 時較有用。

.. code-block:: python

    from je_load_density import prepare_env
    from je_load_density.wrapper.user_template.fast_http_user_template import (
        FastHttpUserWrapper, set_wrapper_fasthttp_user,
    )

    set_wrapper_fasthttp_user(
        {"user": "fast_http_user"},
        tasks=[{"method": "get", "request_url": "https://example.com/"}],
    )
    prepare_env(
        user_class=FastHttpUserWrapper,
        user_count=50,
        spawn_rate=10,
        test_time=60,
        runner_mode="local",
    )

分散式模式
----------

Master::

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        runner_mode="master",
        master_bind_host="0.0.0.0",
        master_bind_port=5557,
        expected_workers=4,
        user_count=200,
        spawn_rate=20,
        test_time=300,
        tasks=[...],
    )

Worker（在每個壓測節點執行，與 master 同網段）::

    start_test(
        user_detail_dict={"user": "fast_http_user"},
        runner_mode="worker",
        master_host="10.0.0.10",
        master_port=5557,
        tasks=[...],
    )

Master 在開始 ramp 前會等待 ``expected_workers`` 個 worker 註冊完成。Workers 加入 master 後，會依群集規模分擔 user count。

原生 asyncio HTTP
-----------------

公開 ``start_test`` 與 ``LD_start_test`` 可傳入 ``engine="asyncio"``；
預設仍為 Locust。現有 event loop 請用 ``await run_async_load(...)``。
套件及原生匯入不載入 Locust，也不修改 socket／TLS／threading。
Locust 會修改所處直譯器；之後執行原生 I/O 請用獨立行程，CLI bench
及桌面 supervisor 均提供此隔離。
支援請求參數、body、header、cookie、auth、redirect、五種 HTTP 斷言、
三種擷取、獨立使用者 session、四種情境模式、重試、
非同步 think time／token bucket、ramp 及 stages／spike／soak。
每位使用者重用 TLS／proxy client，憑證不修改其他使用者的 trust context。
自訂 SSLContext 請直接配置憑證並省略 cert／client_cert。
無效或未支援設定在請求前拒絕。``runner_mode`` 請見 :doc:`../distributed/distributed_doc`。
數量、速率、期間須為正數且有限，數量須為整數。

每一種使用者類型也都能在這個引擎執行。task 欄位、``host`` 與 ``connection`` 的用法與
Locust 相同。每位虛擬使用者有自己的連線：由 ``connect`` 步驟開啟，沒有這一步時由第一個需要
連線的步驟開啟；連線中斷後，下一個步驟會重新連線。缺少 client 函式庫時，會在測試開始前回報。
不同之處：

* ``grpc_user``、``ldap_user`` 與 ``cassandra_user``，以及 Windows 上的 ``zmq_user``，用執行緒
  等待。gevent 會取代執行緒，因此在匯入過 Locust 的行程中會直接拒絕執行。
* ``fuzz_http_user`` 送出的每個變體各計為一次請求。
* ``memcached_user`` 會等到值存入為止。在 Locust 上，``set`` 與 ``delete`` 不等伺服器回應就返回。
* ``mqtt_user`` 以 QoS 1 或 2 發布時，量測到最後一個確認為止。
* ``http3_user`` 會保留連線；在 Locust 上，每次請求都重新交握。
* ``amqp_user`` 可在 ``connect`` 或 ``connection`` 設定 ``"confirm": true``，發布會等到 broker
  收下訊息才算完成。
* ``sftp_user`` 只有在 ``known_hosts`` 指定檔案時才檢查伺服器金鑰。

``AsyncRunHandle`` 提供 awaitable ``start``／``wait`` 及 ``stop``／``snapshot``。
兩個引擎均支援 ``stop_requested`` 與 ``on_environment`` callback。
取消會關閉 task／client；worker／清理例外會向上傳遞。
每次回傳獨立 ``summary`` 可交給 SLA 評估，既有報告清單與選用 canonical
RunContext 仍相容。``requests`` 是成功次數，``summary.totals.requests``
是所有量測次數。HTTP 4xx／5xx 計為失敗，除非 status-code 斷言明確通過。

固定到達率負載
--------------

以使用者數量控制時，目標變慢就會收到較少的請求，看不出它如何承受穩定的
流量。asyncio 引擎可改為依速率啟動流程；一個流程是完整跑過一次 tasks，
或加權模式下抽選的一項：

.. code-block:: json

    {"engine": "asyncio", "user_count": 300, "test_time": 120,
     "load_shape": "arrival_rate",
     "shape_config": {"stages": [{"duration": 60, "rate": 100},
                                 {"duration": 60, "rate": 100}]}}

``shape_config`` 可為單一速率 ``{"rate": 100}``，或 ``stages``。每個 stage 從前一個
stage 的速率平均變化到自己的速率；第一個從 ``start_rate`` 開始，未指定時為 0。
最後一個 stage 結束或到達 ``test_time`` 時停止，以先到者為準。

``user_count`` 是同時忙碌的使用者上限，因此至少要是速率乘上回應秒數。
``spawn_rate`` 不使用。摘要會多一個 ``arrivals`` 項目：

* ``started`` — 已開始的流程。
* ``dropped`` — 該開始時所有使用者都忙碌的流程。這些不會送出，因此大於 0
  表示目標收到的量比要求的少。
* ``unfinished`` — 測試結束時被中斷的流程，其最後一個請求沒有紀錄。

Locust 的形狀只能設定使用者數量，因此 ``engine="locust"`` 會拒絕 ``arrival_rate``。

Canonical 分散式結果
--------------------

Master 從 ``je_load_density.utils.test_record.distributed_context`` 匯入
``DistributedRunContext`` 並傳入 ``run_context=DistributedRunContext()``，
每個 worker 設 ``distributed_records=True``。
Master 保留 worker 身分，整批驗證後才寫入，依 record ID 全域去重。
新接受的紀錄只寫入既有報告一次，診斷見 ``env.record_delivery.snapshot()``。

預設每批 100 筆／262144 bytes、每筆 65536 bytes、待送 1000 筆／4194304
bytes、重試間隔 0.1 秒，drain／terminal acknowledgement 各最多 2 秒。
可用 ``record_batch_size``、``record_batch_bytes``、``record_max_bytes``、
``record_max_pending``、``record_pending_bytes``、``record_flush_interval``、
``record_drain_timeout`` 調整。超額、重試衝突及最後傳送不完整均明確失敗。
資料留在記憶體直到匯出；持續使用者重新分配不重播請求、不搬移 session，
也不提供 finite shards／exactly-once 執行。
