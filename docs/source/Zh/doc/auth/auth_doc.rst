登入與驗證
==========

不要把密碼、權杖與金鑰寫在動作檔中，請以 ``${env.NAME}`` 從環境變數讀取。

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 服務需要
     - 使用方式
   * - 使用者名稱與密碼
     - ``"auth": {"type": "basic", "username": "load", "password": "${env.PASSWORD}"}``
   * - 固定的權杖
     - ``"auth": {"type": "bearer", "token": "${env.TOKEN}"}``
   * - 標頭中的 API 金鑰
     - ``"headers": {"X-Api-Key": "${env.API_KEY}"}``
   * - 登入請求
     - 以一個任務擷取權杖，見 :doc:`../assertions/assertions_doc`。加上 ``"skip_if": "${var.token}"``，每位使用者就只登入
       一次。
   * - 工作階段 cookie
     - 不需設定，每位使用者會保留伺服器設定的 cookie。
   * - 用戶端憑證（mTLS）
     - ``"cert": ["client.pem", "client.key"]``
   * - OAuth 2、簽署的 JWT 或 AWS 簽章
     - 使用下列 Python 工具

其他使用者類型的帳號密碼放在 ``connection``，見 :doc:`../user_types/user_types_doc`。

OAuth 2
-------

.. code-block:: python

    import os

    from je_load_density import OAuth2Client, start_test

    client = OAuth2Client(
        token_url="https://login.example.com/oauth/token",
        client_id="load-test",
        client_secret=os.environ["CLIENT_SECRET"],
        scope="orders.read",
    )
    token = client.get_client_credentials()["access_token"]

    start_test(
        {"user": "fast_http_user", "host": "https://api.example.com"}, 20, 10, 60,
        variables={"token": token},
        tasks=[{"method": "get", "request_url": "/orders",
                "auth": {"type": "bearer", "token": "${var.token}"}}],
    )

用戶端會重複使用權杖，直到到期前 30 秒。另外兩種授權方式是 ``get_password(username, password)`` 與
``refresh(refresh_token)``。如果測試時間超過權杖的有效時間，就需要一個取得新權杖的任務。

JWT
---

.. code-block:: python

    import os

    from je_load_density import decode_jwt, register_variable, sign_jwt

    token = sign_jwt({"sub": "load-user"}, secret=os.environ["JWT_SECRET"], expires_in_seconds=3600)
    register_variable("token", token)
    header, payload, signature = decode_jwt(token)          # does not check the signature

``algorithm`` 使用共用密鑰時為 ``HS256``\ （預設）、``HS384`` 或 ``HS512``；使用 PEM 格式私鑰時為 ``RS256``、``RS384`` 或
``RS512``，後者需要額外套件 ``auth``。

AWS Signature Version 4
-----------------------

.. code-block:: python

    import os

    from je_load_density import sign_aws_request

    headers = sign_aws_request(
        "GET", "https://example-bucket.s3.eu-central-1.amazonaws.com/report.json",
        region="eu-central-1", service="s3",
        access_key=os.environ["AWS_ACCESS_KEY_ID"],
        secret_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        session_token=os.environ.get("AWS_SESSION_TOKEN"),
    )
    task = {"method": "get", "request_url": "https://example-bucket.s3.eu-central-1.amazonaws.com/report.json",
            "headers": headers}

AWS 只接受約五分鐘內的簽章，而且只適用於這一個請求，因此請在短時間測試前才簽署。
