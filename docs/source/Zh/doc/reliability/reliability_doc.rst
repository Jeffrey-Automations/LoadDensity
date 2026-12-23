提前停止與加壓
==============

這些設定可以停止已經沒有意義的測試，也可以刻意讓網路或伺服器的狀況變差。

先檢查伺服器
------------

``preflight`` 會在使用者啟動前先連線到每個伺服器一次。位址錯誤時，只會得到一個清楚的錯誤，而不是數千筆失敗的請求。

.. code-block:: json

    ["LD_start_test", {
      "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
      "preflight": true,
      "tasks": [{"method": "get", "request_url": "/products"}]
    }]

它會查詢名稱、建立連線，並在 HTTPS 上完成 TLS 交握，但不會送出請求。``PreflightError`` 會列出所有連不上的伺服器。

來自 CSV 檔或先前回應的位址無法檢查。遇到這種情況，或使用其他協定時，請自行列出伺服器：

.. code-block:: json

    {"preflight": {"targets": ["tcp://broker.example.com:1883"], "timeout": 10}}

``timeout`` 以每個伺服器計算，預設 5 秒。分散式測試由每個 worker 檢查，master 不檢查。

失敗過多時停止
--------------

.. code-block:: json

    ["LD_install_failure_budget", {"threshold": 0.05, "window_seconds": 30, "min_samples": 50}]

請放在 ``LD_start_test`` 之前。最近 30 秒內至少有 50 筆請求，且失敗超過 5 % 時，測試會以 ``CircuitOpenError`` 結束。

持續超出限制時停止
------------------

.. code-block:: json

    ["LD_install_sla_guard", {
      "rules": [{"type": "latency_p95", "value": 800}, {"type": "failure_rate", "value": 0.02}],
      "window_seconds": 30, "min_samples": 50, "grace_seconds": 60, "breaches": 3
    }]

這項防護每秒以最近 ``window_seconds`` 秒的資料檢查規則，連續 ``breaches`` 次不符合時，以 ``SlaBreachError`` 結束測試。
``grace_seconds`` 可略過剛開始建立連線、快取還是空的階段。規則與 :doc:`../sla/sla_doc` 相同，但不包括只能在結束時判斷的
``requests``。

無論由哪一項停止，紀錄都會保留，因此動作檔中的報告命令仍會執行，命令列也會傳回錯誤碼。兩項防護在同一程序的後續測試中持續
有效，直到執行 ``LD_uninstall_failure_budget`` 與 ``LD_uninstall_sla_guard``。在 Locust master 上，它們依據 worker 每三秒
送出的數據判斷。

較差的網路
----------

.. code-block:: json

    ["LD_install_network_conditioner", {"latency_ms": 50, "jitter_ms": 20, "loss_rate": 0.01, "name_filter": "checkout"}]

名稱包含 ``name_filter`` 的請求都會等待 50 毫秒，上下變動 20 毫秒，並有百分之一會遺失。沒有 ``name_filter`` 時套用到所有
請求。

* 延遲會減少每位使用者的請求數，但不計入回應時間。
* 遺失的請求不會送出，會計為失敗；有 ``retry`` 設定時會重試。

``LD_uninstall_network_conditioner`` 會結束這項設定。

若要干擾自己的兩個服務之間的連線，可以使用以下工具：

* `Toxiproxy <https://github.com/Shopify/toxiproxy>`_ 是在兩者之間執行的代理。``LD_toxiproxy_...`` 命令會在其中建立代理，
  並讓它變慢或降低頻寬。預設位址是 ``http://127.0.0.1:8474``。
* `Chaos Mesh <https://chaos-mesh.org>`_ 在 Kubernetes 內進行。``LD_chaos_network_delay`` 會傳回讓部分 pod 流量延遲的
  manifest；``LD_chaos_apply_manifest`` 與 ``LD_chaos_delete_manifest`` 會將它交給 ``kubectl``。

.. code-block:: json

    {"load_density": [
      ["LD_toxiproxy_create_proxy", {"name": "db", "listen": "127.0.0.1:15432", "upstream": "db.internal:5432"}],
      ["LD_toxiproxy_install_latency", {"proxy_name": "db", "latency_ms": 200, "jitter_ms": 50}]
    ]}

替身伺服器
----------

stub 伺服器會回應固定內容，可用來試跑動作檔，或代替測試不應連線的服務。

.. code-block:: json

    ["LD_start_stub_server", {"port": 8900, "rules": [
      {"method": "GET", "path": "/health", "json": {"ok": true}},
      {"method": "POST", "path_regex": "^/orders", "status": 201, "json": {"id": 1}, "delay_ms": 40}
    ]}]

由第一個符合的規則回應，其他請求會得到 404。``body`` 可取代 ``json`` 傳送文字，``headers`` 可加入標頭。它與測試在同一個
程序中執行，速度不快，請不要用它測量效能。

無人看管時執行
--------------

.. code-block:: python

    from je_load_density import execute_files, with_watchdog

    with_watchdog(execute_files, ["load.json"], timeout_seconds=1800)

呼叫時間過長時，``with_watchdog`` 會引發 ``TimeoutError``。該呼叫仍會在背景繼續，直到程序結束，因此之後請結束程式。

``ProcessSupervisor().kill_orphans()`` 會結束先前測試留下的程序，需要 ``psutil``。它會結束這台機器上名稱或命令列含有
``locust`` 或 ``gevent`` 的\ **所有**\ 程序，包括其他人與其他專案的程序。請只在專用機器上使用，或指定自己的程序名稱：
``ProcessSupervisor(name_substrings=("load-worker",))``。
