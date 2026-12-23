斷言與擷取
==========

``assertions`` 檢查回應，``extract`` 儲存回應中的內容供後續任務使用。兩者只適用於 HTTP 任務。其他使用者類型使用
``expect...`` 欄位，見 :doc:`../user_types/user_type_reference`。

.. code-block:: json

    {
      "method": "post",
      "request_url": "/login",
      "json": {"email": "${csv.users.email}", "password": "${csv.users.password}"},
      "assertions": [
        {"type": "status_code", "value": 200},
        {"type": "json_path", "path": "user.role", "value": "customer"}
      ],
      "extract": [
        {"var": "token", "from": "json_path", "path": "data.token", "required": true}
      ]
    }

斷言
----

.. list-table::
   :header-rows: 1
   :widths: 20 30 50

   * - ``type``
     - 其他欄位
     - 成立條件
   * - ``status_code``
     - ``value``
     - 狀態碼等於 ``value``
   * - ``contains``
     - ``value``
     - 內容包含該文字
   * - ``not_contains``
     - ``value``
     - 內容不包含該文字
   * - ``json_path``
     - ``path``、``value``
     - ``path`` 的值等於 ``value``，型別也要相同：``1`` 不等於 ``"1"``
   * - ``header``
     - ``name``、``value``
     - 標頭的值完全相同

第一個不成立的斷言會使請求失敗，報告會顯示它的訊息。沒有 ``status_code`` 斷言時，400 以上的狀態碼也算失敗。若預期會
出錯，請明確寫出：``{"type": "status_code", "value": 404}``。

``path`` 是以點分隔的鍵與位置，例如 ``data.items.0.id``。它不是 JSONPath，沒有萬用字元與篩選。

擷取
----

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - 欄位
     - 意義
   * - ``var``
     - 變數名稱，後續任務以 ``${var.name}`` 使用
   * - ``from``
     - ``json_path``\ （預設，搭配 ``path``）、``header``\ （搭配 ``name``）或 ``status_code``
   * - ``required``
     - 設為 ``true`` 時，回應沒有該值就算失敗。沒有設定時，變數會保留舊值。
   * - ``scope``
     - ``session`` 會存成另一種變數 ``${session.name}``。預設為 ``var``。

後續任務需要的值都應設定 ``required``，否則登入不再傳回權杖時，只會在後面的任務看到失敗。

整個測試的限制，例如「95 % 在 500 毫秒內」，請使用 :doc:`SLA 規則 <../sla/sla_doc>`。
