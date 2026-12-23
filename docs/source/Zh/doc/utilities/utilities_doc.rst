更多工具
========

與測試相關的小工具，全部都能從 ``je_load_density`` 匯入。

測試資料
--------

``build_user_pool`` 可產生虛構的使用者，例如寫成 CSV 檔：

.. code-block:: python

    import csv

    from je_load_density import build_user_pool

    users = build_user_pool(500, overrides={"country": "TW"})
    with open("users.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, users[0].keys())
        writer.writeheader()
        writer.writerows(users)

``LD_apply_db_fixture`` 會在測試前執行 SQL。若測試後需要清理，請使用 Python，讓 ``run_teardown`` 在測試失敗時也會執行：

.. code-block:: python

    import os

    from je_load_density import apply_fixture, execute_files, run_teardown

    fixture = apply_fixture(
        os.environ["TEST_DATABASE_URL"],
        setup_sql=["INSERT INTO products (id, name) VALUES (1, 'book')"],
        teardown_sql=["DELETE FROM products WHERE id = 1"],
    )
    try:
        execute_files(["load.json"])
    finally:
        run_teardown(fixture)

兩者都需要額外套件 ``sql``。

個人資料
--------

``pii_scrub`` 會取代文字、串列與字典中的電子郵件、卡號與電話號碼，適合用在要轉交的資料。它只能辨識常見格式，請檢查結果。

.. code-block:: python

    from je_load_density import pii_scrub

    print(pii_scrub({"note": "call ana@example.com"}))

大量動作檔
----------

動作檔可以包含自己的說明。``index_catalog`` 會收集資料夾中的說明，``search_catalog`` 則可篩選。

.. code-block:: json

    {
      "metadata": {"name": "Checkout", "owner": "payments", "tags": ["nightly"], "description": "Cart to receipt"},
      "load_density": [["LD_summary"]]
    }

.. code-block:: python

    from je_load_density import index_catalog, search_catalog

    for entry in search_catalog(index_catalog(["load_tests"]), tag="nightly"):
        print(entry["path"], entry["owner"])

``loaddensity init my_project`` 會建立含有範例的資料夾，方便開始使用。

誰執行了什麼
------------

``LD_append_audit_entry`` 會在紀錄檔加入一行時間、使用者與說明，使用者取自 ``LD_AUDIT_USER``。能寫入檔案的人就能修改內容，
因此它只能幫助記憶，不能作為證明。

.. code-block:: json

    ["LD_append_audit_entry", {"log_path": "audit.log", "action": "load test on staging", "details": {"ticket": "OPS-12"}}]

成本
----

.. code-block:: json

    ["LD_generate_cost_report", {
      "duration_seconds": 1800, "workers": 4, "hourly_rate_usd": 0.17, "egress_gb": 12, "egress_rate_usd_per_gb": 0.09
    }]

這些單價只是範例，請依供應商的價目表填寫。

檢查 LoadDensity 本身
---------------------

* ``loaddensity shell`` 會開啟 Python 互動環境，並以 ``ld`` 載入套件。
* ``profile_call(function)`` 顯示 Python 函式的時間花在哪裡，``memory_snapshot(function)`` 顯示記憶體用在哪裡。
* ``start_leak_detector()`` 會在長時間測試期間取樣記憶體，``detect_growing_allocations()`` 則列出持續增加的程式行。
