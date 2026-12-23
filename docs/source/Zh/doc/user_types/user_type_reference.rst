.. This page is written by scripts/docs_reference.py. Edit the texts in docs/reference instead.

使用者類型參考
==============

除了 HTTP 類型（見 :doc:`../http_users/http_users_doc`）以外，所有使用者類型的方法與欄位。共通的規則見 :doc:`user_types_doc`。

網頁協定與 RPC
--------------

.. _websocket_user-zh:

websocket_user
~~~~~~~~~~~~~~

每位使用者以一條連線交換 WebSocket 訊息。

- 額外套件：``websocket``
- 預設 ``host``：``ws://localhost``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟 socket；已連到相同 URL 時不重複開啟。
   * - ``send``
     - 送出 ``payload``。這是預設方法。
   * - ``recv``
     - 等待一則訊息。
   * - ``sendrecv``
     - 送出 ``payload``，再等待一則訊息。
   * - ``close``
     - 關閉 socket。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``request_url``
     - ``ws://`` 或 ``wss://`` 位址；後續步驟沿用最後一個。
   * - ``url``
     - ``request_url`` 的別名。
   * - ``payload``
     - 要送出的文字；非文字的值會以 JSON 送出。
   * - ``expect``
     - 收到的訊息必須包含的文字。

.. code-block:: json

    [{"method": "connect", "request_url": "wss://echo.example.com/socket"},
     {"method": "sendrecv", "payload": "{\"ping\": 1}", "expect": "ping"},
     {"method": "close"}]

在 asyncio 引擎上，伺服器關閉連線後，下一個步驟會開新連線；在 Locust 上不會。

.. _graphql_ws_user-zh:

graphql_ws_user
~~~~~~~~~~~~~~~

透過 WebSocket 執行 GraphQL 訂閱（``graphql-transport-ws``）。

- 額外套件：``websocket``
- 預設 ``host``：``ws://localhost/graphql``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟 socket 並等待伺服器接受連線。
   * - ``subscribe``
     - 訂閱並讀取 ``max_messages`` 則訊息；伺服器提前結束時會較少。
   * - ``complete``
     - 結束訂閱 ``id``。
   * - ``close``
     - 關閉 socket。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``url``
     - ``ws://`` 或 ``wss://`` 位址。
   * - ``protocol``
     - WebSocket 子協定，預設 ``graphql-transport-ws``。
   * - ``headers``
     - 握手時的標頭。
   * - ``init_payload``
     - ``connection_init`` 的內容，例如權杖。
   * - ``id``
     - 訂閱的識別碼，預設 ``1``。
   * - ``query``
     - 訂閱語句。``subscribe`` **必填**。
   * - ``variables``
     - 查詢變數。
   * - ``operation_name``
     - 要執行文件中的哪個操作。
   * - ``max_messages``
     - 要讀取的訊息數，預設 1。

.. code-block:: json

    [{"method": "connect", "url": "wss://api.example.com/graphql", "init_payload": {"token": "${env.TOKEN}"}},
     {"method": "subscribe", "id": "1", "query": "subscription { orderCreated { id } }", "max_messages": 3},
     {"method": "complete", "id": "1"},
     {"method": "close"}]

.. _sse_user-zh:

sse_user
~~~~~~~~

讀取 Server-Sent Events。

- 額外套件：不需要
- 預設 ``host``：``http://localhost``
- 預設 ``timeout``：30 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``open``
     - 開始讀取串流。
   * - ``connect``
     - 等同 ``open``。
   * - ``wait``
     - 讀取事件，直到某個事件的資料包含 ``expect``；沒有 ``expect`` 時，下一個事件就結束步驟。這是預設方法。
   * - ``close``
     - 停止讀取。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``headers``
     - 請求標頭。
   * - ``request_url``
     - 串流位址，預設為 ``host``。
   * - ``url``
     - ``request_url`` 的別名。
   * - ``expect``
     - 要等待的文字。

.. code-block:: json

    [{"method": "open", "request_url": "https://api.example.com/events"},
     {"method": "wait", "expect": "ready", "timeout": 5},
     {"method": "close"}]

.. _http3_user-zh:

http3_user
~~~~~~~~~~

透過 QUIC 傳送 HTTP/3 請求。

- 額外套件：``http3``
- 預設 ``host``：``https://127.0.0.1``
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``get``
     - 送出請求。這是預設方法。
   * - ``head``
     - 送出請求。
   * - ``options``
     - 送出請求。
   * - ``delete``
     - 送出請求。
   * - ``post``
     - 送出請求。
   * - ``put``
     - 送出請求。
   * - ``patch``
     - 送出請求。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``ca_file``
     - 要信任的 CA 憑證檔，用於使用私有憑證的伺服器。
   * - ``headers``
     - 請求標頭。
   * - ``request_url``
     - 請求的 URL；只有路徑時會接在 ``host`` 之後。``get``、``head``、``options``、``delete``、``post``、``put``、``patch`` **必填**。
   * - ``json``
     - 以 JSON 送出的內容。
   * - ``body``
     - 原樣送出的內容。
   * - ``expect_status``
     - 回應必須是的狀態碼。
   * - ``verify_mode``
     - ``0`` 表示接受任何憑證。

.. code-block:: json

    [{"method": "get", "request_url": "https://example.com/"},
     {"method": "post", "request_url": "https://example.com/orders", "json": {"item": 1}, "expect_status": 201}]

asyncio 引擎會保留使用者的連線；Locust 上每個請求都要重新握手。

.. _fuzz_http_user-zh:

fuzz_http_user
~~~~~~~~~~~~~~

傳送 HTTP 請求的變異版本，改動 ``json`` 與 ``params``。只能測試你有權攻擊的系統。

- 額外套件：不需要
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``get``
     - 送出變異版本。這是預設方法。
   * - ``head``
     - 送出變異版本。
   * - ``options``
     - 送出變異版本。
   * - ``delete``
     - 送出變異版本。
   * - ``post``
     - 送出變異版本。
   * - ``put``
     - 送出變異版本。
   * - ``patch``
     - 送出變異版本。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``headers``
     - 請求標頭。
   * - ``request_url``
     - 請求的 URL；只有路徑時會接在 ``host`` 之後。``get``、``post``、``put``、``patch``、``delete``、``head``、``options`` **必填**。
   * - ``params``
     - 查詢參數，會被變異。
   * - ``json``
     - JSON 內容，會被變異。
   * - ``fuzz_count``
     - 每個任務的變異數量，預設 5。

.. code-block:: json

    [{"method": "post", "request_url": "https://staging.example.com/login",
      "json": {"email": "a@example.com", "password": "x"}, "fuzz_count": 10}]

每個變異版本在結果中各算一筆請求。

.. _soap_user-zh:

soap_user
~~~~~~~~~

傳送 SOAP 封包。

- 額外套件：不需要
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``call``
     - 將 ``envelope`` 送到 ``endpoint``。這是預設方法。
   * - ``close``
     - 關閉 HTTP 連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``headers``
     - 請求標頭。
   * - ``endpoint``
     - 服務位址。``call`` **必填**。
   * - ``action``
     - ``SOAPAction`` 標頭的值，也是請求名稱。
   * - ``envelope``
     - 封包文字。
   * - ``content_type``
     - 預設 ``text/xml; charset=utf-8``。
   * - ``expect_contains``
     - 回應必須包含的文字。

.. code-block:: json

    [{"method": "call", "endpoint": "https://api.example.com/soap", "action": "urn:GetPrice",
      "envelope": "<soap:Envelope xmlns:soap=\"http://schemas.xmlsoap.org/soap/envelope/\"/>",
      "expect_contains": "PriceResult"}]

.. _grpc_user-zh:

grpc_user
~~~~~~~~~

透過你自己產生的 ``*_pb2`` 模組呼叫 gRPC 方法。

- 額外套件：``grpc``
- 預設 ``host``：``localhost:50051``
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``method``
     - stub 的方法，例如 ``SayHello``。**必填。**
   * - ``target``
     - 伺服器的 ``host:port``。
   * - ``host``
     - ``target`` 的別名。
   * - ``stub_path``
     - stub 類別的完整路徑。**必填。**
   * - ``request_path``
     - 請求訊息類別的完整路徑。**必填。**
   * - ``payload``
     - 請求訊息的欄位；用戶端串流時為欄位清單。
   * - ``metadata``
     - 中繼資料，可為對應或成對清單。
   * - ``rpc``
     - 哪一端使用串流：``unary``\ （預設）、``server_stream``、``client_stream`` 或 ``bidi_stream``。

.. code-block:: json

    [{"name": "say hello", "target": "localhost:50051", "method": "SayHello",
      "stub_path": "greeter_pb2_grpc.GreeterStub", "request_path": "greeter_pb2.HelloRequest",
      "payload": {"name": "world"}, "metadata": {"x-token": "abc"}}]

執行測試的環境必須能匯入這些模組。每個任務就是一次呼叫，沒有 ``connect`` 步驟。

.. _thrift_user-zh:

thrift_user
~~~~~~~~~~~

呼叫 Thrift 服務的函式；直接讀取 ``.thrift`` 檔，不需產生程式碼。

- 額外套件：``thrift``
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 讀取服務描述並連線。
   * - ``call``
     - 呼叫 ``function``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``thrift_file``
     - ``.thrift`` 檔案路徑。``connect`` **必填**。
   * - ``service``
     - 檔案中的服務名稱。``connect`` **必填**。
   * - ``port``
     - 預設 9090。
   * - ``function``
     - 要呼叫的函式。``call`` **必填**。
   * - ``args``
     - 位置引數。
   * - ``kwargs``
     - 具名引數。

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 9090, "thrift_file": "calc.thrift", "service": "Calculator"},
     {"method": "call", "function": "add", "args": [1, 2]}]

訊息代理
--------

.. _amqp_user-zh:

amqp_user
~~~~~~~~~

對 AMQP 0-9-1 佇列（例如 RabbitMQ）發布與讀取訊息。

- 額外套件：``amqp``
- 預設 ``host``：``amqp://127.0.0.1:5672/%2F``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``declare_queue``
     - ``queue`` 不存在時建立它。
   * - ``publish``
     - 發布 ``body``。
   * - ``consume``
     - 從 ``queue`` 取出最多 ``max_messages`` 則等待中的訊息。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``url``
     - ``amqp://user:password@host:port/vhost``。
   * - ``queue``
     - 佇列名稱。
   * - ``durable``
     - 佇列在代理重新啟動後仍保留。RabbitMQ 4 會拒絕既非 durable 也非 exclusive 的佇列。
   * - ``exclusive``
     - 只有這條連線能使用此佇列。
   * - ``auto_delete``
     - 最後一個消費者離開後刪除佇列。
   * - ``exchange``
     - 要發布的 exchange；預設直接送到名稱為 ``routing_key`` 的佇列。
   * - ``routing_key``
     - 路由鍵。
   * - ``body``
     - 訊息內容。
   * - ``max_messages``
     - 預設 1。
   * - ``auto_ack``
     - 取出訊息時不需確認，預設 true。
   * - ``confirm``
     - 放在 ``connect`` 或 ``connection``：代理收下訊息後，發布才算結束。只適用於 asyncio，Locust 會忽略。

.. code-block:: json

    [{"method": "connect", "url": "amqp://guest:guest@127.0.0.1:5672/%2F"},
     {"method": "declare_queue", "queue": "jobs", "durable": true},
     {"method": "publish", "routing_key": "jobs", "body": "hello"},
     {"method": "consume", "queue": "jobs"}]

.. _kafka_user-zh:

kafka_user
~~~~~~~~~~

對 Kafka 主題生產與消費訊息。

- 額外套件：``kafka``
- 預設 ``host``：``localhost:9092``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``produce``
     - 送出 ``value`` 並等待分割區 leader 收下。
   * - ``consume``
     - 讀取到包含 ``expect`` 的訊息為止；沒有 ``expect`` 時讀取一則。
   * - ``flush``
     - 送出等待中的訊息。
   * - ``close``
     - 中斷連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``topic``
     - 傳送或讀取的主題。``produce``、``consume`` **必填**。
   * - ``bootstrap_servers``
     - 代理的 ``host:port``。建議改用 ``user_detail_dict`` 的 ``host``，兩種引擎都適用。
   * - ``value``
     - 訊息內容。
   * - ``key``
     - 訊息的鍵。
   * - ``expect``
     - 要等待的文字。

.. code-block:: json

    [{"method": "produce", "topic": "events", "key": "session-1", "value": "hello"},
     {"method": "consume", "topic": "events", "timeout": 5}]

消費者從最新訊息開始讀取，所以某主題的第一個 ``consume`` 只看得到它開始之後產生的訊息。

.. _mqtt_user-zh:

mqtt_user
~~~~~~~~~

以 MQTT 3.1.1 發布與訂閱。

- 額外套件：``mqtt``\ （只有 Locust 需要）
- 預設 ``host``：``127.0.0.1:1883``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``publish``
     - 發布 ``payload``。``qos`` 為 1 或 2 時，asyncio 引擎的時間包含代理的確認。這是預設方法。
   * - ``disconnect``
     - 結束連線。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。
   * - ``subscribe``
     - 訂閱 ``topic``。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``username``
     - 登入名稱。
   * - ``password``
     - 登入密碼。
   * - ``topic``
     - 傳送或讀取的主題。``publish``、``subscribe`` **必填**。
   * - ``broker``
     - 代理的 ``host:port``。
   * - ``host``
     - ``broker`` 的別名。
   * - ``payload``
     - 訊息內容。
   * - ``qos``
     - 服務品質：0（預設）、1 或 2。
   * - ``retain``
     - 代理保留訊息給之後的訂閱者。
   * - ``client_id``
     - 預設為隨機名稱。
   * - ``keepalive``
     - 保持連線訊號的間隔秒數，預設 60。

.. code-block:: json

    [{"method": "connect", "broker": "127.0.0.1:1883"},
     {"method": "subscribe", "topic": "devices/#", "qos": 1},
     {"method": "publish", "topic": "devices/1/state", "payload": "on", "qos": 1},
     {"method": "disconnect"}]

.. _nats_user-zh:

nats_user
~~~~~~~~~

使用 NATS 主題（subject）。

- 額外套件：``nats``
- 預設 ``host``：``nats://127.0.0.1:4222``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``publish``
     - 發布 ``payload``；NATS 不會確認。
   * - ``subscribe``
     - 訂閱、讀取 ``max_messages`` 則後取消訂閱。
   * - ``request``
     - 送出 ``payload`` 並等待一個回覆。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``servers``
     - 伺服器位址清單。
   * - ``url``
     - 單一伺服器位址。
   * - ``subject``
     - 使用的 subject。``publish``、``subscribe``、``request`` **必填**。
   * - ``payload``
     - 訊息內容。
   * - ``max_messages``
     - 預設 1。

.. code-block:: json

    [{"method": "connect", "servers": ["nats://127.0.0.1:4222"]},
     {"method": "publish", "subject": "orders", "payload": "hello"},
     {"method": "request", "subject": "price", "payload": "sku-1", "timeout": 1}]

.. _pulsar_user-zh:

pulsar_user
~~~~~~~~~~~

對 Pulsar 主題生產與消費訊息。

- 額外套件：``pulsar``
- 預設 ``host``：``pulsar://127.0.0.1:6650``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``produce``
     - 送出 ``payload`` 並等待代理收下。
   * - ``consume``
     - 讀取並確認 ``max_messages`` 則訊息。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``topic``
     - 傳送或讀取的主題。``produce``、``consume`` **必填**。
   * - ``url``
     - ``pulsar://host:port``。
   * - ``payload``
     - 訊息內容。
   * - ``subscription``
     - 訂閱名稱，預設 ``default``。
   * - ``max_messages``
     - 預設 1。
   * - ``timeout_ms``
     - 每則訊息最多等待的毫秒數，預設 1000。

.. code-block:: json

    [{"method": "connect", "url": "pulsar://127.0.0.1:6650"},
     {"method": "produce", "topic": "events", "payload": "hello"},
     {"method": "consume", "topic": "events", "subscription": "load"}]

.. _zmq_user-zh:

zmq_user
~~~~~~~~

每位使用者使用一個 ZeroMQ socket。

- 額外套件：``zmq``
- 預設 ``host``：``tcp://127.0.0.1:5555``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 建立 socket 並連線；設定 ``bind`` 時改為繫結。
   * - ``send``
     - 送出 ``payload``。
   * - ``recv``
     - 等待一則訊息。
   * - ``subscribe``
     - 讓 ``SUB`` socket 訂閱 ``topic``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``endpoint``
     - 位址，例如 ``tcp://127.0.0.1:5555``。
   * - ``socket_type``
     - ``REQ``\ （預設）、``PUSH``、``SUB`` 等。
   * - ``bind``
     - 改為繫結而不是連線。
   * - ``payload``
     - 訊息內容。
   * - ``topic``
     - 要接收的訊息前綴；空字串表示全部。
   * - ``timeout_ms``
     - ``recv`` 等待的毫秒數，預設 1000。

.. code-block:: json

    [{"method": "connect", "socket_type": "REQ", "endpoint": "tcp://127.0.0.1:5555"},
     {"method": "send", "payload": "hello"},
     {"method": "recv", "timeout_ms": 1000}]

資料庫與儲存服務
----------------

.. _sql_user-zh:

sql_user
~~~~~~~~

透過 SQLAlchemy 執行 SQL 陳述式。

- 額外套件：``sql``
- 預設 ``host``：``sqlite:///:memory:``
- 預設 ``timeout``：30 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``execute``
     - 執行 ``sql`` 並讀取所有資料列。這是預設方法。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``connection_string``
     - 資料庫 URL。建議改用 ``user_detail_dict`` 的 ``host``，兩種引擎都適用。
   * - ``sql``
     - 陳述式，參數寫成 ``:name``。``execute`` **必填**。
   * - ``params``
     - 參數值。
   * - ``expect_rows``
     - 陳述式必須傳回或變更的列數。

.. code-block:: json

    [{"method": "execute", "sql": "SELECT id FROM users WHERE email = :email",
      "params": {"email": "a@example.com"}, "expect_rows": 1, "name": "find user"}]

陳述式不會提交，因此變更會復原。資料庫驅動程式需另外安裝；在 asyncio 引擎上，未指定驅動程式的 URL 會使用 ``aiosqlite``、``asyncpg`` 或 ``aiomysql``。

.. _redis_user-zh:

redis_user
~~~~~~~~~~

傳送 Redis 指令。

- 額外套件：``redis``
- 預設 ``host``：``redis://127.0.0.1:6379/0``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``get``
     - 讀取 ``key``。
   * - ``set``
     - 儲存 ``value``。
   * - ``incr``
     - 將 ``key`` 加一。
   * - ``lpush``
     - 將 ``value`` 放到清單 ``key`` 的前端。
   * - ``rpop``
     - 取出清單 ``key`` 的最後一個值。
   * - ``delete``
     - 刪除 ``key``。
   * - ``exists``
     - 檢查 ``key`` 是否存在。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``key``
     - 項目的鍵。**必填。**
   * - ``url``
     - ``redis://host:port/database``，放在 ``connection`` 或以 ``host`` 指定。
   * - ``value``
     - 要儲存的值。
   * - ``expect``
     - 指令必須傳回的結果，以文字比較。

.. code-block:: json

    [{"method": "set", "key": "greeting", "value": "hello"},
     {"method": "get", "key": "greeting", "expect": "hello"}]

.. _memcached_user-zh:

memcached_user
~~~~~~~~~~~~~~

讀寫 memcached 的鍵。

- 額外套件：``memcached``\ （只有 Locust 需要）
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``set``
     - 儲存 ``value``；在 Locust 上，步驟不會等到儲存完成。
   * - ``get``
     - 讀取 ``key``；鍵不存在不算失敗。
   * - ``delete``
     - 刪除 ``key``；在 Locust 上，步驟不會等待回覆。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``key``
     - 項目的鍵。``set``、``get``、``delete`` **必填**。
   * - ``port``
     - 預設 11211。
   * - ``value``
     - 要儲存的值。
   * - ``expire``
     - 多少秒後丟棄該值；預設 0 表示保留。只適用於 asyncio，Locust 會忽略。

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 11211},
     {"method": "set", "key": "greeting", "value": "hello"},
     {"method": "get", "key": "greeting"}]

.. _mongo_user-zh:

mongo_user
~~~~~~~~~~

讀寫 MongoDB 文件。

- 額外套件：``mongo``
- 預設 ``host``：``mongodb://127.0.0.1:27017``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``find_one``
     - 讀取一份文件。
   * - ``find``
     - 讀取符合的文件。
   * - ``insert_one``
     - 儲存 ``document``。
   * - ``update_one``
     - 變更一份文件。
   * - ``delete_one``
     - 刪除一份文件。
   * - ``count``
     - 計算符合的文件數。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``uri``
     - ``mongodb://host:port``，放在 ``connection`` 或以 ``host`` 指定。
   * - ``timeout_ms``
     - 放在 ``connection``：尋找伺服器的毫秒數，預設 5000。
   * - ``database``
     - 預設 ``test``。
   * - ``collection``
     - 預設 ``default``。
   * - ``filter``
     - 要使用哪些文件。
   * - ``document``
     - 要儲存的文件。
   * - ``update``
     - 更新運算子，例如 ``{"$set": {"seen": true}}``。
   * - ``limit``
     - ``find`` 最多讀取的文件數；預設 0 表示全部。
   * - ``expect_min``
     - 步驟至少要找到的文件數。

.. code-block:: json

    [{"method": "insert_one", "database": "shop", "collection": "orders", "document": {"item": 1}},
     {"method": "count", "database": "shop", "collection": "orders", "filter": {"item": 1}, "expect_min": 1}]

.. _cassandra_user-zh:

cassandra_user
~~~~~~~~~~~~~~

在 Cassandra 或 ScyllaDB 上執行 CQL。

- 額外套件：``cassandra``
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：10 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``execute``
     - 執行 ``cql`` 並讀取所有資料列。這是預設方法。
   * - ``shutdown``
     - 等同 ``close``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``contact_points``
     - 最先連線的節點清單。
   * - ``port``
     - 預設 9042。
   * - ``keyspace``
     - 使用的 keyspace。
   * - ``cql``
     - 陳述式，參數寫成 ``%s``。``execute`` **必填**。
   * - ``parameters``
     - 參數值。

.. code-block:: json

    [{"method": "connect", "contact_points": ["127.0.0.1"], "keyspace": "shop"},
     {"method": "execute", "cql": "SELECT * FROM orders WHERE id = %s", "parameters": [1]}]

.. _couchbase_user-zh:

couchbase_user
~~~~~~~~~~~~~~

讀寫 Couchbase 文件。

- 額外套件：``couchbase``
- 預設 ``host``：``couchbase://127.0.0.1``
- 預設 ``timeout``：10 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``upsert``
     - 將 ``value`` 儲存到 ``key``。
   * - ``get``
     - 讀取 ``key``。
   * - ``remove``
     - 刪除 ``key``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``password``
     - 登入密碼。
   * - ``key``
     - 項目的鍵。``upsert``、``get``、``remove`` **必填**。
   * - ``url``
     - ``couchbase://host``。
   * - ``user``
     - 預設 ``Administrator``。
   * - ``bucket``
     - 預設 ``default``。
   * - ``value``
     - 要儲存的文件。

.. code-block:: json

    [{"method": "connect", "url": "couchbase://127.0.0.1", "user": "load", "password": "${env.CB_PASSWORD}"},
     {"method": "upsert", "key": "order-1", "value": {"item": 1}},
     {"method": "get", "key": "order-1"}]

.. _elasticsearch_user-zh:

elasticsearch_user
~~~~~~~~~~~~~~~~~~

在 Elasticsearch 或 OpenSearch 中索引與搜尋文件。

- 額外套件：``elasticsearch``\ （只有 Locust 需要）
- 預設 ``host``：``http://127.0.0.1:9200``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 之後改用此步驟的 ``hosts``。
   * - ``index``
     - 儲存 ``document``。
   * - ``search``
     - 以 ``body`` 搜尋；沒有時比對全部。
   * - ``get``
     - 讀取文件 ``id``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``hosts``
     - 節點位址清單，請求會輪流使用。
   * - ``index``
     - 索引名稱。``index``、``search``、``get`` **必填**。
   * - ``document``
     - 要儲存的文件。
   * - ``body``
     - 搜尋請求。
   * - ``id``
     - 文件的識別碼。``get`` **必填**。

.. code-block:: json

    [{"method": "connect", "hosts": ["http://127.0.0.1:9200"]},
     {"method": "index", "index": "logs", "document": {"message": "hello"}},
     {"method": "search", "index": "logs", "body": {"query": {"match": {"message": "hello"}}}}]

.. _neo4j_user-zh:

neo4j_user
~~~~~~~~~~

執行 Cypher 查詢。

- 額外套件：``neo4j``
- 預設 ``host``：``bolt://127.0.0.1:7687``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``run``
     - 執行 ``cypher`` 並讀取所有紀錄。這是預設方法。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``uri``
     - ``bolt://host:port`` 或 ``neo4j://host:port``。
   * - ``user``
     - 預設 ``neo4j``。
   * - ``password``
     - 預設 ``neo4j``。
   * - ``cypher``
     - 查詢，參數寫成 ``$name``。``run`` **必填**。
   * - ``parameters``
     - 參數值。
   * - ``database``
     - 使用的資料庫，預設為伺服器的預設值。

.. code-block:: json

    [{"method": "connect", "uri": "bolt://127.0.0.1:7687", "user": "neo4j", "password": "${env.NEO4J_PASSWORD}"},
     {"method": "run", "cypher": "MATCH (n:User {id: $id}) RETURN n", "parameters": {"id": 1}}]

.. _etcd_user-zh:

etcd_user
~~~~~~~~~

讀寫 etcd v3 的鍵。

- 額外套件：``etcd``\ （只有 Locust 需要）
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 之後改用此步驟的 ``host`` 與 ``port``。
   * - ``put``
     - 將 ``value`` 儲存到 ``key``。
   * - ``get``
     - 讀取 ``key``；鍵不存在不算失敗。
   * - ``delete``
     - 刪除 ``key``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``key``
     - 項目的鍵。``put``、``get``、``delete`` **必填**。
   * - ``port``
     - 預設 2379。
   * - ``value``
     - 要儲存的值。

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 2379},
     {"method": "put", "key": "config/a", "value": "1"},
     {"method": "get", "key": "config/a"}]

asyncio 引擎使用 etcd 3.4 以上的 JSON gateway，不需要額外套件。

基礎設施服務
------------

.. _consul_user-zh:

consul_user
~~~~~~~~~~~

讀寫 Consul 的鍵值儲存。

- 額外套件：不需要
- 預設 ``host``：``http://127.0.0.1:8500``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``put``
     - 將 ``value`` 儲存到 ``key``。
   * - ``get``
     - 讀取 ``key``。
   * - ``delete``
     - 刪除 ``key``。
   * - ``services``
     - 列出代理程式的服務。
   * - ``close``
     - 關閉 HTTP 連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``key``
     - 項目的鍵。``put``、``get``、``delete`` **必填**。
   * - ``addr``
     - 代理程式的位址。
   * - ``value``
     - 要儲存的值。

.. code-block:: json

    [{"method": "put", "key": "config/a", "value": "1"},
     {"method": "get", "key": "config/a"},
     {"method": "services"}]

.. _vault_user-zh:

vault_user
~~~~~~~~~~

使用 HashiCorp Vault 的 HTTP API。

- 額外套件：不需要
- 預設 ``host``：``https://127.0.0.1:8200``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``read``
     - 讀取機密。
   * - ``write``
     - 寫入 ``data``。
   * - ``delete``
     - 刪除機密。
   * - ``list``
     - 列出 ``path`` 之下的機密。
   * - ``close``
     - 關閉 HTTP 連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``addr``
     - 伺服器位址。
   * - ``path``
     - ``/v1/`` 之後的路徑。``read``、``write``、``delete``、``list`` **必填**。
   * - ``token``
     - Vault 權杖；請從環境變數取得，不要寫在檔案裡。
   * - ``data``
     - 要寫入的內容；KV 第 2 版引擎需要再包一層 ``data``。

.. code-block:: json

    [{"method": "write", "path": "secret/data/app", "token": "${env.VAULT_TOKEN}", "data": {"data": {"k": "v"}}},
     {"method": "read", "path": "secret/data/app", "token": "${env.VAULT_TOKEN}"}]

.. _ldap_user-zh:

ldap_user
~~~~~~~~~

登入並搜尋 LDAP 目錄。

- 額外套件：``ldap``
- 預設 ``host``：``ldap://127.0.0.1:389``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 連線並登入；``auto_bind`` 為 false 時不登入。
   * - ``bind``
     - 在已開啟的連線上登入。
   * - ``search``
     - 搜尋 ``base_dn`` 之下的項目。
   * - ``unbind``
     - 等同 ``close``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``password``
     - 登入密碼。
   * - ``host``
     - ``ldap://host:port`` 或 ``ldaps://host:port``。
   * - ``user``
     - 登入用的識別名稱（DN）。
   * - ``auto_bind``
     - 連線時一併登入，預設 true。
   * - ``base_dn``
     - 搜尋的起點。``search`` **必填**。
   * - ``filter``
     - 預設 ``(objectClass=*)``。
   * - ``attributes``
     - 要讀取的屬性。

.. code-block:: json

    [{"method": "connect", "host": "ldap://127.0.0.1:389", "user": "cn=load,dc=example", "password": "${env.LDAP_PASSWORD}"},
     {"method": "search", "base_dn": "dc=example", "filter": "(uid=alice)", "attributes": ["mail"]}]

推播通知
--------

.. _apns_user-zh:

apns_user
~~~~~~~~~

透過 HTTP/2 傳送通知到 Apple 裝置。

- 額外套件：``http2``
- 預設 ``host``：``https://api.sandbox.push.apple.com``
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``send``
     - 將 ``payload`` 傳送到一台裝置。這是預設方法。
   * - ``close``
     - 關閉 HTTP 連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``endpoint``
     - 推播服務位址。
   * - ``device_token``
     - 裝置權杖。``send`` **必填**。
   * - ``topic``
     - App 的 bundle id。
   * - ``payload``
     - 通知內容。
   * - ``jwt``
     - 提供者權杖。

.. code-block:: json

    [{"method": "send", "device_token": "${csv.devices.token}", "topic": "com.example.app",
      "jwt": "${env.APNS_JWT}", "payload": {"aps": {"alert": "hello"}}}]

.. _fcm_user-zh:

fcm_user
~~~~~~~~

透過 Firebase Cloud Messaging（HTTP v1）傳送訊息。

- 額外套件：不需要
- 預設 ``host``：``https://fcm.googleapis.com``
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``send``
     - 傳送 ``message``。這是預設方法。
   * - ``close``
     - 關閉 HTTP 連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``endpoint``
     - 服務位址。只適用於 asyncio，Locust 會忽略。
   * - ``project_id``
     - Firebase 專案。``send`` **必填**。
   * - ``token``
     - OAuth 2.0 存取權杖。``send`` **必填**。
   * - ``message``
     - 訊息，裝置寫在其中的 ``token``。

.. code-block:: json

    [{"method": "send", "project_id": "my-project", "token": "${env.FCM_TOKEN}",
      "message": {"token": "${csv.devices.token}", "notification": {"title": "hello"}}}]

.. _webpush_user-zh:

webpush_user
~~~~~~~~~~~~

傳送加密訊息到瀏覽器。

- 額外套件：``webpush``
- 預設 ``timeout``：10 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟 HTTP 用戶端。
   * - ``send``
     - 為訂閱加密 ``data`` 並傳送。這是預設方法。
   * - ``close``
     - 關閉 HTTP 連線。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``subscription``
     - 瀏覽器提供的訂閱，包含 ``endpoint`` 與 ``keys``。``send`` **必填**。
   * - ``data``
     - 訊息內容。
   * - ``vapid_private_key``
     - 傳送者的私鑰。
   * - ``vapid_claims``
     - 傳送者的宣告，例如 ``sub``。
   * - ``ttl``
     - 推播服務可保留訊息的秒數，預設 60。

.. code-block:: json

    [{"method": "send", "data": "hello", "vapid_private_key": "${env.VAPID_KEY}",
      "vapid_claims": {"sub": "mailto:ops@example.com"},
      "subscription": {"endpoint": "https://push.example.com/abc", "keys": {"p256dh": "...", "auth": "..."}}}]

檔案與郵件
----------

.. _ftp_user-zh:

ftp_user
~~~~~~~~

透過一般 FTP 傳輸檔案。

- 額外套件：``ftp``\ （只有 asyncio 需要）
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``login``
     - 以 ``username`` 與 ``password`` 登入；連線需要重新開啟時會自動再登入。
   * - ``list``
     - 列出資料夾。
   * - ``upload``
     - 將 ``local`` 檔案儲存為 ``remote``。
   * - ``download``
     - 讀取 ``remote`` 檔案。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。
   * - ``quit``
     - 等同 ``close``。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``username``
     - 登入名稱。
   * - ``password``
     - 登入密碼。
   * - ``port``
     - 預設 21。
   * - ``path``
     - 要列出的資料夾，預設為目前資料夾。
   * - ``local``
     - 本機檔案路徑；下載時沒有指定，讀取後即丟棄。``upload`` **必填**。
   * - ``remote``
     - 伺服器上的路徑；上傳時預設為本機檔名。``download`` **必填**。

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 21},
     {"method": "login", "username": "load", "password": "${env.FTP_PASSWORD}"},
     {"method": "upload", "local": "./sample.bin", "remote": "sample.bin"},
     {"method": "quit"}]

.. _sftp_user-zh:

sftp_user
~~~~~~~~~

透過 SSH 傳輸檔案。

- 額外套件：``sftp``
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：10 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 連線並登入。
   * - ``list``
     - 列出資料夾中的名稱。
   * - ``upload``
     - 將 ``local`` 檔案儲存為 ``remote``。
   * - ``download``
     - 讀取 ``remote`` 檔案。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。
   * - ``disconnect``
     - 等同 ``close``。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``username``
     - 登入名稱。
   * - ``password``
     - 登入密碼。
   * - ``port``
     - 預設 22。
   * - ``pkey``
     - 私鑰：asyncio 引擎為檔案，Locust 為 paramiko 金鑰物件。
   * - ``known_hosts``
     - 含有伺服器金鑰的檔案；沒有時不檢查金鑰。只適用於 asyncio，Locust 會忽略。
   * - ``path``
     - 要列出的資料夾，預設為目前資料夾。
   * - ``local``
     - 本機檔案路徑。``upload`` **必填**。
   * - ``remote``
     - 伺服器上的路徑。``download`` **必填**。

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "username": "load", "password": "${env.SFTP_PASSWORD}"},
     {"method": "upload", "local": "./sample.bin", "remote": "/tmp/sample.bin"},
     {"method": "list", "path": "/tmp"},
     {"method": "disconnect"}]

.. _smtp_user-zh:

smtp_user
~~~~~~~~~

寄送郵件。

- 額外套件：``smtp``\ （只有 asyncio 需要）
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：10 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``login``
     - 以 ``username`` 與 ``password`` 登入；連線需要重新開啟時會自動再登入。
   * - ``send``
     - 寄送一封郵件。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。
   * - ``quit``
     - 等同 ``close``。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``username``
     - 登入名稱。
   * - ``password``
     - 登入密碼。
   * - ``ca_file``
     - 要信任的 CA 憑證檔，用於使用私有憑證的伺服器。只適用於 asyncio，Locust 會忽略。
   * - ``port``
     - 預設 25。
   * - ``ssl``
     - 一開始就使用 TLS，通常為連接埠 465。
   * - ``tls``
     - 連線後切換為 TLS（STARTTLS），通常為連接埠 587。
   * - ``from``
     - 寄件者。
   * - ``to``
     - 收件者，可為清單。``send`` **必填**。
   * - ``subject``
     - 主旨。
   * - ``body``
     - 郵件內文。

.. code-block:: json

    [{"method": "connect", "host": "smtp.example.com", "port": 587, "tls": true},
     {"method": "login", "username": "load", "password": "${env.SMTP_PASSWORD}"},
     {"method": "send", "from": "load@example.com", "to": ["inbox@example.com"], "subject": "hello", "body": "text"},
     {"method": "quit"}]

.. _imap_user-zh:

imap_user
~~~~~~~~~

讀取信箱。

- 額外套件：``imap``\ （只有 asyncio 需要）
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：10 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``login``
     - 以 ``username`` 與 ``password`` 登入；連線需要重新開啟時會自動再登入。
   * - ``select``
     - 開啟 ``mailbox``。
   * - ``search``
     - 尋找郵件。
   * - ``fetch``
     - 讀取一封郵件。
   * - ``logout``
     - 等同 ``close``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``username``
     - 登入名稱。
   * - ``password``
     - 登入密碼。
   * - ``ca_file``
     - 要信任的 CA 憑證檔，用於使用私有憑證的伺服器。只適用於 asyncio，Locust 會忽略。
   * - ``port``
     - 預設 143；使用 ``ssl`` 時伺服器通常為 993。
   * - ``ssl``
     - 一開始就使用 TLS。
   * - ``mailbox``
     - 預設 ``INBOX``。
   * - ``criteria``
     - 搜尋條件，預設 ``ALL``。
   * - ``msg_id``
     - 郵件編號，預設 1。
   * - ``spec``
     - 要讀取的部分，預設 ``(RFC822)``，即整封郵件。

.. code-block:: json

    [{"method": "connect", "host": "imap.example.com", "port": 993, "ssl": true},
     {"method": "login", "username": "load", "password": "${env.IMAP_PASSWORD}"},
     {"method": "select", "mailbox": "INBOX"},
     {"method": "search", "criteria": "UNSEEN"},
     {"method": "logout"}]

裝置與原始 socket
-----------------

.. _modbus_user-zh:

modbus_user
~~~~~~~~~~~

讀寫 Modbus TCP 暫存器。

- 額外套件：``modbus``
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``read_holding``
     - 從 ``address`` 讀取 ``count`` 個保持暫存器。
   * - ``write_register``
     - 將 ``value`` 寫入暫存器 ``address``。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``port``
     - 預設 502。
   * - ``unit``
     - 裝置的 unit id，預設 1。
   * - ``address``
     - 起始暫存器，預設 0。
   * - ``count``
     - 預設 1。
   * - ``value``
     - 0 到 65535 的數字，預設 0。

.. code-block:: json

    [{"method": "connect", "host": "127.0.0.1", "port": 502},
     {"method": "read_holding", "address": 0, "count": 10, "unit": 1},
     {"method": "write_register", "address": 5, "value": 1234, "unit": 1}]

.. _opcua_user-zh:

opcua_user
~~~~~~~~~~

讀寫 OPC UA 節點。

- 額外套件：``opcua``
- 預設 ``host``：``opc.tcp://127.0.0.1:4840/freeopcua/server/``
- 預設 ``timeout``：10 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟連線，取代目前的連線。
   * - ``read``
     - 讀取節點的值。
   * - ``write``
     - 將 ``value`` 寫入節點。
   * - ``browse``
     - 讀取節點的子節點。
   * - ``close``
     - 結束連線；下一個步驟會重新開啟。
   * - ``disconnect``
     - 等同 ``close``。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``url``
     - ``opc.tcp://host:port/path``。
   * - ``node_id``
     - 節點識別碼，例如 ``ns=2;i=2``；``browse`` 預設從 ``i=85`` 開始。``read``、``write`` **必填**。
   * - ``value``
     - 要寫入的值。``write`` **必填**。

.. code-block:: json

    [{"method": "connect", "url": "opc.tcp://127.0.0.1:4840/server/"},
     {"method": "read", "node_id": "ns=2;i=2"},
     {"method": "write", "node_id": "ns=2;i=2", "value": 42}]

.. _coap_user-zh:

coap_user
~~~~~~~~~

傳送 CoAP 請求；4.04 之類的回應算失敗。

- 額外套件：``coap``
- 預設 ``host``：``coap://127.0.0.1``
- 預設 ``timeout``：5 秒；Locust 上的步驟沒有 ``timeout``

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``connect``
     - 開啟 UDP 端點，不會送出請求。
   * - ``get``
     - 送出請求。這是預設方法。
   * - ``post``
     - 送出帶有 ``payload`` 的請求。
   * - ``put``
     - 送出帶有 ``payload`` 的請求。
   * - ``delete``
     - 送出請求。
   * - ``close``
     - 關閉 UDP 端點。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``uri``
     - 完整的 ``coap://`` 位址。``get``、``post``、``put``、``delete`` **必填**。
   * - ``payload``
     - 請求內容。

.. code-block:: json

    [{"method": "get", "uri": "coap://127.0.0.1/sensors/1"},
     {"method": "put", "uri": "coap://127.0.0.1/sensors/1", "payload": "21"}]

.. _snmp_user-zh:

snmp_user
~~~~~~~~~

讀取 SNMP v1 物件。

- 額外套件：``snmp``
- 預設 ``host``：``127.0.0.1``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``get``
     - 讀取一個物件。
   * - ``walk``
     - 讀取 ``oid`` 之下的所有物件。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``host``
     - 伺服器的主機名稱或位址。
   * - ``port``
     - 預設 161。
   * - ``community``
     - 預設 ``public``。
   * - ``oid``
     - 以數字表示的物件識別碼。**必填。**

.. code-block:: json

    [{"method": "get", "host": "127.0.0.1", "community": "public", "oid": "1.3.6.1.2.1.1.1.0"},
     {"method": "walk", "host": "127.0.0.1", "oid": "1.3.6.1.2.1.1"}]

pysnmp 以系統的文字編碼讀取檔案；讀取失敗時（例如中文版 Windows），請設定 ``PYTHONUTF8=1``。

.. _socket_user-zh:

socket_user
~~~~~~~~~~~

透過 TCP 或 UDP 傳送位元組；每個步驟各自開啟連線。

- 額外套件：不需要
- 預設 ``host``：``127.0.0.1:9000``
- 預設 ``timeout``：5 秒

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 方法
     - 說明
   * - ``tcp``
     - 送出 ``payload``，並讀取最多 ``expect_bytes``。這是預設方法。
   * - ``udp``
     - 送出一個資料包；設定 ``expect_bytes`` 時等待一個回覆。

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 說明
   * - ``protocol``
     - ``tcp``\ （預設）或 ``udp``，取代 ``method``。
   * - ``target``
     - 伺服器的 ``host:port``。
   * - ``host``
     - ``target`` 的別名。
   * - ``payload``
     - 要送出的文字，或以 ``hex:DEADBEEF`` 表示的位元組。
   * - ``expect_bytes``
     - 最多讀取的位元組數；預設 0 表示不讀取。
   * - ``expect_substring``
     - 回應必須包含的文字。

.. code-block:: json

    [{"protocol": "tcp", "target": "127.0.0.1:9000", "payload": "PING\n", "expect_bytes": 64, "expect_substring": "PONG"},
     {"protocol": "udp", "target": "127.0.0.1:9000", "payload": "hex:DEADBEEF", "expect_bytes": 4}]
