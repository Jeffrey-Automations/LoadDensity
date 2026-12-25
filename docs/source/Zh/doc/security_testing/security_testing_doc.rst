安全檢查
========

LoadDensity 可以送出特殊的請求，並檢查回應中是否有常見弱點。這只是快速的初步檢查，無法取代安全審查。

.. warning::

   只能對自己擁有、或已取得書面測試許可的系統使用這些函式。其中許多請求看起來像攻擊，有些可能會干擾服務。

檢查回應
--------

.. code-block:: python

    import httpx

    from je_load_density import run_owasp_checks

    response = httpx.get("https://staging.example.com/users/1", timeout=10)
    findings = run_owasp_checks(
        response_body=response.json(),
        headers=dict(response.headers),
        records=[],
        sensitive_fields=["password", "ssn"],
    )
    for finding in findings:
        print(finding)

它會回報缺少的安全標頭、你指定的欄位，以及看起來像金鑰或 token 的文字。``records`` 可傳入測試的紀錄，這時會一併回報多位使用者
都能讀取的識別碼。

特殊的輸入
----------

``expand_task_fuzz`` 會傳回任務的多個版本，其中的值被改成空白、過長、含有特殊字元，或缺少欄位。執行後請留意狀態碼 500 的
回應。

.. code-block:: python

    from je_load_density import expand_task_fuzz, start_test

    task = {"method": "post", "request_url": "/orders", "json": {"item": "book", "count": 1}}
    start_test({"user": "http_user", "host": "https://staging.example.com"}, user_count=1, spawn_rate=1, test_time=20,
               tasks=expand_task_fuzz(task, count=10))

請求次數限制
------------

``probe_rate_limit`` 會連續送出多筆請求，並回報伺服器在第幾筆之後開始拒絕：

.. code-block:: json

    ["LD_probe_rate_limit", {"url": "https://staging.example.com/login", "method": "POST", "burst": 100}]

準備好的請求
------------

以下函式只傳回資料。請將它放入任務，並以斷言確認伺服器會拒絕。

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - 命令
     - 檢查伺服器是否
   * - ``LD_craft_jwt_attack_pack``
     - 拒絕未簽署、已過期或簽署方式錯誤的 token
   * - ``LD_graphql_attack_pack``
     - 限制過深或重複的 GraphQL 查詢，並隱藏 schema
   * - ``LD_render_ssrf_tasks``
     - 不會存取使用者提供的內部位址
   * - ``LD_smuggling_attack_pack``
     - 與代理對請求結尾的判斷一致。內容是供 ``socket_user`` 使用的原始 HTTP，在共用代理上可能影響其他人的請求，請使用
       自己的測試系統。
