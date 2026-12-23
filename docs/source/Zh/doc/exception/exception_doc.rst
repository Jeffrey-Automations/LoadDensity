錯誤
====

在動作檔中，錯誤只會中止發生錯誤的那個命令。訊息會顯示出來，下一個命令繼續執行，最後命令列傳回錯誤碼。在 Python 中，函式會
引發以下例外：

.. code-block:: text

    LoadDensityTestException
    ├── PreflightError                          a server cannot be reached before the test
    ├── RunAbortedError                         the test was stopped
    │   ├── CircuitOpenError                    ... by the failure budget
    │   └── SlaBreachError                      ... by the SLA guard
    ├── LoadDensityAssertException              assert_sla found a broken rule
    ├── LoadDensityTestExecuteException         wrong action file or unknown command
    ├── LoadDensityTestJsonException            the file is not valid JSON
    ├── LoadDensityAddCommandException          add_command_to_executor got something that is not a function
    ├── LoadDensityHTMLException                report without records
    ├── LoadDensityGenerateJsonReportException  report without records
    ├── XMLException, XMLTypeException          the XML helpers got wrong data
    └── CallbackExecutorException               wrong use of the callback executor

這些例外位於 ``je_load_density.utils.exception.exceptions``；``PreflightError``、``RunAbortedError`` 及其兩個子類別則可以從
``je_load_density`` 匯入。

.. code-block:: python

    from je_load_density import PreflightError, RunAbortedError, start_test

    try:
        start_test({"user": "http_user", "host": "https://api.example.com"}, preflight=True,
                   tasks=[{"method": "get", "request_url": "/products"}])
    except PreflightError as error:
        print("not started:", error)
    except RunAbortedError as error:
        print("stopped early:", error)

``CloudLaunchError`` 與 ``ClusterError`` 屬於 :doc:`../distributed/distributed_doc`。缺少額外套件時，錯誤訊息會提供
``pip install`` 指令。

請求失敗不是例外。它會記錄為失敗，使用者則繼續執行。
