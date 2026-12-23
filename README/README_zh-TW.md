# LoadDensity

<p align="center">
  <strong>對網路服務、訊息佇列、資料庫、裝置等進行負載測試，以 JSON 或 Python 撰寫，由 Locust 或 asyncio 執行。</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/je-load-density/"><img src="https://img.shields.io/pypi/v/je_load_density" alt="PyPI 版本"></a>
  <a href="https://pypi.org/project/je-load-density/"><img src="https://img.shields.io/pypi/pyversions/je_load_density" alt="Python 版本"></a>
  <a href="https://github.com/Jeffrey-Automations/LoadDensity/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Jeffrey-Automations/LoadDensity" alt="授權"></a>
  <a href="https://loaddensity.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/loaddensity/badge/?version=latest" alt="文件狀態"></a>
</p>

<p align="center">
  <a href="../README.md">English</a> |
  <a href="README_zh-CN.md">简体中文</a>
</p>

LoadDensity 模擬許多使用者同時使用系統，並量測系統的表現。您可以用 JSON 檔、Python 或視窗程式描述使用者的行為。LoadDensity
負責執行、在測試期間顯示數據、產生報告，並告訴 CI 結果是否合格。

<p align="center"><img src="https://raw.githubusercontent.com/Jeffrey-Automations/LoadDensity/main/docs/source/_static/gui_running_zh.png" width="860" alt="測試期間的視窗，使用者數、回應時間與每秒請求數共用同一條時間軸"></p>

- **一種格式通用。** 網路服務、訊息佇列、資料庫、檔案、郵件與裝置都使用相同的動作檔。
- **兩種引擎。** 可選擇擁有完整生態系的 Locust，或開始前會先檢查任務的輕量 asyncio 引擎。
- **貼近真實的使用者。** 支援登入、取用先前回應中的值、CSV 檔與資料庫的資料，以及混合不同種類的使用者。
- **結果可信。** 每個請求都有紀錄。由規則判定測試是否通過，儲存的測試結果也能互相比較。
- **適合 CI。** 提供結束代碼、JUnit、Markdown 與 SARIF 報告、GitHub Action，以及提早停止無望測試的防護。
- **從一台筆電到叢集。** 同一個檔案可以在單機、一台 master 加多台 worker，或 Kubernetes 上執行。

## 目錄

- [安裝](#安裝)
- [第一個測試](#第一個測試)
- [可以測試什麼](#可以測試什麼)
- [撰寫測試](#撰寫測試)
- [選擇負載](#選擇負載)
- [判斷結果](#判斷結果)
- [多台機器](#多台機器)
- [匯入現有資料](#匯入現有資料)
- [視窗、AI 助理、編輯器與 CI](#視窗ai-助理編輯器與-ci)
- [安全](#安全)
- [文件](#文件)
- [開發](#開發)
- [授權](#授權)

## 安裝

需要 Python 3.11 以上，支援 Windows、macOS 與 Linux（包含 Raspberry Pi）。

```bash
pip install je_load_density
```

測試 HTTP 只需要這樣。其他協定需要用戶端函式庫，可透過 extra 安裝：

```bash
pip install "je_load_density[redis,mqtt]"
pip install "je_load_density[gui]"
pip install "je_load_density[all]"
```

[所有 extra](https://loaddensity.readthedocs.io/en/latest/Zh/doc/installation/installation_doc.html)

## 第一個測試

請只測試您有權施加負載的系統。想快速查看單一網址的表現：

```bash
loaddensity bench https://api.example.com/health --users 20 --duration 30
```

正式的測試是一個動作檔，也就是一串命令。將以下內容存成 `smoke.json`：

```json
{"load_density": [
  ["LD_start_test", {
    "engine": "asyncio",
    "user_detail_dict": {"user": "http_user", "host": "https://api.example.com"},
    "user_count": 20, "spawn_rate": 10, "test_time": 30,
    "tasks": [
      {"method": "get", "request_url": "/products", "think_time": 0.5},
      {"method": "post", "request_url": "/cart", "json": {"product": 1},
       "assertions": [{"type": "status_code", "value": 201}]}
    ]
  }],
  ["LD_generate_html_report", {"html_name": "smoke"}],
  ["LD_assert_sla", {"rules": [
    {"type": "failure_rate", "value": 0.01},
    {"type": "latency_p95", "value": 500},
    {"type": "requests", "op": "gte", "value": 500}
  ]}]
]}
```

```bash
loaddensity run smoke.json
```

二十個使用者會重複這兩個請求 30 秒。結果顯示在 `smoke.html`。如果超過 1 % 的請求失敗、最慢的 5 % 超過 500 毫秒，或送出的請求少於
500 個，命令就會以失敗結束。

用 Python 撰寫相同的測試：

```python
from je_load_density import assert_sla, generate_html_report, start_test

start_test(
    {"user": "http_user", "host": "https://api.example.com"},
    user_count=20, spawn_rate=10, test_time=30, engine="asyncio",
    tasks=[
        {"method": "get", "request_url": "/products", "think_time": 0.5},
        {"method": "post", "request_url": "/cart", "json": {"product": 1},
         "assertions": [{"type": "status_code", "value": 201}]},
    ],
)
generate_html_report("smoke")
assert_sla([{"type": "failure_rate", "value": 0.01}, {"type": "latency_p95", "value": 500}])
```

沒有 `"engine": "asyncio"` 時，測試會在 Locust 上執行：

| | Locust（預設） | asyncio |
|---|---|---|
| 任務中的錯誤欄位 | 忽略 | 測試開始前就拒絕 |
| Locust 的網頁與外掛 | 有 | 無 |
| 固定到達率、所有 HTTP 使用者皆可用 HTTP/2 | 無 | 有 |
| 使用您自己的事件迴圈 | 無 | `run_async_load` |

## 可以測試什麼

| 領域 | 使用者類型 |
|---|---|
| 網路服務與 RPC | `http_user`, `fast_http_user`, `async_http_user`, `http3_user`, `websocket_user`, `graphql_ws_user`, `sse_user`, `soap_user`, `grpc_user`, `thrift_user`, `fuzz_http_user` |
| 訊息佇列 | `amqp_user`, `kafka_user`, `mqtt_user`, `nats_user`, `pulsar_user`, `zmq_user` |
| 資料庫 | `sql_user`, `redis_user`, `memcached_user`, `mongo_user`, `cassandra_user`, `couchbase_user`, `elasticsearch_user`, `neo4j_user`, `etcd_user` |
| 基礎設施 | `consul_user`, `vault_user`, `ldap_user` |
| 檔案與郵件 | `ftp_user`, `sftp_user`, `smtp_user`, `imap_user` |
| 推播 | `apns_user`, `fcm_user`, `webpush_user` |
| 裝置與 socket | `modbus_user`, `opcua_user`, `coap_user`, `snmp_user`, `socket_user` |

所有類型都能以相同的任務在兩種引擎上執行，一個測試也能混合多種類型。[使用者類型參考](https://loaddensity.readthedocs.io/en/latest/Zh/doc/user_types/user_type_reference.html)列出方法、欄位與所需的 extra。

## 撰寫測試

任務可以依序、依權重、依條件執行，或以狀態機的方式執行。回應中的值可以用在下一個請求，每個使用者也有自己的變數與 cookie。

```json
["LD_start_test", {
  "engine": "asyncio",
  "user_count": 100, "spawn_rate": 10, "test_time": 300,
  "csv_sources": [{"name": "users", "file_path": "users.csv"}],
  "user_detail_dict": {"users": [
    {"user": "http_user", "weight": 9, "host": "https://shop.example.com", "tasks": [
      {"method": "post", "request_url": "/login",
       "json": {"email": "${csv.users.email}", "password": "${csv.users.password}"},
       "extract": [{"var": "token", "from": "json_path", "path": "data.token", "required": true}]},
      {"method": "get", "request_url": "/orders", "auth": {"type": "bearer", "token": "${var.token}"},
       "think_time": {"min": 1, "max": 3}, "retry": {"transient": 2}}
    ]},
    {"user": "redis_user", "weight": 1, "host": "redis://cache.example.com:6379/0", "tasks": [
      {"method": "get", "key": "stock:${randint(1, 500)}"}
    ]}
  ]}
}]
```

| 佔位符 | 值 |
|---|---|
| `${env.NAME}` | 環境變數；密碼與權杖請使用這種方式 |
| `${var.name}` | 來自 `variables` 的變數，或以 `extract` 從回應取得的值 |
| `${csv.source.column}`、`${db.source.column}` | CSV 檔或資料庫查詢的下一列 |
| `${uuid()}`、`${now()}`、`${randint(1, 6)}`、`${faker.email}` | 每個請求都產生新的值 |

更多：[動作檔](https://loaddensity.readthedocs.io/en/latest/Zh/doc/action_executor/action_executor_doc.html)、[HTTP 使用者](https://loaddensity.readthedocs.io/en/latest/Zh/doc/http_users/http_users_doc.html)、[測試資料](https://loaddensity.readthedocs.io/en/latest/Zh/doc/parameter_resolver/parameter_resolver_doc.html)、[情境](https://loaddensity.readthedocs.io/en/latest/Zh/doc/scenarios/scenarios_doc.html)、[斷言](https://loaddensity.readthedocs.io/en/latest/Zh/doc/assertions/assertions_doc.html)、[登入](https://loaddensity.readthedocs.io/en/latest/Zh/doc/auth/auth_doc.html)

## 選擇負載

| `load_shape` | 負載 |
|---|---|
| 未設定 | 依 `spawn_rate` 啟動使用者，直到 `user_count` 個都在執行 |
| `stages` | 一串階段，各有持續時間與使用者數 |
| `spike` | 一般負載、突然湧入、一般負載 |
| `soak` | 持續數小時的穩定負載 |
| `arrival_rate` | 不論系統回應多慢，每秒都開始固定數量的流程（asyncio） |

```json
{"load_shape": "arrival_rate", "user_count": 300, "test_time": 180,
 "shape_config": {"stages": [{"duration": 60, "rate": 100}, {"duration": 120, "rate": 100}]}}
```

`preflight` 會在使用者啟動前確認伺服器可以連線。`LD_install_failure_budget` 與 `LD_install_sla_guard` 會在失敗過多或回應持續過慢時停止測試。`LD_install_network_conditioner` 可以加入延遲與封包遺失。

更多：[負載形狀與尋找上限](https://loaddensity.readthedocs.io/en/latest/Zh/doc/load_shapes/load_shapes_doc.html)、[停止測試與施加壓力](https://loaddensity.readthedocs.io/en/latest/Zh/doc/reliability/reliability_doc.html)

## 判斷結果

- **閱讀：** HTML、Markdown 與 PDF 報告，以及 PNG 圖表。
- **處理：** JSON 摘要，以及 CSV、XLSX、JSON 或 XML 格式的個別請求。
- **CI：** JUnit、Allure、SARIF，以及顯示在 GitHub 工作頁面或 GitLab 合併請求中的摘要。
- **判定：** 規則不成立時，`LD_assert_sla` 會使執行失敗。
- **比較：** `LD_persist_records` 將測試結果存入 SQLite 檔；`LD_diff_runs` 列出變慢或開始失敗的項目。
- **觀察：** 瀏覽器中的即時頁面，以及 Prometheus、InfluxDB、StatsD、OpenTelemetry 與 Datadog 的匯出器。
- **通知：** Slack、Teams、PagerDuty 與 Opsgenie。

```python
from je_load_density import diff_runs, list_runs

current, baseline = list_runs("runs.db", limit=2)
for regression in diff_runs("runs.db", baseline["id"], current["id"], tolerance=0.10)["regressions"]:
    print(regression["name"], regression["metrics"])
```

更多：[報告](https://loaddensity.readthedocs.io/en/latest/Zh/doc/generate_report/generate_report_doc.html)、[規則與比較](https://loaddensity.readthedocs.io/en/latest/Zh/doc/sla/sla_doc.html)、[紀錄](https://loaddensity.readthedocs.io/en/latest/Zh/doc/test_record/test_record_doc.html)、[即時頁面](https://loaddensity.readthedocs.io/en/latest/Zh/doc/live_dashboard/live_dashboard_doc.html)、[指標](https://loaddensity.readthedocs.io/en/latest/Zh/doc/metrics/metrics_doc.html)、[通知](https://loaddensity.readthedocs.io/en/latest/Zh/doc/notifiers/notifiers_doc.html)

## 多台機器

所有機器都執行相同的動作檔，由環境變數指定各自的角色：

```bash
# on the master
LOAD_DENSITY_RUNNER_MODE=master LOAD_DENSITY_EXPECTED_WORKERS=2 loaddensity run load.json

# on every worker
LOAD_DENSITY_RUNNER_MODE=worker LOAD_DENSITY_MASTER_HOST=10.0.0.10 loaddensity run load.json
```

請在 `LD_start_test` 加上 `"distributed_records": true`；使用 asyncio 引擎時，還要在每台機器設定相同的密鑰
`LOAD_DENSITY_CLUSTER_TOKEN`。`deploy/` 提供可自行建置的映像檔、Helm chart、Kubernetes operator 與 Terraform；另有 Python 函式可在
AWS、Azure 與 Google Cloud 啟動 worker。

更多：[多台機器](https://loaddensity.readthedocs.io/en/latest/Zh/doc/distributed/distributed_doc.html)

## 匯入現有資料

瀏覽器錄製檔（HAR）、Postman 集合、OpenAPI 檔、curl 命令、k6 腳本與 JMeter 計畫都能轉成動作檔：

```python
from je_load_density import har_to_action_json, load_har, write_action_json

write_action_json("session.json", har_to_action_json(load_har("session.har"), include=[r"^https://api\.example\.com/"]))
```

錄製檔含有 cookie 與密碼，分享前請先移除。

更多：[匯入與錄製](https://loaddensity.readthedocs.io/en/latest/Zh/doc/importers/importers_doc.html)

## 視窗、AI 助理、編輯器與 CI

- **視窗：** `python -m je_load_density.gui` 可以設定測試，將使用者數、回應時間與每秒請求數畫在同一條時間軸上，並比較已儲存的測試結果。支援五種語言，以及深色與淺色佈景主題。[更多](https://loaddensity.readthedocs.io/en/latest/Zh/doc/gui/gui_doc.html)
- **AI 助理：** MCP 伺服器 `loaddensity-mcp` 提供 13 個工具，讓 Claude 等助理撰寫並執行測試。
  Claude Code 的設定方式：`claude mcp add loaddensity -- loaddensity-mcp`。[更多](https://loaddensity.readthedocs.io/en/latest/Zh/doc/mcp_claude/mcp_claude_doc.html)
- **編輯器：** VS Code 擴充套件、JetBrains 外掛、語言伺服器，以及動作檔的 JSON Schema。
- **CI：** GitHub Action、pre-commit hook，以及其他系統的範本。[更多](https://loaddensity.readthedocs.io/en/latest/Zh/doc/editor_integration/editor_integration_doc.html)

```yaml
- uses: Jeffrey-Automations/LoadDensity@v0.0.86
  with:
    action-file: load_tests/smoke.json
```

| 命令 | 用途 |
|---|---|
| `loaddensity run FILE` | 執行一個動作檔 |
| `loaddensity run-dir FOLDER` | 執行資料夾中的所有動作檔 |
| `loaddensity run-str TEXT` | 執行以文字傳入的 JSON |
| `loaddensity bench URL` | 量測單一網址 |
| `loaddensity init FOLDER` | 建立含有範例的資料夾 |
| `loaddensity shell` | 開啟已載入 LoadDensity 的 Python 提示字元 |
| `loaddensity serve` | 執行透過網路傳來的動作檔 |

更多：[命令列](https://loaddensity.readthedocs.io/en/latest/Zh/doc/cli/cli_doc.html)

## 安全

- 動作檔只能執行 `LD_...` 命令與少數無害的 Python 函式。部分命令仍會寫入檔案與送出請求，因此執行他人提供的檔案前請先閱讀內容。
- 請將機密資料放在環境變數。紀錄檔中的密碼與權杖會被遮蔽。
- 除非設定權杖，`loaddensity serve` 沒有登入機制。開放到網路前，請先閱讀[遠端控制](https://loaddensity.readthedocs.io/en/latest/Zh/doc/socket_server/socket_server_doc.html)。
- [安全檢查](https://loaddensity.readthedocs.io/en/latest/Zh/doc/security_testing/security_testing_doc.html)會送出看似攻擊的請求，請只在獲得許可的系統上使用。

請依照 [SECURITY.md](../SECURITY.md) 的說明，以非公開方式回報漏洞。

## 文件

- [使用手冊](https://loaddensity.readthedocs.io/en/latest/)，提供英文與繁體中文
- [快速上手](https://loaddensity.readthedocs.io/en/latest/Zh/doc/getting_started/getting_started_doc.html)
- [命令參考](https://loaddensity.readthedocs.io/en/latest/Zh/doc/action_executor/command_reference.html)：所有 `LD_...` 命令與參數
- [使用者類型參考](https://loaddensity.readthedocs.io/en/latest/Zh/doc/user_types/user_type_reference.html)
- [範例](../examples/README.md)：`examples/` 資料夾提供 12 個可以執行的範例
- [本機實驗環境](../docker/README.md)：`docker compose -f docker/docker-compose.yml up -d` 會啟動可供範例使用的伺服器
- [架構](../architecture.md)與[更新紀錄](../docs/updates/README.md)，供貢獻者參考

## 開發

```bash
git clone https://github.com/Jeffrey-Automations/LoadDensity.git
cd LoadDensity
pip install -e ".[all]"
pip install -r dev_requirements.txt
pytest test/
python scripts/docs_reference.py --check
```

最後一行會檢查手冊的參考頁面是否與程式碼一致。Pull request 請送往 `dev`，並先閱讀 [CONTRIBUTING.md](../CONTRIBUTING.md)。

## 授權

MIT，見 [LICENSE](../LICENSE)。
