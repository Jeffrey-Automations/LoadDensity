其他協定
========

有 38 種使用者類型使用一般 HTTP 以外的協定：訊息代理、資料庫、檔案與郵件、裝置等。各類型的方法與欄位見
:doc:`user_type_reference`，本頁說明共通的規則。

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {"user": "redis_user", "host": "redis://127.0.0.1:6379/0"},
      "user_count": 20, "spawn_rate": 10, "test_time": 30,
      "tasks": [
        {"method": "set", "key": "greeting", "value": "hello"},
        {"method": "get", "key": "greeting", "expect": "hello", "name": "read greeting"}
      ]
    }]

步驟
----

每個任務就是一個步驟。``method`` 指定要做什麼，其他欄位是它的參數。沒有 ``method`` 時使用該類型的預設方法。``name`` 是報告
中的名稱。

伺服器拒絕、``expect...`` 欄位不成立，或超過 ``timeout`` 秒時，步驟就算失敗。

``assertions`` 與 ``extract`` 只適用於 HTTP 任務。控制流程的欄位（例如 ``weight``、``run_if``、``think_time``、
``retry``）適用於所有類型，見 :doc:`../scenarios/scenarios_doc`。

連線
----

每位使用者都有自己的連線。連線位置可以在三個地方指定，依序採用第一個有設定的：

#. 步驟的欄位，例如 ``connect`` 中的 ``host`` 或 ``url``；
#. ``user_detail_dict`` 中的 ``connection``：所有步驟的預設欄位，例如使用者名稱與密碼；
#. ``user_detail_dict`` 中的 ``host``。

.. code-block:: json

    ["LD_start_test", {
      "engine": "asyncio",
      "user_detail_dict": {
        "user": "sftp_user",
        "host": "files.example.com",
        "connection": {"username": "load", "password": "${env.SFTP_PASSWORD}"}
      },
      "tasks": [{"method": "list", "path": "/incoming"}]
    }]

只有要測量連線時間時才需要 ``connect`` 步驟，否則第一個步驟會自動連線。在 asyncio 引擎上，連線中斷的使用者會在下一個步驟
重新連線。

引擎
----

任務在兩種引擎上寫法相同。缺少用戶端函式庫會是錯誤：asyncio 在測試開始前回報，Locust 則讓每個步驟失敗。

``grpc_user``、``ldap_user``、``cassandra_user``，以及 Windows 上的 ``zmq_user``，在 asyncio 引擎上會在執行緒中等待。
如果程序已經以 Locust 執行過測試，它們會拒絕執行，因為 gevent 已取代該程序的執行緒。

自訂協定
--------

LoadDensity 沒有涵蓋的用戶端函式庫，可以撰寫 Locust 使用者類別，再以 ``prepare_env`` 執行：

.. code-block:: python

    from locust import User, constant, task

    from je_load_density import prepare_env

    class PingUser(User):
        wait_time = constant(1)

        @task
        def ping(self):
            self.environment.events.request.fire(
                request_type="PING", name="ping", response_time=1.5, response_length=0, exception=None, context={})

    prepare_env(PingUser, user_count=5, spawn_rate=5, test_time=10)

以這種方式回報的請求，會和其他請求一樣出現在紀錄與報告中。
