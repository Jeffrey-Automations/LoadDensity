安裝
====

LoadDensity 需要 Python 3.11 以上，可在 Windows、macOS 與 Linux 上執行。

.. code-block:: bash

    pip install je_load_density

這會安裝 `Locust <https://locust.io/>`_、``httpx``、``defusedxml`` 與 ``je_action_core``，足以測試 HTTP、
Server-Sent Events、SOAP、原始 socket、Consul、Vault 與 FCM，並產生所有純文字報告。

額外套件
--------

其他協定、指標匯出與視窗需要各自的用戶端函式庫，只安裝會用到的即可：

.. code-block:: bash

    pip install "je_load_density[redis,mqtt]"
    pip install "je_load_density[all]"

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - 額外套件
     - 用途
   * - ``gui``
     - 桌面視窗
   * - ``http2``
     - HTTP/2，以及 Apple 推播通知
   * - ``http3``、``websocket``、``grpc``、``thrift``
     - 網頁協定與 RPC
   * - ``amqp``、``kafka``、``mqtt``、``nats``、``pulsar``、``zmq``
     - 訊息代理
   * - ``sql``、``redis``、``memcached``、``mongo``、``cassandra``、``couchbase``、``elasticsearch``、``neo4j``、``etcd``
     - 資料庫。``${db...}`` 值與 fixture 也需要 ``sql``
   * - ``ldap``、``webpush``、``ftp``、``sftp``、``smtp``、``imap``
     - 目錄服務、網頁推播、檔案與郵件
   * - ``modbus``、``opcua``、``coap``、``snmp``
     - 裝置
   * - ``prometheus``、``opentelemetry``、``metrics``
     - 指標匯出；``metrics`` 包含前兩者
   * - ``datadog``
     - Datadog 追蹤。StatsD 指標不需要額外套件
   * - ``charts``、``pdf``
     - PNG 與 PDF 報告
   * - ``yaml``
     - YAML 格式的動作檔與 OpenAPI 描述
   * - ``faker``
     - 虛構資料 ``${faker...}``
   * - ``auth``
     - 以 RSA 金鑰簽署的 JWT
   * - ``reliability``
     - 結束殘留的測試程序
   * - ``aws``、``gcp``、``azure``、``cloud``
     - 在雲端啟動 worker；``cloud`` 包含前三者
   * - ``k8s``
     - ``deploy/k8s-operator`` 中的 Kubernetes operator
   * - ``mcp``
     - 沒有內容。MCP 伺服器不需要函式庫，保留名稱是為了相容舊指令
   * - ``all``
     - 以上全部

各使用者類型需要的額外套件見 :doc:`../user_types/user_type_reference`；有些只有其中一種引擎需要。

從原始碼安裝
------------

.. code-block:: bash

    git clone https://github.com/Jeffrey-Automations/LoadDensity.git
    cd LoadDensity
    pip install -e ".[all]"

確認安裝結果
------------

.. code-block:: bash

    python -m je_load_density --help
