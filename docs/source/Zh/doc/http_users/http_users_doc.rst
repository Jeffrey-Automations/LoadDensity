HTTP 使用者
===========

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 使用者類型
     - 在 Locust 上使用的用戶端
   * - ``fast_http_user``
     - geventhttpclient。每個處理器核心能送出的請求最多，是預設類型。
   * - ``http_user``
     - requests
   * - ``async_http_user``
     - httpx

在 asyncio 引擎上，三者都使用 httpx。

``host`` 是位址的開頭。``request_url`` 只有路徑時會接在後面，因此 ``http://api.example.com/v2`` 與 ``/orders`` 會變成
``http://api.example.com/v2/orders``。完整位址則直接使用。

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
      "user_count": 50, "spawn_rate": 10, "test_time": 60,
      "tasks": [
        {"method": "post", "request_url": "/login", "json": {"email": "a@example.com", "password": "${env.PASSWORD}"},
         "extract": [{"var": "token", "from": "json_path", "path": "data.token", "required": true}]},
        {"method": "get", "request_url": "/profile", "name": "profile",
         "auth": {"type": "bearer", "token": "${var.token}"},
         "assertions": [{"type": "status_code", "value": 200}]}
      ]
    }]

任務欄位
--------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - 欄位
     - 意義
   * - ``method``
     - ``get``、``post``、``put``、``patch``、``delete``、``head`` 或 ``options``
   * - ``request_url``
     - 位址或路徑，也可寫成 ``url``。
   * - ``name``
     - 報告中的名稱。沒有設定時，每個位址都算不同端點；只有識別碼不同的位址請給相同名稱。
   * - ``params``
     - 查詢參數
   * - ``headers``、``cookies``
     - 隨此請求送出。伺服器設定的 cookie 會為每位使用者各自保留。
   * - ``json``、``data``、``files``
     - 內容：JSON、表單欄位或文字、上傳檔案
   * - ``auth``
     - ``{"type": "basic", "username": "...", "password": "..."}`` 或 ``{"type": "bearer", "token": "..."}``
   * - ``timeout``
     - 多少秒後視為失敗
   * - ``allow_redirects``
     - 是否跟隨重新導向，預設 true。
   * - ``verify``
     - ``false`` 接受任何憑證；寫路徑則指定 CA 檔。Locust 上的 ``fast_http_user`` 只有在設定 ``verify`` 時才檢查憑證。
   * - ``cert``
     - 用戶端憑證：單一檔案，或憑證與金鑰的清單。也可寫成 ``client_cert``。
   * - ``proxy``
     - 代理伺服器位址，適用於 asyncio 引擎與 ``async_http_user``
   * - ``assertions``、``extract``
     - :doc:`../assertions/assertions_doc`
   * - ``weight``、``run_if``、``skip_if``、``think_time``、``throttle``、``retry`` 等
     - :doc:`../scenarios/scenarios_doc`
   * - ``step_id``、``scenario_id``
     - 共同格式的紀錄使用的自訂識別碼，見 :doc:`../test_record/test_record_doc`

沒有回應、斷言不成立，或狀態碼在 400 以上而沒有 ``status_code`` 斷言預期該狀態時，請求就算失敗。

HTTP/2 與 HTTP/3
----------------

HTTP/2 需要額外套件 ``http2``。在 asyncio 引擎上，於 ``LD_start_test`` 加入 ``"http2": true``；在 Locust 上，以相同設定
使用 ``async_http_user``。HTTP/3 是獨立的使用者類型，見 :doc:`../user_types/user_type_reference` 的 ``http3_user``。

GraphQL
-------

GraphQL 請求就是 POST 請求。``graphql_to_http_task`` 可以產生任務：

.. code-block:: python

    from je_load_density import graphql_to_http_task, start_test

    task = graphql_to_http_task(
        "/graphql",
        "query Product($id: ID!) { product(id: $id) { name } }",
        variables={"id": "1"},
        operation_name="Product",
        assertions=[{"type": "json_path", "path": "data.product.name", "value": "Lamp"}],
    )
    start_test({"user": "fast_http_user", "host": "https://api.example.com"}, 10, 5, 30, tasks=[task])

GraphQL 伺服器常以 200 回應並附上 ``errors`` 清單，所以也要檢查資料內容。訂閱請使用 ``graphql_ws_user``。
