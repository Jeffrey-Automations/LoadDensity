編輯器與 CI
===========

LoadDensity 可以在撰寫時、提交前，以及執行測試的 CI 工作中檢查動作檔。

GitHub Actions
--------------

.. code-block:: yaml

    name: load test
    on: [workflow_dispatch]
    jobs:
      smoke:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v7
          - uses: Jeffrey-Automations/LoadDensity@v0.0.86
            with:
              action-file: load_tests/smoke.json
              extras: http2

它會安裝 Python 與 LoadDensity、檢查並執行檔案，並在工作上標示失敗的請求。

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - 輸入
     - 預設
     - 意義
   * - ``action-file``
     - 必填
     - 要執行的檔案
   * - ``extras``
     - 無
     - 要安裝的額外套件，以逗號分隔
   * - ``fail-on-error``
     - ``true``
     - 只要有一筆請求失敗，工作就失敗。設為 ``false`` 時只計算失敗的命令，例如 ``LD_assert_sla``。
   * - ``python-version``
     - 3.11
     - 使用的 Python 版本
   * - ``pip-install-extra``
     - 無
     - 其他要安裝的套件

其他 CI 系統
------------

在其他系統上，以下三行就能達到相同效果，並以結束代碼判斷結果：

.. code-block:: bash

    pip install je_load_density
    python -m je_load_density.tools.lint_files load_tests/smoke.json
    loaddensity run load_tests/smoke.json

``LD_generate_junit_report`` 會產生 Jenkins 與 GitLab 能顯示的結果。``deploy/ci`` 提供 Argo、Buildkite、Drone、Spinnaker
與 Tekton 的範本。

提交之前
--------

.. code-block:: yaml

    # .pre-commit-config.yaml
    repos:
      - repo: https://github.com/Jeffrey-Automations/LoadDensity
        rev: v0.0.86
        hooks:
          - id: loaddensity-lint
            files: ^load_tests/.*\.json$

檢查的內容
----------

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - 規則
     - 嚴重程度
     - 找出的問題
   * - ``invalid-shape``
     - 錯誤
     - 內容不是命令清單的檔案
   * - ``unknown-command``
     - 錯誤
     - 不存在的 ``LD_...`` 名稱
   * - ``missing-tasks``
     - 錯誤
     - 沒有 ``tasks`` 的 ``LD_start_test``
   * - ``hardcoded-url``
     - 警告
     - 直接寫在任務中的位址。請將伺服器放在 ``host`` 或變數中，讓檔案也能用在其他環境。
   * - ``oversize-body``
     - 警告
     - 超過 1 MiB 的請求內容

在 Python 中，``lint_action_file("smoke.json")`` 會傳回相同的清單；``LD_format_action_file`` 則可格式化檔案。

Visual Studio Code
------------------

``editors/vscode`` 的擴充功能會補全命令名稱，並在輸入時顯示檢查結果。它沒有上架到市集，請自行建置一次：

.. code-block:: bash

    cd editors/vscode
    npm install
    npm run package
    code --install-extension loaddensity-0.1.0.vsix

LoadDensity 安裝在虛擬環境時，請將 ``loaddensity.python`` 設為該環境的 Python。

JetBrains 與其他編輯器
----------------------

``editors/jetbrains`` 提供外掛，可以執行目前開啟的動作檔。任何支援 Language Server Protocol 的編輯器都能啟動
``loaddensity-lsp``。

支援 JSON Schema 的編輯器，可以將 schema 寫成檔案並套用到動作檔：

.. code-block:: json

    ["LD_export_schema", ["loaddensity-schema.json"]]
