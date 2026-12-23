.. This page is written by scripts/docs_reference.py. Edit the texts in docs/reference instead.

Python API
==========

Everything here can be imported from ``je_load_density``. ``TaskSet``, ``SequentialTaskSet`` and ``task`` can too; they are Locust's.

.. currentmodule:: je_load_density

Running tests
-------------

.. autofunction:: add_command_to_executor

.. autoclass:: AsyncRunHandle
   :members:

.. autofunction:: build_load_shape

.. autofunction:: create_env

.. autofunction:: execute_action

.. autofunction:: execute_files

.. autodata:: executor

.. autoclass:: FsmRunner
   :members:

.. autofunction:: get_throttle

.. autofunction:: jar_for_user

.. autodata:: locust_wrapper_proxy

.. autofunction:: prepare_env

.. autofunction:: reset_all_jars

.. autofunction:: reset_throttles

.. autofunction:: reset_user_jar

.. autoclass:: RpsThrottle
   :members:

.. autofunction:: run_async_load

.. autofunction:: SoakShape

.. autofunction:: SpikeShape

.. autofunction:: StagesShape

.. autofunction:: start_test

Test data and variables
-----------------------

.. autofunction:: apply_fixture

.. autofunction:: build_user

.. autofunction:: build_user_pool

.. autofunction:: find_pii

.. autofunction:: get_resolver

.. autodata:: parameter_resolver

.. autofunction:: pii_scrub

.. autofunction:: pii_scrub_string

.. autofunction:: register_csv_source

.. autofunction:: register_csv_sources

.. autofunction:: register_db_source

.. autofunction:: register_db_sources

.. autofunction:: register_session_variable

.. autofunction:: register_variable

.. autofunction:: register_variables

.. autofunction:: resolve

.. autofunction:: run_teardown

.. autofunction:: use_resolver

Logging in
----------

.. autofunction:: decode_jwt

.. autofunction:: fetch_client_credentials_token

.. autofunction:: fetch_password_token

.. autoclass:: OAuth2Client
   :members:

.. autofunction:: refresh_token

.. autofunction:: sign_aws_request

.. autofunction:: sign_jwt

Records and saved runs
----------------------

.. autofunction:: append_audit_entry

.. autofunction:: configure_records

.. autofunction:: fetch_run_records

.. autofunction:: index_catalog

.. autofunction:: issue_share_link

.. autofunction:: list_runs

.. autofunction:: list_tags

.. autofunction:: persist_records

.. autofunction:: read_audit_log

.. autofunction:: search_catalog

.. autofunction:: search_runs_by_tag

.. autofunction:: tag_run

.. autodata:: test_record_instance

.. autofunction:: verify_share_link

Reports
-------

.. autofunction:: build_markdown_report

.. autofunction:: build_service_map

.. autofunction:: build_summary

.. autofunction:: canary_verdict

.. autofunction:: emit_github_annotations

.. autofunction:: estimate_run_cost

.. autofunction:: format_github_annotation

.. autofunction:: generate_allure_report

.. autofunction:: generate_chart_report

.. autofunction:: generate_cost_report

.. autofunction:: generate_csv_report

.. autofunction:: generate_cyclonedx_report

.. autofunction:: generate_excel_report

.. autofunction:: generate_histogram_report

.. autofunction:: generate_html

.. autofunction:: generate_html_report

.. autofunction:: generate_json

.. autofunction:: generate_json_report

.. autofunction:: generate_junit_report

.. autofunction:: generate_markdown_report

.. autofunction:: generate_pdf_report

.. autofunction:: generate_sarif_report

.. autofunction:: generate_service_map

.. autofunction:: generate_summary_report

.. autofunction:: generate_xml

.. autofunction:: generate_xml_report

Rules and comparisons
---------------------

.. autofunction:: assert_sla

.. autoclass:: AutoTuner
   :members:

.. autofunction:: build_root_cause_prompt

.. autofunction:: calibrate_sla

.. autofunction:: cluster_errors

.. autofunction:: diff_runs

.. autofunction:: evaluate_sla

.. autofunction:: find_breaking_point

.. autofunction:: install_sla_guard

.. autofunction:: render_prompt_text

.. autoclass:: SlaBreachError
   :members:

.. autofunction:: summarise_records

.. autofunction:: trend_runs

.. autofunction:: uninstall_sla_guard

Stopping and stressing
----------------------

.. autoclass:: AdaptiveRetryPolicy
   :members:

.. autofunction:: chaos_apply_manifest

.. autofunction:: chaos_build_network_delay

.. autofunction:: chaos_delete_manifest

.. autoclass:: CircuitOpenError
   :members:

.. autofunction:: classify_error

.. autoclass:: FailureBudget
   :members:

.. autofunction:: install_failure_budget

.. autofunction:: install_network_conditioner

.. autoclass:: NetworkConditioner
   :members:

.. autoclass:: PreflightError
   :members:

.. autoclass:: ProcessSupervisor
   :members:

.. autofunction:: run_with_retry

.. autoclass:: RunAbortedError
   :members:

.. autofunction:: start_stub_server

.. autofunction:: stop_stub_server

.. autofunction:: toxiproxy_add_toxic

.. autofunction:: toxiproxy_create_proxy

.. autofunction:: toxiproxy_install_bandwidth

.. autofunction:: toxiproxy_install_latency

.. autofunction:: toxiproxy_list_proxies

.. autofunction:: toxiproxy_remove_proxies

.. autofunction:: toxiproxy_remove_toxic

.. autofunction:: toxiproxy_reset_all

.. autofunction:: uninstall_failure_budget

.. autofunction:: uninstall_network_conditioner

.. autofunction:: with_watchdog

Live page, metrics and notifications
------------------------------------

.. autofunction:: build_gitlab_mr_note

.. autofunction:: build_opsgenie_alert

.. autofunction:: build_pagerduty_event

.. autofunction:: build_slack_summary

.. autofunction:: build_teams_summary

.. autofunction:: post_gitlab_mr_summary

.. autofunction:: post_opsgenie_alert

.. autofunction:: post_pagerduty_event

.. autofunction:: post_slack_summary

.. autofunction:: post_teams_summary

.. autofunction:: snapshot_metrics

.. autofunction:: start_dashboard

.. autofunction:: start_datadog_apm_exporter

.. autofunction:: start_influxdb_sink

.. autofunction:: start_opentelemetry_exporter

.. autofunction:: start_opentelemetry_tracing_exporter

.. autofunction:: start_prometheus_exporter

.. autofunction:: start_statsd_sink

.. autofunction:: stop_dashboard

.. autofunction:: stop_datadog_apm_exporter

.. autofunction:: stop_influxdb_sink

.. autofunction:: stop_opentelemetry_exporter

.. autofunction:: stop_opentelemetry_tracing_exporter

.. autofunction:: stop_prometheus_exporter

.. autofunction:: stop_statsd_sink

Import and record
-----------------

.. autofunction:: capture_cdp_session

.. autofunction:: capture_cdp_to_har

.. autofunction:: cdp_discover_targets

.. autofunction:: curl_to_task

.. autofunction:: extract_field

.. autofunction:: generate_from_curls

.. autofunction:: generate_from_openapi

.. autofunction:: graphql_to_http_task

.. autofunction:: har_to_action_json

.. autofunction:: har_to_tasks

.. autofunction:: jmeter_to_action_json

.. autofunction:: jmeter_to_tasks

.. autofunction:: k6_script_to_action_json

.. autofunction:: k6_script_to_tasks

.. autofunction:: load_har

.. autofunction:: load_jmeter_jmx

.. autofunction:: load_k6_script

.. autofunction:: load_openapi

.. autofunction:: load_postman_collection

.. autofunction:: merge_actions

.. autofunction:: openapi_to_action_json

.. autofunction:: openapi_to_tasks

.. autofunction:: postman_to_action_json

.. autofunction:: postman_to_tasks

Action files
------------

.. autofunction:: action_json_schema

.. autodata:: callback_executor

.. autofunction:: create_project_dir

.. autofunction:: export_schema

.. autofunction:: format_action_document

.. autofunction:: format_action_file

.. autofunction:: format_action_string

.. autofunction:: get_dir_files_as_list

.. autofunction:: lint_action

.. autofunction:: lint_action_file

.. autofunction:: read_action_json

.. autofunction:: read_action_toml

.. autofunction:: read_action_yaml

.. autofunction:: write_action_json

.. autofunction:: write_action_toml

.. autofunction:: write_action_yaml

Several machines
----------------

.. autofunction:: invoke_lambda_workers

.. autofunction:: lambda_worker_handler

.. autofunction:: launch_aci_workers

.. autofunction:: launch_fargate_workers

.. autofunction:: run_cloud_run_job

.. autofunction:: start_load_density_socket_server

Security checks
---------------

.. autofunction:: build_alias_batching_attack

.. autofunction:: build_cl_te

.. autofunction:: build_depth_attack

.. autofunction:: build_introspection_payload

.. autofunction:: build_ssrf_targets

.. autofunction:: build_te_cl

.. autofunction:: build_te_te

.. autofunction:: check_broken_object_level_auth

.. autofunction:: check_excessive_data_exposure

.. autofunction:: check_security_headers

.. autofunction:: check_sensitive_token_leak

.. autofunction:: craft_alg_confusion_token

.. autofunction:: craft_alg_none_token

.. autofunction:: craft_expired_token

.. autofunction:: craft_jwt_attack_pack

.. autofunction:: craft_kid_traversal_token

.. autofunction:: expand_task_fuzz

.. autofunction:: find_metadata_leak

.. autofunction:: fuzz_query_string

.. autofunction:: graphql_attack_pack

.. autofunction:: mutate_json

.. autofunction:: mutate_string

.. autofunction:: probe_rate_limit

.. autofunction:: render_ssrf_tasks

.. autofunction:: run_owasp_checks

.. autofunction:: smuggling_attack_pack

Looking into LoadDensity
------------------------

.. autofunction:: available_locales

.. autofunction:: detect_growing_allocations

.. autofunction:: get_current_locale

.. autofunction:: memory_snapshot

.. autofunction:: profile_call

.. autofunction:: start_leak_detector

.. autofunction:: start_repl

.. autofunction:: stop_leak_detector

.. autofunction:: translate
