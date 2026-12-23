匯入與錄製
==========

任務不必手動撰寫。LoadDensity 可將錄製內容與其他工具的檔案轉換成動作檔。

.. code-block:: python

    from je_load_density import har_to_action_json, load_har, write_action_json

    action = har_to_action_json(
        load_har("session.har"),
        include=[r"^https://api\.example\.com/"],
        user_count=20, spawn_rate=5, test_time=120,
    )
    write_action_json("session.json", action)

.. code-block:: bash

    loaddensity run session.json

.. list-table::
   :header-rows: 1
   :widths: 25 35 40

   * - 來源
     - 函式
     - 轉換內容
   * - 瀏覽器錄製（HAR）
     - ``load_har``、``har_to_action_json``
     - 請求與其標頭、內容；錄製時的狀態碼會成為斷言
   * - Postman collection v2.1
     - ``load_postman_collection``、``postman_to_action_json``
     - 所有資料夾中的請求，不包含指令碼
   * - OpenAPI 3
     - ``generate_from_openapi``
     - 每個操作一個請求。路徑中的 ``{id}`` 會成為 ``${var.id}``，請在 ``variables`` 提供數值。
   * - curl 指令
     - ``generate_from_curls``、``curl_to_task``
     - 方法、標頭、內容、登入資訊與 cookie
   * - k6 指令碼
     - ``load_k6_script``、``k6_script_to_action_json``
     - ``http.get(...)`` 之類的呼叫與狀態檢查。指令碼不會執行，因此迴圈、變數與函式都不會保留。
   * - JMeter 計畫（``.jmx``）
     - ``load_jmeter_jmx``、``jmeter_to_action_json``
     - HTTP sampler 與其標頭，不包含計時器、迴圈與執行緒群組

以 ``..._to_tasks`` 取代 ``..._to_action_json`` 時只會傳回任務。YAML 檔需要額外套件 ``yaml``。

.. code-block:: python

    from je_load_density import generate_from_curls, generate_from_openapi, write_action_json

    write_action_json("api.json", generate_from_openapi(
        "openapi.yaml", base_url="https://staging.example.com", variables={"id": "42"}))

    write_action_json("login.json", generate_from_curls([
        "curl https://staging.example.com/login -H 'Content-Type: application/json' -d '{\"user\": \"ana\"}'",
    ]))

執行匯入的檔案之前
------------------

* **移除機密。** 錄製內容包含實際送出的 cookie、token 與密碼。請改成 ``${env.NAME}``，或依照 :doc:`../auth/auth_doc` 登入。
* **移除對其他網站的請求。** 錄製的頁面也會載入字型、統計與廣告。請用 ``include`` 只保留自己的伺服器。
* **取代會變動的識別碼。** 錄製到的訂單編號只存在一次。請用 ``extract`` 從先前的回應取得，見
  :doc:`../assertions/assertions_doc`。
* 位址中含有識別碼的請求，請\ **設定名稱**。

在瀏覽器中錄製
--------------

在 Chrome、Edge 或 Firefox 的開發人員工具中開啟網路分頁，操作網站後將所有內容存成 HAR 檔。

``editors/chrome-extension`` 的擴充功能只需兩個按鈕就能完成。它會錄製所有分頁，請先關閉其他分頁。

程式也可以錄製。請以 ``--remote-debugging-port=9222`` 與獨立的設定檔（``--user-data-dir``）啟動 Chrome，並安裝額外套件
``websocket``：

.. code-block:: python

    from je_load_density import capture_cdp_to_har, cdp_discover_targets

    page = next(target for target in cdp_discover_targets() if target["type"] == "page")
    capture_cdp_to_har(page["webSocketDebuggerUrl"], "session.har", duration_seconds=60)

錄製應用程式
------------

`mitmproxy <https://mitmproxy.org>`_ 可錄製以它為代理的手機與程式的流量。請將它安裝成獨立的程式，不要與 LoadDensity 安裝在
同一個環境：

.. code-block:: bash

    mitmproxy -s je_load_density/utils/recording/mitmproxy_addon.py \
        --set ld_har=session.har --set ld_filter=api\\.example\\.com

mitmproxy 結束時會寫入檔案。
