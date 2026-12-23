可靠度
======

概觀
----

六項可靠度控制讓 LoadDensity 能在 CI 無人值守跑而不變成「flake 工廠」:

* **自適應重試** — 指數退避 + 抖動 + per-error-class 預算;短暫抖動會
  自動回復,真正的 bug 立刻暴露。
* **失敗預算 / Circuit breaker** — 滑動視窗錯誤率;一旦回歸開始連鎖,
  整次測試會自我中止。
* **SLA guard** — 測試執行時每秒檢查 SLA 規則,持續破線就停止測試。
* **啟動前檢查** — 使用者啟動前先確認每個目標都連得上。
* **網路條件器** — per task 注入延遲 / 抖動 / 丟包,無需 kernel ``tc``
  或外部 proxy。
* **Process supervisor** — 殺死殭屍的 Locust / gevent worker,並對任意
  callable 套上硬牆鐘超時。

六者彼此獨立,任意搭配即可;皆位於
``je_load_density.utils.reliability``。

自適應重試
----------

``classify_error`` 將例外歸成三類:

* ``transient`` — 連線失敗、timeout、remote disconnect(預設預算 5)
* ``flaky`` — ``AssertionError``、``JSONDecodeError``(預設預算 2)
* ``permanent`` — 其餘(預算 0,立即丟出)

.. code-block:: python

    from je_load_density import AdaptiveRetryPolicy, run_with_retry

    policy = AdaptiveRetryPolicy(
        transient_budget=5, flaky_budget=2,
        base_delay=0.1, max_delay=2.0,
        backoff_factor=2.0, jitter=0.25,
    )
    run_with_retry(lambda: do_request(), policy=policy)

action JSON 內 per-task 宣告:

.. code-block:: json

    {"method": "post", "request_url": "${var.base}/x",
     "retry": {"transient": 3, "flaky": 1, "base_delay": 0.2}}

失敗預算
--------

.. code-block:: python

    from je_load_density import install_failure_budget

    budget = install_failure_budget(
        threshold=0.05,        # 錯誤率 > 5%
        window_seconds=30,     # ...近 30 秒內
        min_samples=50,        # ...且至少 50 筆請求
    )

預算被觸發時會停止執行中的測試。``start_test`` 清理後拋出
``CircuitOpenError``;之前的紀錄都會保留,所以動作檔照樣執行後面的報告
動作,CLI 則以非零狀態結束。預算在每次測試開始時重新計算,並持續安裝到
呼叫 ``uninstall_failure_budget()`` 為止。兩種引擎與所有 runner 模式都
適用;在 Locust master 上依據 worker 每三秒送回的統計判斷。

若傳入 ``runner_quit_callback``,每次測試只呼叫它一次,是否停止測試就由
它決定。``current_budget()`` 傳回目前安裝的預算供檢視。

SLA guard
---------

.. code-block:: python

    from je_load_density import install_sla_guard

    install_sla_guard(
        [{"type": "latency_p95", "value": 800},
         {"type": "failure_rate", "value": 0.02}],
        window_seconds=30,     # 判斷近 30 秒
        min_samples=50,        # ...且至少 50 筆請求
        grace_seconds=30,      # 忽略 ramp-up
        breaches=3,            # 連續 3 次檢查失敗才停止
    )

規則格式與 ``evaluate_sla`` 相同。``requests`` 規則會被拒絕,因為總數在
測試結束前無法判斷;``latency_mean`` 必須指定 ``name``,``failure_rate``
則不可指定。規則持續破線時,``start_test`` 拋出 ``SlaBreachError``。以
``uninstall_sla_guard()`` 移除。在 master 上,worker 的回報不會說明哪個
延遲屬於失敗的請求,因此 per-name 百分位數是近似值。

啟動前檢查
----------

``preflight`` 會在使用者啟動前先連線到每個目標一次,因此主機連不上時只會有
一個錯誤,而不是整次測試都是連線被拒:

.. code-block:: json

    ["LD_start_test", {"user_detail_dict": {"user": "fast_http_user"},
                       "preflight": true, "tasks": ["..."]}]

它會查詢主機名稱、開啟 TCP 連線,HTTPS 再進行 TLS 交握。憑證與 proxy 的處理
方式與所選 client 相同:Locust 的 ``fast_http_user`` 接受任何憑證且不使用
proxy,``"verify": false`` 也會照做;client 不檢查憑證時略過 TLS 交握。過程不送出 HTTP 請求。失敗時拋出
``PreflightError``,列出每個失敗的目標。

主機來自 CSV、資料庫列或先前的回應時會略過。若沒有任何目標可檢查,
``PreflightError`` 會要求明確指定目標;其他協定也以這種方式檢查:

.. code-block:: json

    {"preflight": {"targets": ["tcp://broker.example:1883"], "timeout": 10}}

``timeout`` 是每個目標的秒數,預設 5。分散式測試由每個 worker 從自己的機器
檢查,master 不檢查。

網路條件器
----------

per task 注入延遲 / 抖動 / 丟包;丟包以拋出 ``ConnectionError``
模擬(因此會被 retry 視為 transient)。

.. code-block:: python

    from je_load_density import install_network_conditioner

    install_network_conditioner(
        latency_ms=50, jitter_ms=20, loss_rate=0.01,
        name_filter="/checkout",   # 僅此 endpoint
    )

Process supervisor
------------------

.. code-block:: python

    from je_load_density import ProcessSupervisor, with_watchdog

    killed = ProcessSupervisor().kill_orphans()   # 需 psutil 軟相依

    result = with_watchdog(
        lambda: execute_action(action_json),
        timeout_seconds=600,
        on_timeout=lambda: print("dumping state…"),
    )

Action JSON 指令
----------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - 指令
     - 說明
   * - ``LD_install_failure_budget``
     - 訂閱 Locust request 事件,加入滑動視窗失敗預算
   * - ``LD_uninstall_failure_budget``
     - 卸除 listener
   * - ``LD_install_network_conditioner``
     - 設定全域延遲 / 抖動 / 丟包注入
   * - ``LD_uninstall_network_conditioner``
     - 卸除注入
