.. This page is written by scripts/docs_reference.py. Edit the texts in docs/reference instead.

命令參考
========

所有 ``LD_*`` 命令與參數。命令可從動作檔、控制用 socket 與 MCP 伺服器執行，寫法見 :doc:`../action_executor/action_executor_doc`。大部分命令也有對應的 ``je_load_density`` Python 函式。

執行與控制
----------

``LD_start_test``
    執行負載測試。

    參數：``user_detail_dict``、``user_count=50``、``spawn_rate=10``、``test_time=60``、``web_ui_dict=None``、``runner_mode='local'``、``load_shape=None``、``shape_config=None``、``**kwargs``。Python：``start_test``。

``LD_execute_action``
    執行另一份動作清單。

    參數：``action_list``。Python：``execute_action``。

``LD_execute_files``
    依序執行多個動作檔。

    參數：``execute_files_list``。Python：``execute_files``。

``LD_add_package_to_executor``
    將套件的函式加入為命令；環境必須先允許該套件。

    參數：``package``。

``LD_start_socket_server``
    啟動控制用 socket。

    參數：``*args``、``**kwargs``。

``LD_find_breaking_point``
    尋找目標能承受的最多使用者數；``probe`` 是 Python 函式。只適合在 Python 中使用：動作檔無法放入函式。

    參數：``probe``、``min_users=1``、``max_users=1000``、``failure_threshold=0.01``、``max_iterations=12``。Python：``find_breaking_point``。

變數與測試資料
--------------

``LD_register_variable``
    設定一個變數。

    參數：``name``、``value``。Python：``register_variable``。

``LD_register_variables``
    設定多個變數。

    參數：``variables``。Python：``register_variables``。

``LD_register_csv_source``
    從 CSV 檔讀取資料列。

    參數：``name``、``file_path``、``cycle=True``。Python：``register_csv_source``。

``LD_register_csv_sources``
    從多個 CSV 檔讀取資料列。

    參數：``sources``。Python：``register_csv_sources``。

``LD_register_db_source``
    從資料庫查詢讀取資料列。

    參數：``name``、``connection_string``、``query``、``cycle=True``。Python：``register_db_source``。

``LD_register_db_sources``
    從多個查詢讀取資料列。

    參數：``sources``。Python：``register_db_sources``。

``LD_clear_resolver``
    清除所有變數與資料來源。

    沒有參數。

``LD_build_user``
    產生一位虛構使用者，包含名稱、電子郵件與密碼。

    參數：``overrides=None``。Python：``build_user``。

``LD_build_user_pool``
    產生多位虛構使用者。

    參數：``count``、``overrides=None``。Python：``build_user_pool``。

``LD_apply_db_fixture``
    在測試前執行 SQL 陳述式。

    參數：``database_url``、``setup_sql=None``、``teardown_sql=None``。Python：``apply_fixture``。

``LD_run_db_teardown``
    執行 fixture 的 ``teardown_sql``。

    參數：``fixture``。Python：``run_teardown``。

``LD_pii_scrub``
    取代一個值及其內容中的個人資料。

    參數：``value``。

``LD_pii_scrub_string``
    取代文字中的個人資料。

    參數：``text``。

紀錄與已儲存的執行
------------------

``LD_summary``
    傳回紀錄的總計與百分位數。

    參數：``success=None``、``failures=None``。Python：``build_summary``。

``LD_configure_records``
    決定每筆請求保留多少內容。

    參數：``response_bodies='failures'``、``max_body_chars=10000``、``max_records=None``。Python：``configure_records``。

``LD_clear_records``
    清除所有紀錄。

    沒有參數。

``LD_persist_records``
    將紀錄存成 SQLite 檔中的一次執行。

    參數：``database_path``、``label=None``、``metadata=None``。Python：``persist_records``。

``LD_list_runs``
    列出已儲存的執行。

    參數：``database_path``、``limit=20``。Python：``list_runs``。

``LD_fetch_run_records``
    讀取某次執行的紀錄。

    參數：``database_path``、``run_id``。Python：``fetch_run_records``。

``LD_tag_run``
    為已儲存的執行加上標籤。

    參數：``database_path``、``run_id``、``tags``。Python：``tag_run``。

``LD_list_tags``
    讀取某次執行的標籤。

    參數：``database_path``、``run_id``。Python：``list_tags``。

``LD_search_runs_by_tag``
    以標籤尋找已儲存的執行。

    參數：``database_path``、``key``、``value``。Python：``search_runs_by_tag``。

報告
----

``LD_generate_html_report``
    輸出 HTML 報告。

    參數：``html_name='default_name'``。Python：``generate_html_report``。

``LD_generate_html``
    傳回 HTML 報告的內容，不寫入檔案。

    沒有參數。Python：``generate_html``。

``LD_generate_json_report``
    將成功與失敗分別寫成兩個 JSON 檔。

    參數：``json_file_name='default_name'``。Python：``generate_json_report``。

``LD_generate_json``
    傳回 JSON 紀錄，不寫入檔案。

    沒有參數。Python：``generate_json``。

``LD_generate_xml_report``
    將成功與失敗分別寫成兩個 XML 檔。

    參數：``xml_file_name='default_name'``。Python：``generate_xml_report``。

``LD_generate_xml``
    傳回 XML 文字，不寫入檔案。

    沒有參數。Python：``generate_xml``。

``LD_generate_csv_report``
    將所有請求寫成一個 CSV 檔。

    參數：``csv_name='default_name'``。Python：``generate_csv_report``。

``LD_generate_junit_report``
    輸出供 CI 系統使用的 JUnit XML。

    參數：``report_name='loaddensity-junit'``。Python：``generate_junit_report``。

``LD_generate_summary_report``
    將總計與百分位數寫成 JSON。

    參數：``report_name='loaddensity-summary'``。Python：``generate_summary_report``。

``LD_generate_markdown_report``
    輸出易讀的 Markdown 結果。

    參數：``report_name='loaddensity-report'``、``title='LoadDensity run'``、``rules=None``、``github_step_summary=False``。Python：``generate_markdown_report``。

``LD_generate_chart_report``
    將回應時間與吞吐量畫成 PNG 檔。

    參數：``report_name='loaddensity-charts'``、``bucket_size_seconds=1.0``、``max_buckets=10000``。Python：``generate_chart_report``。

``LD_generate_histogram_report``
    將回應時間分布畫成 PNG 檔。

    參數：``report_name='loaddensity-histogram'``、``bins=50``。Python：``generate_histogram_report``。

``LD_generate_pdf_report``
    輸出單頁 PDF。

    參數：``report_name='loaddensity-summary'``、``summary=None``、``title='LoadDensity run'``。Python：``generate_pdf_report``。

``LD_generate_excel_report``
    將所有請求寫成 XLSX 檔。

    參數：``report_name='loaddensity-records'``、``extra_label=None``。Python：``generate_excel_report``。

``LD_generate_allure_report``
    輸出 Allure 的結果檔。

    參數：``output_dir='allure-results'``、``label=None``。Python：``generate_allure_report``。

``LD_generate_sarif_report``
    將失敗寫成 SARIF，供程式碼掃描使用。

    參數：``report_name='loaddensity-sarif'``、``tool_version='1.0'``、``extra_records=None``。Python：``generate_sarif_report``。

``LD_generate_cyclonedx_report``
    輸出已安裝套件的 CycloneDX 清單。

    參數：``report_name='loaddensity-sbom'``。Python：``generate_cyclonedx_report``。

``LD_generate_service_map``
    輸出端點之間的呼叫順序關係。

    參數：``report_name='loaddensity-service-map'``、``min_weight=1``。Python：``generate_service_map``。

``LD_generate_cost_report``
    估算執行成本。

    參數：``report_name='loaddensity-cost'``、``duration_seconds=0.0``、``workers=1``、``hourly_rate_usd=0.05``、``egress_gb=0.0``、``egress_rate_usd_per_gb=0.09``、``extras_usd=None``。Python：``generate_cost_report``。

目標與比較
----------

``LD_assert_sla``
    規則不成立時失敗。

    參數：``rules``、``summary=None``。Python：``assert_sla``。

``LD_evaluate_sla``
    傳回每條規則的結果，但不會失敗。

    參數：``rules``、``summary=None``。Python：``evaluate_sla``。

``LD_calibrate_sla``
    依最近幾次執行建議可通過的規則。

    參數：``database_path``、``runs_to_use=10``、``tolerance_pct=10.0``、``name_filter=None``。Python：``calibrate_sla``。

``LD_diff_runs``
    比較兩次已儲存的執行。

    參數：``database_path``、``baseline_run_id``、``current_run_id``、``tolerance=0.1``。Python：``diff_runs``。

``LD_trend_runs``
    顯示最近幾次執行的變化。

    參數：``database_path``、``limit=10``、``name_filter=None``。Python：``trend_runs``。

``LD_canary_verdict``
    依兩份摘要決定 ``promote`` 或 ``rollback``。

    參數：``baseline_summary``、``candidate_summary``、``sla_rules``、``tolerance_pct=10.0``。Python：``canary_verdict``。

``LD_cluster_errors``
    將相似的錯誤訊息分組。

    參數：``records=None``。Python：``cluster_errors``。

``LD_build_root_cause_prompt``
    整理語言模型尋找原因所需的資料，不會傳送任何內容。

    參數：``diff_report``、``error_clusters``、``summary``、``extra_context=None``、``include_git_log=True``。Python：``build_root_cause_prompt``。

``LD_render_prompt_text``
    將上述資料轉成文字。

    參數：``context``。Python：``render_prompt_text``。

執行期間的防護
--------------

``LD_install_failure_budget``
    失敗請求過多時停止執行。

    參數：``threshold=0.05``、``window_seconds=30.0``、``min_samples=50``。Python：``install_failure_budget``。

``LD_uninstall_failure_budget``
    移除上述防護。

    沒有參數。Python：``uninstall_failure_budget``。

``LD_install_sla_guard``
    持續違反規則時停止執行。

    參數：``rules``、``window_seconds=30.0``、``min_samples=50``、``grace_seconds=0.0``、``breaches=3``。Python：``install_sla_guard``。

``LD_uninstall_sla_guard``
    移除上述防護。

    沒有參數。Python：``uninstall_sla_guard``。

``LD_install_network_conditioner``
    為請求加入延遲與遺失。

    參數：``latency_ms=0.0``、``jitter_ms=0.0``、``loss_rate=0.0``、``name_filter=None``。Python：``install_network_conditioner``。

``LD_uninstall_network_conditioner``
    移除上述設定。

    沒有參數。Python：``uninstall_network_conditioner``。

儀表板與指標
------------

``LD_start_dashboard``
    啟動即時頁面。

    參數：``host='127.0.0.1'``、``port=8765``、``refresh_seconds=1.0``、``window_seconds=10.0``。Python：``start_dashboard``。

``LD_stop_dashboard``
    停止。

    沒有參數。Python：``stop_dashboard``。

``LD_start_prometheus_exporter``
    提供指標給 Prometheus。

    參數：``port=9646``、``addr='127.0.0.1'``。Python：``start_prometheus_exporter``。

``LD_stop_prometheus_exporter``
    停止計數；連接埠會保持開啟到程序結束。

    沒有參數。Python：``stop_prometheus_exporter``。

``LD_start_influxdb_sink``
    將每筆請求送到 InfluxDB。

    參數：``transport='udp'``、``host='127.0.0.1'``、``port=8089``、``url=None``、``token=None``、``measurement='loaddensity_request'``、``timeout=2.0``。Python：``start_influxdb_sink``。

``LD_stop_influxdb_sink``
    停止。

    沒有參數。Python：``stop_influxdb_sink``。

``LD_start_opentelemetry_exporter``
    透過 OTLP 傳送指標。

    參數：``endpoint=None``、``service_name='loaddensity'``、``export_interval_ms=5000``。Python：``start_opentelemetry_exporter``。

``LD_stop_opentelemetry_exporter``
    停止。

    沒有參數。Python：``stop_opentelemetry_exporter``。

``LD_start_opentelemetry_tracing_exporter``
    透過 OTLP 為每筆請求傳送追蹤 span。

    參數：``endpoint=None``、``service_name='loaddensity'``。Python：``start_opentelemetry_tracing_exporter``。

``LD_stop_opentelemetry_tracing_exporter``
    停止。

    沒有參數。Python：``stop_opentelemetry_tracing_exporter``。

``LD_start_statsd_sink``
    將指標送到 StatsD 或 Datadog 代理程式。

    參數：``host='127.0.0.1'``、``port=8125``、``prefix='loaddensity'``。Python：``start_statsd_sink``。

``LD_stop_statsd_sink``
    停止。

    沒有參數。Python：``stop_statsd_sink``。

``LD_start_datadog_apm_exporter``
    為每筆請求傳送 Datadog span。

    參數：``service='loaddensity'``、``env=None``、``agent_url=None``。Python：``start_datadog_apm_exporter``。

``LD_stop_datadog_apm_exporter``
    停止。

    沒有參數。Python：``stop_datadog_apm_exporter``。

通知
----

``LD_post_slack_summary``
    將結果張貼到 Slack。

    參數：``webhook_url``、``summary=None``、``title='LoadDensity run'``、``timeout=5.0``。Python：``post_slack_summary``。

``LD_post_teams_summary``
    將結果張貼到 Microsoft Teams。

    參數：``webhook_url``、``summary=None``、``title='LoadDensity run'``、``timeout=5.0``。Python：``post_teams_summary``。

``LD_post_pagerduty_event``
    在 PagerDuty 建立事件。

    參數：``routing_key``、``summary=None``、``title='LoadDensity SLA breach'``、``severity='error'``、``api_url='https://events.pagerduty.com/v2/enqueue'``、``timeout=5.0``。Python：``post_pagerduty_event``。

``LD_post_opsgenie_alert``
    在 Opsgenie 建立警示。

    參數：``api_key``、``summary=None``、``message='LoadDensity SLA breach'``、``priority='P3'``、``api_url='https://api.opsgenie.com/v2/alerts'``、``timeout=5.0``。Python：``post_opsgenie_alert``。

``LD_post_gitlab_mr_summary``
    在 GitLab 合併請求留言。

    參數：``project_id``、``merge_request_iid``、``token``、``summary=None``、``base_url='https://gitlab.com/api/v4'``、``title='LoadDensity run'``、``timeout=5.0``。Python：``post_gitlab_mr_summary``。

``LD_emit_github_annotations``
    將失敗輸出為 GitHub 註解。

    參數：``title='LoadDensity'``。Python：``emit_github_annotations``。

匯入與錄製
----------

``LD_load_har``
    讀取 HAR 檔。

    參數：``file_path``。Python：``load_har``。

``LD_har_to_tasks``
    將 HAR 文件轉成任務。

    參數：``har``、``include=None``、``exclude=None``。Python：``har_to_tasks``。

``LD_har_to_action_json``
    將 HAR 文件轉成動作文件。

    參數：``har``、``user='fast_http_user'``、``user_count=10``、``spawn_rate=5``、``test_time=60``、``include=None``、``exclude=None``。Python：``har_to_action_json``。

``LD_load_postman_collection``
    讀取 Postman collection。

    參數：``file_path``。Python：``load_postman_collection``。

``LD_postman_to_tasks``
    將 collection 轉成任務。

    參數：``collection``。Python：``postman_to_tasks``。

``LD_postman_to_action_json``
    將 collection 轉成動作文件。

    參數：``collection``、``user='fast_http_user'``、``user_count=10``、``spawn_rate=5``、``test_time=60``。Python：``postman_to_action_json``。

``LD_load_openapi``
    讀取 OpenAPI 描述。

    參數：``file_path``。Python：``load_openapi``。

``LD_openapi_to_tasks``
    將描述轉成任務。

    參數：``spec``、``base_url=None``。Python：``openapi_to_tasks``。

``LD_openapi_to_action_json``
    將描述轉成動作文件。

    參數：``spec``、``user='fast_http_user'``、``user_count=10``、``spawn_rate=5``、``test_time=60``。Python：``openapi_to_action_json``。

``LD_generate_from_openapi``
    讀取 OpenAPI 檔並傳回動作文件。

    參數：``openapi_path``、``user='fast_http_user'``、``user_count=20``、``spawn_rate=5``、``test_time=60``、``variables=None``、``base_url=None``。Python：``generate_from_openapi``。

``LD_curl_to_task``
    將一個 cURL 指令轉成任務。

    參數：``command``。Python：``curl_to_task``。

``LD_generate_from_curls``
    將多個 cURL 指令轉成動作文件。

    參數：``curls``、``user='fast_http_user'``、``user_count=20``、``spawn_rate=5``、``test_time=60``、``variables=None``。Python：``generate_from_curls``。

``LD_load_k6_script``
    讀取 k6 腳本。

    參數：``file_path``。Python：``load_k6_script``。

``LD_k6_script_to_tasks``
    將 k6 腳本的 ``http`` 呼叫轉成任務。

    參數：``source``。Python：``k6_script_to_tasks``。

``LD_k6_script_to_action_json``
    將 k6 腳本轉成動作文件。

    參數：``source``、``user='fast_http_user'``、``user_count=10``、``spawn_rate=5``、``test_time=60``。Python：``k6_script_to_action_json``。

``LD_load_jmeter_jmx``
    讀取 JMeter 計畫。

    參數：``file_path``。Python：``load_jmeter_jmx``。

``LD_jmeter_to_tasks``
    將 JMeter 計畫轉成任務。

    參數：``root``。Python：``jmeter_to_tasks``。

``LD_jmeter_to_action_json``
    將 JMeter 計畫轉成動作文件。

    參數：``root``、``user='fast_http_user'``、``user_count=10``、``spawn_rate=5``、``test_time=60``。Python：``jmeter_to_action_json``。

``LD_cdp_discover_targets``
    列出以偵錯模式啟動的 Chrome 分頁。

    參數：``devtools_url='http://127.0.0.1:9222'``。

``LD_cdp_capture_session``
    錄製某個分頁的請求。

    參數：``target_ws_url``、``duration_seconds=30.0``、``timeout_seconds=1.0``。Python：``capture_cdp_session``。

``LD_cdp_capture_to_har``
    將某個分頁的請求錄製成 HAR 檔。

    參數：``target_ws_url``、``output_path``、``duration_seconds=30.0``。Python：``capture_cdp_to_har``。

動作檔
------

``LD_lint_action``
    檢查動作文件。

    參數：``actions``、``known_commands=None``。Python：``lint_action``。

``LD_lint_action_file``
    檢查動作檔。

    參數：``path``、``known_commands=None``。Python：``lint_action_file``。

``LD_format_action_document``
    傳回格式一致的動作文件。

    參數：``doc``。Python：``format_action_document``。

``LD_format_action_file``
    直接格式化動作檔。

    參數：``file_path``、``indent=2``。Python：``format_action_file``。

``LD_format_action_string``
    格式化動作文件的文字。

    參數：``text``、``indent=2``。Python：``format_action_string``。

``LD_export_schema``
    輸出動作檔的 JSON Schema。

    參數：``path``、``known_commands=None``。Python：``export_schema``。

``LD_read_action_yaml``
    從 YAML 讀取動作文件。

    參數：``yaml_file_path``。Python：``read_action_yaml``。

``LD_write_action_yaml``
    將動作文件寫成 YAML。

    參數：``yaml_save_path``、``action_doc``。Python：``write_action_yaml``。

``LD_read_action_toml``
    從 TOML 讀取動作文件。

    參數：``toml_file_path``。Python：``read_action_toml``。

``LD_write_action_toml``
    將動作文件寫成 TOML。

    參數：``toml_save_path``、``action_doc``。Python：``write_action_toml``。

``LD_index_catalog``
    收集多個資料夾中的動作檔與其中繼資料。

    參數：``directories``。Python：``index_catalog``。

``LD_search_catalog``
    篩選上述清單。

    參數：``entries``、``tag=None``、``owner=None``、``text=None``。Python：``search_catalog``。

故障注入與替身
--------------

``LD_toxiproxy_create_proxy``
    在 Toxiproxy 建立代理。

    參數：``name``、``listen``、``upstream``、``enabled=True``、``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_list_proxies``
    列出代理。

    參數：``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_add_toxic``
    為代理加入任何 toxic。

    參數：``proxy_name``、``toxic_name``、``toxic_type``、``attributes``、``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_remove_toxic``
    移除 toxic。

    參數：``proxy_name``、``toxic_name``、``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_install_latency``
    降低代理的反應速度。

    參數：``proxy_name``、``latency_ms``、``jitter_ms=0``、``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_install_bandwidth``
    限制代理的頻寬。

    參數：``proxy_name``、``rate_kbps``、``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_reset_all``
    移除所有 toxic 並啟用所有代理。

    參數：``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_toxiproxy_remove_proxies``
    刪除代理。

    參數：``names``、``base_url='http://127.0.0.1:8474'``、``timeout=5.0``。

``LD_chaos_network_delay``
    傳回延遲流量的 Chaos Mesh manifest。

    參數：``name``、``namespace``、``selector_labels``、``latency='100ms'``、``duration='30s'``。

``LD_chaos_apply_manifest``
    以 ``kubectl`` 套用 manifest。

    參數：``manifest``、``namespace=None``、``timeout=30.0``。

``LD_chaos_delete_manifest``
    刪除 manifest 建立的內容。

    參數：``manifest``、``namespace=None``、``timeout=30.0``。

``LD_start_stub_server``
    啟動回應固定內容的小型 HTTP 伺服器。

    參數：``rules``、``host='127.0.0.1'``、``port=0``。Python：``start_stub_server``。

``LD_stop_stub_server``
    停止。

    沒有參數。Python：``stop_stub_server``。

安全性探測
----------

``LD_run_owasp_checks``
    檢查回應是否有常見的 API 弱點。

    參數：``response_body``、``headers``、``records``、``sensitive_fields``。Python：``run_owasp_checks``。

``LD_probe_rate_limit``
    持續送出請求，直到伺服器限流。

    參數：``url``、``method='GET'``、``burst=100``、``delay_ms=0``、``timeout=2.0``、``headers=None``、``rate_limit_statuses=None``。Python：``probe_rate_limit``。

``LD_expand_task_fuzz``
    傳回任務的變異版本。

    參數：``task``、``count=5``。Python：``expand_task_fuzz``。

``LD_mutate_json``
    傳回 JSON 物件的變異版本。

    參數：``seed``、``count=5``。Python：``mutate_json``。

``LD_mutate_string``
    傳回文字的變異版本。

    參數：``seed``、``count=5``。Python：``mutate_string``。

``LD_craft_jwt_attack_pack``
    一次傳回下列所有被竄改的 JWT。

    參數：``claims``、``public_key_pem=None``、``hmac_secret=''``。

``LD_craft_alg_none_token``
    傳回沒有簽章的 JWT。

    參數：``claims``。Python：``craft_alg_none_token``。

``LD_craft_alg_confusion_token``
    傳回以公鑰作為 HMAC 密鑰簽署的 JWT。

    參數：``claims``、``public_key_pem``。Python：``craft_alg_confusion_token``。

``LD_craft_expired_token``
    傳回已過期的 JWT。

    參數：``claims``、``secret``、``seconds_ago=3600``。Python：``craft_expired_token``。

``LD_craft_kid_traversal_token``
    傳回 ``kid`` 指向其他檔案的 JWT。

    參數：``claims``、``kid_path='../../dev/null'``、``secret=''``。Python：``craft_kid_traversal_token``。

``LD_graphql_attack_pack``
    一次傳回下列三種 GraphQL 探測。

    參數：``field='viewer'``、``depth=20``、``aliases=100``。Python：``graphql_attack_pack``。

``LD_graphql_introspection_payload``
    傳回 introspection 查詢。

    沒有參數。Python：``build_introspection_payload``。

``LD_graphql_depth_attack``
    傳回深層巢狀查詢。

    參數：``depth=20``、``leaf_field='id'``。Python：``build_depth_attack``。

``LD_graphql_alias_batching``
    傳回重複要求同一欄位的查詢。

    參數：``field='viewer'``、``aliases=100``。Python：``build_alias_batching_attack``。

``LD_ssrf_targets``
    傳回伺服器不應存取的位址。

    沒有參數。Python：``build_ssrf_targets``。

``LD_render_ssrf_tasks``
    為每個上述位址傳回一個任務。

    參數：``template_task``。Python：``render_ssrf_tasks``。

``LD_find_metadata_leak``
    在回應中尋找雲端中繼資料。

    參數：``body``。Python：``find_metadata_leak``。

``LD_smuggling_attack_pack``
    一次傳回下列三種請求走私內容。

    參數：``host``、``path='/'``。Python：``smuggling_attack_pack``。

``LD_smuggling_cl_te``
    傳回 CL.TE 內容。

    參數：``host``、``path='/'``。Python：``build_cl_te``。

``LD_smuggling_te_cl``
    傳回 TE.CL 內容。

    參數：``host``、``path='/'``。Python：``build_te_cl``。

``LD_smuggling_te_te``
    傳回 TE.TE 內容。

    參數：``host``、``path='/'``。Python：``build_te_te``。

稽核與分享
----------

``LD_append_audit_entry``
    在稽核日誌加入一行。

    參數：``log_path``、``action``、``user=None``、``details=None``。Python：``append_audit_entry``。

``LD_read_audit_log``
    讀取稽核日誌。

    參數：``log_path``。Python：``read_audit_log``。

``LD_issue_share_link``
    傳回會過期的簽章報告連結。

    參數：``base_url``、``report_path``、``secret``、``expires_in_seconds=86400``、``extra_claims=None``。Python：``issue_share_link``。

``LD_verify_share_link``
    檢查上述連結的權杖。

    參數：``token``、``secret``。Python：``verify_share_link``。
