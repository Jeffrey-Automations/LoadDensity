快速上手
========

本頁用三種方式執行第一次測試：命令列、動作檔與 Python。只能測試你有權施加負載的系統。

單一位址
--------

.. code-block:: bash

    python -m je_load_density bench https://api.example.com/health --users 10 --duration 10

``bench`` 會先確認目標有回應，再以十位使用者送出十秒的請求，並以 JSON 印出總計與百分位數。

動作檔
------

動作檔是一份命令清單。將以下內容存成 ``smoke.json``：

.. code-block:: json

    {"load_density": [
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user", "host": "https://api.example.com"},
        "user_count": 20,
        "spawn_rate": 10,
        "test_time": 30,
        "tasks": [
          {"method": "get", "request_url": "/products"},
          {"method": "post", "request_url": "/cart", "json": {"product": 1},
           "assertions": [{"type": "status_code", "value": 201}]}
        ]
      }],
      ["LD_generate_html_report", {"html_name": "smoke"}],
      ["LD_assert_sla", {"rules": [{"type": "failure_rate", "value": 0.01},
                                   {"type": "latency_p95", "value": 500}]}]
    ]}

.. code-block:: bash

    python -m je_load_density run smoke.json

這會以每秒十位的速度啟動 20 位使用者，每位在 30 秒內重複這兩個請求。之後 ``smoke.html`` 會列出所有請求；
如果超過 1 % 的請求失敗，或最慢的 5 % 超過 500 毫秒，指令就會以失敗結束。

以 Python 執行相同測試
----------------------

.. code-block:: python

    from je_load_density import assert_sla, generate_html_report, start_test

    start_test(
        {"user": "fast_http_user", "host": "https://api.example.com"},
        user_count=20,
        spawn_rate=10,
        test_time=30,
        tasks=[
            {"method": "get", "request_url": "/products"},
            {"method": "post", "request_url": "/cart", "json": {"product": 1},
             "assertions": [{"type": "status_code", "value": 201}]},
        ],
    )
    generate_html_report("smoke")
    assert_sla([{"type": "failure_rate", "value": 0.01}, {"type": "latency_p95", "value": 500}])

專案資料夾
----------

.. code-block:: bash

    python -m je_load_density init ./load_tests

這會建立 ``LoadDensity/keyword``\ （兩個動作檔）與 ``LoadDensity/executor``\ （兩個執行腳本，分別執行單一檔案與整個
資料夾）。

接下來
------

* :doc:`../architecture/architecture_doc` 說明引擎、使用者、任務與紀錄等名詞。
* :doc:`../action_executor/action_executor_doc` 說明動作檔。
* :doc:`../user_types/user_types_doc` 列出 HTTP 以外的協定。
* :doc:`../gui/gui_doc` 介紹桌面視窗。
