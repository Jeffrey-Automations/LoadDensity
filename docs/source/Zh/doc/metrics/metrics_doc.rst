將指標送往其他系統
==================

匯出器會在測試期間將每筆請求的數據送往監控系統，方便與伺服器的數據對照。請在測試前啟動：

.. code-block:: json

    {"load_density": [
      ["LD_start_prometheus_exporter", {"port": 9646}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "tasks": [{"method": "get", "request_url": "/products"}]
      }],
      ["LD_stop_prometheus_exporter"]
    ]}

.. list-table::
   :header-rows: 1
   :widths: 40 18 42

   * - 命令
     - 額外套件
     - 送出內容
   * - ``LD_start_prometheus_exporter``
     - ``prometheus``
     - 計數器與直方圖，由 Prometheus 從 ``http://127.0.0.1:9646/metrics`` 收集
   * - ``LD_start_influxdb_sink``
     -
     - 每筆請求一個資料點，使用 UDP，或以 ``url`` 與 ``token`` 使用 HTTP
   * - ``LD_start_statsd_sink``
     -
     - 帶有 DogStatsD 標籤的計數與時間，使用 UDP 連接埠 8125
   * - ``LD_start_opentelemetry_exporter``
     - ``opentelemetry``
     - 以 OTLP/gRPC 傳送的 OpenTelemetry 指標
   * - ``LD_start_opentelemetry_tracing_exporter``
     - ``opentelemetry``
     - 每筆請求一個 OpenTelemetry span
   * - ``LD_start_datadog_apm_exporter``
     - ``datadog``
     - 每筆請求一個 Datadog span

每個命令都有以 ``LD_stop_`` 開頭的對應命令。位址與密鑰可以來自環境變數：

.. code-block:: json

    ["LD_start_influxdb_sink", {
      "transport": "http",
      "url": "https://influx.example.com/api/v2/write?org=load&bucket=load",
      "token": "${env.INFLUX_TOKEN}"
    }]

指標名稱
--------

.. list-table::
   :header-rows: 1
   :widths: 25 45 30

   * - 系統
     - 指標
     - 標籤
   * - Prometheus
     - ``loaddensity_requests_total``、``loaddensity_request_latency_ms``、``loaddensity_response_bytes``
     - ``request_type``、``name``、``outcome``\ （僅請求數）
   * - OpenTelemetry
     - ``loaddensity.requests``、``loaddensity.request.latency``、``loaddensity.response.size``
     - ``request_type``、``name``、``outcome``
   * - StatsD
     - ``loaddensity.requests``、``loaddensity.request.latency``、``loaddensity.response.size``
     - ``method``、``name``、``outcome``

``deploy/grafana`` 提供使用 Prometheus 指標的儀表板。

注意事項
--------

* 位址中含有識別碼時，請為任務設定 ``name``，否則每個識別碼都會成為一個獨立的指標。
* Prometheus 匯出器只在本機監聽。Prometheus 在其他機器上時，請將 ``addr`` 設為 ``0.0.0.0``，並只在可信任的網路中使用。
* 分散式測試的請求由 worker 送出，因此請在每個 worker 上啟動匯出器。
* 在 asyncio 引擎上，太慢的匯出器會遺失部分請求並記錄警告，但不會拖慢測試。

自訂匯出器
----------

.. code-block:: python

    from je_load_density.utils.metrics.request_events import request_events

    def on_request(name, response_time, exception, **_details):
        if exception is not None:
            print(name, response_time, exception)

    request_events.subscribe(on_request)

這個函式在兩個引擎上都會收到 Locust ``request`` 事件的參數。請接受 ``**_details``，因為之後的版本可能會增加參數。
