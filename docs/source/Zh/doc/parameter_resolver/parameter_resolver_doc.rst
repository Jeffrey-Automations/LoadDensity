變數與測試資料
==============

任務中的任何文字都可以包含佔位符，步驟執行前才會填入內容。

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - 佔位符
     - 內容
   * - ``${var.name}``
     - 變數
   * - ``${session.name}``
     - 以 ``"scope": "session"`` 擷取的變數
   * - ``${env.NAME}``
     - 環境變數，密碼與權杖應放在這裡。
   * - ``${csv.users.email}``
     - CSV 來源 ``users`` 下一列的 ``email`` 欄
   * - ``${db.users.email}``
     - 同上，來源為資料庫查詢（額外套件 ``sql``）
   * - ``${faker.email}``
     - `Faker <https://faker.readthedocs.io/>`_ 產生的虛構資料（額外套件 ``faker``）
   * - ``${uuid()}``
     - 新的 UUID
   * - ``${now()}``
     - 本地日期與時間
   * - ``${randint(1, 100)}``
     - 隨機整數，包含上下限

``${env...}`` 與 ``${var...}`` 也可用於 ``host``、``connection`` 與資料庫來源的 ``connection_string``，只在測試開始時填入一次。

沒有內容的佔位符會原樣保留在文字中。如果請求的位址包含 ``${``，就是這個原因。

變數
----

.. code-block:: json

    {"load_density": [
      ["LD_register_variables", {"variables": {"tenant": "acme"}}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "variables": {"page": "1"},
        "csv_sources": [{"name": "users", "file_path": "users.csv"}],
        "tasks": [
          {"method": "post", "request_url": "/${var.tenant}/login",
           "json": {"email": "${csv.users.email}", "password": "${csv.users.password}"},
           "extract": [{"var": "token", "from": "json_path", "path": "token"}]},
          {"method": "get", "request_url": "/${var.tenant}/orders?page=${var.page}",
           "auth": {"type": "bearer", "token": "${var.token}"}}
        ]
      }]
    ]}

``LD_start_test`` 的 ``variables``、``csv_sources`` 與 ``db_sources``，等同於先執行 ``LD_register_variables``、
``LD_register_csv_sources`` 與 ``LD_register_db_sources``。變數會保留到 ``LD_clear_resolver`` 為止。

回應可透過 ``extract`` 設定變數，見 :doc:`../assertions/assertions_doc`。在 asyncio 引擎上，以及 Locust 上的 HTTP
使用者，每位使用者都有自己的變數，不會互相覆蓋權杖。Locust 上的其他使用者類型則共用同一組變數。

檔案或資料庫中的資料列
----------------------

CSV 檔需要標題列。資料列會依序分配給所有使用者：

* 一個步驟使用同一來源的一列，所以範例中的電子郵件與密碼屬於同一筆。
* 下一個步驟會取得下一列。要重複使用同一列，請擷取需要的值或存入變數。
* 用完最後一列後會從頭開始。設定 ``"cycle": false`` 時，佔位符則不再填入。
* 重送的請求（``retry``）會使用原本那一列。
* 分散式執行時，每個 worker 都從頭讀取自己的一份。

.. code-block:: json

    ["LD_register_db_source", {
      "name": "users",
      "connection_string": "postgresql+psycopg://load:${env.DB_PASSWORD}@db.example.com/shop",
      "query": "SELECT email, password FROM test_users"
    }]

查詢只在註冊來源時執行一次。

準備資料庫
----------

``LD_apply_db_fixture`` 會在測試前執行 SQL。事後清除需要它的結果，因此請在 Python 中進行：

.. code-block:: python

    from je_load_density import apply_fixture, run_teardown

    fixture = apply_fixture(
        "sqlite:///shop.db",
        setup_sql=["INSERT INTO users (email) VALUES ('load@example.com')"],
        teardown_sql=["DELETE FROM users WHERE email = 'load@example.com'"],
    )
    try:
        ...                                                 # run the test
    finally:
        run_teardown(fixture)

在 Python 中使用
----------------

.. code-block:: python

    from je_load_density import get_resolver, register_csv_source, register_variable, resolve, use_resolver

    register_variable("tenant", "acme")
    register_csv_source("users", "users.csv", cycle=False)
    print(resolve({"url": "/${var.tenant}"}))               # {'url': '/acme'}

    with use_resolver(get_resolver().fork()):               # changes in here stay in here
        register_variable("tenant", "other")
