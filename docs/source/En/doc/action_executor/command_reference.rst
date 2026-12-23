.. This page is written by scripts/docs_reference.py. Edit the texts in docs/reference instead.

Command reference
=================

Every ``LD_*`` command with its parameters. Commands run from action files, the control socket and the MCP server; :doc:`../action_executor/action_executor_doc` explains how to write them. Most of them exist as a Python function of ``je_load_density`` too.

Run and control
---------------

``LD_start_test``
    Run a load test.

    Parameters: ``user_detail_dict``, ``user_count=50``, ``spawn_rate=10``, ``test_time=60``, ``web_ui_dict=None``, ``runner_mode='local'``, ``load_shape=None``, ``shape_config=None``, ``**kwargs``. Python: ``start_test``.

``LD_execute_action``
    Run another list of actions.

    Parameters: ``action_list``. Python: ``execute_action``.

``LD_execute_files``
    Run several action files in order.

    Parameters: ``execute_files_list``. Python: ``execute_files``.

``LD_add_package_to_executor``
    Add the functions of a package as commands. The environment must allow the package first.

    Parameters: ``package``.

``LD_start_socket_server``
    Start the control socket.

    Parameters: ``*args``, ``**kwargs``.

``LD_find_breaking_point``
    Search for the most users a target takes. ``probe`` is a Python function. Useful from Python only: an action file cannot hold a function.

    Parameters: ``probe``, ``min_users=1``, ``max_users=1000``, ``failure_threshold=0.01``, ``max_iterations=12``. Python: ``find_breaking_point``.

Variables and test data
-----------------------

``LD_register_variable``
    Set one variable.

    Parameters: ``name``, ``value``. Python: ``register_variable``.

``LD_register_variables``
    Set several variables.

    Parameters: ``variables``. Python: ``register_variables``.

``LD_register_csv_source``
    Read rows from a CSV file.

    Parameters: ``name``, ``file_path``, ``cycle=True``. Python: ``register_csv_source``.

``LD_register_csv_sources``
    Read rows from several CSV files.

    Parameters: ``sources``. Python: ``register_csv_sources``.

``LD_register_db_source``
    Read rows from a database query.

    Parameters: ``name``, ``connection_string``, ``query``, ``cycle=True``. Python: ``register_db_source``.

``LD_register_db_sources``
    Read rows from several queries.

    Parameters: ``sources``. Python: ``register_db_sources``.

``LD_clear_resolver``
    Forget all variables and sources.

    No parameters.

``LD_build_user``
    Make up one user with name, e-mail and password.

    Parameters: ``overrides=None``. Python: ``build_user``.

``LD_build_user_pool``
    Make up several users.

    Parameters: ``count``, ``overrides=None``. Python: ``build_user_pool``.

``LD_apply_db_fixture``
    Run SQL statements before a test.

    Parameters: ``database_url``, ``setup_sql=None``, ``teardown_sql=None``. Python: ``apply_fixture``.

``LD_run_db_teardown``
    Run the ``teardown_sql`` of a fixture.

    Parameters: ``fixture``. Python: ``run_teardown``.

``LD_pii_scrub``
    Replace personal data in a value and everything inside it.

    Parameters: ``value``.

``LD_pii_scrub_string``
    Replace personal data in a text.

    Parameters: ``text``.

Records and saved runs
----------------------

``LD_summary``
    Return totals and percentiles of the records.

    Parameters: ``success=None``, ``failures=None``. Python: ``build_summary``.

``LD_configure_records``
    Choose how much of each request is kept.

    Parameters: ``response_bodies='failures'``, ``max_body_chars=10000``, ``max_records=None``. Python: ``configure_records``.

``LD_clear_records``
    Forget all records.

    No parameters.

``LD_persist_records``
    Save the records as a run in a SQLite file.

    Parameters: ``database_path``, ``label=None``, ``metadata=None``. Python: ``persist_records``.

``LD_list_runs``
    List the saved runs.

    Parameters: ``database_path``, ``limit=20``. Python: ``list_runs``.

``LD_fetch_run_records``
    Read the records of a saved run.

    Parameters: ``database_path``, ``run_id``. Python: ``fetch_run_records``.

``LD_tag_run``
    Attach tags to a saved run.

    Parameters: ``database_path``, ``run_id``, ``tags``. Python: ``tag_run``.

``LD_list_tags``
    Read the tags of a saved run.

    Parameters: ``database_path``, ``run_id``. Python: ``list_tags``.

``LD_search_runs_by_tag``
    Find saved runs by a tag.

    Parameters: ``database_path``, ``key``, ``value``. Python: ``search_runs_by_tag``.

Reports
-------

``LD_generate_html_report``
    Write an HTML report.

    Parameters: ``html_name='default_name'``. Python: ``generate_html_report``.

``LD_generate_html``
    Return the parts of the HTML report without writing a file.

    No parameters. Python: ``generate_html``.

``LD_generate_json_report``
    Write successes and failures as two JSON files.

    Parameters: ``json_file_name='default_name'``. Python: ``generate_json_report``.

``LD_generate_json``
    Return the JSON records without writing a file.

    No parameters. Python: ``generate_json``.

``LD_generate_xml_report``
    Write successes and failures as two XML files.

    Parameters: ``xml_file_name='default_name'``. Python: ``generate_xml_report``.

``LD_generate_xml``
    Return the XML text without writing a file.

    No parameters. Python: ``generate_xml``.

``LD_generate_csv_report``
    Write all requests as one CSV file.

    Parameters: ``csv_name='default_name'``. Python: ``generate_csv_report``.

``LD_generate_junit_report``
    Write JUnit XML for CI systems.

    Parameters: ``report_name='loaddensity-junit'``. Python: ``generate_junit_report``.

``LD_generate_summary_report``
    Write totals and percentiles as JSON.

    Parameters: ``report_name='loaddensity-summary'``. Python: ``generate_summary_report``.

``LD_generate_markdown_report``
    Write a readable result as Markdown.

    Parameters: ``report_name='loaddensity-report'``, ``title='LoadDensity run'``, ``rules=None``, ``github_step_summary=False``. Python: ``generate_markdown_report``.

``LD_generate_chart_report``
    Draw response time and throughput as PNG files.

    Parameters: ``report_name='loaddensity-charts'``, ``bucket_size_seconds=1.0``, ``max_buckets=10000``. Python: ``generate_chart_report``.

``LD_generate_histogram_report``
    Draw the distribution of response times as PNG files.

    Parameters: ``report_name='loaddensity-histogram'``, ``bins=50``. Python: ``generate_histogram_report``.

``LD_generate_pdf_report``
    Write a one-page PDF.

    Parameters: ``report_name='loaddensity-summary'``, ``summary=None``, ``title='LoadDensity run'``. Python: ``generate_pdf_report``.

``LD_generate_excel_report``
    Write all requests as an XLSX file.

    Parameters: ``report_name='loaddensity-records'``, ``extra_label=None``. Python: ``generate_excel_report``.

``LD_generate_allure_report``
    Write result files for Allure.

    Parameters: ``output_dir='allure-results'``, ``label=None``. Python: ``generate_allure_report``.

``LD_generate_sarif_report``
    Write failures as SARIF for code scanning.

    Parameters: ``report_name='loaddensity-sarif'``, ``tool_version='1.0'``, ``extra_records=None``. Python: ``generate_sarif_report``.

``LD_generate_cyclonedx_report``
    Write a CycloneDX list of the installed packages.

    Parameters: ``report_name='loaddensity-sbom'``. Python: ``generate_cyclonedx_report``.

``LD_generate_service_map``
    Write which endpoint was called after which.

    Parameters: ``report_name='loaddensity-service-map'``, ``min_weight=1``. Python: ``generate_service_map``.

``LD_generate_cost_report``
    Estimate what the run cost.

    Parameters: ``report_name='loaddensity-cost'``, ``duration_seconds=0.0``, ``workers=1``, ``hourly_rate_usd=0.05``, ``egress_gb=0.0``, ``egress_rate_usd_per_gb=0.09``, ``extras_usd=None``. Python: ``generate_cost_report``.

Goals and comparison
--------------------

``LD_assert_sla``
    Fail when a rule is broken.

    Parameters: ``rules``, ``summary=None``. Python: ``assert_sla``.

``LD_evaluate_sla``
    Return the result of every rule without failing.

    Parameters: ``rules``, ``summary=None``. Python: ``evaluate_sla``.

``LD_calibrate_sla``
    Suggest rules that the last runs would have met.

    Parameters: ``database_path``, ``runs_to_use=10``, ``tolerance_pct=10.0``, ``name_filter=None``. Python: ``calibrate_sla``.

``LD_diff_runs``
    Compare two saved runs.

    Parameters: ``database_path``, ``baseline_run_id``, ``current_run_id``, ``tolerance=0.1``. Python: ``diff_runs``.

``LD_trend_runs``
    Show how the last runs developed.

    Parameters: ``database_path``, ``limit=10``, ``name_filter=None``. Python: ``trend_runs``.

``LD_canary_verdict``
    Decide between ``promote`` and ``rollback`` from two summaries.

    Parameters: ``baseline_summary``, ``candidate_summary``, ``sla_rules``, ``tolerance_pct=10.0``. Python: ``canary_verdict``.

``LD_cluster_errors``
    Group similar error messages.

    Parameters: ``records=None``. Python: ``cluster_errors``.

``LD_build_root_cause_prompt``
    Collect what a language model needs to look for a cause. Nothing is sent.

    Parameters: ``diff_report``, ``error_clusters``, ``summary``, ``extra_context=None``, ``include_git_log=True``. Python: ``build_root_cause_prompt``.

``LD_render_prompt_text``
    Turn that collection into text.

    Parameters: ``context``. Python: ``render_prompt_text``.

Guards during a run
-------------------

``LD_install_failure_budget``
    Stop runs in which too many requests fail.

    Parameters: ``threshold=0.05``, ``window_seconds=30.0``, ``min_samples=50``. Python: ``install_failure_budget``.

``LD_uninstall_failure_budget``
    Remove that guard.

    No parameters. Python: ``uninstall_failure_budget``.

``LD_install_sla_guard``
    Stop runs that keep breaking rules.

    Parameters: ``rules``, ``window_seconds=30.0``, ``min_samples=50``, ``grace_seconds=0.0``, ``breaches=3``. Python: ``install_sla_guard``.

``LD_uninstall_sla_guard``
    Remove that guard.

    No parameters. Python: ``uninstall_sla_guard``.

``LD_install_network_conditioner``
    Add delay and loss to the requests.

    Parameters: ``latency_ms=0.0``, ``jitter_ms=0.0``, ``loss_rate=0.0``, ``name_filter=None``. Python: ``install_network_conditioner``.

``LD_uninstall_network_conditioner``
    Remove them.

    No parameters. Python: ``uninstall_network_conditioner``.

Dashboard and metrics
---------------------

``LD_start_dashboard``
    Start the live page.

    Parameters: ``host='127.0.0.1'``, ``port=8765``, ``refresh_seconds=1.0``, ``window_seconds=10.0``. Python: ``start_dashboard``.

``LD_stop_dashboard``
    Stop it.

    No parameters. Python: ``stop_dashboard``.

``LD_start_prometheus_exporter``
    Offer metrics to Prometheus.

    Parameters: ``port=9646``, ``addr='127.0.0.1'``. Python: ``start_prometheus_exporter``.

``LD_stop_prometheus_exporter``
    Stop counting; the port stays open until the process ends.

    No parameters. Python: ``stop_prometheus_exporter``.

``LD_start_influxdb_sink``
    Send every request to InfluxDB.

    Parameters: ``transport='udp'``, ``host='127.0.0.1'``, ``port=8089``, ``url=None``, ``token=None``, ``measurement='loaddensity_request'``, ``timeout=2.0``. Python: ``start_influxdb_sink``.

``LD_stop_influxdb_sink``
    Stop it.

    No parameters. Python: ``stop_influxdb_sink``.

``LD_start_opentelemetry_exporter``
    Send metrics over OTLP.

    Parameters: ``endpoint=None``, ``service_name='loaddensity'``, ``export_interval_ms=5000``. Python: ``start_opentelemetry_exporter``.

``LD_stop_opentelemetry_exporter``
    Stop it.

    No parameters. Python: ``stop_opentelemetry_exporter``.

``LD_start_opentelemetry_tracing_exporter``
    Send a trace span per request over OTLP.

    Parameters: ``endpoint=None``, ``service_name='loaddensity'``. Python: ``start_opentelemetry_tracing_exporter``.

``LD_stop_opentelemetry_tracing_exporter``
    Stop it.

    No parameters. Python: ``stop_opentelemetry_tracing_exporter``.

``LD_start_statsd_sink``
    Send metrics to a StatsD or Datadog agent.

    Parameters: ``host='127.0.0.1'``, ``port=8125``, ``prefix='loaddensity'``. Python: ``start_statsd_sink``.

``LD_stop_statsd_sink``
    Stop it.

    No parameters. Python: ``stop_statsd_sink``.

``LD_start_datadog_apm_exporter``
    Send a Datadog span per request.

    Parameters: ``service='loaddensity'``, ``env=None``, ``agent_url=None``. Python: ``start_datadog_apm_exporter``.

``LD_stop_datadog_apm_exporter``
    Stop it.

    No parameters. Python: ``stop_datadog_apm_exporter``.

Notifications
-------------

``LD_post_slack_summary``
    Post the result to Slack.

    Parameters: ``webhook_url``, ``summary=None``, ``title='LoadDensity run'``, ``timeout=5.0``. Python: ``post_slack_summary``.

``LD_post_teams_summary``
    Post the result to Microsoft Teams.

    Parameters: ``webhook_url``, ``summary=None``, ``title='LoadDensity run'``, ``timeout=5.0``. Python: ``post_teams_summary``.

``LD_post_pagerduty_event``
    Open an incident in PagerDuty.

    Parameters: ``routing_key``, ``summary=None``, ``title='LoadDensity SLA breach'``, ``severity='error'``, ``api_url='https://events.pagerduty.com/v2/enqueue'``, ``timeout=5.0``. Python: ``post_pagerduty_event``.

``LD_post_opsgenie_alert``
    Open an alert in Opsgenie.

    Parameters: ``api_key``, ``summary=None``, ``message='LoadDensity SLA breach'``, ``priority='P3'``, ``api_url='https://api.opsgenie.com/v2/alerts'``, ``timeout=5.0``. Python: ``post_opsgenie_alert``.

``LD_post_gitlab_mr_summary``
    Comment on a GitLab merge request.

    Parameters: ``project_id``, ``merge_request_iid``, ``token``, ``summary=None``, ``base_url='https://gitlab.com/api/v4'``, ``title='LoadDensity run'``, ``timeout=5.0``. Python: ``post_gitlab_mr_summary``.

``LD_emit_github_annotations``
    Print failures as GitHub annotations.

    Parameters: ``title='LoadDensity'``. Python: ``emit_github_annotations``.

Import and record
-----------------

``LD_load_har``
    Read a HAR file.

    Parameters: ``file_path``. Python: ``load_har``.

``LD_har_to_tasks``
    Turn a HAR document into tasks.

    Parameters: ``har``, ``include=None``, ``exclude=None``. Python: ``har_to_tasks``.

``LD_har_to_action_json``
    Turn a HAR document into an action document.

    Parameters: ``har``, ``user='fast_http_user'``, ``user_count=10``, ``spawn_rate=5``, ``test_time=60``, ``include=None``, ``exclude=None``. Python: ``har_to_action_json``.

``LD_load_postman_collection``
    Read a Postman collection.

    Parameters: ``file_path``. Python: ``load_postman_collection``.

``LD_postman_to_tasks``
    Turn a collection into tasks.

    Parameters: ``collection``. Python: ``postman_to_tasks``.

``LD_postman_to_action_json``
    Turn a collection into an action document.

    Parameters: ``collection``, ``user='fast_http_user'``, ``user_count=10``, ``spawn_rate=5``, ``test_time=60``. Python: ``postman_to_action_json``.

``LD_load_openapi``
    Read an OpenAPI description.

    Parameters: ``file_path``. Python: ``load_openapi``.

``LD_openapi_to_tasks``
    Turn a description into tasks.

    Parameters: ``spec``, ``base_url=None``. Python: ``openapi_to_tasks``.

``LD_openapi_to_action_json``
    Turn a description into an action document.

    Parameters: ``spec``, ``user='fast_http_user'``, ``user_count=10``, ``spawn_rate=5``, ``test_time=60``. Python: ``openapi_to_action_json``.

``LD_generate_from_openapi``
    Read an OpenAPI file and return an action document.

    Parameters: ``openapi_path``, ``user='fast_http_user'``, ``user_count=20``, ``spawn_rate=5``, ``test_time=60``, ``variables=None``, ``base_url=None``. Python: ``generate_from_openapi``.

``LD_curl_to_task``
    Turn one cURL command into a task.

    Parameters: ``command``. Python: ``curl_to_task``.

``LD_generate_from_curls``
    Turn several cURL commands into an action document.

    Parameters: ``curls``, ``user='fast_http_user'``, ``user_count=20``, ``spawn_rate=5``, ``test_time=60``, ``variables=None``. Python: ``generate_from_curls``.

``LD_load_k6_script``
    Read a k6 script.

    Parameters: ``file_path``. Python: ``load_k6_script``.

``LD_k6_script_to_tasks``
    Turn the ``http`` calls of a k6 script into tasks.

    Parameters: ``source``. Python: ``k6_script_to_tasks``.

``LD_k6_script_to_action_json``
    Turn a k6 script into an action document.

    Parameters: ``source``, ``user='fast_http_user'``, ``user_count=10``, ``spawn_rate=5``, ``test_time=60``. Python: ``k6_script_to_action_json``.

``LD_load_jmeter_jmx``
    Read a JMeter plan.

    Parameters: ``file_path``. Python: ``load_jmeter_jmx``.

``LD_jmeter_to_tasks``
    Turn a JMeter plan into tasks.

    Parameters: ``root``. Python: ``jmeter_to_tasks``.

``LD_jmeter_to_action_json``
    Turn a JMeter plan into an action document.

    Parameters: ``root``, ``user='fast_http_user'``, ``user_count=10``, ``spawn_rate=5``, ``test_time=60``. Python: ``jmeter_to_action_json``.

``LD_cdp_discover_targets``
    List the tabs of a Chrome started for debugging.

    Parameters: ``devtools_url='http://127.0.0.1:9222'``.

``LD_cdp_capture_session``
    Record the requests of a tab.

    Parameters: ``target_ws_url``, ``duration_seconds=30.0``, ``timeout_seconds=1.0``. Python: ``capture_cdp_session``.

``LD_cdp_capture_to_har``
    Record the requests of a tab into a HAR file.

    Parameters: ``target_ws_url``, ``output_path``, ``duration_seconds=30.0``. Python: ``capture_cdp_to_har``.

Action files
------------

``LD_lint_action``
    Check an action document.

    Parameters: ``actions``, ``known_commands=None``. Python: ``lint_action``.

``LD_lint_action_file``
    Check an action file.

    Parameters: ``path``, ``known_commands=None``. Python: ``lint_action_file``.

``LD_format_action_document``
    Return an action document in the usual form.

    Parameters: ``doc``. Python: ``format_action_document``.

``LD_format_action_file``
    Format an action file in place.

    Parameters: ``file_path``, ``indent=2``. Python: ``format_action_file``.

``LD_format_action_string``
    Format the text of an action document.

    Parameters: ``text``, ``indent=2``. Python: ``format_action_string``.

``LD_export_schema``
    Write the JSON Schema of action files.

    Parameters: ``path``, ``known_commands=None``. Python: ``export_schema``.

``LD_read_action_yaml``
    Read an action document from YAML.

    Parameters: ``yaml_file_path``. Python: ``read_action_yaml``.

``LD_write_action_yaml``
    Write an action document as YAML.

    Parameters: ``yaml_save_path``, ``action_doc``. Python: ``write_action_yaml``.

``LD_read_action_toml``
    Read an action document from TOML.

    Parameters: ``toml_file_path``. Python: ``read_action_toml``.

``LD_write_action_toml``
    Write an action document as TOML.

    Parameters: ``toml_save_path``, ``action_doc``. Python: ``write_action_toml``.

``LD_index_catalog``
    Collect the action files of several folders with their metadata.

    Parameters: ``directories``. Python: ``index_catalog``.

``LD_search_catalog``
    Filter that collection.

    Parameters: ``entries``, ``tag=None``, ``owner=None``, ``text=None``. Python: ``search_catalog``.

Faults and stand-ins
--------------------

``LD_toxiproxy_create_proxy``
    Create a proxy in Toxiproxy.

    Parameters: ``name``, ``listen``, ``upstream``, ``enabled=True``, ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_list_proxies``
    List its proxies.

    Parameters: ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_add_toxic``
    Add any toxic to a proxy.

    Parameters: ``proxy_name``, ``toxic_name``, ``toxic_type``, ``attributes``, ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_remove_toxic``
    Remove a toxic.

    Parameters: ``proxy_name``, ``toxic_name``, ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_install_latency``
    Slow a proxy down.

    Parameters: ``proxy_name``, ``latency_ms``, ``jitter_ms=0``, ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_install_bandwidth``
    Limit the bandwidth of a proxy.

    Parameters: ``proxy_name``, ``rate_kbps``, ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_reset_all``
    Remove all toxics and enable all proxies.

    Parameters: ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_toxiproxy_remove_proxies``
    Delete proxies.

    Parameters: ``names``, ``base_url='http://127.0.0.1:8474'``, ``timeout=5.0``.

``LD_chaos_network_delay``
    Return a Chaos Mesh manifest that delays traffic.

    Parameters: ``name``, ``namespace``, ``selector_labels``, ``latency='100ms'``, ``duration='30s'``.

``LD_chaos_apply_manifest``
    Apply a manifest with ``kubectl``.

    Parameters: ``manifest``, ``namespace=None``, ``timeout=30.0``.

``LD_chaos_delete_manifest``
    Delete what a manifest created.

    Parameters: ``manifest``, ``namespace=None``, ``timeout=30.0``.

``LD_start_stub_server``
    Start a small HTTP server with fixed answers.

    Parameters: ``rules``, ``host='127.0.0.1'``, ``port=0``. Python: ``start_stub_server``.

``LD_stop_stub_server``
    Stop it.

    No parameters. Python: ``stop_stub_server``.

Security probes
---------------

``LD_run_owasp_checks``
    Check a response for common API weaknesses.

    Parameters: ``response_body``, ``headers``, ``records``, ``sensitive_fields``. Python: ``run_owasp_checks``.

``LD_probe_rate_limit``
    Send requests until the server limits them.

    Parameters: ``url``, ``method='GET'``, ``burst=100``, ``delay_ms=0``, ``timeout=2.0``, ``headers=None``, ``rate_limit_statuses=None``. Python: ``probe_rate_limit``.

``LD_expand_task_fuzz``
    Return mutated variants of a task.

    Parameters: ``task``, ``count=5``. Python: ``expand_task_fuzz``.

``LD_mutate_json``
    Return mutated variants of a JSON object.

    Parameters: ``seed``, ``count=5``. Python: ``mutate_json``.

``LD_mutate_string``
    Return mutated variants of a text.

    Parameters: ``seed``, ``count=5``. Python: ``mutate_string``.

``LD_craft_jwt_attack_pack``
    Return all manipulated JWTs below at once.

    Parameters: ``claims``, ``public_key_pem=None``, ``hmac_secret=''``.

``LD_craft_alg_none_token``
    Return a JWT without a signature.

    Parameters: ``claims``. Python: ``craft_alg_none_token``.

``LD_craft_alg_confusion_token``
    Return a JWT signed with the public key as an HMAC secret.

    Parameters: ``claims``, ``public_key_pem``. Python: ``craft_alg_confusion_token``.

``LD_craft_expired_token``
    Return an expired JWT.

    Parameters: ``claims``, ``secret``, ``seconds_ago=3600``. Python: ``craft_expired_token``.

``LD_craft_kid_traversal_token``
    Return a JWT whose ``kid`` names another file.

    Parameters: ``claims``, ``kid_path='../../dev/null'``, ``secret=''``. Python: ``craft_kid_traversal_token``.

``LD_graphql_attack_pack``
    Return the three GraphQL probes below at once.

    Parameters: ``field='viewer'``, ``depth=20``, ``aliases=100``. Python: ``graphql_attack_pack``.

``LD_graphql_introspection_payload``
    Return an introspection query.

    No parameters. Python: ``build_introspection_payload``.

``LD_graphql_depth_attack``
    Return a deeply nested query.

    Parameters: ``depth=20``, ``leaf_field='id'``. Python: ``build_depth_attack``.

``LD_graphql_alias_batching``
    Return a query that asks for one field many times.

    Parameters: ``field='viewer'``, ``aliases=100``. Python: ``build_alias_batching_attack``.

``LD_ssrf_targets``
    Return addresses that a server should not fetch.

    No parameters. Python: ``build_ssrf_targets``.

``LD_render_ssrf_tasks``
    Return one task per such address.

    Parameters: ``template_task``. Python: ``render_ssrf_tasks``.

``LD_find_metadata_leak``
    Look for cloud metadata in a response.

    Parameters: ``body``. Python: ``find_metadata_leak``.

``LD_smuggling_attack_pack``
    Return the three request smuggling payloads below at once.

    Parameters: ``host``, ``path='/'``. Python: ``smuggling_attack_pack``.

``LD_smuggling_cl_te``
    Return a CL.TE payload.

    Parameters: ``host``, ``path='/'``. Python: ``build_cl_te``.

``LD_smuggling_te_cl``
    Return a TE.CL payload.

    Parameters: ``host``, ``path='/'``. Python: ``build_te_cl``.

``LD_smuggling_te_te``
    Return a TE.TE payload.

    Parameters: ``host``, ``path='/'``. Python: ``build_te_te``.

Audit and sharing
-----------------

``LD_append_audit_entry``
    Add a line to an audit log.

    Parameters: ``log_path``, ``action``, ``user=None``, ``details=None``. Python: ``append_audit_entry``.

``LD_read_audit_log``
    Read an audit log.

    Parameters: ``log_path``. Python: ``read_audit_log``.

``LD_issue_share_link``
    Return a signed link to a report that expires.

    Parameters: ``base_url``, ``report_path``, ``secret``, ``expires_in_seconds=86400``, ``extra_claims=None``. Python: ``issue_share_link``.

``LD_verify_share_link``
    Check the token of such a link.

    Parameters: ``token``, ``secret``. Python: ``verify_share_link``.
