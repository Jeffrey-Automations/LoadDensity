動作檔
======

動作檔列出依序執行的命令，可以手寫、由桌面視窗儲存，或由匯入工具產生。

.. code-block:: json

    {"load_density": [
      ["LD_register_variables", {"variables": {"base": "https://api.example.com"}}],
      ["LD_start_test", {
        "user_detail_dict": {"user": "fast_http_user"},
        "user_count": 20, "spawn_rate": 10, "test_time": 30,
        "tasks": [{"method": "get", "request_url": "${var.base}/health"}]
      }],
      ["LD_generate_summary_report", {"report_name": "smoke"}]
    ]}

.. code-block:: bash

    python -m je_load_density run smoke.json

格式
----

一個命令是一個清單：先寫名稱，再依名稱或順序寫參數。外層的 ``{"load_density": [...]}`` 可以省略。

.. code-block:: json

    [
      ["LD_clear_records"],
      ["LD_persist_records", {"database_path": "runs.db", "label": "nightly"}],
      ["LD_persist_records", ["runs.db", "nightly"]]
    ]

所有命令與參數見 :doc:`command_reference`。除此之外，只能呼叫 22 個無害的 Python 函式，例如 ``print`` 與 ``len``。

即使某個命令失敗，後面的命令仍會執行，因此一定會產生報告。只要有命令失敗，``run`` 就會以錯誤結束。在 Python 中，
``execute_action`` 會傳回字典，內含每個命令的結果或錯誤。

命令無法使用前一個命令的結果。因此 ``LD_summary``、``LD_har_to_tasks`` 這類傳回資料的命令，是供 Python、
:doc:`控制用 socket <../socket_server/socket_server_doc>` 與 :doc:`MCP <../mcp_claude/mcp_claude_doc>` 使用的。
要將一個請求的值傳給下一個請求，請使用 :doc:`變數 <../parameter_resolver/parameter_resolver_doc>`。

在 Python 中執行
----------------

.. code-block:: python

    from je_load_density import execute_action, execute_files, get_dir_files_as_list, read_action_json

    execute_action(read_action_json("smoke.json"))
    execute_files(get_dir_files_as_list("load_tests"))      # every .json file below the folder

YAML 與 TOML
~~~~~~~~~~~~

命令列讀取 JSON。在 Python 中，動作檔也可以是 YAML（需要額外套件 ``yaml``）或 TOML。桌面視窗可執行 JSON 與 YAML 檔。

.. code-block:: python

    from je_load_density import execute_action, read_action_yaml, write_action_yaml

    actions = read_action_yaml("smoke.yaml")
    write_action_yaml("copy.yaml", actions)
    execute_action(actions)

自訂命令
--------

.. code-block:: python

    from je_load_density import add_command_to_executor, execute_action

    def warm_up(url: str) -> None:
        ...

    add_command_to_executor({"LD_warm_up": warm_up})
    execute_action([["LD_warm_up", {"url": "https://api.example.com"}]])

.. _package-gate-zh:

套件中的函式
~~~~~~~~~~~~

``LD_add_package_to_executor`` 會將已安裝套件的函式變成命令。套件能做任何事，所以可以載入哪些套件，是由執行動作檔的程式
決定，而不是由動作檔決定：

.. code-block:: bash

    LOAD_DENSITY_ALLOWED_PACKAGES=my_utils,company.helpers python -m je_load_density run test.json

.. code-block:: python

    from je_load_density import executor

    executor.allow_packages("my_utils")

兩種方式都包含子模組。其他套件在匯入前就會被拒絕，該命令會失敗。環境變數只在啟動時讀取一次。
``executor.set_allow_arbitrary_packages(True)`` 會解除限制，只應用於你完全信任的檔案。

測試後執行函式
~~~~~~~~~~~~~~

``callback_executor`` 會在測試或報告完成後執行一個函式，並傳回前者的結果：

.. code-block:: python

    from je_load_density import callback_executor

    callback_executor.callback_function(
        trigger_function_name="user_test",
        callback_function=print,
        callback_function_param=["finished"],
        callback_param_method="args",
        user_detail_dict={"user": "fast_http_user", "host": "https://api.example.com"},
        user_count=10, spawn_rate=5, test_time=5,
        tasks=[{"method": "get", "request_url": "/health"}],
    )

觸發項目可以是 ``user_test``，或 HTML、JSON、XML 的 ``LD_generate_...`` 命令。
