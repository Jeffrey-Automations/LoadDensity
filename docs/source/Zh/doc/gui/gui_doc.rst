桌面視窗
========

這個選用的視窗可以設定一次測試、即時顯示過程，並說明結果。它以 PySide6
撰寫，每次測試都在獨立的行程中執行，引擎可選 Locust 或 asyncio。

.. code-block:: bash

    pip install "je_load_density[gui]"
    python -m je_load_density.gui

.. image:: /_static/gui_running_zh.png
   :alt: 測試執行中的視窗，使用者數、回應時間與每秒請求數共用一條時間軸

設定測試
--------

* **測試目標。** *單一網址* 會重複送出同一個請求。*動作檔* 會執行 JSON 或 YAML
  檔，使用者數、時間與報告都由檔案決定；視窗中選擇的引擎會套用到檔案裡的
  ``LD_start_test``。
* **負載。** 使用者數、每秒啟動人數與持續時間。下方的句子會說明所有使用者何時
  全部上線、滿載多久。如果測試會在所有使用者啟動前結束，這句話會變成警告。
* **執行引擎。** Locust 支援所有使用者類型；asyncio 較輕量，並支援 HTTP/2。
* **另存為動作檔** 會把表單寫成檔案，可用 ``python -m je_load_density run`` 執行。

有問題時（例如網址沒有 ``http://``），會在該欄位旁說明，而且不會開始測試。使用
*單一網址* 時，視窗會在啟動使用者之前先連線一次，目標沒有回應就會告知。

閱讀時間軸
----------

三張圖共用一條時間軸：

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - 圖表
     - 內容
   * - 使用者數
     - 虛線是計畫的負載，上面疊著實際執行中的使用者數。
   * - 回應時間
     - 每一秒的中位數（p50），以及最慢的 5 % 與 1 %（p95、p99），包含失敗的請求。
       沒有請求的那一秒會留下空隙。
   * - 每秒請求數
     - 所有請求；出現失敗時，也會畫出失敗的請求。

指向任一張圖，就能讀取三張圖在那一秒的數值。使用鍵盤時，先用 ``Tab`` 移到圖表，
再按左右方向鍵；按 ``Escape`` 回到最新的數值。上圖中，16 秒之後吞吐量不再增加，
回應時間卻持續上升，表示目標已經飽和。

超過兩分鐘的測試可以查看整次測試，或只看最近兩分鐘。圖表保留最近一小時的資料。
**複製數值** 會以 CSV 複製每秒一列的數值，可貼到試算表。

其他分頁
--------

* **請求** 列出最新 200 筆請求的狀態與回應時間。即使後面有大量成功的請求，最多仍會
  保留 50 筆失敗的請求。
* **記錄** 顯示測試的訊息，最多 500 行。
* **已儲存的測試** 比較 ``LD_persist_records`` 寫入的 SQLite 檔中的各次測試。最後一欄
  是 p95 與前一次測試相比的變化。

顯示的網址不含使用者名稱、密碼與查詢字串；請求的內容與標頭不會離開測試行程。

語言、佈景主題與按鍵
--------------------

**顯示** 選單可切換語言（英文、繁體中文、簡體中文、日文、韓文）與佈景主題（深色、
淺色或跟隨系統）。兩者都會立即套用並記住。``F5`` 開始測試，``Shift+F5`` 停止測試。

放進其他視窗
------------

.. code-block:: python

    from je_load_density.gui.main_widget import LoadDensityWidget

    widget = LoadDensityWidget()            # dark, unless the user picked a theme
    widget = LoadDensityWidget(default_theme="light")

外層視窗關閉前，請呼叫 ``widget.shutdown()``。它會取消進行中的測試並等待行程結束；
如果來不及完成，會回傳 ``False``。要在程式中指定語言，請在建立元件前呼叫
``je_load_density.gui.language_wrapper.multi_language_wrapper`` 的
``language_wrapper.reset_language("Japanese")``，或在之後呼叫 ``widget.retranslate()``。

如何監管執行中的測試
--------------------

``LoadDensityGUIThread`` 會在新的直譯器中啟動 ``je_load_density.gui.run_worker``，因此
視窗不會載入 Locust 或 gevent。該行程每秒回報四次總計、圖表與最近的請求，格式為每行
最多 128 KiB 的 JSON。**停止** 會先要求引擎結束，三秒後才強制結束行程。關閉視窗時也
一樣，並會等待行程結束。
