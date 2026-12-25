# LoadDensity

<p align="center">
  <strong>对网络服务、消息队列、数据库、设备等进行负载测试，用 JSON 或 Python 编写，由 Locust 或 asyncio 运行。</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/je-load-density/"><img src="https://img.shields.io/pypi/v/je_load_density" alt="PyPI 版本"></a>
  <a href="https://pypi.org/project/je-load-density/"><img src="https://img.shields.io/pypi/pyversions/je_load_density" alt="Python 版本"></a>
  <a href="https://github.com/Jeffrey-Automations/LoadDensity/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Jeffrey-Automations/LoadDensity" alt="许可证"></a>
  <a href="https://loaddensity.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/loaddensity/badge/?version=latest" alt="文档状态"></a>
</p>

<p align="center">
  <a href="../README.md">English</a> |
  <a href="README_zh-TW.md">繁體中文</a>
</p>

LoadDensity 模拟许多用户同时使用系统，并测量系统的表现。您可以用 JSON 文件、Python 或窗口程序描述用户的行为。LoadDensity
负责运行、在测试期间显示数据、生成报告，并告诉 CI 结果是否合格。

<p align="center"><img src="https://raw.githubusercontent.com/Jeffrey-Automations/LoadDensity/main/docs/source/_static/gui_running_zh-CN.png" width="860" alt="测试期间的窗口，用户数、响应时间与每秒请求数共用同一条时间轴"></p>

- **一种格式通用。** 网络服务、消息队列、数据库、文件、邮件与设备都使用相同的动作文件。
- **两种引擎。** 可选择拥有完整生态的 Locust，或开始前会先检查任务的轻量 asyncio 引擎。
- **贴近真实的用户。** 支持登录、取用先前响应中的值、CSV 文件与数据库的数据，以及混合不同种类的用户。
- **结果可信。** 每个请求都有记录。由规则判定测试是否通过，保存的测试结果也能互相比较。
- **适合 CI。** 提供退出码、JUnit、Markdown 与 SARIF 报告、GitHub Action，以及提前停止无望测试的防护。
- **从一台笔记本到集群。** 同一个文件可以在单机、一台 master 加多台 worker，或 Kubernetes 上运行。

## 目录

- [安装](#安装)
- [第一个测试](#第一个测试)
- [可以测试什么](#可以测试什么)
- [编写测试](#编写测试)
- [选择负载](#选择负载)
- [判断结果](#判断结果)
- [多台机器](#多台机器)
- [导入现有数据](#导入现有数据)
- [窗口、AI 助手、编辑器与 CI](#窗口ai-助手编辑器与-ci)
- [安全](#安全)
- [文档](#文档)
- [开发](#开发)
- [许可证](#许可证)

## 安装

需要 Python 3.11 以上，支持 Windows、macOS 与 Linux（包括 Raspberry Pi）。

```bash
pip install je_load_density
```

测试 HTTP 只需要这样。其他协议需要客户端库，可通过 extra 安装：

```bash
pip install "je_load_density[redis,mqtt]"
pip install "je_load_density[gui]"
pip install "je_load_density[all]"
```

[所有 extra](https://loaddensity.readthedocs.io/en/latest/Zh/doc/installation/installation_doc.html)（手册的中文版为繁体中文）

## 第一个测试

请只测试您有权施加负载的系统。想快速查看单个网址的表现：

```bash
loaddensity bench https://api.example.com/health --users 20 --duration 30
```

正式的测试是一个动作文件，也就是一串命令。将以下内容保存为 `smoke.json`：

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

二十个用户会重复这两个请求 30 秒。结果显示在 `smoke.html`。如果超过 1 % 的请求失败、最慢的 5 % 超过 500 毫秒，或发出的请求少于
500 个，命令就会以失败结束。

用 Python 编写相同的测试：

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

没有 `"engine": "asyncio"` 时，测试会在 Locust 上运行：

| | Locust（默认） | asyncio |
|---|---|---|
| 任务中的错误字段 | 忽略 | 测试开始前就拒绝 |
| Locust 的网页与插件 | 有 | 无 |
| 固定到达率、所有 HTTP 用户皆可用 HTTP/2 | 无 | 有 |
| 使用您自己的事件循环 | 无 | `run_async_load` |

## 可以测试什么

| 领域 | 用户类型 |
|---|---|
| 网络服务与 RPC | `http_user`, `fast_http_user`, `async_http_user`, `http3_user`, `websocket_user`, `graphql_ws_user`, `sse_user`, `soap_user`, `grpc_user`, `thrift_user`, `fuzz_http_user` |
| 消息队列 | `amqp_user`, `kafka_user`, `mqtt_user`, `nats_user`, `pulsar_user`, `zmq_user` |
| 数据库 | `sql_user`, `redis_user`, `memcached_user`, `mongo_user`, `cassandra_user`, `couchbase_user`, `elasticsearch_user`, `neo4j_user`, `etcd_user` |
| 基础设施 | `consul_user`, `vault_user`, `ldap_user` |
| 文件与邮件 | `ftp_user`, `sftp_user`, `smtp_user`, `imap_user` |
| 推送 | `apns_user`, `fcm_user`, `webpush_user` |
| 设备与 socket | `modbus_user`, `opcua_user`, `coap_user`, `snmp_user`, `socket_user` |

所有类型都能以相同的任务在两种引擎上运行，一个测试也能混合多种类型。[用户类型参考](https://loaddensity.readthedocs.io/en/latest/Zh/doc/user_types/user_type_reference.html)列出方法、字段与所需的 extra。

## 编写测试

任务可以按顺序、按权重、按条件执行，或以状态机的方式执行。响应中的值可以用在下一个请求，每个用户也有自己的变量与 cookie。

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

| 占位符 | 值 |
|---|---|
| `${env.NAME}` | 环境变量；密码与令牌请使用这种方式 |
| `${var.name}` | 来自 `variables` 的变量，或以 `extract` 从响应取得的值 |
| `${csv.source.column}`、`${db.source.column}` | CSV 文件或数据库查询的下一行 |
| `${uuid()}`、`${now()}`、`${randint(1, 6)}`、`${faker.email}` | 每个请求都生成新的值 |

更多：[动作文件](https://loaddensity.readthedocs.io/en/latest/Zh/doc/action_executor/action_executor_doc.html)、[HTTP 用户](https://loaddensity.readthedocs.io/en/latest/Zh/doc/http_users/http_users_doc.html)、[测试数据](https://loaddensity.readthedocs.io/en/latest/Zh/doc/parameter_resolver/parameter_resolver_doc.html)、[场景](https://loaddensity.readthedocs.io/en/latest/Zh/doc/scenarios/scenarios_doc.html)、[断言](https://loaddensity.readthedocs.io/en/latest/Zh/doc/assertions/assertions_doc.html)、[登录](https://loaddensity.readthedocs.io/en/latest/Zh/doc/auth/auth_doc.html)

## 选择负载

| `load_shape` | 负载 |
|---|---|
| 未设置 | 按 `spawn_rate` 启动用户，直到 `user_count` 个都在运行 |
| `stages` | 一串阶段，各有持续时间与用户数 |
| `spike` | 一般负载、突然涌入、一般负载 |
| `soak` | 持续数小时的稳定负载 |
| `arrival_rate` | 不论系统响应多慢，每秒都开始固定数量的流程（asyncio） |

```json
{"load_shape": "arrival_rate", "user_count": 300, "test_time": 180,
 "shape_config": {"stages": [{"duration": 60, "rate": 100}, {"duration": 120, "rate": 100}]}}
```

`preflight` 会在用户启动前确认服务器可以连接。`LD_install_failure_budget` 与 `LD_install_sla_guard` 会在失败过多或响应持续过慢时停止测试。`LD_install_network_conditioner` 可以加入延迟与丢包。

更多：[负载形状与寻找上限](https://loaddensity.readthedocs.io/en/latest/Zh/doc/load_shapes/load_shapes_doc.html)、[停止测试与施加压力](https://loaddensity.readthedocs.io/en/latest/Zh/doc/reliability/reliability_doc.html)

## 判断结果

- **阅读：** HTML、Markdown 与 PDF 报告，以及 PNG 图表。
- **处理：** JSON 摘要，以及 CSV、XLSX、JSON 或 XML 格式的单个请求。
- **CI：** JUnit、Allure、SARIF，以及显示在 GitHub 作业页面或 GitLab 合并请求中的摘要。
- **判定：** 规则不成立时，`LD_assert_sla` 会使运行失败。
- **比较：** `LD_persist_records` 将测试结果存入 SQLite 文件；`LD_diff_runs` 列出变慢或开始失败的项目。
- **观察：** 浏览器中的实时页面，以及 Prometheus、InfluxDB、StatsD、OpenTelemetry 与 Datadog 的导出器。
- **通知：** Slack、Teams、PagerDuty 与 Opsgenie。

```python
from je_load_density import diff_runs, list_runs

current, baseline = list_runs("runs.db", limit=2)
for regression in diff_runs("runs.db", baseline["id"], current["id"], tolerance=0.10)["regressions"]:
    print(regression["name"], regression["metrics"])
```

更多：[报告](https://loaddensity.readthedocs.io/en/latest/Zh/doc/generate_report/generate_report_doc.html)、[规则与比较](https://loaddensity.readthedocs.io/en/latest/Zh/doc/sla/sla_doc.html)、[记录](https://loaddensity.readthedocs.io/en/latest/Zh/doc/test_record/test_record_doc.html)、[实时页面](https://loaddensity.readthedocs.io/en/latest/Zh/doc/live_dashboard/live_dashboard_doc.html)、[指标](https://loaddensity.readthedocs.io/en/latest/Zh/doc/metrics/metrics_doc.html)、[通知](https://loaddensity.readthedocs.io/en/latest/Zh/doc/notifiers/notifiers_doc.html)

## 多台机器

所有机器都运行相同的动作文件，由环境变量指定各自的角色：

```bash
# on the master
LOAD_DENSITY_RUNNER_MODE=master LOAD_DENSITY_EXPECTED_WORKERS=2 loaddensity run load.json

# on every worker
LOAD_DENSITY_RUNNER_MODE=worker LOAD_DENSITY_MASTER_HOST=10.0.0.10 loaddensity run load.json
```

请在 `LD_start_test` 加上 `"distributed_records": true`；使用 asyncio 引擎时，还要在每台机器设置相同的密钥
`LOAD_DENSITY_CLUSTER_TOKEN`。`deploy/` 提供可自行构建的镜像、Helm chart、Kubernetes operator 与 Terraform；另有 Python 函数可在
AWS、Azure 与 Google Cloud 启动 worker。

更多：[多台机器](https://loaddensity.readthedocs.io/en/latest/Zh/doc/distributed/distributed_doc.html)

## 导入现有数据

浏览器录制文件（HAR）、Postman 集合、OpenAPI 文件、curl 命令、k6 脚本与 JMeter 计划都能转成动作文件：

```python
from je_load_density import har_to_action_json, load_har, write_action_json

write_action_json("session.json", har_to_action_json(load_har("session.har"), include=[r"^https://api\.example\.com/"]))
```

录制文件含有 cookie 与密码，分享前请先移除。

更多：[导入与录制](https://loaddensity.readthedocs.io/en/latest/Zh/doc/importers/importers_doc.html)

## 窗口、AI 助手、编辑器与 CI

- **窗口：** `python -m je_load_density.gui` 可以设置测试，将用户数、响应时间与每秒请求数画在同一条时间轴上，并比较已保存的测试结果。支持五种语言，以及深色与浅色主题。[更多](https://loaddensity.readthedocs.io/en/latest/Zh/doc/gui/gui_doc.html)
- **AI 助手：** MCP 服务器 `loaddensity-mcp` 提供 13 个工具，让 Claude 等助手编写并运行测试。
  Claude Code 的设置方式：`claude mcp add loaddensity -- loaddensity-mcp`。[更多](https://loaddensity.readthedocs.io/en/latest/Zh/doc/mcp_claude/mcp_claude_doc.html)
- **编辑器：** VS Code 扩展、JetBrains 插件、语言服务器，以及动作文件的 JSON Schema。
- **CI：** GitHub Action、pre-commit hook，以及其他系统的模板。[更多](https://loaddensity.readthedocs.io/en/latest/Zh/doc/editor_integration/editor_integration_doc.html)

```yaml
- uses: Jeffrey-Automations/LoadDensity@v0.0.86
  with:
    action-file: load_tests/smoke.json
```

| 命令 | 用途 |
|---|---|
| `loaddensity run FILE` | 运行一个动作文件 |
| `loaddensity run-dir FOLDER` | 运行文件夹中的所有动作文件 |
| `loaddensity run-str TEXT` | 运行以文本传入的 JSON |
| `loaddensity bench URL` | 测量单个网址 |
| `loaddensity init FOLDER` | 创建含有示例的文件夹 |
| `loaddensity shell` | 打开已加载 LoadDensity 的 Python 提示符 |
| `loaddensity serve` | 运行通过网络传来的动作文件 |

更多：[命令行](https://loaddensity.readthedocs.io/en/latest/Zh/doc/cli/cli_doc.html)

## 安全

- 动作文件只能运行 `LD_...` 命令与少数无害的 Python 函数。部分命令仍会写入文件与发出请求，因此运行他人提供的文件前请先阅读内容。
- 请将机密数据放在环境变量。日志中的密码与令牌会被遮蔽。
- 除非设置令牌，`loaddensity serve` 没有登录机制。开放到网络前，请先阅读[远程控制](https://loaddensity.readthedocs.io/en/latest/Zh/doc/socket_server/socket_server_doc.html)。
- [安全检查](https://loaddensity.readthedocs.io/en/latest/Zh/doc/security_testing/security_testing_doc.html)会发出看似攻击的请求，请只在获得许可的系统上使用。

请按照 [SECURITY.md](../SECURITY.md) 的说明，以非公开方式报告漏洞。

## 文档

- [使用手册](https://loaddensity.readthedocs.io/en/latest/)，提供英文与繁体中文
- [快速上手](https://loaddensity.readthedocs.io/en/latest/Zh/doc/getting_started/getting_started_doc.html)
- [命令参考](https://loaddensity.readthedocs.io/en/latest/Zh/doc/action_executor/command_reference.html)：所有 `LD_...` 命令与参数
- [用户类型参考](https://loaddensity.readthedocs.io/en/latest/Zh/doc/user_types/user_type_reference.html)
- [示例](../examples/README.md)：`examples/` 文件夹提供 12 个可以运行的示例
- [本机实验环境](../docker/README.md)：`docker compose -f docker/docker-compose.yml up -d` 会启动可供示例使用的服务器
- [架构](../architecture.md)与[更新记录](../docs/updates/README.md)，供贡献者参考

## 开发

```bash
git clone https://github.com/Jeffrey-Automations/LoadDensity.git
cd LoadDensity
pip install -e ".[all]"
pip install -r dev_requirements.txt
pytest test/
python scripts/docs_reference.py --check
```

最后一行会检查手册的参考页面是否与代码一致。Pull request 请提交到 `dev`，并先阅读 [CONTRIBUTING.md](../CONTRIBUTING.md)。

## 许可证

MIT，见 [LICENSE](../LICENSE)。
