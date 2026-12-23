# LoadDensity

<p align="center">
  <strong>Load tests for web services, message brokers, databases, devices and more, written in JSON or Python, run on Locust or asyncio.</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/je-load-density/"><img src="https://img.shields.io/pypi/v/je_load_density" alt="PyPI version"></a>
  <a href="https://pypi.org/project/je-load-density/"><img src="https://img.shields.io/pypi/pyversions/je_load_density" alt="Python versions"></a>
  <a href="https://github.com/Jeffrey-Automations/LoadDensity/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Jeffrey-Automations/LoadDensity" alt="License"></a>
  <a href="https://loaddensity.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/loaddensity/badge/?version=latest" alt="Documentation status"></a>
</p>

<p align="center">
  <a href="README/README_zh-TW.md">繁體中文</a> |
  <a href="README/README_zh-CN.md">简体中文</a>
</p>

LoadDensity simulates many users of a system and measures how it copes. You describe what the users do in a JSON file, in
Python, or in a window. LoadDensity runs them, shows the figures while the test runs, writes reports, and tells your CI
job whether the result is good enough.

<p align="center"><img src="https://raw.githubusercontent.com/Jeffrey-Automations/LoadDensity/main/docs/source/_static/gui_running.png" width="860" alt="The window during a test, with users, response time and requests per second on one time axis"></p>

- **One format for everything.** Web, message brokers, databases, files, mail and devices use the same action file.
- **Two engines.** Locust with its ecosystem, or a light asyncio engine that checks your tasks before it starts.
- **Realistic users.** Logins, values taken from earlier answers, data from CSV files and databases, mixed kinds of users.
- **Honest results.** Every request is recorded. Rules decide whether a run passed, and saved runs can be compared.
- **Made for CI.** Exit codes, JUnit, Markdown and SARIF reports, a GitHub Action, and guards that stop a hopeless test.
- **From one laptop to a cluster.** The same file runs on one machine, on a master with workers, or on Kubernetes.

## Contents

- [Install](#install)
- [First test](#first-test)
- [What it can test](#what-it-can-test)
- [Write a test](#write-a-test)
- [Choose the load](#choose-the-load)
- [Judge the result](#judge-the-result)
- [Several machines](#several-machines)
- [Import what you have](#import-what-you-have)
- [Window, assistants, editors and CI](#window-assistants-editors-and-ci)
- [Safety](#safety)
- [Documentation](#documentation)
- [Development](#development)
- [License](#license)

## Install

Python 3.11 or newer, on Windows, macOS or Linux (also on a Raspberry Pi).

```bash
pip install je_load_density
```

That is enough for HTTP. Other protocols need a client library, which comes with an extra:

```bash
pip install "je_load_density[redis,mqtt]"
pip install "je_load_density[gui]"
pip install "je_load_density[all]"
```

[All extras](https://loaddensity.readthedocs.io/en/latest/En/doc/installation/installation_doc.html)

## First test

Test only systems that you may put under load. The quickest look at one address:

```bash
loaddensity bench https://api.example.com/health --users 20 --duration 30
```

A real test is an action file, a list of commands. Save this as `smoke.json`:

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

Twenty users repeat the two requests for 30 seconds. `smoke.html` shows the result. The command fails when more than 1 %
of the requests failed, when the slowest 5 % took longer than 500 ms, or when fewer than 500 requests were sent.

The same in Python:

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

Without `"engine": "asyncio"` the test runs on Locust:

| | Locust (default) | asyncio |
|---|---|---|
| Wrong fields in a task | ignored | refused before the test starts |
| Locust's web page and plugins | yes | no |
| Constant arrival rate, HTTP/2 for all HTTP users | no | yes |
| Your own event loop | no | `run_async_load` |

## What it can test

| Area | User types |
|---|---|
| Web and RPC | `http_user`, `fast_http_user`, `async_http_user`, `http3_user`, `websocket_user`, `graphql_ws_user`, `sse_user`, `soap_user`, `grpc_user`, `thrift_user`, `fuzz_http_user` |
| Message brokers | `amqp_user`, `kafka_user`, `mqtt_user`, `nats_user`, `pulsar_user`, `zmq_user` |
| Databases | `sql_user`, `redis_user`, `memcached_user`, `mongo_user`, `cassandra_user`, `couchbase_user`, `elasticsearch_user`, `neo4j_user`, `etcd_user` |
| Infrastructure | `consul_user`, `vault_user`, `ldap_user` |
| Files and mail | `ftp_user`, `sftp_user`, `smtp_user`, `imap_user` |
| Push | `apns_user`, `fcm_user`, `webpush_user` |
| Devices and sockets | `modbus_user`, `opcua_user`, `coap_user`, `snmp_user`, `socket_user` |

All of them run on both engines with the same tasks, and one test can mix them. The
[user type reference](https://loaddensity.readthedocs.io/en/latest/En/doc/user_types/user_type_reference.html) lists methods, fields and extras.

## Write a test

Tasks run in order, by weight, by condition, or as a state machine. Values from one answer feed the next request, and
every user has variables and cookies of its own.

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

| Placeholder | Value |
|---|---|
| `${env.NAME}` | Environment variable; use it for passwords and tokens |
| `${var.name}` | Variable from `variables`, or taken from an answer with `extract` |
| `${csv.source.column}`, `${db.source.column}` | Next row of a CSV file or a database query |
| `${uuid()}`, `${now()}`, `${randint(1, 6)}`, `${faker.email}` | New value for every request |

More: [action files](https://loaddensity.readthedocs.io/en/latest/En/doc/action_executor/action_executor_doc.html),
[HTTP users](https://loaddensity.readthedocs.io/en/latest/En/doc/http_users/http_users_doc.html),
[test data](https://loaddensity.readthedocs.io/en/latest/En/doc/parameter_resolver/parameter_resolver_doc.html),
[scenarios](https://loaddensity.readthedocs.io/en/latest/En/doc/scenarios/scenarios_doc.html),
[assertions](https://loaddensity.readthedocs.io/en/latest/En/doc/assertions/assertions_doc.html),
[login](https://loaddensity.readthedocs.io/en/latest/En/doc/auth/auth_doc.html)

## Choose the load

| `load_shape` | Load |
|---|---|
| none | Users start at `spawn_rate` until `user_count` run |
| `stages` | A list of steps, each with a duration and a number of users |
| `spike` | Normal load, a rush, normal load |
| `soak` | Steady load for hours |
| `arrival_rate` | A fixed number of journeys per second, however slowly the system answers (asyncio) |

```json
{"load_shape": "arrival_rate", "user_count": 300, "test_time": 180,
 "shape_config": {"stages": [{"duration": 60, "rate": 100}, {"duration": 120, "rate": 100}]}}
```

`preflight` checks that the servers can be reached before users start. `LD_install_failure_budget` and
`LD_install_sla_guard` stop a test in which too much fails or answers stay too slow.
`LD_install_network_conditioner` adds delay and loss.

More: [load shapes and finding the limit](https://loaddensity.readthedocs.io/en/latest/En/doc/load_shapes/load_shapes_doc.html),
[stopping and stressing](https://loaddensity.readthedocs.io/en/latest/En/doc/reliability/reliability_doc.html)

## Judge the result

- **Read:** HTML, Markdown and PDF reports, charts as PNG.
- **Process:** summary as JSON, single requests as CSV, XLSX, JSON or XML.
- **CI:** JUnit, Allure, SARIF, and a summary on the page of a GitHub job or in a GitLab merge request.
- **Decide:** `LD_assert_sla` fails the run when a rule does not hold.
- **Compare:** `LD_persist_records` saves a run to a SQLite file; `LD_diff_runs` lists what became slower or fails now.
- **Watch:** a live page in the browser, and exporters for Prometheus, InfluxDB, StatsD, OpenTelemetry and Datadog.
- **Tell others:** Slack, Teams, PagerDuty and Opsgenie.

```python
from je_load_density import diff_runs, list_runs

current, baseline = list_runs("runs.db", limit=2)
for regression in diff_runs("runs.db", baseline["id"], current["id"], tolerance=0.10)["regressions"]:
    print(regression["name"], regression["metrics"])
```

More: [reports](https://loaddensity.readthedocs.io/en/latest/En/doc/generate_report/generate_report_doc.html),
[rules and comparisons](https://loaddensity.readthedocs.io/en/latest/En/doc/sla/sla_doc.html),
[records](https://loaddensity.readthedocs.io/en/latest/En/doc/test_record/test_record_doc.html),
[live page](https://loaddensity.readthedocs.io/en/latest/En/doc/live_dashboard/live_dashboard_doc.html),
[metrics](https://loaddensity.readthedocs.io/en/latest/En/doc/metrics/metrics_doc.html),
[notifications](https://loaddensity.readthedocs.io/en/latest/En/doc/notifiers/notifiers_doc.html)

## Several machines

All machines run the same action file. The environment tells each its role:

```bash
# on the master
LOAD_DENSITY_RUNNER_MODE=master LOAD_DENSITY_EXPECTED_WORKERS=2 loaddensity run load.json

# on every worker
LOAD_DENSITY_RUNNER_MODE=worker LOAD_DENSITY_MASTER_HOST=10.0.0.10 loaddensity run load.json
```

Add `"distributed_records": true` to `LD_start_test`, and set the same secret `LOAD_DENSITY_CLUSTER_TOKEN` everywhere for
the asyncio engine. `deploy/` holds an image to build, a Helm chart, a Kubernetes operator and Terraform; Python functions
start workers on AWS, Azure and Google Cloud.

More: [several machines](https://loaddensity.readthedocs.io/en/latest/En/doc/distributed/distributed_doc.html)

## Import what you have

Browser recordings (HAR), Postman collections, OpenAPI files, curl commands, k6 scripts and JMeter plans become action
files:

```python
from je_load_density import har_to_action_json, load_har, write_action_json

write_action_json("session.json", har_to_action_json(load_har("session.har"), include=[r"^https://api\.example\.com/"]))
```

Recordings contain cookies and passwords; remove them before you share the file.

More: [import and record](https://loaddensity.readthedocs.io/en/latest/En/doc/importers/importers_doc.html)

## Window, assistants, editors and CI

- **Window:** `python -m je_load_density.gui` sets up a test, draws users, response times and requests per second on one time
  axis, and compares saved runs. It speaks five languages and has a dark and a light theme.
  [More](https://loaddensity.readthedocs.io/en/latest/En/doc/gui/gui_doc.html)
- **AI assistants:** the MCP server `loaddensity-mcp` exposes 13 tools, so that Claude and others can write and run tests.
  For Claude Code: `claude mcp add loaddensity -- loaddensity-mcp`. [More](https://loaddensity.readthedocs.io/en/latest/En/doc/mcp_claude/mcp_claude_doc.html)
- **Editors:** a VS Code extension, a JetBrains plugin, a language server and a JSON Schema for action files.
- **CI:** a GitHub Action, a pre-commit hook, and templates for other systems.
  [More](https://loaddensity.readthedocs.io/en/latest/En/doc/editor_integration/editor_integration_doc.html)

```yaml
- uses: Jeffrey-Automations/LoadDensity@v0.0.86
  with:
    action-file: load_tests/smoke.json
```

| Command | What it does |
|---|---|
| `loaddensity run FILE` | Runs an action file |
| `loaddensity run-dir FOLDER` | Runs all action files of a folder |
| `loaddensity run-str TEXT` | Runs JSON given as text |
| `loaddensity bench URL` | Measures one address |
| `loaddensity init FOLDER` | Creates a folder with an example |
| `loaddensity shell` | Opens a Python prompt with LoadDensity loaded |
| `loaddensity serve` | Runs action files sent over the network |

More: [command line](https://loaddensity.readthedocs.io/en/latest/En/doc/cli/cli_doc.html)

## Safety

- An action file can run the `LD_...` commands and a few harmless Python functions, and nothing else. Some commands still
  write files and send requests, so read a file from others before you run it.
- Keep secrets in environment variables. Passwords and tokens are masked in the log.
- `loaddensity serve` has no login unless you set a token. Read
  [remote control](https://loaddensity.readthedocs.io/en/latest/En/doc/socket_server/socket_server_doc.html) before you open it to a network.
- The [security checks](https://loaddensity.readthedocs.io/en/latest/En/doc/security_testing/security_testing_doc.html) send requests that look like attacks.
  Use them only where you have permission.

Report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md).

## Documentation

- [Manual](https://loaddensity.readthedocs.io/en/latest/), in English and Traditional Chinese
- [Getting started](https://loaddensity.readthedocs.io/en/latest/En/doc/getting_started/getting_started_doc.html)
- [Command reference](https://loaddensity.readthedocs.io/en/latest/En/doc/action_executor/command_reference.html): all `LD_...` commands with their arguments
- [User type reference](https://loaddensity.readthedocs.io/en/latest/En/doc/user_types/user_type_reference.html)
- [Examples](examples/README.md): the folder `examples/` ships 12 runnable recipes
- [Local lab](docker/README.md): `docker compose -f docker/docker-compose.yml up -d` starts servers to try them on
- [Architecture](architecture.md) and [update log](docs/updates/README.md), for contributors

## Development

```bash
git clone https://github.com/Jeffrey-Automations/LoadDensity.git
cd LoadDensity
pip install -e ".[all]"
pip install -r dev_requirements.txt
pytest test/
python scripts/docs_reference.py --check
```

The last line tells whether the reference pages of the manual match the code. Pull requests go to `dev`. Read
[CONTRIBUTING.md](CONTRIBUTING.md) first.

## License

MIT, see [LICENSE](LICENSE).
